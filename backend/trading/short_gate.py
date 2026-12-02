"""The short gate — the directional short books stand aside while BTC is rising (2026-11-20).

The cascade-day study found that the reversal lane's shorts (and every book that mirrors them) are a bet on BTC's next
24 hours wearing a cross-sectional score: on the year-long 4h panel the lane's short rule earned +2.2% a leg when BTC
fell during the hold and lost −2.6% when it rose, and nothing in the books looked at BTC's direction. The lab
(research/short_regime_lab.py) scored the candidate fixes in R at the lane's own stop over 2025-10 → 2026-10:

  no gate                         −316R over 11,070 legs; the seven bull months −290R, the six bear months −26R
  BTC below its 20-day mean AND
  its week down ("bear")           −56R; the bull months −14R, 44% of slots traded          ← this gate
  below the 20-day mean alone      −73R; the bull months −64R
  BTC-rise kills on open legs      whipsaw: closing a short once BTC is up 1–2% from entry made every gate worse

So the gate is on entry only: while BTC's last daily close is above its 20-day mean or its week is up, no listed book
opens a short. Open shorts are left to their own stops and hold rules — the kills lost money on the panel. Our live
record cannot judge the gate yet (the modern short books traded with it off on 1 of 106 local legs and 5 of 106 on
production: they have only ever seen the bear leg), so every short it refuses is written down at its price and scored
24h later, the way the long gate and the side switch keep their records. The verdict is pre-registered: at 40 settled
refusals, if the refused shorts would have averaged ≥ BACK_PCT over the 24h with both halves positive, the gate is wrong
for this market and the report says so; it is not switched off by the record alone, because a bull leg is exactly where
the refused shorts look good right before they do not.

The thrust (2026-11-23). BTC bottomed at 55,130 on 11-21 and was +14% off the low two days later with both conditions
above still reading "bear": the gate refused nothing and the shorts opened 11-21 → 11-23 lost about $2,800 across the
books. research/momentum_turn_lab.py scored fourteen "momentum has turned" readings on the same panel, as an extra
condition on this gate (in-sample to 2026-10-24, R at the lane's stop; the gate alone −54R on 4,330 legs):

  BTC off its low (5–8% above the 3/7-day low, 2 ATRs, a V after a flush)   the refused shorts were flat: −1 to +10R
  BTC's own momentum up (72h return, above the 5-day mean, 1d/5d cross)     WRONG WAY: the refused shorts were the gate's
                                                                            best (+63 to +94R, t 4.7–6.7, both halves) —
                                                                            a rally of days inside a downtrend is the entry
  the whole market up on the day (≥ 85% of the panel's coins green)         the refused shorts lost −56R on 600 legs, 9 of 12
                                                                            months, both halves; ≥ 90% green −0.12R a leg   ← added
  flip: buy while the turn is on (the picks, the other end, every coin, BTC) no variant holds: buying inside the bear gate on
                                                                            BTC's momentum −740 to −930R (t −20); on a thrust
                                                                            day one month carries it and the holdout loses
  kill: close open shorts when the turn fires                               worse on every reading that helps at entry

So the one addition is the thrust: no short opens while ≥ SHORT_GATE_BREADTH of regime.BREADTH_COINS are up over 24h.
It is modest, and said so: on the holdout month (10-25 → 11-22) the shorts it refuses were flat (+3R on 80 legs), and in
the event it was on for about half the losing entries. Nothing here turns the books long: the record of a refused short
also carries what buying it would have made (record()["flip"]), so the flip is measured forward instead of traded.

The thrust did not replicate (2026-11-23, later). research/short_rally_lab.py fetched the same coins back to 2023-10 —
two years no lab here had seen — and asked the thrust and the day's other find ("sell the rally": shorts only while BTC's
1-day mean is above its 5-day mean, +94R on the last year) as written hypotheses. Both failed: inside the gate, shorts on a
≥ 85%-green day made +0.005R a leg on 1,525 unseen legs against −0.026R on the rest; the rally shorts −0.036R against
−0.016R. Across the three years the short rule loses about its fees in every slice (−0.02R a leg inside the gate, −0.04R
outside), so a filter on it is a filter on noise. The thrust is therefore OFF by default (SHORT_GATE_BREADTH=0.85 turns it
on; the reading, the cause tag and the flip record stay). What the day's research did support is elsewhere:
research/trend_switch_lab.py — on seven years of daily BTC, ETH and alt-basket data, after fees and funding, following the
trend pays on the LONG side (t 2.4–3.1 chosen on 2020-23, still positive on 2024-26) and on no short side at all; and
trading/short_heat.py, which stops one short being held by four books.

Books gated: the reversal lane and its mirrors (composite, prop, the index leg), the TA lane and the mirror lanes
(event, unlock, weekly, factor), weekly_rs, the burst short books. Not gated: the copy books (the leader's decision —
one flag away), the unlock and event books' own hedges and supply shorts (event-driven, not a regime bet), and the
cascade book (long by construction). SHORT_GATE=off disables it; SHORT_GATE=ma20 drops the week condition;
SHORT_GATE_BREADTH=0 drops the thrust.

One refused short is one record (daily review, 2026-12-02). A lane that keeps asking for the same leg (the weekly basket
retries a missing leg every pass) was written once per quarter hour: on 12-01 the gate was shut for twenty hours and the
record took 166 rows of two coins (AAVE, QNT) against 10 for the reversal lane's whole day — enough to fill the 40-row
verdict with two shorts. A refusal of the same book and coin within RETRY_S of the one before is that short asked for
again: it is not written, and the rows already stored are read as their first (records(); every stored row stays in
raw_records()). The 25 rows settled before this were all separate shorts and count as before.
"""
from __future__ import annotations

import logging
import os
import time

from storage import state as kv

logger = logging.getLogger("trading.short_gate")

RULE = os.getenv("SHORT_GATE", "bear").strip().lower()          # bear | ma20 | off
BREADTH = float(os.getenv("SHORT_GATE_BREADTH", "0"))             # shorts off while this share of the large coins is up on the day (0.85 was the lab's line);
                                                                  # 0 = off, the default since it failed on the unseen 2023-25 data (research/short_rally_lab.py)
BACK_N = int(os.getenv("SHORT_GATE_BACK_N", "40"))
BACK_PCT = float(os.getenv("SHORT_GATE_BACK_PCT", "0.5"))
HOLD_H = 24
RETRY_S = 1800                         # the same book and coin refused again within this long of the last time: one short, asked for again
FEE_RT_PCT = 0.10
WHY = "short_gate"
THRUST = f", and fewer than {BREADTH:.0%} of the large coins up on the day" if BREADTH > 0 else ""
RULES = {"bear": "BTC's last daily close below its 20-day mean and its 7-day return ≤ 0" + THRUST,
         "ma20": "BTC's last daily close below its 20-day mean" + THRUST,
         "off": "no gate"}


def _k(*parts: str) -> str:
    return kv.key("short_gate", *parts)


def decide(regime: dict | None, rule: str | None = None) -> dict:
    """Whether shorts may open under `regime` (trading/regime.current()): {"open": bool, "why": str, ...}. Without BTC data the
    gate does not apply (fail-open, and says so): a feed hiccup should not silence the books, and the regime reader keeps
    its last reading for 15 minutes anyway."""
    rule = (rule or RULE)
    if rule == "off":
        return {"open": True, "rule": rule, "why": "short gate off"}
    if not regime or not regime.get("btc_trend"):
        return {"open": True, "rule": rule, "why": "BTC data unavailable — gate not applied", "btc_trend": None, "btc_7d_pct": None}
    trend, r7 = regime["btc_trend"], regime.get("btc_7d_pct")
    below = trend == "down"
    wk_down = r7 is not None and r7 <= 0
    if rule == "ma20":
        open_ = below
    else:
        open_ = below and (wk_down or r7 is None)
    parts = [f"BTC {'below' if below else 'above'} its 20-day mean"]
    if r7 is not None:
        parts.append(f"week {r7:+.1f}%")
    breadth = regime.get("breadth_24h")
    thrust = BREADTH > 0 and breadth is not None and breadth >= BREADTH          # nearly every coin up on the day (2026-11-23)
    cause = None if open_ and not thrust else "trend" if not open_ else "thrust"
    if breadth is not None:
        parts.append(f"{breadth:.0%} of the large coins up on the day" + (" (a thrust)" if thrust else ""))
    open_ = open_ and not thrust
    why = ("shorts open — " if open_ else "shorts gated (thrust) — " if cause == "thrust" else "shorts gated — ") + ", ".join(parts)
    return {"open": open_, "rule": rule, "why": why, "cause": cause, "btc_trend": trend, "btc_7d_pct": r7, "breadth_24h": breadth}


async def state(now: float | None = None) -> dict:
    from trading import regime
    try:
        r = await regime.current()
    except Exception as e:
        logger.warning("Short gate: regime unavailable (%s)", e)
        r = None
    return decide(r)


async def shorts_off(now: float | None = None) -> str | None:
    """The reason no short may open now, or None."""
    d = await state(now)
    return None if d["open"] else d["why"]


async def refuse(book: str, symbol: str, now: float, price: float | None, why: str | None = None) -> str:
    """Write the refused short down at `price` (scored HOLD_H later by settle) and say why. The caller opens nothing."""
    why = why or (await state(now))["why"]
    cause = "thrust" if why.startswith("shorts gated (thrust)") else "trend"         # which condition refused it — each is judged on its own
    if price:
        key = f"{book}:{symbol}:{int(now // 900)}"                     # one record per book, coin and quarter hour…
        try:
            seen = {k: t for k, t in (kv.get_sync(_k("last")) or {}).items() if now - t <= 2 * RETRY_S}   # when each book last asked for each coin
            last = seen.get(f"{book}:{symbol}")
            kv.set_sync(_k("last"), {**seen, f"{book}:{symbol}": now})
            if not (last is not None and now - last <= RETRY_S) and not kv.get_sync(_k("refused", key)):   # not a short asked for again (RETRY_S)
                kv.set_sync(_k("refused", key), {"book": book, "symbol": symbol, "opened_ts": now, "price": price, "why": why, "cause": cause, "result": None})
                idx = kv.get_sync(_k("index")) or []
                kv.set_sync(_k("index"), (idx + [key])[-3000:])
        except Exception as e:
            logger.warning("Refused short %s %s not recorded: %s", book, symbol, e)
    return why


async def settle(now: float | None = None) -> int:
    """Score the refused shorts whose 24h have passed: what the short would have made, net of the round trip."""
    from experiments.index_shadow import price_at
    now = now or time.time()
    done = 0
    for key in kv.get_sync(_k("index")) or []:                        # every stored row is scored, the repeats too: nothing stored is skipped
        rec = kv.get_sync(_k("refused", key))
        if not rec or rec.get("result") or rec["opened_ts"] + HOLD_H * 3600 + 300 > now:
            continue
        p1 = await price_at(rec["symbol"], rec["opened_ts"] + HOLD_H * 3600)
        if not p1:
            continue
        rec["result"] = {"short_pct": round((1 - p1 / rec["price"]) * 100 - FEE_RT_PCT, 4)}      # the short's P&L on its notional
        kv.set_sync(_k("refused", key), rec)
        done += 1
    return done


def raw_records() -> list[dict]:
    """Every stored row, the repeats of one refused short included."""
    return [r for r in (kv.get_sync(_k("refused", key)) for key in (kv.get_sync(_k("index")) or [])) if r]


def records() -> list[dict]:
    """The refused shorts, one row each: a row within RETRY_S of the row before it for the same book and coin is the same
    short asked for again, and the first row (the price it was first refused at) stands for the run."""
    out, seen = [], {}
    for r in sorted(raw_records(), key=lambda r: r["opened_ts"]):
        k = (r["book"], r["symbol"])
        if k not in seen or r["opened_ts"] - seen[k] > RETRY_S:
            out.append(r)
        seen[k] = r["opened_ts"]
    return out


def _stats(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    m = sum(xs) / len(xs)
    sd = (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5 if len(xs) > 1 else 0.0
    return {"n": len(xs), "mean_pct": round(m, 3), "sum_pct": round(sum(xs), 2), "wins": sum(1 for x in xs if x > 0),
            "t": round(m / (sd / len(xs) ** 0.5), 2) if sd else None}


def record() -> dict:
    """The refused shorts, scored 24h on: the last BACK_N settled, their mean, the halves, and the pre-registered verdict."""
    rows = records()
    done = sorted((r for r in rows if r.get("result")), key=lambda r: r["opened_ts"])
    pct = [r["result"]["short_pct"] for r in done[-BACK_N:]]
    half = len(pct) // 2
    s = _stats(pct)
    mean = s.get("mean_pct")
    wrong = len(pct) >= BACK_N and mean is not None and mean >= BACK_PCT and half > 0 and sum(pct[:half]) > 0 and sum(pct[half:]) > 0
    if len(pct) < BACK_N:
        verdict = f"measuring — {len(pct)} of {BACK_N} refused shorts settled"
    elif wrong:
        verdict = f"gate wrong for this market — the refused shorts averaged {mean:+.2f}% over 24h with both halves positive"
    else:
        verdict = f"gate stands — the refused shorts averaged {mean:+.2f}% over 24h"
    flip = _stats([-(x + FEE_RT_PCT) - FEE_RT_PCT for x in pct])                     # the same names bought instead, net of their own round trip
    return {"refused": len(rows), "settled": len(done), "repeats": len(raw_records()) - len(rows), "last": s, "flip": flip,
            "by_cause": {c: _stats([r["result"]["short_pct"] for r in done if (r.get("cause") or "trend") == c]) for c in ("trend", "thrust")},
            "halves_pct": [round(sum(pct[:half]) / half, 3) if half else None, round(sum(pct[half:]) / (len(pct) - half), 3) if len(pct) - half else None],
            "by_book": {b: _stats([r["result"]["short_pct"] for r in done if r["book"] == b]) for b in sorted({r["book"] for r in rows})},
            "verdict": verdict, "wrong": bool(wrong)}


async def report(now: float | None = None) -> dict:
    d = await state(now)
    return {"rule": RULE, "rule_text": RULES.get(RULE, RULE), "breadth_min": BREADTH, "back_n": BACK_N, "back_pct": BACK_PCT, "now": d,
            "evidence": "research/short_regime_lab.py: the lane's short rule on 2025-10 → 2026-10 lost −316R ungated (the bull months −290R); "
                        "gated by this rule −56R (the bull months −14R). BTC-rise kills on open legs whipsawed. "
                        "research/momentum_turn_lab.py (2026-11-23): inside the gate, shorts opened with ≥ 85% of the large coins up on the "
                        "day lost −56R on 600 legs (9 of 12 months) — but not on the two unseen years before (research/short_rally_lab.py: +0.005R a leg), "
                        "so that condition is off by default. Over three years the short rule loses about its fees in every slice.",
            "record": record(), "recent": sorted(records(), key=lambda r: -r["opened_ts"])[:15]}


async def tick(now: float | None = None) -> None:
    try:
        await settle(now)
    except Exception as e:
        logger.warning("Short gate settle failed: %s", e)
