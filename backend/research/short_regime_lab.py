"""Making the short books survive a bull market (2026-11-20).

Run: PYTHONPATH=. venv/bin/python -m research.short_regime_lab   (the year-long 4h panel of research/signal_rebuild_lab:
40 perps, 2025-10 → 2026-10; writes research_cache/short_regime_results.json)

The cascade-day study found the reversal lane's shorts are a bet on BTC's next 24 hours: +2.2% a leg when BTC fell during
the hold, −2.6% when it rose, and the bull months (September 2026, May, August) bled at full size because nothing in the
books looks at BTC's direction. This lab pre-registers the candidate fixes and scores them on the year, in R at the
lane's own stop (1.5 × daily ATR), so a gate is judged by the money it keeps, not by the slots it skips.

The short rule (the lane's, rebuilt from what the panel carries): every 4h, sell the five names ranking highest on 24h
and 7d momentum, volume, taker buying and funding; stop 1.5 daily ATR above entry; otherwise out at 24h. 16 bps round trip.

Entry gates (all known at the slot, from BTC's PRIOR 4h close):
  none          the lane today
  below_ma30    BTC under its 30-day mean close             below_ma20   under its 20-day mean (the regime stamp's line)
  wk_down       BTC's 7-day return ≤ 0                      day_down     BTC's 24h return ≤ 0
  day_not_up2   BTC's 24h return < +2% (the btc_up_day cell says the opposite — this tests it on a year)
  bar_down      BTC's last 4h bar red                       breadth      fewer than half the panel's coins up on the day
  bear          below_ma20 AND wk_down                      day_wk_down  day_down AND wk_down
Exit kills (checked at each 4h close while the leg is open), on top of the coin stop:
  none / btc_up_1 / btc_up_1.5 / btc_up_2   close the short once BTC is up that much from its price at entry
  bar_up_1                                  close once BTC's last 4h bar is up ≥ 1%
A bull month is one with BTC above its 30-day mean on at least half its slots.
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd

from research import signal_rebuild_lab as SR
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "short_regime_results.json")
K = 5
HOLD = 6                       # 4h bars
STOP_ATR = 1.5
COST = 0.0016                  # round trip
FEATS = {"mom_24h": -1, "mom_7d": -1, "volume_z": -1, "taker_24h": -1, "fund_now": -1}
KILLS = {"none": None, "btc_up_1": ("btc", 0.01), "btc_up_1.5": ("btc", 0.015), "btc_up_2": ("btc", 0.02), "bar_up_1": ("bar", 0.01)}


def _daily_atr_pct(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> np.ndarray:
    """At each 4h bar, the mean of the last 7 days' (high − low) / close, days built from blocks of six bars."""
    n = len(c)
    out = np.full(n, np.nan)
    for i in range(42, n):
        rs = [(h[j - 6:j].max() - l[j - 6:j].min()) / c[j - 1] for j in range(i - 36, i + 1, 6)]
        out[i] = float(np.mean(rs))
    return out


def legs_for_year(data: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    big = SR.build(data).dropna(subset=["target"]).copy()
    big["ts"] = pd.to_datetime(big["ts"], utc=True)
    k = {s: d["k"].astype(float) for s, d in data.items()}
    for s in k:
        k[s].index = pd.to_datetime(k[s].index, utc=True)
    btc = k["BTCUSDT"]
    bc = btc["c"].values
    idx = {t: i for i, t in enumerate(btc.index)}
    prev = btc["c"].shift(1)
    ctx = pd.DataFrame({
        "below_ma30": prev < btc["c"].rolling(180).mean().shift(1), "below_ma20": prev < btc["c"].rolling(120).mean().shift(1),
        "wk_down": prev / btc["c"].shift(43) - 1 <= 0, "day_ret": prev / btc["c"].shift(7) - 1, "bar_down": prev / btc["c"].shift(2) - 1 <= 0,
    }, index=btc.index)
    ctx["day_down"] = ctx["day_ret"] <= 0
    ctx["day_not_up2"] = ctx["day_ret"] < 0.02
    ctx["bear"] = ctx["below_ma20"] & ctx["wk_down"]
    ctx["day_wk_down"] = ctx["day_down"] & ctx["wk_down"]
    atr = {s: _daily_atr_pct(k[s]["h"].values, k[s]["l"].values, k[s]["c"].values) for s in k}
    rows = []
    for ts, g in big.groupby("ts"):
        if len(g) < 12 or ts not in idx:
            continue
        i = idx[ts]
        if i + HOLD >= len(bc) or i < 180:
            continue
        parts = [s * (g[f].rank(pct=True) - 0.5) for f, s in FEATS.items() if g[f].notna().sum() >= 12]
        sc = pd.concat(parts, axis=1).mean(axis=1)
        picks = g.assign(score=sc).nsmallest(K, "score")["symbol"].tolist()
        breadth = float((g["mom_24h"] > 0).mean())                    # share of coins up on the day
        c_ctx = ctx.iloc[i].to_dict()
        c_ctx["breadth"] = breadth < 0.5
        for rank, sym in enumerate(picks):
            kk = k[sym]
            if ts not in kk.index:
                continue
            j0 = kk.index.get_loc(ts)
            if j0 + HOLD >= len(kk) or np.isnan(atr[sym][j0]):
                continue
            c, h = kk["c"].values, kk["h"].values
            e = c[j0]
            stop_pct = STOP_ATR * atr[sym][j0]
            stop_px = e * (1 + stop_pct)
            b0 = bc[i]
            res = {}
            for kname, kill in KILLS.items():
                exit_px, exit_j, how = None, None, "hold"
                for j in range(1, HOLD + 1):
                    if h[j0 + j] >= stop_px:
                        exit_px, exit_j, how = stop_px, j, "stop"
                        break
                    if kill:
                        kind, x = kill
                        moved = bc[i + j] / b0 - 1 if kind == "btc" else bc[i + j] / bc[i + j - 1] - 1
                        if moved >= x:
                            exit_px, exit_j, how = c[j0 + j], j, "kill"
                            break
                if exit_px is None:
                    exit_px, exit_j = c[j0 + HOLD], HOLD
                raw = -(exit_px / e - 1) - COST
                hedged = raw + (bc[i + exit_j] / b0 - 1)
                res[kname] = {"raw": raw, "hedged": hedged, "r": raw / stop_pct, "how": how}
            rows.append({"ts": ts, "month": ts.strftime("%Y-%m"), "symbol": sym, "rank": rank, "stop_pct": stop_pct,
                         "btc_rose": bc[i + HOLD] > b0, **{f"g_{kname}": bool(v) for kname, v in c_ctx.items() if kname != "day_ret"},
                         **{f"{kname}_{m}": v[m] for kname, v in res.items() for m in ("raw", "hedged", "r", "how")}})
    legs = pd.DataFrame(rows)
    months = legs.groupby("month")["g_below_ma30"].mean()
    bull = {m: bool(v < 0.5) for m, v in months.items()}             # below the MA on fewer than half the slots → a bull month
    legs["bull_month"] = legs["month"].map(bull)
    return legs, ctx


def _stats(s: pd.Series) -> dict:
    if len(s) < 3:
        return {"n": int(len(s))}
    sd = s.std(ddof=1)
    return {"n": int(len(s)), "avg": round(float(s.mean()), 4), "sum": round(float(s.sum()), 2), "hit": round(float((s > 0).mean() * 100), 1),
            "t": round(float(s.mean() / (sd / np.sqrt(len(s)))), 2) if sd > 0 else None}


def score(legs: pd.DataFrame) -> dict:
    gates = ["none", "below_ma30", "below_ma20", "wk_down", "day_down", "day_not_up2", "bar_down", "breadth", "bear", "day_wk_down"]
    out: dict = {"legs": int(len(legs)), "months": sorted(legs["month"].unique()), "bull_months": sorted(legs[legs.bull_month]["month"].unique()), "variants": {}}
    for gname in gates:
        sel = legs if gname == "none" else legs[legs[f"g_{gname}"]]
        for kname in KILLS:
            r = sel[f"{kname}_r"]
            m = sel.groupby("month")[f"{kname}_r"].sum()
            v = {"gate": gname, "kill": kname, "traded_share": round(len(sel) / len(legs), 3), "r": _stats(r), "raw_pct": _stats(sel[f"{kname}_raw"] * 100),
                 "hedged_pct": _stats(sel[f"{kname}_hedged"] * 100),
                 "bull_months_r": _stats(sel[sel.bull_month][f"{kname}_r"]), "bear_months_r": _stats(sel[~sel.bull_month][f"{kname}_r"]),
                 "btc_rose_r": _stats(sel[sel.btc_rose][f"{kname}_r"]), "btc_fell_r": _stats(sel[~sel.btc_rose][f"{kname}_r"]),
                 "worst_month_r": round(float(m.min()), 1) if len(m) else None, "worst_month": str(m.idxmin()) if len(m) else None,
                 "months_positive": int((m > 0).sum()), "months": int(len(m)),
                 "exits": sel[f"{kname}_how"].value_counts(normalize=True).round(3).to_dict(),
                 "first_half_r": _stats(r.iloc[: len(r) // 2]), "second_half_r": _stats(r.iloc[len(r) // 2:])}
            out["variants"][f"{gname}|{kname}"] = v
    return out


def main() -> dict:
    t0 = time.time()
    data = pd.read_pickle(SR.DATA)
    legs, _ = legs_for_year(data)
    res = score(legs)
    res["by_month_none"] = {m: {"sum_r": round(float(g["none_r"].sum()), 1), "legs": int(len(g)), "bull": bool(g["bull_month"].iloc[0])} for m, g in legs.groupby("month")}
    res["took_s"] = round(time.time() - t0, 1)
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    print(f"legs {res['legs']}  bull months {res['bull_months']}  ({res['took_s']}s)")
    print(f"{'gate|kill':<24}{'share':>6}{'sumR':>8}{'avgR':>8}{'t':>6} {'bullR':>8}{'bearR':>8} {'roseR':>8}{'fellR':>8} {'worst':>8} {'m+':>5}  exits")
    for key, v in sorted(res["variants"].items(), key=lambda kv: -(kv[1]["r"].get("sum") or 0)):
        print(f"{key:<24}{v['traded_share']:>6.2f}{v['r'].get('sum', 0):>8.1f}{v['r'].get('avg', 0):>8.3f}{v['r'].get('t') or 0:>6.1f} "
              f"{v['bull_months_r'].get('sum', 0):>8.1f}{v['bear_months_r'].get('sum', 0):>8.1f} {v['btc_rose_r'].get('sum', 0):>8.1f}{v['btc_fell_r'].get('sum', 0):>8.1f} "
              f"{v['worst_month_r']:>8.1f} {v['months_positive']:>2d}/{v['months']:<2d} {v['exits']}")
    print("\nby month, no gate:", {m: x["sum_r"] for m, x in res["by_month_none"].items()})
