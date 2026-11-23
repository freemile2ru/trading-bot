"""Sizing the shorts instead of timing them — volatility and coin size (2026-11-23).

Run: PYTHONPATH=. venv/bin/python -m research.short_size_lab   (the panel and legs of research/momentum_turn_lab.py;
writes research_cache/short_size_results.json)

After the 11-21 rebound the literature was read for what it does about shorts that lose into a bounce. Two claims are
testable on our panel, on the legs today's gate lets through (bear):

  1. Daniel & Moskowitz (2016), Barroso & Santa-Clara (2015), Grobys et al. (2025, crypto): the short leg is fragile in
     "panic states" — after a fall, with volatility high — and the remedy is SIZE: scale exposure by the inverse of recent
     realised volatility (the market's, or the strategy's own). Tested: the legs' R by bucket of
       btc_rv7        BTC's 7-day realised volatility (4h returns, annualised)
       btc_rv_ratio   that against its 30-day figure (a volatility spike)
       strat_vol      the lane's own realised volatility: the st. dev. of its slot results over the prior 30 days
                      (only slots already settled, i.e. lagged 24h)
     and weights w = clip(median / x, 0.25, 2) applied leg by leg. A weighting earns its place if the R per unit of
     weight beats the unweighted mean in both halves and the holdout — scaling alone cannot change that number.
  2. The crypto reversal literature (2021): short-term reversal lives in the small, illiquid names; the largest coins
     trend from day to day. The lane sells the strongest names, large ones included. Tested: the legs' R by the coin's
     size — its tercile of 30-day mean dollar volume among the panel's coins at the slot.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "short_size_results.json")
VOLS = ["btc_rv7", "btc_rv_ratio", "strat_vol"]


def enrich(data: dict, shorts: pd.DataFrame) -> pd.DataFrame:
    btc = data["BTCUSDT"]["k"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    lr = np.log(btc["c"]).diff()
    ann = np.sqrt(6 * 365)
    rv7, rv30 = lr.rolling(42).std() * ann, lr.rolling(180).std() * ann
    s = shorts.copy()
    s["btc_rv7"], s["btc_rv_ratio"] = s.ts.map(rv7), s.ts.map(rv7 / rv30)
    slot = s[s.bear].groupby("ts")["r"].mean().reindex(btc.index)                   # the gated lane's result per slot (NaN where it stood aside)
    s["strat_vol"] = s.ts.map(slot.shift(L.HOLD).rolling(180, min_periods=40).std())
    dv = {}
    for sym, d in data.items():
        k = d["k"].astype(float)
        k.index = pd.to_datetime(k.index, utc=True)
        dv[sym] = (k["v"] * k["c"]).rolling(180).mean()
    rank = pd.DataFrame(dv).drop(columns="BTCUSDT").reindex(btc.index).rank(axis=1, pct=True)
    s["size_rank"] = [rank.at[t, sym] if sym in rank.columns else np.nan for t, sym in zip(s.ts, s.symbol)]
    s["size"] = pd.cut(s["size_rank"], [0, 1 / 3, 2 / 3, 1.0], labels=["small", "mid", "large"])
    return s


def _st(x: pd.Series) -> dict:
    if len(x) < 3:
        return {"n": int(len(x))}
    sd = x.std(ddof=1)
    return {"n": int(len(x)), "sum": round(float(x.sum()), 1), "avg": round(float(x.mean()), 4),
            "t": round(float(x.mean() / (sd / np.sqrt(len(x)))), 2) if sd > 0 else None}


def _split(g: pd.DataFrame) -> dict:
    ins, ho = g[g.ts <= L.SPLIT], g[g.ts > L.SPLIT]
    h = len(ins) // 2
    m = ins.groupby("month")["r"].sum()
    return {"in": _st(ins.r), "h1": _st(ins.r.iloc[:h]), "h2": _st(ins.r.iloc[h:]), "holdout": _st(ho.r),
            "months_positive": int((m > 0).sum()), "months": int(len(m))}


def _weighted(g: pd.DataFrame, w: pd.Series) -> dict:
    def per_unit(d):
        ww = w.loc[d.index]
        return round(float((ww * d.r).sum() / ww.sum()), 4) if len(d) and ww.sum() > 0 else None
    ins, ho = g[g.ts <= L.SPLIT], g[g.ts > L.SPLIT]
    h = len(ins) // 2
    return {"in": per_unit(ins), "h1": per_unit(ins.iloc[:h]), "h2": per_unit(ins.iloc[h:]), "holdout": per_unit(ho),
            "flat": {"in": round(float(ins.r.mean()), 4), "h1": round(float(ins.r.iloc[:h].mean()), 4), "h2": round(float(ins.r.iloc[h:].mean()), 4),
                     "holdout": round(float(ho.r.mean()), 4) if len(ho) else None}}


def score(s: pd.DataFrame) -> dict:
    g = s[s.bear].sort_values("ts")
    out: dict = {"legs": int(len(g)), "vol_buckets": {}, "vol_weights": {}, "size": {}, "size_all": {}, "size_x_vol": {}}
    ins = g[g.ts <= L.SPLIT]
    for v in VOLS:
        edges = ins[v].quantile([0, .2, .4, .6, .8, 1]).values                      # in-sample quintile edges, applied to the holdout unchanged
        edges[0], edges[-1] = -np.inf, np.inf
        b = pd.cut(g[v], edges, labels=["q1 low", "q2", "q3", "q4", "q5 high"])
        out["vol_buckets"][v] = {str(k): _split(x) for k, x in g.groupby(b, observed=True)}
        gg = g.dropna(subset=[v])
        med = gg[gg.ts <= L.SPLIT][v].expanding(min_periods=200).median().reindex(gg.index).ffill()   # the median known at the time
        ok = gg[med.notna()]
        out["vol_weights"][v] = _weighted(ok, (med[ok.index] / ok[v]).clip(0.25, 2.0))
    for name, d, key in (("size", g, "size"), ("size_all", s.sort_values("ts"), "size")):
        out[name] = {str(k): _split(x) for k, x in d.groupby(key, observed=True)}
    hi = g["btc_rv7"] >= ins["btc_rv7"].quantile(0.6)
    for k, x in g.groupby("size", observed=True):
        out["size_x_vol"][f"{k} | calm"] = _split(x[~hi.loc[x.index]])
        out["size_x_vol"][f"{k} | volatile"] = _split(x[hi.loc[x.index]])
    return out


def main() -> dict:
    data = L.load()
    shorts, _, _ = L.legs(data, longs=False)
    res = score(enrich(data, shorts))
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


def _p(name: str, v: dict) -> None:
    f = lambda d: f"{d.get('n', 0):>5d}{d.get('sum', 0):>8.1f}{d.get('avg', 0):>8.3f}{d.get('t') or 0:>6.1f}"
    print(f"{name:<22}{f(v['in'])} |{v['h1'].get('sum', 0):>7.1f}{v['h2'].get('sum', 0):>7.1f} {v['months_positive']:>2d}/{v['months']:<2d} |{f(v['holdout'])}")


if __name__ == "__main__":
    res = main()
    head = f"{'':<22}{'n':>5}{'sumR':>8}{'avgR':>8}{'t':>6} |{'half1':>7}{'half2':>7}  m+   |  holdout n, sumR, avgR, t"
    print(f"bear short legs {res['legs']}")
    for v, b in res["vol_buckets"].items():
        print(f"\n{v} — quintiles\n{head}")
        for k, x in b.items():
            _p(k, x)
        w = res["vol_weights"][v]
        print(f"  inverse-vol weight, R per unit: in {w['in']} (flat {w['flat']['in']}), halves {w['h1']}/{w['h2']} (flat {w['flat']['h1']}/{w['flat']['h2']}), holdout {w['holdout']} (flat {w['flat']['holdout']})")
    for name in ("size", "size_all", "size_x_vol"):
        print(f"\n{name}\n{head}")
        for k, x in res[name].items():
            _p(k, x)
