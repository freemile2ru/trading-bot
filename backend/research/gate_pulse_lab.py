"""A faster pulse for the short gate — can a quick BTC reading reopen the shorts the slow gate refuses? (2026-11-27)

Run: PYTHONPATH=. venv/bin/python -m research.gate_pulse_lab
(the three-year 4h panel of research/short_rally_lab.py, cached; writes research_cache/gate_pulse_results.json)

The event. The gate (BTC below its 20-day mean AND its 7-day return ≤ 0, read live every 15 minutes) shut on 11-26/27
when BTC's week turned positive after the 58k → 61.7k bounce. On 11-27 BTC then fell 61.7k → 59.7k in a few hours; the
17 shorts the gate refused that day were all in profit by 15:30 UTC (the reversal picks +2 to +6%, the burst names +1 to
+35%). The week reading still said +0.4%. The user: "can't you have like a heart beat to detect this switch, i.e. turn
it on or off". The gate already is one — it is the reading that is slow (seven days). So the question is whether a FAST
reading of BTC, added as a second way for the gate to open, lets through shorts that pay.

Written before running. Legs: the reversal lane's short rule, five names every 4h, 1.5-ATR stop, 24h hold, R net of
costs (research/momentum_turn_lab.legs). Periods: OLD = before 2025-10-20 (unseen when the gate was chosen), NEW, HOLD =
after 2026-10-24. The pulses, each read on BTC's 4h closes up to the entry bar:

  down_1d2    24h return ≤ −2%
  down_1d1    24h return ≤ −1%
  down_3d     72h return ≤ 0 while below the 20-day mean                 (the week condition at 3 days instead of 7)
  break_3d    close below the lowest low of the prior 3 days
  below_5d    close below its 5-day mean and 24h return ≤ 0
  bar_dn15    the last 4h bar fell ≥ 1.5%

  H1 (reopen)  among the legs the slow gate REFUSES (not bear), the ones with the pulse on average > 0 R with a daily t
               ≥ 2 on OLD, and are positive on NEW. Then the pulse is added as "open if bear OR pulse".
  H2 (replace) the gate "pulse alone" or "bear OR pulse" beats "bear" in total R on OLD and NEW both.
  H3 (close)   among the legs the gate ALLOWS (bear), the ones with the opposite pulse on (24h ≥ +2%, 72h > 0, above
               the 5-day mean) average below the rest on OLD and NEW both. Scored three times before (momentum_turn_lab,
               short_rally_lab, vol_size_lab) and failed each time; repeated here only so one table holds both directions.
Anything that passes on NEW/HOLD but not on OLD is the last month talking, and is not built.

RESULTS (2026-11-27). No pulse passes; nothing built.
  The refused legs lose on the unseen years with or without a pulse (R a leg, daily t in brackets; all refused legs
  −0.047 OLD, −0.042 NEW):
    pulse on:  down_1d2 −0.041 (−1.2) / −0.036   down_1d1 −0.043 / −0.060   down_3d −0.009 (−0.2) / +0.029 (0.5)
               break_3d +0.025 (0.4) / −0.077    below_5d −0.005 / −0.063   bar_dn15 −0.010 / −0.079
  H1 fails for all six: the best reading on OLD (break_3d, +0.025R, t 0.4, 400 legs) is negative on NEW; the best on
  NEW (down_3d, +0.029R, t 0.5) is negative on OLD. A fast fall in BTC makes the refused shorts lose less, not earn.
  H2 fails: "bear OR pulse" totals −132 to −266R on OLD against bear's −142R, and −42 to −149R on NEW against −59R; the
  two that edge it (break_3d on OLD by 10R, down_3d on NEW by 17R) each lose on the other period. No pulse alone beats bear.
  H3 fails a fourth time: allowed legs with BTC up 2% on the day −0.020R against −0.020R on OLD; up_3d and above_5d are
  the gate's BEST legs on NEW (+0.073R, +0.075R) and no different on OLD.
  So 11-27 (17 refused shorts, all in profit within hours) is what a single day looks like, not a rule: over three years
  the shorts opened right after BTC drops 2% in a day, outside the gate, lost 0.04R a leg.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research import short_rally_lab as R
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "gate_pulse_results.json")
PULSES = ["down_1d2", "down_1d1", "down_3d", "break_3d", "below_5d", "bar_dn15"]
UPS = ["up_1d2", "up_3d", "above_5d"]


def pulses(btc: pd.DataFrame) -> pd.DataFrame:
    c, lo = btc["c"], btc["l"]
    d1, d3 = c / c.shift(6) - 1, c / c.shift(18) - 1
    return pd.DataFrame({
        "down_1d2": d1 <= -0.02, "down_1d1": d1 <= -0.01,
        "down_3d": (d3 <= 0) & (c < c.rolling(120).mean()),
        "break_3d": c < lo.shift(1).rolling(18).min(),
        "below_5d": (c < c.rolling(30).mean()) & (d1 <= 0),
        "bar_dn15": c / c.shift(1) - 1 <= -0.015,
        "up_1d2": d1 >= 0.02,
    }, index=btc.index).fillna(False).astype(bool)


def main() -> dict:
    data = R.load()
    s, _, _ = L.legs(data, longs=False)
    btc = data["BTCUSDT"]["k"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    p = pulses(btc)
    for col in p.columns:
        s[col] = s.ts.map(p[col]).astype(bool)
    s["period"] = R.period(s.ts)
    s = s.sort_values("ts")
    res: dict = {"base": {}, "reopen": {}, "gates": {}, "close": {}}
    per = lambda d: {k: R._st(g) for k, g in d.groupby("period")}
    res["base"] = {"none": per(s), "bear": per(s[s.bear]), "refused (not bear)": per(s[~s.bear])}
    for name in PULSES:
        res["reopen"][name] = {"on": per(s[~s.bear & s[name]]), "off": per(s[~s.bear & ~s[name]])}
        res["gates"][f"bear OR {name}"] = per(s[s.bear | s[name]])
        res["gates"][f"{name} alone"] = per(s[s[name]])
    for name in UPS:
        res["close"][name] = {"on": per(s[s.bear & s[name]]), "off": per(s[s.bear & ~s[name]])}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    f = lambda d: f"{d.get('n', 0):>6d}{d.get('sum', 0):>8.1f}{d.get('avg', 0):>8.3f}{d.get('t_day', 0):>6.1f}"
    line = lambda name, v: print(f"{name:<28}| " + " | ".join(f(v.get(k, {})) for k in ("old", "new", "hold")))
    print(f"{'':<28}| OLD n, sumR, avgR, t(day)    | NEW                          | HOLD")
    for k, v in res["base"].items():
        line(k, v)
    print("\nreopen: the refused legs, pulse on / off")
    for k, v in res["reopen"].items():
        line(k + " on", v["on"]); line(k + " off", v["off"])
    print("\ngates")
    for k, v in res["gates"].items():
        line(k, v)
    print("\nclose: the allowed legs, up-pulse on / off")
    for k, v in res["close"].items():
        line(k + " on", v["on"]); line(k + " off", v["off"])
