"""Sell the rally, not the hole — the one positive finding of 2026-11-23, tested on years it never saw.

Run: PYTHONPATH=. venv/bin/python -m research.short_rally_lab [--refetch]
(the same 40 perps back to 2023-09 where they existed, cached in research_cache/short_rally_data.pkl; writes
research_cache/short_rally_results.json)

research/momentum_turn_lab.py looked for a "the market has turned up" reading that would keep the shorts out of a
rebound, and found the opposite for BTC's own short-term momentum: inside today's gate (BTC below its 20-day mean, week
down) the shorts opened while BTC's 1-day mean was ABOVE its 5-day mean were the gate's best (+94R on ~1,000 legs,
t 6.7, both halves), and the ones opened while it was below — selling into the hole — were its loss (−149R). That was
found by looking, on the 2025-10 → 2026-10 panel. So it is written down here as a hypothesis BEFORE the earlier data is
fetched, and that data decides:

  H1  bear & cross      mean R > 0, and above bear & not cross          (the rule: sell the rally inside a downtrend)
  H2  bear & breadth85  mean R below bear & not breadth85               (the thrust condition added to the gate today)
  H3  bear & up_3d, bear & above_5d agree with H1 in sign               (the same idea measured two other ways)
Periods: OLD = slots before 2025-10-20 (never seen by any lab here), NEW = the panel the idea came from, HOLD = after
2026-10-24. Legs overlap (five names every 4h, held 24h), so beside the per-leg t there is a t on DAILY sums of R, which
is the honest one. The cross is also scored on a grid of neighbouring speeds: a rule that only works at 6/30 is a fit.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research import signal_rebuild_lab as SR
from research.swing_lab import CACHE_DIR

DATA = os.path.join(CACHE_DIR, "short_rally_data.pkl")
OUT = os.path.join(CACHE_DIR, "short_rally_results.json")
DAYS = 1165                                                    # back to 2023-09-15
OLD_END = pd.Timestamp("2025-10-20", tz="UTC")
GRID_FAST, GRID_SLOW = (3, 6, 12), (18, 30, 42, 60)


def load(refetch: bool = False) -> dict:
    if refetch or not os.path.exists(DATA):
        old = (SR.DATA, SR.DAYS)
        SR.DATA, SR.DAYS = DATA, DAYS
        try:
            asyncio.run(SR.fetch())
        finally:
            SR.DATA, SR.DAYS = old
    return pd.read_pickle(DATA)


def period(ts: pd.Series) -> pd.Series:
    return pd.Series(np.where(ts < OLD_END, "old", np.where(ts <= L.SPLIT, "new", "hold")), index=ts.index)


def _st(g: pd.DataFrame) -> dict:
    if len(g) < 3:
        return {"n": int(len(g))}
    r = g.r
    day = g.groupby(g.ts.dt.floor("D")).r.sum()
    tl = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std(ddof=1) > 0 else np.nan
    td = day.mean() / (day.std(ddof=1) / np.sqrt(len(day))) if len(day) > 2 and day.std(ddof=1) > 0 else np.nan
    m = g.groupby("month").r.sum()
    return {"n": int(len(g)), "sum": round(float(r.sum()), 1), "avg": round(float(r.mean()), 4), "t_leg": round(float(tl), 2), "t_day": round(float(td), 2),
            "days": int(len(day)), "months_positive": int((m > 0).sum()), "months": int(len(m))}


def main(refetch: bool = False) -> dict:
    data = load(refetch)
    s, _, _ = L.legs(data, longs=False)
    big = SR.build(data)
    big["ts"] = pd.to_datetime(big["ts"], utc=True)
    s["breadth85"] = s.ts.map(big.groupby("ts")["mom_24h"].apply(lambda x: float((x > 0).mean()))) >= 0.85
    btc = data["BTCUSDT"]["k"]["c"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    for f in GRID_FAST:
        for sl in GRID_SLOW:
            s[f"x{f}_{sl}"] = s.ts.map(btc.rolling(f).mean() > btc.rolling(sl).mean()).astype(bool)
    s["period"] = period(s.ts)
    s = s.sort_values("ts")
    res: dict = {"coins_by_period": {}, "tests": {}, "grid": {}, "by_quarter": {}}
    for p, g in s.groupby("period"):
        res["coins_by_period"][p] = {"legs": int(len(g)), "from": str(g.ts.min()), "to": str(g.ts.max()), "symbols": int(g.symbol.nunique())}
    sets = {"none": lambda d: d, "bear": lambda d: d[d.bear],
            "bear & cross": lambda d: d[d.bear & d.cross], "bear & not cross": lambda d: d[d.bear & ~d.cross],
            "bear & up_3d": lambda d: d[d.bear & d.up_3d], "bear & not up_3d": lambda d: d[d.bear & ~d.up_3d],
            "bear & above_5d": lambda d: d[d.bear & d.above_5d], "bear & not above_5d": lambda d: d[d.bear & ~d.above_5d],
            "bear & breadth85": lambda d: d[d.bear & d.breadth85], "bear & not breadth85": lambda d: d[d.bear & ~d.breadth85],
            "bear & cross & not breadth85": lambda d: d[d.bear & d.cross & ~d.breadth85],
            "not bear & cross": lambda d: d[~d.bear & d.cross], "not bear & not cross": lambda d: d[~d.bear & ~d.cross]}
    for name, f in sets.items():
        res["tests"][name] = {p: _st(f(g)) for p, g in s.groupby("period")}
    for f in GRID_FAST:
        for sl in GRID_SLOW:
            c = f"x{f}_{sl}"
            res["grid"][f"{f}/{sl}"] = {p: {"on": _st(g[g.bear & g[c]]), "off": _st(g[g.bear & ~g[c]])} for p, g in s.groupby("period")}
    q = s[s.bear].assign(q=lambda d: d.ts.dt.tz_localize(None).dt.to_period("Q").astype(str))
    for k, g in q.groupby("q"):
        res["by_quarter"][k] = {"cross": _st(g[g.cross]), "not_cross": _st(g[~g.cross])}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main("--refetch" in sys.argv)
    print(json.dumps(res["coins_by_period"], indent=1))
    f = lambda d: f"{d.get('n', 0):>6d}{d.get('sum', 0):>8.1f}{d.get('avg', 0):>8.3f}{d.get('t_leg', 0):>6.1f}{d.get('t_day', 0):>6.1f} {d.get('months_positive', 0):>2d}/{d.get('months', 0):<2d}"
    head = "n, sumR, avgR, t(leg), t(day), months+"
    print(f"\n{'':<30}| OLD (unseen) {head} | NEW | HOLD")
    for name, v in res["tests"].items():
        print(f"{name:<30}|{f(v.get('old', {}))} |{f(v.get('new', {}))} |{f(v.get('hold', {}))}")
    print("\ncross grid fast/slow (bars of 4h) — avgR on / off, t(day) on, per period")
    for k, v in res["grid"].items():
        print(f"{k:<8}" + " | ".join(f"{p}: on {v[p]['on'].get('avg', 0):+.3f} (t {v[p]['on'].get('t_day', 0):.1f}, n {v[p]['on'].get('n', 0)}) off {v[p]['off'].get('avg', 0):+.3f}" for p in ("old", "new", "hold") if p in v))
    print("\nbear legs by quarter: cross sumR/avgR/n vs not cross")
    for k, v in res["by_quarter"].items():
        print(f"{k}  cross {v['cross'].get('sum', 0):>7.1f} {v['cross'].get('avg', 0):>7.3f} {v['cross'].get('n', 0):>5d} | not {v['not_cross'].get('sum', 0):>7.1f} {v['not_cross'].get('avg', 0):>7.3f} {v['not_cross'].get('n', 0):>5d}")
