"""The trend switch — follow the market's direction both ways, in the market itself (2026-11-23, pre-registered).

Run: PYTHONPATH=. venv/bin/python -m research.trend_switch_lab [--refetch]
(daily perp klines from 2019-09 for BTC, ETH and the research panel's coins, cached in research_cache/trend_switch_daily.pkl;
writes research_cache/trend_switch_results.json)

Why: the user asked for a system that sees the market's momentum switch and flips direction. Today's labs say the
reversal lane's coin shorts cannot carry that: on three years of 4h data the short rule loses about its fees in every
regime slice (research/short_rally_lab.py: −0.02 to −0.04R a leg, the two filters found on the last year both failed
on the two years before). What the literature supports instead is time-series momentum in the large coins themselves
(Liu, Tsyvinski & Wu 2022; Goulding, Harvey & Mazzoleni 2023 on the speed of the signal). So: hold the MARKET, long
when it trends up and short when it trends down, and judge the long and the short leg separately.

Instruments  BTC, ETH, and ALT — the equal-weight daily return of the panel's coins listed at the time (survivorship: the
             panel is today's liquid names, which flatters the long side of ALT; BTC and ETH carry no such bias)
Signals      (decided at the daily close, position held over the next day)
  gate       the short gate, made symmetric: long when close > 20-day mean and the 7-day return > 0; short when below
             and ≤ 0; flat otherwise
  ma20/ma50  long above the mean, short below
  mom28      the sign of the 28-day return                         don20   long at a 20-day high, short at a 20-day low, held until the other
  blend      the mean of ma20, ma50 and mom28 positions (−1…+1)
Sizing       position × min(MAX_LEV, VOL_TARGET / 20-day realised daily volatility)  — one risk a day whatever the market
Costs        8 bps a side on every change of position, and the perp's own funding: each day the position pays (long) or
             receives (short) the sum of that day's settled funding rates (BTC's and ETH's own history; ALT pays the mean of
             its listed coins'). In an uptrend longs pay it — the long leg is judged after it.
Split        chosen on 2020-01 → 2023-12, judged ONCE on 2024-01 → today. A signal "works" on a leg when that leg's mean
             daily return is > 0 with t ≥ 2 in the choice period AND > 0 in the judgment period.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import httpx
import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research.swing_lab import CACHE_DIR

DATA = os.path.join(CACHE_DIR, "trend_switch_daily.pkl")
OUT = os.path.join(CACHE_DIR, "trend_switch_results.json")
FAPI = "https://fapi.binance.com/fapi/v1/klines"
FUND = "https://fapi.binance.com/fapi/v1/fundingRate"
FDATA = os.path.join(CACHE_DIR, "trend_switch_funding.pkl")
START = pd.Timestamp("2019-09-01", tz="UTC")
CHOOSE_FROM, JUDGE_FROM = pd.Timestamp("2020-01-01", tz="UTC"), pd.Timestamp("2024-01-01", tz="UTC")
COST, VOL_TARGET, MAX_LEV = 0.0008, 0.02, 2.0
SIGNALS = ["gate", "ma20", "ma50", "mom28", "don20", "blend"]


async def fetch() -> pd.DataFrame:
    coins = list(L.load())
    out = {}
    async with httpx.AsyncClient(timeout=20) as c:
        for sym in coins:
            rows, t = [], int(START.timestamp() * 1000)
            while True:
                r = await c.get(FAPI, params={"symbol": sym, "interval": "1d", "startTime": t, "limit": 1500})
                chunk = r.json() if r.status_code == 200 else []
                rows += chunk
                if len(chunk) < 1500:
                    break
                t = chunk[-1][0] + 1
            if rows:
                out[sym] = pd.Series({pd.to_datetime(x[6] + 1, unit="ms", utc=True): float(x[4]) for x in rows[:-1]})   # completed days, stamped at the close
            await asyncio.sleep(0.15)
    df = pd.DataFrame(out).sort_index()
    df.to_pickle(DATA)
    return df


async def fetch_funding(coins: list[str]) -> pd.DataFrame:
    """Daily sums of settled funding per coin (a rate on notional; positive = longs pay)."""
    out = {}
    async with httpx.AsyncClient(timeout=20) as c:
        for sym in coins:
            rows, t = [], int(START.timestamp() * 1000)
            while True:
                r = await c.get(FUND, params={"symbol": sym, "startTime": t, "limit": 1000})
                chunk = r.json() if r.status_code == 200 else []
                rows += chunk
                if len(chunk) < 1000:
                    break
                t = chunk[-1]["fundingTime"] + 1
                await asyncio.sleep(0.25)
            if rows:
                f = pd.Series({pd.to_datetime(x["fundingTime"], unit="ms", utc=True): float(x["fundingRate"]) for x in rows})
                out[sym] = f.groupby(f.index.floor("D")).sum().shift(1, freq="D")       # the day's settlements, stamped like the bars: at its close
            await asyncio.sleep(0.25)
    df = pd.DataFrame(out).sort_index()
    df.to_pickle(FDATA)
    return df


def positions(px: pd.Series) -> pd.DataFrame:
    ma20, ma50 = px.rolling(20).mean(), px.rolling(50).mean()
    r7, r28 = px / px.shift(7) - 1, px / px.shift(28) - 1
    p = pd.DataFrame(index=px.index)
    p["gate"] = np.where((px > ma20) & (r7 > 0), 1.0, np.where((px < ma20) & (r7 <= 0), -1.0, 0.0))
    p["ma20"], p["ma50"], p["mom28"] = np.sign(px - ma20), np.sign(px - ma50), np.sign(r28)
    hi, lo = px >= px.rolling(20).max(), px <= px.rolling(20).min()
    p["don20"] = pd.Series(np.where(hi, 1.0, np.where(lo, -1.0, np.nan)), index=px.index).ffill()
    p["blend"] = p[["ma20", "ma50", "mom28"]].mean(axis=1)
    return p.fillna(0.0)


def run(px: pd.Series, ret: pd.Series | None = None, fund: pd.Series | None = None) -> dict[str, pd.DataFrame]:
    """Per signal: the daily net return of the whole rule, of its long days and of its short days."""
    ret = px.pct_change() if ret is None else ret
    lev = (VOL_TARGET / ret.rolling(20).std()).clip(upper=MAX_LEV)
    fund = fund.reindex(ret.index).fillna(0.0) if fund is not None else 0.0 * ret
    out = {}
    for name, pos in positions(px).items():
        w = (pos * lev).shift(1)                                              # decided at yesterday's close
        cost = w.diff().abs().fillna(0.0) * COST
        net = w * ret - cost - w * fund
        out[name] = pd.DataFrame({"all": net, "long": net.where(w > 0, 0.0), "short": net.where(w < 0, 0.0), "w": w})
    out["hold"] = pd.DataFrame({"all": lev.shift(1) * (ret - fund), "long": lev.shift(1) * (ret - fund), "short": 0.0 * ret, "w": lev.shift(1)})   # always long, same sizing
    return out


def _st(x: pd.Series, w: pd.Series | None = None) -> dict:
    x = x.dropna()
    if len(x) < 30 or x.std() == 0:
        return {"n": int(len(x))}
    eq = (1 + x).cumprod()
    return {"days": int(len(x)), "active": round(float((w.reindex(x.index).abs() > 0).mean()), 2) if w is not None else None,
            "mean_bp": round(float(x.mean() * 1e4), 2), "ann_pct": round(float(x.mean() * 365 * 100), 1),
            "sharpe": round(float(x.mean() / x.std() * np.sqrt(365)), 2), "t": round(float(x.mean() / (x.std() / np.sqrt(len(x)))), 2),
            "maxdd_pct": round(float((eq / eq.cummax() - 1).min() * 100), 1)}


def main(refetch: bool = False) -> dict:
    df = asyncio.run(fetch()) if refetch or not os.path.exists(DATA) else pd.read_pickle(DATA)
    alts = df.drop(columns=["BTCUSDT"])
    alt_ret = alts.pct_change().where(alts.notna() & alts.shift(1).notna()).mean(axis=1)
    alt_px = (1 + alt_ret.fillna(0.0)).cumprod()
    fd = asyncio.run(fetch_funding(list(df.columns))) if refetch or not os.path.exists(FDATA) else pd.read_pickle(FDATA)
    alt_fund = fd.drop(columns=["BTCUSDT"]).reindex(alts.index).where(alts.notna()).mean(axis=1)
    inst = {"BTC": (df["BTCUSDT"], None, fd["BTCUSDT"]), "ETH": (df["ETHUSDT"], None, fd["ETHUSDT"]), "ALT": (alt_px, alt_ret, alt_fund)}
    res_fund = {k: round(float(v[2].loc["2020":].mean() * 365 * 100), 1) for k, v in inst.items()}
    res: dict = {"instruments": {}, "by_year": {}, "listed": {str(y): int(alts.loc[str(y)].notna().any().sum()) for y in range(2020, 2027)}}
    for name, (px, ret, fund) in inst.items():
        runs = run(px.dropna(), ret, fund)
        res["instruments"][name] = {}
        for sig, r in runs.items():
            ch, ju = r[(r.index >= CHOOSE_FROM) & (r.index < JUDGE_FROM)], r[r.index >= JUDGE_FROM]
            res["instruments"][name][sig] = {leg: {"choose": _st(ch[leg], ch["w"]), "judge": _st(ju[leg], ju["w"])} for leg in ("all", "long", "short")}
        g = runs["gate"]
        res["by_year"][name] = {str(y): {leg: round(float(x[leg].sum() * 100), 1) for leg in ("all", "long", "short")} | {"hold": round(float(runs["hold"]["all"].loc[str(y)].sum() * 100), 1)}
                                for y, x in g[g.index >= CHOOSE_FROM].groupby(g[g.index >= CHOOSE_FROM].index.year)}
    res["funding_ann_pct"] = res_fund
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main("--refetch" in sys.argv)
    print("mean funding a long paid since 2020, % a year on notional:", res["funding_ann_pct"])
    print("alts listed by year:", res["listed"])
    f = lambda d: f"{d.get('ann_pct', 0):>7.1f}{d.get('sharpe', 0):>6.2f}{d.get('t', 0):>6.1f}{d.get('maxdd_pct', 0):>7.1f}"
    for name, sigs in res["instruments"].items():
        print(f"\n{name}  — ann %, Sharpe, t, max DD %   |  CHOOSE 2020-23: all / long leg / short leg   ||  JUDGE 2024-26: all / long leg / short leg")
        for sig, v in sigs.items():
            print(f"{sig:<7}|{f(v['all']['choose'])} /{f(v['long']['choose'])} /{f(v['short']['choose'])} ||{f(v['all']['judge'])} /{f(v['long']['judge'])} /{f(v['short']['judge'])}")
    print("\nthe gate rule by year, sum of daily % (all / long / short / always-long at the same sizing)")
    for name, ys in res["by_year"].items():
        print(name, "  ".join(f"{y}: {v['all']:+.0f} ({v['long']:+.0f}/{v['short']:+.0f}) hold {v['hold']:+.0f}" for y, v in ys.items()))
