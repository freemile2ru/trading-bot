"""Trend or range — which reading of BTC should decide the side a book may take? (2026-11-27)

Run: PYTHONPATH=. venv/bin/python -m research.regime_side_lab
(cached data only: research_cache/short_rally_data.pkl — 40 perps, 4h, 2023-09 → 2026-11 — and the burst lab's 5-minute
bars and events, 2026-07-27 → 11-23; writes research_cache/regime_side_results.json)

The user (2026-11-27), on the four burst books: "which should have a gate that either switched on the long or short and
not both in a trending market depending on the direction of the trend and both should only be turn on in a range market
so come up with the best way to determine this. research online. similarly for the other systems, the longs should only
be turn on in a trending long market since the data has been losses so far".

So the design is given: UP → longs only, DOWN → shorts only, RANGE → both. What is open is the classifier. The online
read (sources in docs/research/regime-side-2026-11-27.md): the only peer-reviewed out-of-sample support in crypto is for
price against a moving average and for the sign of past returns (Detzel et al. 2021; Liu & Tsyvinski; Dobrynskaya 2023 —
momentum to 2–4 weeks, reversal past a month). ADX, the efficiency ratio and the Choppiness Index carry vendor thresholds
only; Hurst is unreliable on short windows; hidden-Markov states sort by volatility, not direction; no source compares
the filters, and none tests "continuation in trends, fades in ranges" on crypto. So the candidates are written here and
our own trades decide. Each is read on BTC's COMPLETED UTC days and applies from the next day:

  C0 now      the system's regime today: UP = close above the 20-day mean and 7-day return > 0; DOWN = below and ≤ 0;
              RANGE = the two disagree (trading/long_regime "bull", trading/short_gate "bear")
  C1 ma_band  s = (close − SMA50) / ATR20. UP once s > +1 with SMA50 above its value 10 days ago, until s < +0.5; DOWN
              mirrored; otherwise RANGE
  C2 er       20-day return gated by Kaufman's efficiency ratio over 20 days: a trend while ER is above its trailing-year
              60th percentile (direction = the return's sign), RANGE below the 40th, the last state kept in between
  C3 vote     the signs of the 7-, 14- and 28-day returns: all up = UP, all down = DOWN, mixed = RANGE
  C4 adx      Wilder's ADX(14): a trend from ADX > 25 until < 20, direction by +DI against −DI; otherwise RANGE

What is scored:
  A. the burst books (2026-07-27 → 11-23, the books' top-40 universe; the first 60% of the days DISCOVER, the rest CONFIRM —
     the burst lab's own split): up_long and down_short at 4h with the 15% stop, rip_short at 4h, and the dip book's v2
     rule (the calm-coin dip, long +60 min, 24h, 15% stop). Under each classifier: the mean of the trades the gate KEEPS
     (longs in UP/RANGE, shorts in DOWN/RANGE) and of the ones it REFUSES.
  B. the other systems' longs (three years of 4h legs, research/momentum_turn_lab.legs: the strongest names, the dip, every
     coin; OLD = before 2025-10-20, NEW, HOLD): mean R of longs in each state.
  C. the reversal shorts in each state, same panel — the design opens shorts in RANGE, which today's short gate does not.

Written before running:
  H1  for some classifier the burst trades it refuses average below the ones it keeps in BOTH parts, and below zero.
  H2  for some classifier longs opened in UP beat C0's on OLD and NEW both, and longs in RANGE and DOWN are ≤ 0 on both.
  H3  shorts in RANGE are not worse than shorts in DOWN on OLD and NEW (else RANGE stays closed to the non-burst shorts).
Choice rule: the gate is built either way — the user asked for it and a side switch only removes trades. The classifier
that drives it is the one that passes H1 and H2; if several, the one with the fewest parameters; if none, C0 stays (it is
already the system's regime, so every book reads one state) and the report says the gate is unproven. The burst history
is 120 days of mostly falling tape: whatever it says about UP is thin, and is said so.

RESULTS (2026-11-27). H1, H2 and H3 all fail; the gate is built on ADX, chosen after the fact, and said so.
  Days by state over three years (up / range / down): C0 515/189/442, C1 443/383/280, C2 293/535/197, C3 386/466/285,
  C4 350/457/332. State changes a year: C0 82, C1 24, C2 36, C3 85, C4 16.
  A. burst books, the four together — mean of the trades kept | refused, DISCOVER then CONFIRM (n kept / refused):
       C0 now      +0.28% | +1.16%  (1122 / 448)      −0.57% | +1.80%  (461 / 1065)
       C1 ma_band  +0.94% | −1.48%  (1305 / 265)      +0.82% | +1.71%  (1072 / 454)
       C2 er       +0.64% | −0.44%  (1413 / 157)      +1.06% | +1.13%  (1075 / 451)
       C3 vote     +0.79% | −0.81%  (1317 / 253)      +0.01% | +2.11%  (743 / 783)
       C4 adx      +0.88% | −2.01%  (1383 / 187)      +1.18% | +0.64%  (1252 / 274)
     H1 fails for all five: in CONFIRM every classifier's refused trades made money. The reason is the longs: in the
     falling second part the calm-coin dip made +1.83% a trade and the up-burst +2.14% while C0 read DOWN (866 and 186
     trades) — the long burst books earn most in a falling tape, the opposite of the gate's premise. The short books lose in
     nearly every cell under every classifier. C4 is the only reading whose kept trades beat its refused ones in both parts.
  B. the lanes' longs, R a leg, OLD / NEW. The strongest names (long_same) in UP: C0 +0.016 / +0.045, C1 +0.006 / +0.067,
     C2 +0.023 / +0.009, C3 +0.011 / +0.063, C4 +0.035 / +0.029 (no daily t above 2.2). None beats C0 on both periods, and
     RANGE or DOWN is positive somewhere under each. The dip (long_opp) is ≤ +0.004 in UP under all five. H2 fails:
     trading/long_regime.py keeps C0.
  C. the reversal shorts, R a leg, OLD / NEW, under C0: UP −0.044 / −0.054, RANGE −0.059 / −0.025, DOWN −0.018 / −0.009.
     Shorts in a range lose more than shorts in a down-trend. H3 fails: a range stays closed to the non-burst shorts.
  Built: trading/regime_side.py (ADX 14, 25 / 20) on the four burst books only, in place of the short gate there, with
  every refused entry scored at the book's hold. The tie-break written above named C0; it was NOT followed, because C0
  is the reading that would have refused the books' best trades. That is a choice made after seeing the results.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from research import burst_adapt_lab as B
from research import momentum_turn_lab as L
from research import short_rally_lab as R
from research.swing_lab import CACHE_DIR

OUT = os.path.join(CACHE_DIR, "regime_side_results.json")
NAMES = ["C0_now", "C1_ma_band", "C2_er", "C3_vote", "C4_adx"]
UP, DOWN, RANGE = "up", "down", "range"


def daily(btc4h: pd.DataFrame) -> pd.DataFrame:
    d = btc4h.resample("1D").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    return d.iloc[:-1] if len(btc4h) % 6 else d                    # a part day at the end is not a completed day


def _hyst(enter_up: pd.Series, enter_dn: pd.Series, exit_up: pd.Series, exit_dn: pd.Series) -> pd.Series:
    out, st = [], RANGE
    for eu, ed, xu, xd in zip(enter_up.values, enter_dn.values, exit_up.values, exit_dn.values):
        if st == UP and xu:
            st = RANGE
        elif st == DOWN and xd:
            st = RANGE
        if st == RANGE:
            st = UP if eu else DOWN if ed else RANGE
        out.append(st)
    return pd.Series(out, index=enter_up.index)


def classify(d: pd.DataFrame) -> pd.DataFrame:
    """Each classifier's state at the close of every completed day (rows without enough history are NaN)."""
    c, h, lo = d["c"], d["h"], d["l"]
    out = pd.DataFrame(index=d.index)
    ma20, r7 = c.rolling(20).mean(), c / c.shift(7) - 1
    out["C0_now"] = np.where((c > ma20) & (r7 > 0), UP, np.where((c < ma20) & (r7 <= 0), DOWN, RANGE))
    out.loc[ma20.isna() | r7.isna(), "C0_now"] = np.nan
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    sma50, atr20 = c.rolling(50).mean(), tr.rolling(20).mean()
    s, slope = (c - sma50) / atr20, sma50 - sma50.shift(10)
    out["C1_ma_band"] = _hyst((s > 1) & (slope > 0), (s < -1) & (slope < 0), s < 0.5, s > -0.5)
    out.loc[s.isna() | slope.isna(), "C1_ma_band"] = np.nan
    r20 = np.log(c / c.shift(20))
    er = (c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()
    hi, low = er.rolling(365, min_periods=120).quantile(0.6).shift(1), er.rolling(365, min_periods=120).quantile(0.4).shift(1)
    st, last = [], RANGE
    for e, a, b, r in zip(er.values, hi.values, low.values, r20.values):
        if not np.isfinite(a) or not np.isfinite(e):
            st.append(np.nan)
            continue
        if e > a:
            last = UP if r > 0 else DOWN
        elif e < b:
            last = RANGE
        elif last != RANGE:
            last = UP if r > 0 else DOWN                           # between the bands: the trend is kept, its direction is the return's
        st.append(last)
    out["C2_er"] = st
    sg = sum(np.sign(c / c.shift(n) - 1) for n in (7, 14, 28))
    out["C3_vote"] = np.where(sg == 3, UP, np.where(sg == -3, DOWN, RANGE))
    out.loc[c.shift(28).isna(), "C3_vote"] = np.nan
    n = 14
    up_m, dn_m = h.diff(), -lo.diff()
    pdm = pd.Series(np.where((up_m > dn_m) & (up_m > 0), up_m, 0.0), index=d.index)
    ndm = pd.Series(np.where((dn_m > up_m) & (dn_m > 0), dn_m, 0.0), index=d.index)
    w = lambda x: x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    pdi, ndi = 100 * w(pdm) / w(tr), 100 * w(ndm) / w(tr)
    adx = w(100 * (pdi - ndi).abs() / (pdi + ndi))
    old = _hyst((adx > 25) & (pdi > ndi), (adx > 25) & (ndi > pdi), (adx < 20) | (ndi > pdi), (adx < 20) | (pdi > ndi))
    old[adx.isna()] = np.nan
    from trading import regime_side
    out["C4_adx"] = regime_side.adx_frame(d, 14, 25, 20)["state"].values          # the function the live gate runs
    assert (out["C4_adx"].fillna("na") == old.fillna("na")).all()
    return out


def at(states: pd.DataFrame, ts: pd.Series) -> pd.DataFrame:
    """The state in force at each timestamp: the one set at the close of the last completed UTC day before it."""
    s = states.copy()
    s.index = s.index + pd.Timedelta(days=1)                       # the close of day D is known from D+1 00:00
    return s.reindex(pd.DatetimeIndex(ts.dt.floor("D")), method="ffill").set_index(ts.index)


def calm_dips(data: dict) -> pd.DataFrame:
    """The dip book's v2 events on the burst lab's 5-minute bars: a fall ≥ 1.5% and ≥ 5σ on ≥ 3× volume in a coin whose
    5-minute sigma is ≤ 0.4%, one per coin per hour; long 60 minutes later for 24h with the 15% stop."""
    rows = []
    idx = data["BTCUSDT"].index
    for sym, k in data.items():
        if sym == "BTCUSDT":
            continue
        k = k.reindex(idx)
        c, h, lo, qv = k["c"].values, k["h"].values, k["l"].values, k["qv"].values
        r = pd.Series(c).pct_change()
        sd = r.rolling(B.DAY, min_periods=B.DAY // 2).std().shift(1).values
        medv = pd.Series(qv).rolling(B.DAY, min_periods=B.DAY // 2).median().shift(1).values
        r = r.values
        last = -10 ** 9
        for i in np.where((r <= -0.015) & (-r >= 5 * sd) & (qv >= 3 * medv) & (sd <= 0.004))[0]:
            if i - last < B.COOLDOWN:
                continue
            last = i
            rows.append({"ts": idx[i], "symbol": sym, "dir": "down", "calm_dip": B._sim(c, h, lo, i + 12, 24 * 12, +1, 0.15)})
    return pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)


def _bst(x: pd.Series, ev: pd.DataFrame) -> dict:
    x = x.dropna()
    if len(x) < 5:
        return {"n": int(len(x)), "mean_pct": round(float(x.mean() * 100), 2) if len(x) else None}
    g = x.groupby([ev.loc[x.index, "symbol"], ev.loc[x.index, "ts"].dt.floor("D")]).mean()
    t = float(g.mean() / (g.std(ddof=1) / np.sqrt(len(g)))) if len(g) > 2 and g.std(ddof=1) > 0 else None
    return {"n": int(len(x)), "mean_pct": round(float(x.mean() * 100), 2), "sum_pct": round(float(x.sum() * 100), 1), "win_pct": round(float((x > 0).mean() * 100)),
            "t_coin_day": round(t, 2) if t is not None else None}


def main() -> dict:
    data = R.load()
    btc = data["BTCUSDT"]["k"].astype(float)
    btc.index = pd.to_datetime(btc.index, utc=True)
    states = classify(daily(btc))
    res: dict = {"days": {n: states[n].value_counts(dropna=True).to_dict() for n in NAMES},
                 "days_burst_window": {}, "flips_per_year": {}, "burst": {}, "longs": {}, "shorts": {}}
    yrs = len(states) / 365
    for n in NAMES:
        s = states[n].dropna()
        res["flips_per_year"][n] = round(float((s != s.shift()).sum() / yrs), 1)
    # A. the burst books
    ev = pd.read_pickle(os.path.join(CACHE_DIR, "burst_adapt_events.pkl"))
    ev = ev[ev["rank"] <= 40].reset_index(drop=True)
    ev["ts"] = pd.to_datetime(ev["ts"], utc=True)
    dips = calm_dips(pd.read_pickle(B.DATA))
    dips["ts"] = pd.to_datetime(dips["ts"], utc=True)
    split = ev.ts.min() + (ev.ts.max() - ev.ts.min()) * 0.6
    win = states[(states.index >= ev.ts.min().floor("D")) & (states.index <= ev.ts.max())]
    res["days_burst_window"] = {n: win[n].value_counts().to_dict() for n in NAMES}
    books = {"burst_up": (ev, "up_long|4|0.15", +1), "burst_down": (ev, "down_short|4|0.15", -1), "burst_rip": (ev, "rip_short|4|0.15", -1),
             "burst_dip_v2": (dips, "calm_dip", +1)}
    for n in NAMES:
        R_: dict = {}
        tot = {p: {"kept": [], "refused": []} for p in ("discover", "confirm")}
        for book, (frame, col, side) in books.items():
            f = frame[frame[col].notna()].copy()
            f["state"] = at(states[[n]], f.ts)[n].values
            f["part"] = np.where(f.ts <= split, "discover", "confirm")
            keep = f.state.isin([UP, RANGE] if side > 0 else [DOWN, RANGE])
            R_[book] = {}
            for p in ("discover", "confirm"):
                m = f.part == p
                R_[book][p] = {"all": _bst(f[m][col], f), "kept": _bst(f[m & keep][col], f), "refused": _bst(f[m & ~keep][col], f),
                               "by_state": {s: _bst(f[m & (f.state == s)][col], f) for s in (UP, RANGE, DOWN)}}
                tot[p]["kept"].append(f[m & keep][col])
                tot[p]["refused"].append(f[m & ~keep][col])
        R_["four_books"] = {p: {k: {"n": int(len(x := pd.concat(v))), "mean_pct": round(float(x.mean() * 100), 2) if len(x) else None,
                                    "sum_pct": round(float(x.sum() * 100), 1)} for k, v in tot[p].items()} for p in tot}
        res["burst"][n] = R_
    # B, C. the lanes' longs and shorts on the three-year panel
    shorts, longs, _ = L.legs(data, longs=True)
    for frame, key in ((longs, "longs"), (shorts, "shorts")):
        frame["period"] = R.period(frame.ts)
        st = at(states, frame.ts)
        for n in NAMES:
            frame[n] = st[n].values
            groups = frame.groupby("kind") if key == "longs" else [("reversal_short", frame)]
            res[key][n] = {kind: {p: {s: R._st(g[(g.period == p) & (g[n] == s)]) for s in (UP, RANGE, DOWN)} for p in ("old", "new", "hold")} for kind, g in groups}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    res = main()
    print("days by state, three years:", json.dumps(res["days"]))
    print("days by state, burst window:", json.dumps(res["days_burst_window"]))
    print("state changes a year:", res["flips_per_year"])
    b = lambda d: f"{d.get('n', 0):>4d} {d.get('mean_pct') if d.get('mean_pct') is not None else 0:>+6.2f}%"
    print("\nA. burst books — discover | confirm: all, kept, refused (n, mean); then up / range / down")
    for n in NAMES:
        print(n)
        for book, v in res["burst"][n].items():
            if book == "four_books":
                print(f"  {'FOUR BOOKS':<13}" + " | ".join(f"kept {b(v[p]['kept'])} ({v[p]['kept']['sum_pct']:+.0f}) refused {b(v[p]['refused'])} ({v[p]['refused']['sum_pct']:+.0f})" for p in ("discover", "confirm")))
            else:
                print(f"  {book:<13}" + " | ".join(f"all {b(v[p]['all'])} kept {b(v[p]['kept'])} ref {b(v[p]['refused'])}  [{' '.join(b(v[p]['by_state'][s]) for s in (UP, RANGE, DOWN))}]" for p in ("discover", "confirm")))
    f = lambda d: f"{d.get('n', 0):>6d}{d.get('avg', 0):>8.3f}{d.get('t_day', 0):>6.1f}"
    for key in ("longs", "shorts"):
        print(f"\n{key}: OLD | NEW | HOLD — n, avg R, t(day)")
        for n in NAMES:
            for kind, v in res[key][n].items():
                for s in (UP, RANGE, DOWN):
                    print(f"  {n:<11}{kind:<15}{s:<6}| " + " | ".join(f(v[p][s]) for p in ("old", "new", "hold")))
