"""A long worth taking — four long ideas no lab here has tested, each with a bounded loss (2026-11-25, pre-registered).

Run: PYTHONPATH=. venv/bin/python -m research.long_edge_lab
(daily closes from 2019-09 of research/trend_switch_lab.py and the three-year 4h panel of research/short_rally_lab.py,
both cached; writes research_cache/long_edge_results.json)

The user, 2026-11-25: "keep researching on a good strategy for long trades that will guarantee profits or minimal
losses". Nothing guarantees a profit; what can be asked of a rule is a positive mean on data it never saw and a loss
that is small and known when it is wrong. What the labs already say about longs (the inventory of the same day): the dip
loses in every regime (long_side_lab, entry research); the one long with evidence is BTC/ETH above the 50-day mean,
volatility-targeted (trend_switch_lab: t ≈ 2.5 chosen, positive judged — built as experiments/trend_long.py, flat since);
the strongest alts under a regime gate are positive in both periods but t ≈ 1.2–1.65; momentum longs disappear once
hedged at the weekly horizon. Not tested anywhere: a capitulation long on the majors with a time stop, a breakout held
with a trailing stop, a dip inside an established uptrend on the majors, and the strong-alt long with BTC sold against it
at the 4h horizon. Those four, written down before any is computed:

A. Daily, BTC and ETH (closes; σ = the 20-day standard deviation of daily returns known at the entry; stops act on the
   close, so a stopped trade can lose more than 1R — reported as the worst trade). 8 bps a side and the perp's funding.
   One position a coin at a time. R = net return ÷ the stop distance.
   A1 capitulation   enter at a close where the 3-day return ≤ −z·σ·√3 (z = 2, 2.5); out after h days (h = 3, 5) or at a
                     close 2σ below the entry.
   A2 breakout       enter at a close that is an N-day high (N = 20, 55); out at the first close k·σ·entry below the
                     highest close since the entry (k = 3, 4) — the stop trails, the initial risk is kσ.
   A3 uptrend dip    while the close is above its 50-day mean and that mean is above its value 10 days ago: enter at a
                     close where the 2-day return ≤ −1.5·σ·√2; out after 5 days or at a close 2σ below the entry.
   Choice period 2020-01 → 2023-12, judged once on 2024-01 → today (the split of trend_switch_lab).
   H-A  a rule passes when its mean R > 0 with t ≥ 2 on the choice period AND its mean R > 0 on the judgment period.

B. 4h panel, 40 perps, hedged strength: long the K strongest names of the reversal score (long_same of long_side_lab),
   SHORT BTC for the same notional, 24h, no stop; the leg's return is the name's 24h return minus BTC's, less both round
   trips. Regimes: always, not_bear, bull. OLD = before 2025-10-20 (long_same's unhedged legs were seen there by
   long_side_lab on 11-23; the hedged spread was not), NEW after, HOLD the last month.
   H-B  passes when the daily-sum t ≥ 2 on OLD and the mean is > 0 on NEW.

Twelve variants: about one in forty passes a one-sided t ≥ 2 by luck, so a single bare pass is a candidate for a forward
book, not a finding. "Minimal losses" is read off each rule's worst trade, its share of losing trades and its drawdown.

RESULTS (filled in after the run; nothing above was changed):
                             choose 2020-23                       judged 2024 → 2026-11                worst trade
  A1 capitulation (4)        −0.24 to −0.42R, n 30–57             −0.07 to −0.24R, n 36–59             −3.8 to −6.9R    no
  A2 breakout N20 k3         +0.89R t 2.8 (63), 51% won           +0.24R t 0.7 (46), 30% won           −2.1R            passes
  A2 breakout N20 k4         +0.85R t 2.6 (48)                    +0.33R t 1.0 (32), 34% won           −1.4R            passes
  A2 breakout N55 k3         +0.87R t 2.6 (44)                    +0.49R t 1.1 (27), 44% won           −1.8R            passes
  A2 breakout N55 k4         +0.88R t 2.5 (35)                    +0.35R t 0.9 (23), 48% won           −1.4R            passes
  A3 uptrend dip             +0.07R t 0.4 (39)                    +0.21R t 0.8 (25)                    −2.1R            no
  B hedged strength          OLD −0.08% / +0.04% / +0.09% a leg (always / not_bear / bull), t ≤ 0.6; won 40%         no

Read: (1) buying the capitulation on the majors loses in both periods and is the one rule here whose loss is NOT bounded:
the falling knife closes far through a close-based stop (worst −5 to −7R). (2) The breakout held with a trailing stop
passes the pre-set rule in all four variants, on both coins, and each loss is about 1R (average loss −0.7 to −1.1R,
worst −1.2 to −2.1R). It is the same phenomenon as trend_switch_lab's long leg (don20, ma50) — trend in the majors — not
a second, independent edge; what the trailing stop adds is a known loss per trade. The judged period is positive but
weak (t 0.7–1.1) and wins only 30–48% of the time: many 1R losses paid for by a few long runs, and nothing at all while
the market is below its highs (no entry since BTC lost its 20-day high). (3) Selling BTC against the strong alts removes
what little the unhedged leg had. (4) The dip inside an uptrend is positive on the majors, unlike on the alts, but far
from the bar. So: one candidate (A2), for a forward paper book beside trend_long, not a finding to size on.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import momentum_turn_lab as L
from research import short_rally_lab as SRL
from research import trend_switch_lab as TS
from research.short_regime_lab import COST as COST_4H
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "long_edge_results.json")
COST = TS.COST                                                     # 8 bps a side
COINS = ("BTCUSDT", "ETHUSDT")


def _trades(px: pd.Series, fund: pd.Series, entry: pd.Series, risk: pd.Series, hold: int | None, trail_k: float | None) -> pd.DataFrame:
    """Walk the closes: enter where `entry` is true and flat; leave at the stop (a close beyond it) or after `hold` days."""
    p, f, e, rk = px.values, fund.reindex(px.index).fillna(0.0).values, entry.values, risk.values
    rows, i, n = [], 0, len(p)
    while i < n - 1:
        if not e[i] or not np.isfinite(rk[i]) or rk[i] <= 0:
            i += 1
            continue
        ent, r0, top, j = p[i], rk[i], p[i], i
        stop = ent * (1 - r0)
        while True:
            j += 1
            if j >= n:
                j = None
                break
            if trail_k is not None:
                top = max(top, p[j])
                stop = max(stop, top - r0 * ent)                       # r0 = k·σ: the stop trails k sigmas (of the entry price) under the best close
            if p[j] <= stop or (hold is not None and j - i >= hold):
                break
        if j is None:
            break                                                      # still open at the end of the data: not counted
        net = p[j] / ent - 1 - 2 * COST - f[i + 1:j + 1].sum()
        rows.append({"ts": px.index[i], "out": px.index[j], "days": j - i, "ret": net, "r": net / r0})
        i = j
    return pd.DataFrame(rows)


def daily_rules(px: pd.Series) -> dict[str, tuple[pd.Series, pd.Series, int | None, float | None]]:
    ret = px.pct_change()
    s = ret.rolling(20).std()
    out = {}
    for z in (2.0, 2.5):
        for h in (3, 5):
            out[f"A1 capitulation z{z:g} h{h}"] = ((px / px.shift(3) - 1) <= -z * s.shift(3) * np.sqrt(3), 2 * s.shift(3), h, None)
    for n in (20, 55):
        for k in (3.0, 4.0):
            out[f"A2 breakout N{n} k{k:g}"] = (px >= px.rolling(n).max(), k * s, None, k)
    ma = px.rolling(50).mean()
    up = (px > ma) & (ma > ma.shift(10))
    out["A3 uptrend dip"] = (up & ((px / px.shift(2) - 1) <= -1.5 * s.shift(2) * np.sqrt(2)), 2 * s.shift(2), 5, None)
    return out


def _st(t: pd.DataFrame) -> dict:
    if len(t) < 5:
        return {"n": int(len(t))}
    r = t.r
    sd = r.std(ddof=1)
    eq = r.cumsum()
    return {"n": int(len(t)), "avg_r": round(float(r.mean()), 3), "t": round(float(r.mean() / (sd / np.sqrt(len(r)))), 2) if sd > 0 else None,
            "sum_r": round(float(r.sum()), 1), "won_pct": round(float((r > 0).mean() * 100), 1), "avg_ret_pct": round(float(t.ret.mean() * 100), 2),
            "worst_r": round(float(r.min()), 2), "avg_loss_r": round(float(r[r <= 0].mean()), 2) if (r <= 0).any() else None,
            "max_dd_r": round(float((eq - eq.cummax()).min()), 1), "avg_days": round(float(t.days.mean()), 1)}


def part_a() -> dict:
    df = pd.read_pickle(TS.DATA)
    fund = pd.read_pickle(TS.FDATA) if os.path.exists(TS.FDATA) else pd.DataFrame()
    res: dict = {}
    for coin in COINS:
        px = df[coin].dropna()
        px = px[px.index >= TS.CHOOSE_FROM - pd.Timedelta(days=90)]
        f = fund[coin] if coin in fund else pd.Series(0.0, index=px.index)
        for name, (entry, risk, hold, k) in daily_rules(px).items():
            t = _trades(px, f, entry.fillna(False), risk, hold, k)
            t["coin"] = coin
            res.setdefault(name, []).append(t)
    out = {}
    for name, parts in res.items():
        t = pd.concat(parts).sort_values("ts") if parts else pd.DataFrame()
        t = t[t.ts >= TS.CHOOSE_FROM] if len(t) else t
        ch, ju = t[t.ts < TS.JUDGE_FROM], t[t.ts >= TS.JUDGE_FROM]
        c, j = _st(ch), _st(ju)
        ok = (c.get("avg_r") or -1) > 0 and (c.get("t") or 0) >= 2 and (j.get("avg_r") or -1) > 0
        out[name] = {"choose": c, "judge": j, "by_coin": {k: {"choose": _st(g[g.ts < TS.JUDGE_FROM]), "judge": _st(g[g.ts >= TS.JUDGE_FROM])} for k, g in t.groupby("coin")},
                     "verdict": "passes — a candidate for a forward book" if ok else "no"}
    return out


def part_b() -> dict:
    data = SRL.load()
    _, longs, _ = L.legs(data, longs=True)
    g = longs[longs.kind == "long_same"].sort_values("ts").copy()
    btc = data["BTCUSDT"]["k"]["c"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    cl = {}
    for s, d in data.items():
        k = d["k"]["c"].astype(float)
        k.index = pd.to_datetime(k.index, utc=True)
        cl[s] = k.reindex(btc.index)
    fwd = (pd.DataFrame(cl).shift(-6) / pd.DataFrame(cl) - 1)
    bf = fwd["BTCUSDT"]
    g["alt"] = [fwd.at[t, s] if s in fwd.columns and t in fwd.index else np.nan for t, s in zip(g.ts, g.symbol)]
    g["r"] = g["alt"] - g.ts.map(bf) - 2 * COST_4H                    # a spread in % of notional, both round trips paid
    g["r"] = g["r"] * 100
    g = g[g.r.notna() & (g.symbol != "BTCUSDT")]
    bull = (btc > btc.rolling(120).mean()) & (btc / btc.shift(42) - 1 > 0)
    g["always"], g["not_bear"], g["bull"] = True, ~g["bear"], g.ts.map(bull).astype(bool)
    g["period"] = SRL.period(g.ts)
    out = {}
    for reg in ("always", "not_bear", "bull"):
        v = {p: SRL._st(x[x[reg]]) for p, x in g.groupby("period")}
        for p, x in g.groupby("period"):
            y = x[x[reg]]
            d = y.groupby(y.ts.dt.floor("D")).r.sum()
            v[p]["worst_day_pct"] = round(float(d.min()), 1) if len(d) else None
            v[p]["won_pct"] = round(float((y.r > 0).mean() * 100), 1) if len(y) else None
        o, nw = v.get("old", {}), v.get("new", {})
        ok = (o.get("t_day") or 0) >= 2 and (nw.get("avg") or -1) > 0
        out[f"B hedged strength | {reg}"] = {**v, "verdict": "passes — a candidate for a forward book" if ok else "no"}
    return out


def main() -> dict:
    res = {"A": part_a(), "B": part_b()}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    f = lambda d: (f"n {d.get('n', 0):>3} avg {d.get('avg_r', 0):+.3f}R t {d.get('t', 0)} won {d.get('won_pct', 0)}% ret {d.get('avg_ret_pct', 0):+.2f}% worst {d.get('worst_r')}R avgloss {d.get('avg_loss_r')}R dd {d.get('max_dd_r')}R days {d.get('avg_days')}")
    print("A. daily BTC + ETH — choose 2020-23 | judge 2024-")
    for k, v in res["A"].items():
        print(f"{k:<28} → {v['verdict']}\n     choose {f(v['choose'])}\n     judge  {f(v['judge'])}")
        for c, x in v["by_coin"].items():
            print(f"       {c}: choose n {x['choose'].get('n', 0)} avg {x['choose'].get('avg_r')} | judge n {x['judge'].get('n', 0)} avg {x['judge'].get('avg_r')}")
    print("\nB. hedged strength (% of notional per leg, 24h) — n, sum, avg, t(day), worst day, won")
    for k, v in res["B"].items():
        print(f"{k:<28} → {v['verdict']}")
        for p in ("old", "new", "hold"):
            x = v.get(p, {})
            print(f"     {p:<5} n {x.get('n', 0):>6} sum {x.get('sum', 0):>8} avg {x.get('avg', 0):+.4f} t_day {x.get('t_day')} months+ {x.get('months_positive')}/{x.get('months')} worst day {x.get('worst_day_pct')} won {x.get('won_pct')}%")
