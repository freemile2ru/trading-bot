"""The reversal shorts' exit: does the profit lock tighten too early? (2026-12-28)

Run: PYTHONPATH=. venv/bin/python -m research.exit_lock_lab            (the year; writes research_cache/exit_lock_results.json)
     PYTHONPATH=. venv/bin/python -m research.exit_lock_lab recent FILE (the recent legs, from a JSON export of the ledger)

Why. The user, 2026-12-28, on two screenshots: "we had a great day with winning streak in December 2nd and 3rd followed
by this consecutive losses going into December 4th … the system should have caught it", and of an INJ copy "why didn't
this trade stop early?". Read on production's 233 reversal shorts (11-04 → 12-28): nothing in the market had flipped on
12-04 (BTC fell all day); the four losses in a row were "tightened stop" exits, and that exit is the largest loss
bucket in the ledger — 19 legs, −$3,535, −0.51R each, none a winner. It is the live lock: once a leg is 1% of its
notional up, the stop moves to 1 daily ATR above the best price. On a leg that has moved less than 1 ATR that stop
still sits on the LOSING side of entry, so a normal bounce books about half the original risk as a loss.
The same ledger says two entry fixes the user asked about do not help (shorts opened after BTC bounced ≥ 2% in 4h were
the best cell; a second short on a coin inside 24h still made +0.05R), so this lab is about the exit only.

Not found on this data. The idea comes from production's ledger of November–December 2026. It is tested on the short
rule's entries over the year BEFORE that: the 4h panel of research/signal_rebuild_lab (40 perps) with the legs of
research/short_regime_lab.legs_for_year — every 4h, the five names ranking highest on 24h and 7d momentum, volume,
taker buying and funding, stop 1.5 daily ATR above entry, out at 24h — walked on the cached 15-minute bars
(klines15m_365d_40c.pkl, 2025-08-23 → 2026-09-27). Entries from 2025-10-20 to 2026-09-26. 16 bps a round trip.

Exits compared, all from the same entry and the same original stop, out at 24h if nothing else closes the leg:
  hold          the original stop only.
  live          today's rule: once the best price is 1% in favour, the stop trails 1 daily ATR above the best price;
                once the leg has been 0.5R up the stop never gives back more than half the peak gain. The stop only
                ever tightens, and a new level takes effect from the next bar.
  no_loss_side  H1. The same trail and floor, but a new stop level is taken only if it sits at entry or better. Until
                the leg has moved about 1 ATR the original stop stands; the trail can no longer turn a small gain into
                a half-size loss.
  tp_033        H2a. The original stop, and a take-profit half an ATR (0.33R) in favour — a fixed "take it" rule the
                size of the user's hand closes (66 legs, +0.34R each).
  tp_067        H2b. The original stop and a take-profit one ATR (0.67R) in favour.
Inside a 15-minute bar the stop is checked before anything favourable (a bar that touches both is a stop), and a bar
that opens through the stop fills at its open.

Population. Primary: the slots the lane trades today, i.e. the short gate's rule (BTC's prior close under its 20-day
mean and its 7-day return ≤ 0: legs_for_year's g_bear). All slots are reported beside it.

Pass bar, set before any of this was run (docs/review/RUNBOOK.md, "A rule change ships only when…"):
  1. unseen year, gated slots: the variant's R minus live's R, paired per leg and averaged per UTC day, has mean > 0
     with a daily t-statistic ≥ 2;
  2. both halves of the year positive;
  3. still positive with its best two days removed;
  4. the same sign on the recent period: production's own reversal shorts, each replayed from its recorded entry,
     original stop and ATR on 5-minute bars under the same five exits (`recent` mode). Hand closes are ignored there:
     every leg is walked to the rule's own exit.
A variant that fails any of the four is written up as rejected. Four variants are tried against one baseline, so a
t of 2 on one of them is the minimum, not proof; the report gives all four.
The replay is not the monitor's code (trading/exits.apply_bar) but a re-statement of the short side of it. `recent`
mode therefore also prints how often the `live` replay lands within 0.15R of what the book actually booked on the legs
the rule itself closed; if that is under 70% the recent-period line is not to be relied on.

RESULTS (run 2026-12-28, after the commit that registered the above)
  REJECTED, all four. On the unseen year the live rule is the best of the five exits.
  Unseen year, the slots the short gate allows (4,485 legs, 2025-10-20 → 2026-09-26), R a leg after costs:
    live −0.011 · hold −0.018 · no_loss_side −0.018 · tp_033 −0.016 · tp_067 −0.020
    against live, per day:  hold −0.006 (t −1.2) · no_loss_side −0.005 (t −1.4) · tp_033 −0.003 (t −0.4) · tp_067 −0.007 (t −1.5)
    Point 1 fails for every variant (no mean above zero); no_loss_side and tp_067 are negative in both halves.
  Every slot (10,260 legs): the same order, more firmly — hold −0.008 (t −2.3), no_loss_side −0.008 (t −3.1),
    tp_067 −0.010 (t −3.0), tp_033 level (t 0.1).
  The "tightened" exit is in the year too: 760 of the 4,485 gated legs, −0.42R each (production: 19 legs, −0.51R). It
    looks like the leak and is not: the same legs left on their original stop (no_loss_side) lose more. A leg that has
    been 1% up and comes back a full ATR mostly keeps going; taking half the risk there is the cheaper way out.
  A fixed take-profit raises the win rate (58.7% at 0.33R against 51.7%) and not the result: it caps the trail's
    winners (498 legs, +0.37R each) to pay for it.
  Recent period (production's 213 short legs with a recorded ATR, 11-04 → 12-28, replayed on 5m bars with hand closes
    ignored): live +0.108R a leg, hold +0.114, no_loss_side +0.104, tp_067 +0.096, tp_033 +0.060; no difference from
    live reaches t 1.2. The replay check is BELOW its own bar: the `live` replay lands within 0.15R of the booked
    result on 41 of the 69 legs the rule itself closed (59%, bar 70%), so this line is a direction and no more. The
    legs it misses are closed in the book by the 24-hour check's rules (reverted, flipped), which the replay does not
    model, or by a one-minute wick the 5-minute bar hides.
  Also seen, not a finding of this lab: over the year the short rule itself loses about its costs (−0.011R a leg even
    gated), as research/short_regime_lab found. No exit here turns that around; the exit is not where the edge is.
  Left open for a separate look: in the recent replay the rule left alone to 24 hours makes about +0.11R a leg, more
    than the ledger's +0.06R with 64 hand closes in it. At a 59% replay match that is a question, not a result; the
    control replays (experiments/control.py) can answer it leg by leg.
  Decision: nothing changes. The lock stays as it is.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "exit_lock_results.json")
BARS_15M = os.path.join(CACHE_DIR, "klines15m_365d_40c.pkl")
COST = 0.0016
HOLD_H = 24
ARM = 0.01                     # the trail arms once the best price is this far in favour (the lane's lock_arm_pct)
TRAIL_ATR = 1.0
FLOOR_R, FLOOR_KEEP = 0.5, 0.5
VARIANTS = ("hold", "live", "no_loss_side", "tp_033", "tp_067")
TP = {"tp_033": 0.5, "tp_067": 1.0}                # take-profit distance in daily ATRs (the stop is 1.5 ATR, so 0.33R and 0.67R)


def walk_short(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, entry: float, stop0: float, atr: float, variant: str) -> tuple[float, str]:
    """One short from `entry` over the bars given (open, high, low, close), under one exit. Returns (exit price, how)."""
    stop, peak = stop0, entry
    tp = entry * (1 - TP[variant] * atr) if variant in TP else None
    risk = stop0 - entry
    for i in range(len(c)):
        if o[i] >= stop:
            return o[i], "gap"
        if h[i] >= stop:
            return stop, "trail" if stop < stop0 and stop <= entry else "tightened" if stop < stop0 else "stop"
        if tp is not None and l[i] <= tp:
            return tp, "target"
        peak = min(peak, l[i])
        if variant in ("live", "no_loss_side") and (entry - peak) / entry >= ARM:
            level = peak * (1 + TRAIL_ATR * atr)
            if entry - peak >= FLOOR_R * risk:
                level = min(level, entry - FLOOR_KEEP * (entry - peak))
            if variant == "no_loss_side" and level > entry:
                continue
            if level < stop and c[i] < level:           # only ever tighter, and never a level the price has already crossed
                stop = level
    return c[-1], "time"


def run_legs(legs: pd.DataFrame, bars: dict, bar_min: int) -> pd.DataFrame:
    """Every leg (ts, symbol, entry, stop_pct, atr) under every variant: r_<variant>, how_<variant>."""
    n_bars = HOLD_H * 60 // bar_min
    rows = []
    for sym, g in legs.groupby("symbol"):
        b = bars.get(sym)
        if b is None or len(b) == 0:
            continue
        idx = b.index.values
        O, H, L, C = (b[k].values.astype(float) for k in ("open", "high", "low", "close"))
        for t in g.itertuples():
            j = int(np.searchsorted(idx, np.datetime64(t.ts.tz_convert("UTC").tz_localize(None)), side="left"))
            if j + n_bars > len(idx) or (idx[j] - np.datetime64(t.ts.tz_convert("UTC").tz_localize(None))) > np.timedelta64(bar_min, "m"):
                continue
            entry = t.entry if not np.isnan(t.entry) else O[j]
            stop0 = entry * (1 + t.stop_pct)
            sl = slice(j, j + n_bars)
            row = {"ts": t.ts, "symbol": sym, "stop_pct": t.stop_pct, **{k: getattr(t, k) for k in ("gated", "actual_r", "actual_how") if hasattr(t, k)}}
            for v in VARIANTS:
                px, how = walk_short(O[sl], H[sl], L[sl], C[sl], entry, stop0, t.atr, v)
                row[f"r_{v}"] = ((entry - px) / entry - COST) / t.stop_pct
                row[f"how_{v}"] = how
            rows.append(row)
    return pd.DataFrame(rows)


def _daily(d: pd.Series) -> dict:
    d = d.dropna()
    if len(d) < 3 or d.std() == 0:
        return {"days": int(len(d)), "mean": float(d.mean()) if len(d) else None, "t": None}
    return {"days": int(len(d)), "mean": round(float(d.mean()), 4), "t": round(float(d.mean() / (d.std() / np.sqrt(len(d)))), 2)}


def judge(res: pd.DataFrame, label: str) -> dict:
    """Each variant against `live`, paired per leg and averaged per UTC day; the pass bar's points 1 to 3."""
    out = {"label": label, "legs": int(len(res)), "variants": {}, "exits": {}}
    if res.empty:
        return out
    day = res["ts"].dt.strftime("%Y-%m-%d")
    half = res["ts"] < res["ts"].sort_values().iloc[len(res) // 2]
    for v in VARIANTS:
        r = res[f"r_{v}"]
        out["variants"][v] = {"avg_r": round(float(r.mean()), 4), "win_pct": round(float((r > 0).mean() * 100), 1), "sum_r": round(float(r.sum()), 1)}
        out["exits"][v] = {k: {"n": int(n), "avg_r": round(float(res.loc[res[f"how_{v}"] == k, f"r_{v}"].mean()), 3)}
                           for k, n in res[f"how_{v}"].value_counts().items()}
        if v == "live":
            continue
        diff = r - res["r_live"]
        per_day = diff.groupby(day).mean()
        ex2 = per_day.sort_values().iloc[:-2] if len(per_day) > 4 else per_day
        j = {"vs_live": _daily(per_day), "first_half": _daily(diff[half].groupby(day[half]).mean()),
             "second_half": _daily(diff[~half].groupby(day[~half]).mean()), "without_best_two_days": _daily(ex2)}
        m = [j[k]["mean"] for k in ("vs_live", "first_half", "second_half", "without_best_two_days")]
        j["passes_1_to_3"] = bool(all(x is not None and x > 0 for x in m) and (j["vs_live"]["t"] or 0) >= 2)
        out["variants"][v].update(j)
    return out


def year() -> dict:
    from research import short_regime_lab as SRL
    from research import signal_rebuild_lab as SR
    data = pd.read_pickle(SR.DATA)
    legs, _ = SRL.legs_for_year(data)
    k = {s: d["k"] for s, d in data.items()}
    entry, atr = [], []
    for t in legs.itertuples():
        kk = k[t.symbol]
        entry.append(float(kk["c"].loc[t.ts.tz_convert(kk.index.tz) if kk.index.tz is not None else t.ts.tz_localize(None)]))
        atr.append(t.stop_pct / SRL.STOP_ATR)
    legs = legs.assign(entry=entry, atr=atr, gated=legs["g_bear"])[["ts", "symbol", "entry", "stop_pct", "atr", "gated"]]
    bars = pd.read_pickle(BARS_15M)
    for s in bars:
        b = bars[s]
        b.index = pd.to_datetime(b.index, utc=True).tz_localize(None)
        bars[s] = b.sort_index()
    res = run_legs(legs, bars, 15)
    return {"period": [str(res["ts"].min()), str(res["ts"].max())],
            "gated": judge(res[res["gated"]], "the slots the short gate allows (primary)"),
            "all": judge(res, "every slot")}


def recent(path: str) -> dict:
    """Production's reversal shorts replayed on 5-minute bars. `path`: a JSON list of
    {symbol, opened_ts, entry_price, r_unit, atr_pct, r, exit_reason} from the ledger."""
    import asyncio

    from research.exit_rethink import bars_for
    import httpx
    raw = [t for t in json.load(open(path)) if t.get("r_unit") and t.get("atr_pct") and t.get("entry_price")]
    legs = pd.DataFrame([{"ts": pd.Timestamp(t["opened_ts"], unit="s", tz="UTC"), "symbol": t["symbol"], "entry": float(t["entry_price"]),
                          "stop_pct": abs(float(t["r_unit"])) / float(t["entry_price"]), "atr": float(t["atr_pct"]) / 100,
                          "gated": True, "actual_r": t.get("r"), "actual_how": t.get("exit_reason")} for t in raw])

    async def fetch() -> dict:
        out = {}
        async with httpx.AsyncClient(timeout=30) as c:
            for sym, g in legs.groupby("symbol"):
                parts = []
                for day0 in sorted({int(ts.timestamp() // 86400) for ts in g["ts"]}):
                    for d in (day0, day0 + 1):
                        parts += await bars_for(c, sym, d * 86400 * 1000)
                seen = {}
                for b in parts:
                    seen[b[0]] = b
                if seen:
                    df = pd.DataFrame([[float(x) for x in b[1:5]] for _, b in sorted(seen.items())], columns=["open", "high", "low", "close"],
                                      index=pd.to_datetime(sorted(seen), unit="ms"))
                    out[sym] = df
        return out
    bars = asyncio.run(fetch())
    res = run_legs(legs, bars, 5)
    own = res[res["actual_how"].isin(["trailing_stop", "tightened_stop", "stop_loss"])].dropna(subset=["actual_r"])
    close = (own["r_live"] - own["actual_r"].astype(float)).abs() <= 0.15
    return {"period": [str(res["ts"].min()), str(res["ts"].max())], "legs_in": int(len(legs)),
            "replay_check": {"legs_the_rule_closed": int(len(own)), "within_0.15R": int(close.sum()),
                             "share_pct": round(float(close.mean() * 100), 1) if len(own) else None},
            "recent": judge(res, "production's reversal shorts, replayed")}


def main() -> dict:
    out = recent(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "recent" else year()
    path = OUT.replace(".json", "_recent.json") if "recent" in out else OUT
    with open(path, "w") as f:
        json.dump(out, f, indent=1, default=str)
    for key in ("gated", "all", "recent"):
        if key in out:
            j = out[key]
            print(f"\n== {j['label']} — {j['legs']} legs")
            for v, s in j["variants"].items():
                line = f"  {v:13s} avg {s['avg_r']:+.3f}R  won {s['win_pct']:4.1f}%  sum {s['sum_r']:+8.1f}R"
                if "vs_live" in s:
                    line += (f"   vs live {s['vs_live']['mean']:+.4f}R/day-leg t {s['vs_live']['t']}  halves {s['first_half']['mean']:+.4f} / {s['second_half']['mean']:+.4f}"
                             f"  ex-best-2 {s['without_best_two_days']['mean']:+.4f}  → {'passes 1–3' if s['passes_1_to_3'] else 'fails'}")
                print(line)
            print("  live exits:", j["exits"].get("live"))
    if "replay_check" in out:
        print("\nreplay check:", out["replay_check"])
    return out


if __name__ == "__main__":
    main()
