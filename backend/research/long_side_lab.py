"""Turning the longs back on — is there a condition under which the long side pays? (2026-11-23, pre-registered)

Run: PYTHONPATH=. venv/bin/python -m research.long_side_lab   (the three-year 4h panel of research/short_rally_lab.py;
writes research_cache/long_side_results.json)

Why the longs are off: the entry research of 2026-11-12 found our long entries random (E-ratio ≈ 1, −1% a trade over 331
trades), and each review since switched another long lane off (LONGS_OFF, AUTOTRADER_REVERSAL_SIDES=short, COPY_SIDES=short
on production). That record was made in a falling market by lanes that buy dips. The user, 2026-11-23: find the workaround
and turn them all back on. research/trend_switch_lab.py says where to look: on seven years of daily data the long leg pays
while the market trends up. So the question, on the coin legs the lanes actually trade:

Long legs (every 4h, 1.5 daily-ATR stop, out at 24h, 16 bps round trip, in R — the short labs' rules mirrored):
  long_opp    the five names at the bottom of the reversal score — the dip, what our long lanes bought
  long_same   the five at the top — the strongest names, the ones the lane sells
  long_all    every coin in the panel (the market)             long_btc   BTC itself
Regimes, from BTC at the slot:
  always      no gate                                           not_bear   the short gate's complement
  bull        BTC above its 20-day mean AND its 7-day return > 0 (the short gate, mirrored)
  ma50        BTC above its 50-day mean (the trend-long book's line)
  bull_ma50   both                                              cross      BTC's 1-day mean above its 5-day mean (fast)
  bear        the short gate's own state — where the longs' record was made
Written down before the OLD period's long legs were computed (the morning's lab saw only 2025-10 → 2026-11):
  H1  a long book gated by bull, ma50 or bull_ma50 has mean R > 0 on the unseen OLD period, with t on daily sums ≥ 2
  H2  the same long book in `bear` has mean R < 0 on OLD — the record that switched the longs off was the regime, not the side
  H3  long_same ≥ long_opp inside the gate (buy strength, not the dip)
A gate is adopted for the live longs only if H1 holds on OLD and the sign holds on NEW.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research import short_rally_lab as SRL
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "long_side_results.json")
REGIMES = ["always", "not_bear", "bull", "ma50", "bull_ma50", "cross", "bear"]


def main() -> dict:
    data = SRL.load()
    _, longs, _ = L.legs(data, longs=True)
    btc = data["BTCUSDT"]["k"]["c"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    bull = (btc > btc.rolling(120).mean()) & (btc / btc.shift(42) - 1 > 0)
    ma50 = btc > btc.rolling(300).mean()
    g = longs.sort_values("ts").copy()
    g["always"], g["not_bear"] = True, ~g["bear"]
    g["bull"], g["ma50"] = g.ts.map(bull).astype(bool), g.ts.map(ma50).astype(bool)
    g["bull_ma50"] = g.bull & g.ma50
    g["period"] = SRL.period(g.ts)
    res: dict = {"share": {p: {r: round(float(x[x.kind == "long_btc"][r].mean()), 3) for r in REGIMES} for p, x in g.groupby("period")}, "tests": {}, "by_quarter": {}}
    for kind, k in g.groupby("kind"):
        for r in REGIMES:
            res["tests"][f"{kind} | {r}"] = {p: SRL._st(x[x[r]]) for p, x in k.groupby("period")}
    for kind in ("long_same", "long_opp", "long_all"):
        k = g[(g.kind == kind) & g.bull_ma50].assign(q=lambda d: d.ts.dt.tz_localize(None).dt.to_period("Q").astype(str))
        res["by_quarter"][kind] = {q: SRL._st(x) for q, x in k.groupby("q")}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    print("share of slots in each regime:", json.dumps(res["share"]))
    f = lambda d: f"{d.get('n', 0):>7d}{d.get('sum', 0):>9.1f}{d.get('avg', 0):>8.3f}{d.get('t_day', 0) or 0:>6.1f} {d.get('months_positive', 0):>2d}/{d.get('months', 0):<2d}"
    print(f"\n{'':<24}| OLD (unseen): n, sumR, avgR, t(day), months+ | NEW | HOLD")
    for name, v in res["tests"].items():
        print(f"{name:<24}|{f(v.get('old', {}))} |{f(v.get('new', {}))} |{f(v.get('hold', {}))}")
    for kind, qs in res["by_quarter"].items():
        print(f"\n{kind} | bull_ma50 by quarter: " + "  ".join(f"{q} {v.get('sum', 0):+.0f}R/{v.get('n', 0)}" for q, v in qs.items()))
