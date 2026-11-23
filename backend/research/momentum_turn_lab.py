"""Detecting the turn — shorts into a rebound, and whether to flip long (2026-11-23).

Run: PYTHONPATH=. venv/bin/python -m research.momentum_turn_lab [--refetch]
(a fresh 400-day 4h panel of the same 40 perps, cached in research_cache/momentum_turn_data.pkl; writes
research_cache/momentum_turn_results.json)

Why: BTC bottomed at 55,130 on 2026-11-21 04:00 UTC and was +14% off the low two days later (alts +15–23%). The short
gate (trading/short_gate.py) reads BTC against its 20-day mean and its 7-day return — both still "bear" at +14% off the
low — so it refused nothing, and the shorts opened 11-21 → 11-23 lost about $2,800 across the books. The gate measures
the level; this lab asks what measures the turn.

Same short rule and scoring as research/short_regime_lab.py (every 4h sell the five names ranking highest on 24h and 7d
momentum, volume, taker buying and funding; stop 1.5 daily ATR; out at 24h; 16 bps round trip; results in R).

Turn signals — "BTC's momentum has turned up", read at the slot's own 4h close:
  bounce7_5 / bounce7_8   BTC ≥ 5% / 8% above its lowest low of the last 7 days
  bounce3_5               ≥ 5% above its 3-day low
  bounce7_2atr            above its 7-day low by ≥ 2 daily ATRs (the same thing in the market's own volatility)
  up_3d                   BTC's 72h return > 0
  above_5d                BTC above its 5-day mean close
  cross                   BTC's 1-day mean above its 5-day mean
  day_up2                 BTC's 24h return ≥ +2%
Second pass — the crowd rather than the price (a rebound after a flush is a squeeze of crowded shorts):
  capit                   a V after a flush: BTC's 7-day low was made in the last 3 days, sits ≥ 10% under the 7-day high, and
                          BTC is ≥ 5% off it
  alt_bounce10            the equal-weight index of the panel's coins ≥ 10% above its 7-day low
  breadth80               ≥ 80% of the panel's coins up on the day
  alt_day3                the coins' mean 24h return ≥ +3%
  fund_neg                the median coin's last funding rate below zero (shorts are paying)
  fund_neg_bounce         fund_neg AND bounce7_5
Asked of each:
  1. gate     shorts open only when bear AND NOT turn (bear = today's gate), against bear alone
  2. kill     an open short is closed at the first 4h close where the turn fires (it had not fired at entry)
  3. flip     while the turn is on, BUY instead — the lane's short picks (long_same), the other end of the score
              (long_opp), every coin in the panel (long_all), or BTC (long_btc) — 1.5 ATR stop, 24h
SUPERSEDED the same day: the two readings that looked like findings here (breadth ≥ 85% as a reason not to short; BTC's
1d/5d cross as a reason TO short) both failed on two earlier, unseen years — research/short_rally_lab.py.

In-sample is the panel up to 2026-10-24 (what short_regime_lab saw); everything after is holdout and includes the event.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

import numpy as np
import pandas as pd

from research import signal_rebuild_lab as SR
from research.short_regime_lab import COST, FEATS, HOLD, K, STOP_ATR, _daily_atr_pct
from research.swing_lab import CACHE_DIR

DATA = os.path.join(CACHE_DIR, "momentum_turn_data.pkl")
OUT = os.path.join(CACHE_DIR, "momentum_turn_results.json")
SPLIT = pd.Timestamp("2026-10-24 20:00", tz="UTC")
TURNS = ["bounce7_5", "bounce7_8", "bounce3_5", "bounce7_2atr", "up_3d", "above_5d", "cross", "day_up2",
         "capit", "alt_bounce10", "breadth80", "alt_day3", "fund_neg", "fund_neg_bounce"]
KILL_TURNS = ["bounce7_5", "bounce7_2atr", "above_5d", "cross", "breadth80", "alt_day3", "day_up2"]


def load(refetch: bool = False) -> dict:
    if refetch or not os.path.exists(DATA):
        old = SR.DATA
        SR.DATA = DATA
        try:
            asyncio.run(SR.fetch())
        finally:
            SR.DATA = old
    return pd.read_pickle(DATA)


def context(btc: pd.DataFrame, big: pd.DataFrame, closes: pd.DataFrame) -> pd.DataFrame:
    c, lo = btc["c"], btc["l"]
    atr = pd.Series(_daily_atr_pct(btc["h"].values, lo.values, c.values), index=btc.index)
    off7, off3 = c / lo.rolling(42).min() - 1, c / lo.rolling(18).min() - 1
    ctx = pd.DataFrame({
        "bear": (c.shift(1) < c.rolling(120).mean().shift(1)) & (c.shift(1) / c.shift(43) - 1 <= 0),
        "bounce7_5": off7 >= 0.05, "bounce7_8": off7 >= 0.08, "bounce3_5": off3 >= 0.05, "bounce7_2atr": off7 >= 2 * atr,
        "up_3d": c / c.shift(18) - 1 > 0, "above_5d": c > c.rolling(30).mean(),
        "cross": c.rolling(6).mean() > c.rolling(30).mean(), "day_up2": c / c.shift(6) - 1 >= 0.02,
    }, index=btc.index)
    lo3, lo7, hi7 = lo.rolling(18).min(), lo.rolling(42).min(), btc["h"].rolling(42).max()
    ctx["capit"] = (lo3 <= lo7) & (lo7 / hi7 - 1 <= -0.10) & (off7 >= 0.05)
    alt = np.log(closes.drop(columns="BTCUSDT")).diff().mean(axis=1).cumsum()            # the equal-weight index of the coins, in logs
    ctx["alt_bounce10"] = alt - alt.rolling(42).min() >= np.log(1.10)
    xs = big.groupby("ts").agg(breadth=("mom_24h", lambda x: float((x > 0).mean())), alt_day=("mom_24h", "mean"), fund=("fund_now", "median")).reindex(btc.index)
    ctx["breadth80"], ctx["alt_day3"], ctx["fund_neg"] = xs["breadth"] >= 0.8, xs["alt_day"] >= 0.03, xs["fund"] < 0
    ctx["fund_neg_bounce"] = ctx["fund_neg"] & ctx["bounce7_5"]
    return ctx.fillna(False).astype(bool)


def _leg(c, h, lo, i: int, stop_pct: float, side: int, kill=None) -> tuple[float, int, str] | None:
    """One leg from the close of bar i: (net return on notional, bars held, how it ended). side +1 long, −1 short."""
    e = c[i]
    if not np.isfinite(e) or not np.isfinite(c[i + 1:i + HOLD + 1]).all():
        return None
    stop_px = e * (1 - side * stop_pct)
    for j in range(1, HOLD + 1):
        if (side < 0 and h[i + j] >= stop_px) or (side > 0 and lo[i + j] <= stop_px):
            return side * (stop_px / e - 1) - COST, j, "stop"
        if kill is not None and kill[i + j]:
            return side * (c[i + j] / e - 1) - COST, j, "kill"
    return side * (c[i + HOLD] / e - 1) - COST, HOLD, "hold"


def legs(data: dict, longs: bool = True) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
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
    ctx = context(btc, big, pd.DataFrame(cl))
    kills = {t: ctx[t].values for t in KILL_TURNS}
    n = len(btc)
    shorts, longs_ = [], []
    for ts, g in big.groupby("ts"):
        i = pos.get(ts)
        if len(g) < 12 or i is None or i < 180 or i + HOLD >= n:
            continue
        parts = [s * (g[f].rank(pct=True) - 0.5) for f, s in FEATS.items() if g[f].notna().sum() >= 12]
        g = g.assign(score=pd.concat(parts, axis=1).mean(axis=1))
        sell, buy = g.nsmallest(K, "score")["symbol"].tolist(), g.nlargest(K, "score")["symbol"].tolist()
        base = {"ts": ts, "month": ts.strftime("%Y-%m"), **ctx.iloc[i].to_dict()}
        for sym in sell:
            c, h, lo = arr[sym]
            sp = STOP_ATR * atr[sym][i]
            if not np.isfinite(sp) or sp <= 0:
                continue
            x = _leg(c, h, lo, i, sp, -1)
            if x is None:
                continue
            row = {**base, "symbol": sym, "r": x[0] / sp, "raw": x[0]}
            for t, kv in kills.items():
                kx = _leg(c, h, lo, i, sp, -1, kv)
                row[f"kill_{t}_r"] = kx[0] / sp
                row[f"kill_{t}_how"] = kx[2]
            shorts.append(row)
        for kind, syms in (("long_same", sell), ("long_opp", buy), ("long_all", g["symbol"].tolist()), ("long_btc", ["BTCUSDT"])) if longs else ():
            for sym in syms:
                c, h, lo = arr[sym]
                sp = STOP_ATR * atr[sym][i]
                if not np.isfinite(sp) or sp <= 0:
                    continue
                x = _leg(c, h, lo, i, sp, +1)
                if x is not None:
                    longs_.append({**base, "kind": kind, "symbol": sym, "r": x[0] / sp, "raw": x[0]})
    return pd.DataFrame(shorts), pd.DataFrame(longs_), ctx


def _stats(s: pd.Series) -> dict:
    if len(s) < 3:
        return {"n": int(len(s)), "sum": round(float(s.sum()), 2) if len(s) else 0.0}
    sd = s.std(ddof=1)
    return {"n": int(len(s)), "avg": round(float(s.mean()), 4), "sum": round(float(s.sum()), 2), "hit": round(float((s > 0).mean() * 100), 1),
            "t": round(float(s.mean() / (sd / np.sqrt(len(s)))), 2) if sd > 0 else None}


def _row(sel: pd.DataFrame, col: str, total: int) -> dict:
    ins, hold = sel[sel.ts <= SPLIT], sel[sel.ts > SPLIT]
    m = ins.groupby("month")[col].sum()
    half = len(ins) // 2
    return {"share": round(len(sel) / total, 3) if total else None, "in": _stats(ins[col]), "holdout": _stats(hold[col]),
            "first_half": _stats(ins[col].iloc[:half]), "second_half": _stats(ins[col].iloc[half:]),
            "months_positive": int((m > 0).sum()), "months": int(len(m)), "worst_month": round(float(m.min()), 1) if len(m) else None}


def score(shorts: pd.DataFrame, longs: pd.DataFrame) -> dict:
    out: dict = {"short_legs": int(len(shorts)), "split": str(SPLIT), "gates": {}, "kills": {}, "flips": {}, "refused": {}}
    n = len(shorts)
    out["gates"]["none"] = _row(shorts, "r", n)
    out["gates"]["bear"] = _row(shorts[shorts.bear], "r", n)
    for t in TURNS:
        out["gates"][f"bear & not {t}"] = _row(shorts[shorts.bear & ~shorts[t]], "r", n)
        out["gates"][f"not {t}"] = _row(shorts[~shorts[t]], "r", n)
        out["refused"][t] = _row(shorts[shorts.bear & shorts[t]], "r", n)          # the shorts the turn would take away from today's gate
    for t in KILL_TURNS:                                                            # the kill on the legs today's gate lets through, turn not yet on at entry
        sel = shorts[shorts.bear & ~shorts[t]]
        out["kills"][t] = {"kept": _row(sel, "r", n), "killed": _row(sel, f"kill_{t}_r", n),
                           "exits": sel[f"kill_{t}_how"].value_counts(normalize=True).round(3).to_dict()}
    for kind, g in longs.groupby("kind"):
        nk = len(g)
        out["flips"][f"{kind} | always"] = _row(g, "r", nk)
        for t in TURNS:
            out["flips"][f"{kind} | {t}"] = _row(g[g[t]], "r", nk)
            out["flips"][f"{kind} | bear & {t}"] = _row(g[g.bear & g[t]], "r", nk)
    return out


def main(refetch: bool = False) -> dict:
    t0 = time.time()
    shorts, longs, ctx = legs(load(refetch))
    res = score(shorts, longs)
    res["event"] = {str(ts): {k: bool(v) for k, v in row.items()} for ts, row in ctx.loc["2026-11-20":"2026-11-23"].iterrows()}
    res["turn_share"] = {t: round(float(ctx[t].mean()), 3) for t in TURNS}
    res["took_s"] = round(time.time() - t0, 1)
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


def _p(name: str, v: dict) -> None:
    i, h = v["in"], v["holdout"]
    print(f"{name:<32}{v['share'] or 0:>6.2f}{i.get('sum', 0):>9.1f}{i.get('avg', 0):>8.3f}{i.get('t') or 0:>6.1f}"
          f"{v['first_half'].get('sum', 0):>9.1f}{v['second_half'].get('sum', 0):>9.1f}{v['months_positive']:>4d}/{v['months']:<3d}{v['worst_month'] or 0:>7.1f}"
          f" |{h.get('n', 0):>5d}{h.get('sum', 0):>8.1f}{h.get('avg', 0):>8.3f}")


if __name__ == "__main__":
    res = main("--refetch" in sys.argv)
    head = f"{'':<32}{'share':>6}{'sumR':>9}{'avgR':>8}{'t':>6}{'half1':>9}{'half2':>9}{'m+':>8}{'worst':>7} | holdout n, sumR, avgR"
    print(f"short legs {res['short_legs']} ({res['took_s']}s); in-sample to {res['split']}\n\nGATES (shorts)\n{head}")
    for k, v in sorted(res["gates"].items(), key=lambda kv: -kv[1]["in"].get("sum", 0)):
        _p(k, v)
    print(f"\nREFUSED — the shorts each turn takes from today's gate\n{head}")
    for k, v in res["refused"].items():
        _p(k, v)
    print(f"\nKILLS — bear legs, turn off at entry: kept vs closed when the turn fires\n{head}")
    for k, v in res["kills"].items():
        _p(f"{k} kept", v["kept"])
        _p(f"{k} killed", v["killed"])
        print(f"{'':<32}exits {v['exits']}")
    print(f"\nFLIPS (longs)\n{head}")
    for k, v in res["flips"].items():
        _p(k, v)
    print("\nturn on, share of all slots:", res["turn_share"])
    print("\nthe event (4h closes):  " + " ".join(["bear"] + TURNS))
    for ts, row in res["event"].items():
        print(ts[5:16], " ".join(("Y" if row[k] else "-").center(len(k)) for k in ["bear"] + TURNS))
