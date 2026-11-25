"""Bigger when the tape pays, and adding to winners — two ways to make more of a volatile day (2026-11-25).

Run: PYTHONPATH=. venv/bin/python -m research.vol_size_lab
(the three-year 4h panel of research/short_rally_lab.py, cached; writes research_cache/vol_size_results.json)

The user, after a day when BTC ranged 5.3% and production made $570 on nine winning shorts: "how could this wins from
this volatility be optimized for maximum returns we should have made nothing less than 2-3K", then "go ahead also factor
in the idea of adding to winning trades". Size alone is linear both ways (4.4× yesterday is also 4.4× the 11-21 → 11-23
bounce), so the only honest route to more is a reading, known at the entry, that says WHEN the legs are worth more —
or an add that has its own edge. Written before anything below is computed:

The legs: the reversal lane's shorts as short_regime_lab scores them (the K weakest of the panel every 4h, a 1.5-ATR
stop, 24h, costs in), inside today's gate only (bear: BTC below its 20-day mean, week ≤ 0). Periods as in
short_rally_lab: OLD = before 2025-10-20 (the two years no sizing idea has seen), NEW = 2025-10-20 → 2026-10-24,
HOLD = after. t on DAILY sums of R (legs overlap).

A. Size by the tape. Each reading is known at the close the leg opens on:
     fall24_2   BTC ≤ −2% over the last 24h                 fall24_3   ≤ −3%
     fall72_5   BTC ≤ −5% over the last 3 days
     vol_hi     BTC's 24h realised volatility in the top quarter of its trailing 90 days
     range_hi   BTC's 24h high-low range ≥ 1.5 × its trailing 30-day median
     paying     the lane's own legs that closed in the last 24h averaged > 0R (at least 3 of them)
   H1 (a reading earns a size rule): legs inside it average more R than legs outside it in OLD and in NEW, AND the
      inside legs' daily t ≥ 2 in OLD. Then the sized book (×2 inside, ×0.5 outside, rescaled to the flat book's total
      risk) must beat flat on R per unit of worst drawdown in OLD. Anything less: no size rule.

B. Adding to a winner. At the first 4h close where the open leg is ≥ X R in profit (X = 0.5, 1.0), add A × the original
   notional (A = 0.5, 1.0) at that close; the add leaves with the leg (24h from the ORIGINAL entry), with either the
   original stop ("same") or, from the add on, a stop at the original entry for the whole position ("be").
   H2 (an add earns its place): the add's own return — its notional's P&L in units of the original risk, its cost in —
      averages > 0 in OLD and in NEW with daily t ≥ 2 in OLD. An add is a second entry in the same direction after the
      move; it is worth it only if a winning short keeps going (continuation inside the 24h), and
      research/scale_in_out_lab.py (2026-10-26) found every add worse than none on the swing book.

Verdict strings: "build", "suggestive — forward shadow only", "no".

RESULTS (filled in after the run below; nothing above was changed): NO to all six readings and all eight adds.
Legs inside the gate: OLD 7,150 (−0.018R), NEW 4,945 (−0.012R), HOLD 845 (+0.078R, 29 days — the month we traded).

  A. avg R inside / outside the reading       OLD (unseen)            NEW                 HOLD
     fall24_2                                 −0.061 / −0.004         −0.011 / −0.012     +0.125 / +0.062
     fall24_3                                 −0.094 / −0.006         −0.026 / −0.010     +0.091 / +0.075
     fall72_5                                 −0.041 / −0.013         −0.003 / −0.014     +0.078 / +0.078
     vol_hi                                   −0.087 (t −3.6) / +0.018  −0.002 / −0.017   +0.114 / +0.050
     range_hi                                 −0.075 (t −1.9) / +0.002  +0.039 / −0.026   +0.134 / +0.045
     paying                                   −0.046 / +0.006         −0.016 / −0.009     +0.092 / +0.059
     Sized ×2 inside / ×0.5 outside at the flat book's total risk, OLD: vol_hi −380R against flat −130R, the worst
     drawdown 395R against 189R; every reading at least doubles the OLD loss.
  B. the add's own R (original-risk units)    OLD                     NEW                 HOLD
     at +0.5R, 0.5× (same stop)               −0.037 (t −1.7, 798)    +0.006 (623)        +0.003 (152)
     at +1R,   0.5× (same stop)               −0.204 (t −2.9, 135)    −0.029 (100)        −0.149 (t −2.0, 29)
     1× adds are these doubled; the breakeven stop changes nothing. An add at +1R wins 23% of the time in OLD.

Read: (1) the hard, volatile down-tape is where these shorts paid THIS month and where they lost most in the two years
before — the legs opened after BTC had already fallen or volatility had already jumped are the ones that get squeezed
(the bounce of 11-21 → 11-23 is the usual case, not the exception). Sizing up on that reading would have tripled the
unseen loss. (2) A short that is already a winner inside its 24h does not keep going: the add buys the move after it
happened and gives it back, at +1R in every period including the good month. (3) So there is no "when" in these
readings; what made 11-24/25 a good day was the direction of the day, which none of them knows in advance.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research import short_rally_lab as SRL
from research import signal_rebuild_lab as SR
from research.short_regime_lab import COST, FEATS, HOLD, K, STOP_ATR, _daily_atr_pct
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "vol_size_results.json")
READINGS = ["fall24_2", "fall24_3", "fall72_5", "vol_hi", "range_hi", "paying"]
ADDS = [(x, a, s) for x in (0.5, 1.0) for a in (0.5, 1.0) for s in ("same", "be")]
UP, DOWN = 2.0, 0.5


def tape(btc: pd.DataFrame) -> pd.DataFrame:
    """BTC's readings at each 4h close, from bars up to and including it."""
    c, h, lo = btc["c"], btc["h"], btc["l"]
    r = np.log(c).diff()
    rv = r.rolling(6).std()
    rng = h.rolling(6).max() / lo.rolling(6).min() - 1
    return pd.DataFrame({
        "fall24_2": c / c.shift(6) - 1 <= -0.02, "fall24_3": c / c.shift(6) - 1 <= -0.03, "fall72_5": c / c.shift(18) - 1 <= -0.05,
        "vol_hi": rv >= rv.rolling(540).quantile(0.75).shift(1), "range_hi": rng >= 1.5 * rng.rolling(180).median().shift(1),
    }, index=btc.index).fillna(False).astype(bool)


def leg(c, h, lo, i: int, sp: float) -> dict | None:
    """A short from the close of bar i with a stop `sp` away, 24h: its R, and every add variant's own R (original-risk units)."""
    e = c[i]
    if not np.isfinite(e) or not np.isfinite(c[i + 1:i + HOLD + 1]).all():
        return None
    stop = e * (1 + sp)
    base, end = None, HOLD
    for j in range(1, HOLD + 1):
        if h[i + j] >= stop:
            base, end = -(stop / e - 1) - COST, j
            break
    if base is None:
        base = -(c[i + HOLD] / e - 1) - COST
    out = {"r": base / sp, "bars": end}
    for x, a, how in ADDS:
        key = f"add{x:g}_{a:g}_{how}"
        j0 = next((j for j in range(1, min(end, HOLD - 1) + 1) if j < end and -(c[i + j] / e - 1) >= x * sp), None)   # a 4h close in profit, before the leg has ended
        if j0 is None:
            out[key], out[key + "_tot"] = np.nan, out["r"]
            continue
        pa = c[i + j0]                                                    # the add's entry
        px, orig = None, None
        for j in range(j0 + 1, HOLD + 1):
            lvl = e if how == "be" else stop                              # "be": the whole position leaves at the original entry
            if h[i + j] >= lvl:
                px = lvl
                break
        if px is None:
            px = c[i + HOLD]
        add = a * (-(px / pa - 1) - COST)                                 # on the add's notional, in units of the original notional
        orig = (-(px / e - 1) - COST) if how == "be" else base            # under "be" the original leaves with it
        out[key], out[key + "_tot"] = add / sp, (orig + add) / sp
    return out


def build() -> pd.DataFrame:
    data = SRL.load()
    big = SR.build(data).copy()
    big["ts"] = pd.to_datetime(big["ts"], utc=True)
    btc = data["BTCUSDT"]["k"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    pos = {t: i for i, t in enumerate(btc.index)}
    arr, atr, cl = {}, {}, {}
    for s, d in data.items():
        k = d["k"].astype(float)
        k.index = pd.to_datetime(k.index, utc=True)
        k = k.reindex(btc.index)
        arr[s] = (k["c"].values, k["h"].values, k["l"].values)
        cl[s] = k["c"]
        atr[s] = _daily_atr_pct(k["h"].values, k["l"].values, k["c"].values)
    ctx = L.context(btc, big, pd.DataFrame(cl))
    tp = tape(btc)
    n, rows = len(btc), []
    for ts, g in big.groupby("ts"):
        i = pos.get(ts)
        if len(g) < 12 or i is None or i < 600 or i + HOLD >= n or not ctx["bear"].iloc[i]:
            continue
        parts = [s * (g[f].rank(pct=True) - 0.5) for f, s in FEATS.items() if g[f].notna().sum() >= 12]
        g = g.assign(score=pd.concat(parts, axis=1).mean(axis=1))
        for sym in g.nsmallest(K, "score")["symbol"].tolist():
            c, h, lo = arr[sym]
            sp = STOP_ATR * atr[sym][i]
            if not np.isfinite(sp) or sp <= 0:
                continue
            x = leg(c, h, lo, i, sp)
            if x:
                rows.append({"ts": ts, "i": i, "month": ts.strftime("%Y-%m"), "symbol": sym, **tp.iloc[i].to_dict(), **x})
    s = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)
    by_i = s.groupby("i").r.agg(["sum", "count"])
    pay = {}
    for i in s.i.unique():                                                # legs opened 24–44h ago have all closed by bar i
        w = by_i[(by_i.index <= i - HOLD) & (by_i.index > i - 2 * HOLD)]
        pay[i] = bool(w["count"].sum() >= 3 and w["sum"].sum() / w["count"].sum() > 0)
    s["paying"] = s.i.map(pay)
    s["period"] = SRL.period(s.ts)
    return s


def _day(g: pd.DataFrame, col: str = "r", w: pd.Series | None = None) -> pd.Series:
    v = g[col] if w is None else g[col] * w
    return v.groupby(g.ts.dt.floor("D")).sum()


def _st(g: pd.DataFrame, col: str = "r") -> dict:
    g = g[g[col].notna()]
    if len(g) < 5:
        return {"n": int(len(g))}
    d = _day(g, col)
    td = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 2 and d.std(ddof=1) > 0 else np.nan
    return {"n": int(len(g)), "avg": round(float(g[col].mean()), 4), "sum": round(float(g[col].sum()), 1), "t_day": round(float(td), 2),
            "hit": round(float((g[col] > 0).mean() * 100), 1), "days": int(len(d))}


def _book(g: pd.DataFrame, w: pd.Series | None = None) -> dict:
    d = _day(g, "r", w)
    eq = d.cumsum()
    dd = float((eq - eq.cummax()).min()) if len(eq) else 0.0
    return {"sum": round(float(d.sum()), 1), "worst_day": round(float(d.min()), 1) if len(d) else None, "best_day": round(float(d.max()), 1) if len(d) else None,
            "max_dd": round(dd, 1), "per_dd": round(float(d.sum()) / abs(dd), 2) if dd < 0 else None}


def main() -> dict:
    s = build()
    res: dict = {"legs": {p: _st(g) for p, g in s.groupby("period")}, "readings": {}, "adds": {}, "verdicts": {}}
    for rd in READINGS:
        res["readings"][rd] = {}
        for p, g in s.groupby("period"):
            w = pd.Series(np.where(g[rd], UP, DOWN), index=g.index)
            w = w / w.mean()                                              # the sized book carries the flat book's total risk
            res["readings"][rd][p] = {"share": round(float(g[rd].mean()), 3), "in": _st(g[g[rd]]), "out": _st(g[~g[rd]]),
                                      "flat": _book(g), "sized": _book(g, w)}
        o, nw = res["readings"][rd].get("old", {}), res["readings"][rd].get("new", {})
        sep = all((x.get("in", {}).get("avg") is not None and x.get("out", {}).get("avg") is not None and x["in"]["avg"] > x["out"]["avg"]) for x in (o, nw))
        strong = sep and (o["in"].get("t_day") or 0) >= 2
        better = strong and (o["sized"]["per_dd"] or 0) > (o["flat"]["per_dd"] or 0)
        res["verdicts"][rd] = "build" if better else "suggestive — forward shadow only" if sep else "no"
    for x, a, how in ADDS:
        key = f"add{x:g}_{a:g}_{how}"
        res["adds"][key] = {p: {"add": _st(g, key), "total": _st(g, key + "_tot"), "base": _st(g), "book": _book(g.assign(r=g[key + "_tot"])), "flat": _book(g)}
                            for p, g in s.groupby("period")}
        o, nw = res["adds"][key].get("old", {}).get("add", {}), res["adds"][key].get("new", {}).get("add", {})
        pos = (o.get("avg") or -1) > 0 and (nw.get("avg") or -1) > 0
        res["verdicts"][key] = "build" if pos and (o.get("t_day") or 0) >= 2 else "suggestive — forward shadow only" if pos else "no"
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    P = ("old", "new", "hold")
    print("bear short legs:", {p: res["legs"].get(p) for p in P})
    print("\nA. readings — share of legs | avgR in / out (t_day of in) | sized vs flat: sumR, worst day, max DD, R per DD")
    for rd, v in res["readings"].items():
        print(f"{rd:<9} → {res['verdicts'][rd]}")
        for p in P:
            if p in v:
                x = v[p]
                print(f"   {p:<5} {x['share']:.0%} | in {x['in'].get('avg', 0):+.3f} (n {x['in'].get('n', 0)}, t {x['in'].get('t_day', 0)}) out {x['out'].get('avg', 0):+.3f} (n {x['out'].get('n', 0)}) |"
                      f" flat {x['flat']['sum']:>7} wd {x['flat']['worst_day']} dd {x['flat']['max_dd']} r/dd {x['flat']['per_dd']} | sized {x['sized']['sum']:>7} wd {x['sized']['worst_day']} dd {x['sized']['max_dd']} r/dd {x['sized']['per_dd']}")
    print("\nB. adds — the add's own R (n, avg, t_day) | whole position avgR vs base | book sumR / max DD vs flat")
    for k, v in res["adds"].items():
        print(f"{k:<14} → {res['verdicts'][k]}")
        for p in P:
            if p in v:
                x = v[p]
                print(f"   {p:<5} add n {x['add'].get('n', 0):>5} avg {x['add'].get('avg', 0):+.3f} t {x['add'].get('t_day', 0)} hit {x['add'].get('hit', 0)}% | total {x['total'].get('avg', 0):+.4f} vs base {x['base'].get('avg', 0):+.4f} |"
                      f" book {x['book']['sum']} dd {x['book']['max_dd']} vs flat {x['flat']['sum']} dd {x['flat']['max_dd']}")
