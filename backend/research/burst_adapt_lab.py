"""Adapting the burst books — the root causes of a flat forward record, tested on a longer history (2026-11-23).

Run: PYTHONPATH=. venv/bin/python -m research.burst_adapt_lab [--fetch]
(--fetch: 120 days of 5-minute perp bars for the N_COINS most-traded crypto perps, cached in
research_cache/burst_adapt_5m.pkl; writes research_cache/burst_adapt_results.json)

The four burst books after their forward record (2026-11-06 → 11-23): the two long rules flat after 66 and 55 trades
(+0.4% and −0.5% of notional a trade against the spike lab's +1.65% and +1.12%), the two short mirrors +2.5% and +6.3% on
18–19 trades in one falling week. The user: don't retire — find the root causes and adapt. What the live trades point at,
each written here as a question BEFORE the history is read:

  Q1 stop      the 15% "never matters" stop closed 29% of the up-burst longs inside 4h. No stop / 8% / 15% / 25%?
  Q2 regime    do the long rules pay only while BTC trends up, and the short mirrors only while it trends down?
               (bull / bear as in trading/long_regime.py and trading/short_gate.py; BTC's own 24h return as a second cut)
  Q3 liquidity every live trade was in a thin coin. Does the result differ by the coin's 24h volume rank at the burst?
  Q4 repeats   one coin was 28 of 158 live trades. Is the first burst in a coin (none in the prior 3 days) different from
               the third?
  Q5 hold      held 24–48h instead of 4h the up-burst longs looked far better live. 4h / 12h / 24h / 48h?
  Q6 size      a 5–8% burst against a 12%+ one
  Q7 friction  an extra 20 / 50 bps a side of slippage on top of fees: which rules survive what a thin coin really costs?
Method: bursts as the books define them, on 5-minute bars (a closed 5-minute bar moving ≥ 5%, ≥ 4σ of the trailing day's
5-minute moves, on ≥ 3× the trailing day's median volume; one per coin per hour; the coin among the 40 most-traded of
the panel over the prior 24h — the books' daily universe, without hindsight). Four rules: up-burst long +15m, dip long
+60m, down-burst short +15m, rip short +60m; 4h hold; 15% stop; 10 bps round trip.
DISCOVER = the first 60% of the days, CONFIRM = the rest. An adaptation is read on DISCOVER and counts only if CONFIRM
agrees in sign. The panel is today's most-traded coins, so it over-represents coins that pumped recently: a bias toward
the up-burst rules, stated with every result.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

import httpx
import numpy as np
import pandas as pd

from research.swing_lab import CACHE_DIR

DATA = os.path.join(CACHE_DIR, "burst_adapt_5m.pkl")
OUT = os.path.join(CACHE_DIR, "burst_adapt_results.json")
FAPI = "https://fapi.binance.com/fapi/v1"
N_COINS, DAYS = 100, 120
THR, SIGMA_X, VOL_X, COOLDOWN = 0.05, 4.0, 3.0, 12            # bars of 5 minutes
DAY = 288
COST = 0.0010
RULES = {"up_long": ("up", 3, +1), "dip_long": ("down", 12, +1), "down_short": ("down", 3, -1), "rip_short": ("up", 12, -1)}


async def fetch() -> dict:
    out = {}
    async with httpx.AsyncClient(timeout=25) as c:
        info = (await c.get(f"{FAPI}/exchangeInfo")).json()
        crypto = {s["symbol"] for s in info["symbols"] if s.get("contractType") == "PERPETUAL" and s.get("quoteAsset") == "USDT"
                  and s.get("status") == "TRADING" and (s.get("underlyingType") or "COIN").upper() == "COIN" and s["symbol"].isascii()}
        tick = (await c.get(f"{FAPI}/ticker/24hr")).json()
        top = [t["symbol"] for t in sorted((t for t in tick if t["symbol"] in crypto), key=lambda t: -float(t["quoteVolume"]))][:N_COINS]
        if "BTCUSDT" not in top:
            top.append("BTCUSDT")
        start = int((time.time() - DAYS * 86400) * 1000)
        for n, sym in enumerate(top):
            rows, t = [], start
            while True:
                for attempt in range(4):
                    try:
                        r = await c.get(f"{FAPI}/klines", params={"symbol": sym, "interval": "5m", "startTime": t, "limit": 1000})
                        if r.status_code in (418, 429):
                            await asyncio.sleep(60)
                            continue
                        chunk = r.json()
                        break
                    except Exception:
                        await asyncio.sleep(3 + attempt * 3)
                        chunk = []
                rows += chunk
                await asyncio.sleep(0.4)                                  # ~150 requests a minute at weight 5: a third of the limit, the live server shares the address
                if len(chunk) < 1000:
                    break
                t = chunk[-1][0] + 1
            if len(rows) > DAY * 5:
                k = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c", "v", "ct", "qv", "n", "tbv", "tbqv", "x"])[["t", "o", "h", "l", "c", "qv"]].astype(float)
                k.index = pd.to_datetime(k["t"], unit="ms", utc=True)
                out[sym] = k.drop(columns="t").iloc[:-1]
            if n % 10 == 0:
                print(f"fetched {n + 1}/{len(top)} ({sym}, {len(rows)} bars)", flush=True)
                pd.to_pickle(out, DATA)
    pd.to_pickle(out, DATA)
    return out


def _sim(c, h, lo, i0: int, hold: int, side: int, stop: float | None) -> float | None:
    """Net return on notional of a leg entered at the close of bar i0."""
    if i0 + hold >= len(c) or not np.isfinite(c[i0]):
        return None
    e = c[i0]
    if stop:
        px = e * (1 - side * stop)
        seg = (lo[i0 + 1:i0 + hold + 1] <= px) if side > 0 else (h[i0 + 1:i0 + hold + 1] >= px)
        if seg.any():
            return -stop - COST
    return side * (c[i0 + hold] / e - 1) - COST


def events(data: dict) -> pd.DataFrame:
    idx = data["BTCUSDT"].index
    C = pd.DataFrame({s: k["c"] for s, k in data.items()}).reindex(idx)
    QV = pd.DataFrame({s: k["qv"] for s, k in data.items()}).reindex(idx)
    rank = QV.rolling(DAY, min_periods=DAY // 2).sum().shift(1).rank(axis=1, ascending=False)        # 1 = the most traded over the prior 24h
    btc = C["BTCUSDT"]
    bull = (btc > btc.rolling(20 * DAY).mean()) & (btc / btc.shift(7 * DAY) - 1 > 0)
    bear = (btc < btc.rolling(20 * DAY).mean()) & (btc / btc.shift(7 * DAY) - 1 <= 0)
    btc24 = btc / btc.shift(DAY) - 1
    rows = []
    for sym, k in data.items():
        if sym == "BTCUSDT":
            continue
        k = k.reindex(idx)
        c, h, lo, qv = k["c"].values, k["h"].values, k["l"].values, k["qv"].values
        r = pd.Series(c).pct_change()
        sd = r.rolling(DAY, min_periods=DAY // 2).std().shift(1).values
        medv = pd.Series(qv).rolling(DAY, min_periods=DAY // 2).median().shift(1).values
        hi7 = pd.Series(h).rolling(7 * DAY, min_periods=DAY).max().shift(1).values
        r = r.values
        rk = rank[sym].values
        last, recent = -10 ** 9, []
        for i in np.where((np.abs(r) >= THR) & (np.abs(r) >= SIGMA_X * sd) & (qv >= VOL_X * medv))[0]:
            if i - last < COOLDOWN:
                continue
            last = i
            recent = [j for j in recent if i - j <= 3 * DAY]
            row = {"ts": idx[i], "symbol": sym, "dir": "up" if r[i] > 0 else "down", "size": abs(r[i]), "vol_x": qv[i] / medv[i] if medv[i] else np.nan,
                   "rank": rk[i], "sd": sd[i], "prior_3d": len(recent), "pre24": c[i - 1] / c[i - 1 - DAY] - 1 if i > DAY and np.isfinite(c[i - 1 - DAY]) else np.nan,
                   "new_high": bool(c[i] >= hi7[i]) if np.isfinite(hi7[i]) else False,
                   "bull": bool(bull.iloc[i]), "bear": bool(bear.iloc[i]), "btc24": btc24.iloc[i]}
            recent.append(i)
            for name, (d, delay, side) in RULES.items():
                if d != row["dir"]:
                    continue
                for hold_h in (4, 12, 24, 48):
                    for stop in (None, 0.08, 0.15, 0.25):
                        row[f"{name}|{hold_h}|{stop}"] = _sim(c, h, lo, i + delay, hold_h * 12, side, stop)
            rows.append(row)
    return pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)


def _st(x: pd.Series, ev: pd.DataFrame | None = None) -> dict:
    x = x.dropna()
    if len(x) < 5:
        return {"n": int(len(x))}
    sd = x.std(ddof=1)
    out = {"n": int(len(x)), "mean_pct": round(float(x.mean() * 100), 2), "median_pct": round(float(x.median() * 100), 2), "win_pct": round(float((x > 0).mean() * 100), 1),
           "t": round(float(x.mean() / (sd / np.sqrt(len(x)))), 2) if sd > 0 else None}
    if ev is not None:                                                    # the honest t: bursts cluster by coin and day
        g = x.groupby([ev.loc[x.index, "symbol"], ev.loc[x.index, "ts"].dt.floor("D")]).mean()
        out["t_coin_day"] = round(float(g.mean() / (g.std(ddof=1) / np.sqrt(len(g)))), 2) if len(g) > 2 and g.std(ddof=1) > 0 else None
        out["coin_days"] = int(len(g))
    return out


def main(do_fetch: bool = False) -> dict:
    data = asyncio.run(fetch()) if do_fetch or not os.path.exists(DATA) else pd.read_pickle(DATA)
    ev = events(data)
    live = ev[ev["rank"] <= 40].copy()                                    # the books' universe
    split = live.ts.min() + (live.ts.max() - live.ts.min()) * 0.6
    live["part"] = np.where(live.ts <= split, "discover", "confirm")
    res: dict = {"coins": len(data), "from": str(ev.ts.min()), "to": str(ev.ts.max()), "split": str(split), "bursts_all": int(len(ev)),
                 "bursts_universe": int(len(live)), "by_dir": live.groupby(["part", "dir"]).size().unstack().to_dict(), "rules": {}}

    def both(sel: pd.DataFrame, col: str) -> dict:
        return {p: _st(sel[sel.part == p][col], live) for p in ("discover", "confirm")}
    for name in RULES:
        base = f"{name}|4|0.15"
        sub = live[live[base].notna() | live[f"{name}|4|None"].notna()]
        R: dict = {"baseline": both(sub, base)}
        R["Q1_stop"] = {str(s): both(sub, f"{name}|4|{s}") for s in (None, 0.08, 0.15, 0.25)}
        R["Q2_regime"] = {"bull": both(sub[sub.bull], base), "bear": both(sub[sub.bear], base), "between": both(sub[~sub.bull & ~sub.bear], base),
                          "btc_up_day": both(sub[sub.btc24 > 0], base), "btc_down_day": both(sub[sub.btc24 <= 0], base)}
        R["Q3_liquidity"] = {"rank 1-10": both(sub[sub["rank"] <= 10], base), "rank 11-25": both(sub[(sub["rank"] > 10) & (sub["rank"] <= 25)], base),
                             "rank 26-40": both(sub[sub["rank"] > 25], base)}
        R["Q4_repeats"] = {"first in 3d": both(sub[sub.prior_3d == 0], base), "2nd-3rd": both(sub[(sub.prior_3d >= 1) & (sub.prior_3d <= 2)], base),
                           "4th+": both(sub[sub.prior_3d >= 3], base)}
        R["Q5_hold"] = {f"{hh}h": both(sub, f"{name}|{hh}|None") for hh in (4, 12, 24, 48)}
        R["Q6_size"] = {"5-8%": both(sub[sub["size"] < 0.08], base), "8-12%": both(sub[(sub["size"] >= 0.08) & (sub["size"] < 0.12)], base), "12%+": both(sub[sub["size"] >= 0.12], base)}
        R["Q7_friction"] = {f"+{b}bps a side": {p: round(float((sub[sub.part == p][base].dropna() - 2 * b / 1e4).mean() * 100), 2) for p in ("discover", "confirm")} for b in (20, 50)}
        R["extra"] = {"at a 7d high": both(sub[sub.new_high], base), "not at a 7d high": both(sub[~sub.new_high], base),
                      "coin up >20% in the 24h before": both(sub[sub.pre24 > 0.2], base), "coin not up 20%": both(sub[~(sub.pre24 > 0.2)], base)}
        res["rules"][name] = R
    res["outside_universe"] = {name: {p: _st(ev[(ev["rank"] > 40) & ((ev.ts <= split) == (p == "discover"))][f"{name}|4|0.15"]) for p in ("discover", "confirm")} for name in RULES}
    ev.to_pickle(os.path.join(CACHE_DIR, "burst_adapt_events.pkl"))
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


def _line(label: str, v: dict) -> str:
    f = lambda d: f"{d.get('n', 0):>5d} {d.get('mean_pct', 0):>6.2f} {d.get('median_pct', 0):>6.2f} {d.get('win_pct', 0):>5.1f} {d.get('t_coin_day') or 0:>5.1f}"
    return f"  {label:<32}{f(v['discover'])}  |{f(v['confirm'])}"


if __name__ == "__main__":
    res = main("--fetch" in sys.argv)
    print(f"{res['coins']} coins, {res['from'][:10]} → {res['to'][:10]}, split {res['split'][:10]}; bursts {res['bursts_all']} (in the books' universe {res['bursts_universe']}) {res['by_dir']}")
    for name, R in res["rules"].items():
        print(f"\n=== {name}   DISCOVER: n, mean %, median %, win %, t(coin-day)  | CONFIRM")
        print(_line("baseline 4h, 15% stop", R["baseline"]))
        for q in ("Q1_stop", "Q2_regime", "Q3_liquidity", "Q4_repeats", "Q5_hold", "Q6_size", "extra"):
            print(f" {q}")
            for k, v in R[q].items():
                print(_line(k, v))
        print(" Q7_friction (mean % after extra slippage):", R["Q7_friction"])
    print("\noutside the books' universe (rank > 40):", json.dumps(res["outside_universe"])[:900])
