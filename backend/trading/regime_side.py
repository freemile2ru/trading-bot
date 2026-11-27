"""Trend or range — the side a burst book may take (2026-11-27).

The user, on the four burst books: "which should have a gate that either switched on the long or short and not both in a
trending market depending on the direction of the trend and both should only be turn on in a range market so come up
with the best way to determine this. research online."

The rule: BTC in an UP trend → the long books only (burst_up, burst_dip); DOWN → the short books only (burst_down,
burst_rip); RANGE → all four. For these books it replaces the short gate (trading/short_gate.py), which knows no range.

The reading: Wilder's ADX(14) on BTC's completed UTC days. A trend begins when ADX rises above ENTER (25) and lasts until
it falls below EXIT (20) or the directional lines cross; its direction is +DI against −DI; anything else is a range.

Why this one, and how much it is worth (research/regime_side_lab.py, docs/research/regime-side-2026-11-27.md). Published
out-of-sample support in crypto exists only for price against a moving average and the sign of past returns; ADX, the
efficiency ratio and the Choppiness Index carry vendor thresholds, and no source compares them. So five readings were
written down and scored on the books' own history (2026-07-27 → 11-23, 1,570 and 1,526 trades in the two parts):

                                      trades kept (mean)       trades refused (mean)
  the system's regime (20-day mean    +0.28% / −0.57%          +1.16% / +1.80%     ← refuses the books' best trades: the dip
    and the week)                                                                    and the up-burst earn most in a falling tape
  SMA50 band                          +0.94% / +0.82%          −1.48% / +1.71%
  efficiency ratio                    +0.64% / +1.06%          −0.44% / +1.13%
  7/14/28-day vote                    +0.79% / +0.01%          −0.81% / +2.11%
  ADX(14), 25 / 20                    +0.88% / +1.18%          −2.01% / +0.64%     ← this gate

None met the pre-set bar (refused trades below the kept ones AND below zero in both parts). ADX is the only reading under
which the kept trades beat the refused ones in both parts, and it changes state least (16 times a year against 82 for the
system's regime). It was picked AFTER the results were seen, against the lab's own tie-break (which named the system's
regime — the reading that would have cost the books most), so it is the least-bad choice, not a finding: the gate is on
because the user asked for it. Every entry it refuses is written down and scored at the book's own hold, and report()
shows what the refused trades would have made, so the forward record can say the gate is wrong.

Not changed: every other book's longs already need BTC in the "bull" state (trading/long_regime.py, 2026-11-23) and their
shorts the "bear" state (trading/short_gate.py). The lab scored the five readings on those too (three years of 4h legs):
none beats the current rule on both the unseen years and the last one, and shorts opened in a range lose more than shorts
opened in a down-trend under the current rule (−0.059R / −0.025R against −0.018R / −0.009R), so a range stays closed to them.

BURST_REGIME=off disables it (the short books then fall back to the short gate).
"""
from __future__ import annotations

import logging
import os
import time

import numpy as np
import pandas as pd

from storage import state as kv

logger = logging.getLogger("trading.regime_side")

RULE = os.getenv("BURST_REGIME", "adx").strip().lower()             # adx | off
N = int(os.getenv("REGIME_ADX_N", "14"))
ENTER = float(os.getenv("REGIME_ADX_ENTER", "25"))
EXIT = float(os.getenv("REGIME_ADX_EXIT", "20"))
DAYS = 250                                                          # history fetched: Wilder's smoothing and the hysteresis need a long run-in
UP, DOWN, RANGE = "up", "down", "range"
FEE_RT_PCT = 0.10
FAPI = "https://fapi.binance.com/fapi/v1"
_cache: dict = {"at": 0.0, "value": None}


def _k(*parts: str) -> str:
    return kv.key("regime_side", *parts)


def adx_frame(d: pd.DataFrame, n: int = N, enter: float = ENTER, exit_: float = EXIT) -> pd.DataFrame:
    """Per completed day of `d` (columns h, l, c): adx, pdi, ndi and the state at that day's close."""
    h, lo, c = d["h"].astype(float), d["l"].astype(float), d["c"].astype(float)
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    up_m, dn_m = h.diff(), -lo.diff()
    pdm = pd.Series(np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0), index=d.index)
    ndm = pd.Series(np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0), index=d.index)
    w = lambda x: x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    pdi, ndi = 100 * w(pdm) / w(tr), 100 * w(ndm) / w(tr)
    adx = w(100 * (pdi - ndi).abs() / (pdi + ndi))
    states, st = [], RANGE
    for a, p, m in zip(adx.values, pdi.values, ndi.values):
        if not np.isfinite(a):
            states.append(None)
            continue
        if (st == UP and (a < exit_ or m > p)) or (st == DOWN and (a < exit_ or p > m)):
            st = RANGE
        if st == RANGE and a > enter:
            st = UP if p > m else DOWN if m > p else RANGE
        states.append(st)
    return pd.DataFrame({"adx": adx, "pdi": pdi, "ndi": ndi, "state": states}, index=d.index)


def allows(state: str | None, side: str) -> bool:
    """UP → longs, DOWN → shorts, RANGE (or no reading) → both."""
    return state not in (UP, DOWN) or (state == UP) == (side == "long")


async def state(now: float | None = None) -> dict:
    """{"state": up | down | range | None, "adx", "pdi", "ndi", "why"}; None when BTC's days cannot be read (the gate then
    does not apply — a feed hiccup should not silence the books)."""
    now = now or time.time()
    if RULE == "off":
        return {"state": None, "rule": RULE, "why": "regime gate off"}
    if _cache["value"] and now - _cache["at"] < 600 and int(now // 86400) == int(_cache["at"] // 86400):
        return _cache["value"]
    try:
        from data.http import get_json
        rows = await get_json(f"{FAPI}/klines", params={"symbol": "BTCUSDT", "interval": "1d", "limit": DAYS})
        rows = [r for r in rows if int(r[6]) < now * 1000]                         # completed days only
        d = pd.DataFrame({"h": [float(r[2]) for r in rows], "l": [float(r[3]) for r in rows], "c": [float(r[4]) for r in rows]},
                         index=pd.to_datetime([int(r[0]) for r in rows], unit="ms", utc=True))
        f = adx_frame(d).iloc[-1]
        if f["state"] is None:
            raise ValueError("not enough days")
        text = {UP: "an up-trend — longs only", DOWN: "a down-trend — shorts only", RANGE: "a range — both sides"}[f["state"]]
        value = {"state": f["state"], "rule": RULE, "adx": round(float(f["adx"]), 1), "pdi": round(float(f["pdi"]), 1), "ndi": round(float(f["ndi"]), 1),
                 "as_of": str(d.index[-1].date()),
                 "why": f"BTC is in {text} (ADX {f['adx']:.0f}, +DI {f['pdi']:.0f} / −DI {f['ndi']:.0f} at the {d.index[-1].date()} close)"}
    except Exception as e:
        logger.warning("Regime side: BTC days unavailable (%s) — gate not applied", e)
        return {"state": None, "rule": RULE, "why": "BTC data unavailable — regime gate not applied"}
    _cache.update(at=now, value=value)
    return value


async def side_off(side: str, now: float | None = None) -> str | None:
    """The reason `side` may not open now, or None."""
    s = await state(now)
    return None if allows(s.get("state"), side) else s["why"]


def refuse(book: str, symbol: str, side: str, now: float, price: float | None, hold_h: float, why: str, state_: str | None = None) -> str:
    """Write the refused entry down at its price, to be scored after the book's own hold. The caller opens nothing."""
    if price:
        key = f"{book}:{symbol}:{int(now // 3600)}"
        try:
            if not kv.get_sync(_k("refused", key)):
                kv.set_sync(_k("refused", key), {"book": book, "symbol": symbol, "side": side, "opened_ts": now, "price": price, "hold_h": hold_h,
                                                 "state": state_, "why": why, "result": None}, 120 * 86400)
                kv.set_sync(_k("index"), ((kv.get_sync(_k("index")) or []) + [key])[-600:], 120 * 86400)
        except Exception as e:
            logger.warning("Refused %s %s %s not recorded: %s", book, side, symbol, e)
    return why


async def settle(now: float | None = None) -> int:
    """Score the refused entries whose hold has passed: what the trade would have made on its notional, net of the round trip."""
    from experiments.index_shadow import price_at
    now = now or time.time()
    done = 0
    for key in kv.get_sync(_k("index")) or []:
        rec = kv.get_sync(_k("refused", key))
        if not rec or rec.get("result") or rec["opened_ts"] + rec["hold_h"] * 3600 + 300 > now:
            continue
        p1 = await price_at(rec["symbol"], rec["opened_ts"] + rec["hold_h"] * 3600)
        if not p1:
            continue
        sgn = 1 if rec["side"] == "long" else -1
        rec["result"] = {"pct": round(sgn * (p1 / rec["price"] - 1) * 100 - FEE_RT_PCT, 4)}
        kv.set_sync(_k("refused", key), rec, 120 * 86400)
        done += 1
    return done


def records() -> list[dict]:
    return [r for r in (kv.get_sync(_k("refused", key)) for key in (kv.get_sync(_k("index")) or [])) if r]


def record() -> dict:
    """The refused entries, scored: all, by book and by the state that refused them."""
    rows = records()

    def st(rs: list[dict]) -> dict:
        pct = [r["result"]["pct"] for r in rs if r.get("result")]
        return {"refused": len(rs), "settled": len(pct), "mean_pct": round(sum(pct) / len(pct), 3) if pct else None,
                "sum_pct": round(sum(pct), 2) if pct else None, "wins": sum(1 for x in pct if x > 0)}
    out = st(rows)
    out["by_book"] = {b: st([r for r in rows if r["book"] == b]) for b in sorted({r["book"] for r in rows})}
    out["by_state"] = {s: st([r for r in rows if r.get("state") == s]) for s in (UP, DOWN)}
    m = out["mean_pct"]
    out["verdict"] = ("measuring — %d of 40 refused entries settled" % out["settled"] if out["settled"] < 40
                      else f"gate wrong for these books — the refused entries averaged {m:+.2f}% each" if m > 0
                      else f"gate stands — the refused entries averaged {m:+.2f}% each")
    return out


async def report(now: float | None = None) -> dict:
    return {"rule": RULE, "rule_text": f"BTC's ADX({N}) on completed days: a trend from ADX > {ENTER:g} until < {EXIT:g}, direction by +DI against −DI; "
                                       "up → the long burst books only, down → the short ones only, range → all four",
            "now": await state(now), "record": record(), "recent": sorted(records(), key=lambda r: -r["opened_ts"])[:15],
            "evidence": "research/regime_side_lab.py: five trend/range readings on the burst books' 120 days; none met the pre-set bar. ADX is the only one "
                        "whose kept trades beat its refused ones in both parts (+0.88% / +1.18% against −2.01% / +0.64%); the system's own regime would "
                        "have refused the books' best trades (+1.16% / +1.80%). Chosen after the fact; judged forward by the refused entries."}


async def tick(now: float | None = None) -> None:
    try:
        await settle(now)
    except Exception as e:
        logger.warning("Regime side settle failed: %s", e)
