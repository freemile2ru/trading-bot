"""Stock-copy shorts — leader skill, or a falling tape? (2026-11-24, pre-registered)

Run: PYTHONPATH=. venv/bin/python -m research.stock_copy_lab   (writes research_cache/stock_copy_results.json)

Why: the review of 2026-11-24 cut both ledgers every way it could and one slice stood out — the shorts the copy_stocks
book takes from leaders' stock perps: +0.43R over 19 on production (t 3.5; +0.44R with the crash days 11-19/20 removed),
+0.25R over 34 locally. Every other short slice is mostly those two days. But the same book's longs lose (−0.33R over 27),
the winners are AI and semiconductor names in a month when they fell, and the slice was never set against a benchmark.
If the stocks simply fell, any short made money and there is nothing to build on. The user: "go ahead".

What was seen before this was written: our own 34 + 19 copies above. NOT seen: the outcome of the wider set below — every
stock-perp position the tracked leaders opened, copied or not (data/copy_trading.db, since 2026-10-28).

Method, fixed before looking:
  legs       each leader position on a Binance stock perp (TRADIFI_PERPETUAL, EQUITY) first seen after it opened (not
             "held before tracking"), entered at the first 15m close after OUR first sight of it — what a copier can get,
             not the leader's own price. One leg per leader, symbol and side a day (adds are the same bet).
  outcome    the perp's return over the next 4h and 24h, signed by the leader's side, in %; and to the leader's own exit
             (the last poll that still saw the position; open ones left out of that column)
  basket     the equal-weight return of every stock perp in the universe over the same window, signed the same way —
             "short stocks, any stocks, at that moment". excess_basket = leg − basket.
  placebo    the same symbol, side and horizon entered at other times: bars in the sample with the same UTC hour and
             the same weekday/weekend flag. excess_name = leg − the placebo mean; the permutation p is the share of
             2,000 draws (one random matched bar per leg) whose mean is at least the legs' mean.
  stats      t on the per-day means of the entry day (legs of one day are one observation)
Hypotheses:
  H1  leader shorts beat the basket short at 24h: mean excess_basket > 0 with t ≥ 2
  H2  leader shorts beat the same name at other times at 24h: permutation p < 0.05
  H3  it is not the two crash days: H1's sign holds with entries of 2026-11-19 and 11-20 removed
  H4  if it is skill and not tape, the leaders' longs do not lose to the basket either (mean excess_basket ≥ 0); a short
      edge beside longs that lose to the basket by as much is a tape, read in the opposite direction
Verdict: "skill — worth its own allocation" only if H1, H2 and H3 all hold. H1 or H2 alone: "suggestive — keep measuring
at today's size". Neither: "tape — the slice is market direction; no build".

Result (2026-11-24, 196 legs from 42 leaders over 209 stock perps, 10-28 → 11-24): TAPE, no build. The basket itself fell
0.54% per 24h. Leader shorts made +1.62% raw at 24h but +0.63% over the basket (t 1.9, under the bar) and +0.19% over the
same name at other times (permutation p 0.41); H1 and H2 fail, H3 holds in sign only (+0.24%), H4 fails (the longs lose
1.08% to the basket). Not in the hypotheses, so a thing to watch and not a finding: the 25 shorts our filters copied beat
the basket by 2.38% (t 2.9; vs the name +1.47%, p 0.19) while the 62 they skipped did not (−0.07%); and the whole effect is
the second half of the window (first half −0.38% vs the basket). One leader (lighter:719444) lost 3.5% to the basket over 15.

The forward question (pre-registered 2026-11-24, the user: "do all"): do OUR filters pick the better stock shorts? Only legs
first seen from FORWARD_FROM on count — none of them existed when this was written. copied = a copy book took the position;
skipped = the leaders' other stock shorts in the same log. Measure: excess over the basket at 24h (xb_24h).
  adds       once both groups have FORWARD_N legs: mean(copied) − mean(skipped) > 0 with Welch t ≥ 2 AND mean(copied) > 0
             → the filters carry the slice; size the stock copy shorts on that, not on the leaders
  does not   the difference ≤ 0 at FORWARD_N each → the 25-leg hint was chance; nothing to build
  unclear    anything else → keep going to 2 × FORWARD_N each, then "does not"
Re-run this module to read it; it prints the forward line last.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time

import httpx
import numpy as np
import pandas as pd

from research.stock_reversal_lab import FAPI, _get

HERE = os.path.dirname(__file__)
DB = os.path.join(HERE, "..", "data", "copy_trading.db")
CACHE = os.path.join(HERE, "..", "data", "research_cache", "stock_copy")
OUT = os.path.join(HERE, "..", "data", "research_cache", "stock_copy_results.json")
BAR = 900                                     # 15m
HORIZONS = {"4h": 4 * 3600, "24h": 24 * 3600}
CRASH = ("2026-11-19", "2026-11-20")
DRAWS = 2000
FORWARD_FROM = "2026-11-25"                   # legs first seen from this day: unseen when the forward rule was written
FORWARD_N = 30
COST_PCT = 0.16                               # the round trip the copy book pays, for the raw column only


def stock_perps(c: httpx.Client) -> list[str]:
    info = c.get(f"{FAPI}/fapi/v1/exchangeInfo").json()
    return [s["symbol"] for s in info["symbols"] if s["contractType"] == "TRADIFI_PERPETUAL" and (s.get("underlyingType") or "EQUITY") == "EQUITY"]


def legs_from_db(stocks: set[str]) -> pd.DataFrame:
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    q = """select leader_id, venue, position_id, symbol, side, min(poll_ts) first_ts, max(poll_ts) last_ts, min(opened_ts) opened_ts,
                  max(state = 'copied') copied
           from observations where opened_ts is not null and state not like 'held before%' and symbol in ({})
           group by leader_id, position_id""".format(",".join("?" * len(stocks)))
    df = pd.read_sql_query(q, con, params=sorted(stocks))
    end = con.execute("select max(poll_ts) from observations").fetchone()[0]
    con.close()
    df["open_now"] = df.last_ts >= end - 1800
    df["day"] = pd.to_datetime(df.first_ts, unit="s", utc=True).dt.strftime("%Y-%m-%d")
    df = df.sort_values("first_ts").drop_duplicates(["leader_id", "symbol", "side", "day"])      # adds are the same bet
    return df.reset_index(drop=True)


def klines(c: httpx.Client, sym: str, start: float, end: float) -> pd.Series | None:
    path = os.path.join(CACHE, f"{sym}_{int(end) // 3600}.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    rows, cur = [], int(start * 1000)
    while cur < end * 1000:
        got = _get(c, "/fapi/v1/klines", symbol=sym, interval="15m", startTime=cur, endTime=int(end * 1000), limit=1500)
        if not got:
            break
        rows += got
        if len(got) < 1500:
            break
        cur = got[-1][0] + 1
    if len(rows) < 96:
        return None
    s = pd.Series({int(r[6] + 1) // 1000: float(r[4]) for r in rows}).sort_index()                # close time (s) → close
    s = s[s.index <= time.time()]                                                               # the bar still forming is not a close
    os.makedirs(CACHE, exist_ok=True)
    s.to_pickle(path)
    return s


def fwd(px: pd.Series, h: int) -> pd.Series:
    """% return from each 15m close to the close h seconds later (NaN where the later bar is missing)."""
    later = px.reindex(px.index + h)
    return pd.Series((later.values / px.values - 1) * 100, index=px.index)


def _st(d: pd.DataFrame, col: str) -> dict:
    d = d.dropna(subset=[col])
    if len(d) < 3:
        return {"n": len(d)}
    days = d.groupby("day")[col].mean()
    t = float(days.mean() / (days.std(ddof=1) / np.sqrt(len(days)))) if len(days) > 2 and days.std(ddof=1) > 0 else None
    return {"n": len(d), "days": len(days), "mean": round(float(d[col].mean()), 3), "t_day": round(t, 2) if t is not None else None,
            "win": round(float((d[col] > 0).mean()), 2)}


def forward(g: pd.DataFrame) -> dict:
    """The filters' forward record: copied vs skipped leader shorts on stock perps since FORWARD_FROM, excess over the basket at 24h."""
    d = g[(g.side == "short") & (g.day >= FORWARD_FROM)].dropna(subset=["xb_24h"])
    a, b = d[d.copied].xb_24h, d[~d.copied].xb_24h
    out = {"since": FORWARD_FROM, "need": FORWARD_N, "copied": {"n": len(a), "mean": round(float(a.mean()), 3) if len(a) else None},
           "skipped": {"n": len(b), "mean": round(float(b.mean()), 3) if len(b) else None}}
    if len(a) < 2 or len(b) < 2:
        return {**out, "verdict": f"measuring — {len(a)} copied and {len(b)} skipped of {FORWARD_N} each"}
    diff = float(a.mean() - b.mean())
    se = float(np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    out |= {"diff": round(diff, 3), "t": round(diff / se, 2) if se > 0 else None}
    n = min(len(a), len(b))
    if n < FORWARD_N:
        return {**out, "verdict": f"measuring — {len(a)} copied and {len(b)} skipped of {FORWARD_N} each"}
    if diff > 0 and se > 0 and diff / se >= 2 and a.mean() > 0:
        return {**out, "verdict": "adds — the filters carry the slice"}
    if diff <= 0 or n >= 2 * FORWARD_N:
        return {**out, "verdict": "does not — the 25-leg hint was chance"}
    return {**out, "verdict": f"unclear — keep going to {2 * FORWARD_N} each"}


def main() -> dict:
    rng = np.random.default_rng(7)
    with httpx.Client(timeout=30) as c:
        universe = stock_perps(c)
        legs = legs_from_db(set(universe))
        start, end = legs.first_ts.min() - 2 * 86400, time.time()
        px = {s: k for s in universe if (k := klines(c, s, start, end)) is not None}
    grid = np.arange(int(start) // BAR * BAR, int(end) // BAR * BAR + BAR, BAR)
    panel = pd.DataFrame({s: k.reindex(grid) for s, k in px.items()})
    out_rows = []
    f = {h: panel.apply(lambda col: fwd(col.dropna(), sec).reindex(grid)) for h, sec in HORIZONS.items()}
    basket = {h: x.mean(axis=1) for h, x in f.items()}                                         # every stock perp, equal weight
    hour = pd.Series(pd.to_datetime(grid, unit="s", utc=True).hour, index=grid)
    wkend = pd.Series(pd.to_datetime(grid, unit="s", utc=True).dayofweek >= 5, index=grid)
    pools: dict = {}
    for r in legs.itertuples():
        if r.symbol not in px:
            continue
        t0 = (int(r.first_ts) // BAR + 1) * BAR                                                # the first 15m close after we saw it
        if t0 not in f["24h"].index:
            continue
        s = 1 if r.side == "long" else -1
        row = {"leader": r.leader_id, "venue": r.venue, "symbol": r.symbol, "side": r.side, "day": r.day, "copied": bool(r.copied), "t0": t0,
               "seen_after_min": round((r.first_ts - r.opened_ts) / 60, 1) if r.opened_ts else None}
        for h in HORIZONS:
            v = f[h].at[t0, r.symbol]
            row[f"raw_{h}"] = s * v - COST_PCT if pd.notna(v) else np.nan
            row[f"xb_{h}"] = s * (v - basket[h].at[t0]) if pd.notna(v) else np.nan
            key = (r.symbol, int(hour.at[t0]), bool(wkend.at[t0]), h)
            if key not in pools:
                m = (hour == key[1]) & (wkend == key[2])
                pools[key] = f[h].loc[m[m].index, r.symbol].dropna().values
            pool = pools[key]
            row[f"xn_{h}"] = s * (v - pool.mean()) if pd.notna(v) and len(pool) >= 8 else np.nan
        if not r.open_now:                                                                     # to the leader's own exit
            t1 = int(r.last_ts) // BAR * BAR + BAR
            a, b = panel[r.symbol].get(t0), panel[r.symbol].get(t1)
            row["raw_exit"] = s * (b / a - 1) * 100 - COST_PCT if a and b and pd.notna(a) and pd.notna(b) and t1 > t0 else np.nan
            row["hold_h"] = round((r.last_ts - r.first_ts) / 3600, 1)
        out_rows.append(row)
    g = pd.DataFrame(out_rows)

    def perm(d: pd.DataFrame, h: str) -> float | None:
        d = d.dropna(subset=[f"raw_{h}"])
        ps = [pools[(r.symbol, int(hour.at[r.t0]), bool(wkend.at[r.t0]), h)] for r in d.itertuples()]
        if len(d) < 5 or any(len(p) < 8 for p in ps):
            return None
        sign = np.where(d.side == "long", 1, -1)
        real = float((d[f"raw_{h}"] + COST_PCT).mean())
        draws = np.array([np.mean([sg * p[rng.integers(len(p))] for sg, p in zip(sign, ps)]) for _ in range(DRAWS)])
        return round(float((draws >= real).mean()), 4)

    res: dict = {"universe": len(px), "legs": len(g), "window": [legs.day.min(), legs.day.max()], "leaders": int(g.leader.nunique()),
                 "basket_24h_mean_pct": round(float(basket["24h"].mean()), 3), "tests": {}}
    cuts = {"all": g, "ex_crash": g[~g.day.isin(CRASH)], "copied": g[g.copied], "not_copied": g[~g.copied],
            "first_half": g[g.t0 <= g.t0.median()], "second_half": g[g.t0 > g.t0.median()]}
    for side in ("short", "long"):
        for name, d in cuts.items():
            d = d[d.side == side]
            res["tests"][f"{side} | {name}"] = {**{col: _st(d, col) for col in ("raw_4h", "xb_4h", "xn_4h", "raw_24h", "xb_24h", "xn_24h", "raw_exit")},
                                               "perm_p_24h": perm(d, "24h"), "perm_p_4h": perm(d, "4h")}
    sh = g[g.side == "short"]
    res["short_by_leader"] = {k: {"n": len(v), "raw_24h": round(float(v.raw_24h.mean()), 2), "xb_24h": round(float(v.xb_24h.mean()), 2)}
                              for k, v in sh.dropna(subset=["raw_24h"]).groupby("leader") if len(v) >= 3}
    res["short_by_symbol"] = {k: {"n": len(v), "raw_24h": round(float(v.raw_24h.mean()), 2), "xb_24h": round(float(v.xb_24h.mean()), 2)}
                              for k, v in sh.dropna(subset=["raw_24h"]).groupby("symbol") if len(v) >= 3}
    t = res["tests"]
    a, x, lo = t["short | all"], t["short | ex_crash"], t["long | all"]
    h1 = (a["xb_24h"].get("mean") or 0) > 0 and (a["xb_24h"].get("t_day") or 0) >= 2
    h2 = a["perm_p_24h"] is not None and a["perm_p_24h"] < 0.05
    h3 = (x["xb_24h"].get("mean") or 0) > 0
    h4 = (lo["xb_24h"].get("mean") or 0) >= 0
    res["hypotheses"] = {"H1": h1, "H2": h2, "H3": h3, "H4": h4}
    res["verdict"] = ("skill — worth its own allocation" if h1 and h2 and h3 else
                      "suggestive — keep measuring at today's size" if h1 or h2 else "tape — the slice is market direction; no build")
    res["forward"] = forward(g)
    g.to_pickle(os.path.join(CACHE, "legs.pkl"))
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    print({k: res[k] for k in ("universe", "legs", "window", "leaders", "basket_24h_mean_pct")})
    p = lambda d: f"{d.get('n', 0):>4d} {d.get('mean', 0) or 0:>+7.2f} {d.get('t_day') or 0:>+5.1f} {d.get('win', 0) or 0:>4.0%}"
    print(f"\n{'':<22}| raw 24h: n, mean %, t(day), win | vs basket 24h | vs same name 24h | perm p | raw 4h | vs basket 4h | to leader's exit")
    for name, v in res["tests"].items():
        print(f"{name:<22}|{p(v['raw_24h'])} |{p(v['xb_24h'])} |{p(v['xn_24h'])} | {v['perm_p_24h']} |{p(v['raw_4h'])} |{p(v['xb_4h'])} |{p(v['raw_exit'])}")
    print("\nshorts by leader:", json.dumps(res["short_by_leader"]))
    print("shorts by symbol:", json.dumps(res["short_by_symbol"]))
    print("\n", res["hypotheses"], "→", res["verdict"])
    print("forward (our filters, legs since", FORWARD_FROM + "):", json.dumps(res["forward"]))
