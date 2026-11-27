"""Burst book — two long rules after a 5% five-minute burst (pre-registered 2026-11-06) and, from 2026-11-17, their two short
mirrors (ride the down-burst, sell the rip), each on its own paper wallet.

Why: the ZEC spike that stopped the reversal lane (2026-11-06) asked whether rapid moves can be traded. The spike lab
(research/spike_lab.py: 40 Binance crypto perps, 45 days of minute bars, 423 bursts of ≥5% in 5 minutes at ≥4σ on 3×
volume) found no pre-registered rule that pays; split by direction AFTER the fact, two long rules stood out:
  burst_up    ride an UP-burst: long 15 minutes after it, hold 4 hours — +165 bps a trade after costs, but the median
              trade −42 bps and 48% winners: a few runners carry the average (t 1.5, both halves positive, 70% of coins)
  burst_dip   buy the dip after a DOWN-burst: long 60 minutes after it, hold 4 hours — +112 bps, median +44, 54% winners
              (t 1.3, both halves positive, 62% of coins); the cascade book's rule on a wider universe
Both held against BTC's move over the same hours (BTC was flat), and both swung by hundreds of bps week to week.
They were chosen by looking at that data, so this is a forward test, not a finding: each wallet is judged on its own
40 trades by the usual verdict (trading/verdicts.py); a rule that passes becomes an autotrader lane the usual way and
reaches production only on that record. Nothing here runs on the production instance (not promoted).

The rule, as the lab ran it:
  universe   the UNIVERSE_N most-traded crypto perps on Binance by 24-hour volume, refreshed daily (stock, ETF and
             commodity perps excluded)
  burst      at a CLOSED minute, the last 5 minutes moved ≥ THR_PCT %, at least SIGMA_X × the trailing day's standard
             deviation of 5-minute moves, on ≥ VOL_X × the trailing day's median 5-minute volume; one burst per coin
             per COOLDOWN_MIN minutes (the first counts); the lab's filter, line for line
  entry      long at market DELAY minutes after the burst's minute closed (a fire missed by more than LATE_S is dropped,
             never entered late); LEG_PCT of the wallet's equity a leg, at most MAX_OPEN open per wallet
  exit       HOLD_H hours after entry (expires_at), or a STOP_PCT disaster stop. The lab's rules carried no stop at all
             (a 2% stop closed three quarters of the up-burst legs before the runners ran); the wallet needs one, so it
             is wide enough never to matter inside four hours short of a crash. No profit lock: the books stay on the
             plain manual policy locally so the forward record is the lab's rule and nothing else. Every exit policy
             (trail, the protect family, the profit lock) is shadowed beside each entry from 2026-11-07, so the
             40-trade verdict can say whether a trailed exit would have beaten hold-to-expiry without changing the rule.

2026-11-23, the dip book adapted (the user, on the flat forward record: "instead of retiring the strategy can't we research
on root causes and adapt it?" … "go ahead"). The record to that day: burst_up 66 trades +$46 (−$402 without its two best),
burst_dip 55 trades −$74, the short mirrors +$112 and +$287 on 18–19 trades in one falling week; none of the 158 trades was
in a large coin and one coin was 28 of them. research/burst_adapt_lab.py (100 coins, 120 days of 5-minute bars, 792 bursts
in the books' universe; the first 60% of the days to look, the rest to confirm) found:
  the burst itself    after the coin's own average drift is taken out, the return after a 5% burst is zero at 4, 24 and 48
                      hours in both parts; ten coins are 63% of all bursts
  seven adaptations   the stop (none / 8 / 15 / 25%), BTC's regime, the coin's volume rank, first vs repeated bursts, the
                      burst's size: nothing holds in both parts; the short mirrors lose on the longer history
  what did hold       buying the dip in CALM coins and holding a day: a five-minute fall of at least 1.5% and 5σ, on 3×
                      volume, in a coin whose normal five-minute move is ≤ 0.4% — 271 and 315 dips across 55 coins, long
                      60 minutes later for 24 hours: +1.21% and +1.31% a trade after costs (median +0.77% / +1.87%, 62%
                      won in both; with the 15% stop +1.04% / +1.27%). The same dips held 4 hours: −0.3% / −0.1%. The
                      t on daily means is 1.8 and 0.8 — dips cluster on a few crash days — so this is a second forward
                      test, not a finding.
So burst_dip runs rule v2 from DIP_V2_SINCE: its own trigger (calm_trigger), a 24-hour hold, everything else as before; its
verdict counts only v2 trades (trading/verdicts.rule_since). burst_up keeps its rule and gains a cap of COIN_WEEK_CAP entries
a coin a week, so one coin cannot be the book. The two short books are unchanged until their 40 trades.
"""
from __future__ import annotations

import logging
import os
import time

import numpy as np
import pandas as pd

from storage import state as kv
from trading import book_switches, monitor

logger = logging.getLogger("experiments.burst")

BOOKS: dict[str, dict] = {
    "burst_up": {"bursts": 1, "delay_min": 15, "coin_week_cap": True, "label": "Burst · ride the up-burst (+15m, 4h)"},
    "burst_dip": {"bursts": -1, "delay_min": 60, "trigger": "calm", "hold_h": 24.0, "rule": "v2", "since": 1795459800.0,
                  "label": "Burst · buy the dip (calm coins, +60m, 24h)"},
    # 2026-11-17 (the user: "can we create a short equivalent for them? then based on the market trend you can switch"): the
    # two rules mirrored to the short side, registered before their first trade, each judged on its own 40 trades. The
    # spike lab never split these lines out, so they are pure forward tests; every leg carries btc24_pct at entry so the
    # four books can be read by regime before any trend switch is written.
    "burst_down": {"bursts": -1, "delay_min": 15, "side": "short", "since": 1794960000.0, "label": "Burst · ride the down-burst (+15m, 4h, short)"},
    "burst_rip": {"bursts": 1, "delay_min": 60, "side": "short", "since": 1794960000.0, "label": "Burst · sell the rip (+60m, 4h, short)"},
    # 2026-11-16: a 24h-hold twin of burst_up was built and withdrawn the same day — an independent review of the 45 legs found
    # the held-24h gain (+$932 in the control replay) was two coin-days (AKE 11-13, JCT 11-08); without them held-24h is −$162
    # and 58% of entries hit the 15% stop inside a day. A book may carry "hold_h" to override HOLD_H; none does.
}
THR_PCT = float(os.getenv("BURST_THR_PCT", "5"))
SIGMA_X, VOL_X, WINDOW, COOLDOWN_MIN = 4.0, 3.0, 1440, 60
HOLD_H = float(os.getenv("BURST_HOLD_HOURS", "4"))
LEG_PCT = float(os.getenv("BURST_LEG_PCT", "5"))
MAX_OPEN = int(os.getenv("BURST_MAX_OPEN", "6"))
STOP_PCT = float(os.getenv("BURST_STOP_PCT", "15"))           # a disaster stop only: the lab's rules had none
LEVERAGE = 2
UNIVERSE_N = int(os.getenv("BURST_UNIVERSE", "40"))
LATE_S = 600
RULE_SINCE = 1793980800.0                                     # 2026-11-06 16:00 UTC: registered before the first trade
DIP_V2_SINCE = BOOKS["burst_dip"]["since"]                    # 2026-11-23 18:50 UTC: the calm-coin dip, held a day; earlier trades stay on record, out of the verdict
CALM_THR_PCT = float(os.getenv("BURST_CALM_THR_PCT", "1.5"))  # the calm trigger: a fall of at least this much…
CALM_SIGMA_X = float(os.getenv("BURST_CALM_SIGMA_X", "5"))    # …and this many of the trailing day's five-minute sigmas…
CALM_MAX_SIGMA_PCT = float(os.getenv("BURST_CALM_MAX_SIGMA_PCT", "0.4"))   # …in a coin whose five-minute sigma is at most this (a large, calm coin)
COIN_WEEK_CAP = int(os.getenv("BURST_COIN_WEEK_CAP", "2"))    # entries a coin a rolling week, for the books that carry coin_week_cap
PENDING_KEY = kv.key("burst", "pending")
UNIVERSE_KEY = kv.key("burst", "universe")
FAPI = "https://fapi.binance.com/fapi/v1"
_bars: dict[str, pd.DataFrame] = {}
_last_eval: dict[str, int] = {}


async def universe(now: float | None = None) -> list[str]:
    """The lab's universe: the most-traded USDT crypto perps on Binance (underlyingType COIN), cached for a day."""
    from data.http import get_json
    now = now or time.time()
    cached = kv.get_sync(UNIVERSE_KEY)
    if cached and now - cached.get("at", 0) < 86400 and cached.get("symbols"):
        return list(cached["symbols"])
    try:
        info = await get_json(f"{FAPI}/exchangeInfo")
        tick = await get_json(f"{FAPI}/ticker/24hr")
    except Exception as e:
        logger.warning("Burst universe not refreshed (%s)", e)
        return list((cached or {}).get("symbols") or [])
    crypto = {s["symbol"] for s in info["symbols"]
              if s.get("contractType") == "PERPETUAL" and s.get("status") == "TRADING" and s.get("quoteAsset") == "USDT"
              and s.get("underlyingType") == "COIN"}
    rows = sorted((r for r in tick if r["symbol"] in crypto), key=lambda r: -float(r["quoteVolume"]))
    syms = [r["symbol"] for r in rows[:UNIVERSE_N]]
    kv.set_sync(UNIVERSE_KEY, {"at": now, "symbols": syms}, 7 * 86400)
    return syms


async def _fetch(symbol: str, start_ms: int, limit: int = 1500) -> list[list]:
    from data.http import get_json
    return await get_json(f"{FAPI}/klines", params={"symbol": symbol, "interval": "1m", "startTime": start_ms, "limit": limit})


async def bars_for(symbol: str, now_ms: int) -> pd.DataFrame:
    """The coin's last WINDOW+ closed minute bars (o, h, l, c, v), kept in memory and topped up each tick."""
    cur = _bars.get(symbol)
    start = int(cur.index[-1]) + 60_000 if cur is not None and len(cur) else now_ms - (WINDOW + 10) * 60_000
    rows = await _fetch(symbol, start) if start < now_ms - 60_000 else []
    if rows:
        new = pd.DataFrame([[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])] for r in rows],
                           columns=["t", "o", "h", "l", "c", "v"]).set_index("t")
        new = new[new.index + 60_000 <= now_ms]                            # closed minutes only
        cur = new if cur is None else pd.concat([cur, new[~new.index.isin(cur.index)]])
        _bars[symbol] = cur = cur.iloc[-(WINDOW + 10):]
    return cur if cur is not None else pd.DataFrame(columns=["o", "h", "l", "c", "v"])


def trigger(df: pd.DataFrame) -> dict | None:
    """The lab's burst test on the last closed minute: the move, its size in trailing-day sigmas, and volume vs the median."""
    if len(df) < WINDOW // 2 + 6:
        return None
    c = df["c"]
    ret5 = c / c.shift(5) - 1
    sigma = float(ret5.iloc[:-1].rolling(WINDOW, min_periods=WINDOW // 2).std().iloc[-1])
    vol5 = df["v"].rolling(5).sum()
    vmed = float(vol5.iloc[:-1].rolling(WINDOW, min_periods=WINDOW // 2).median().iloc[-1])
    move, vol = float(ret5.iloc[-1]), float(vol5.iloc[-1])
    if not (sigma == sigma and vmed == vmed) or sigma <= 0 or vmed <= 0:
        return None
    if abs(move) < THR_PCT / 100 or abs(move) < SIGMA_X * sigma or vol < VOL_X * vmed:
        return None
    return {"dir": 1 if move > 0 else -1, "move_pct": round(move * 100, 2), "sigma_x": round(abs(move) / sigma, 1), "vol_x": round(vol / vmed, 1)}


def calm_trigger(df: pd.DataFrame) -> dict | None:
    """The dip book's v2 test (2026-11-23): a five-minute FALL of ≥ CALM_THR_PCT and ≥ CALM_SIGMA_X sigmas on ≥ VOL_X × volume,
    in a coin whose trailing-day five-minute sigma is ≤ CALM_MAX_SIGMA_PCT. Up-moves and wild coins are not its business."""
    if len(df) < WINDOW // 2 + 6:
        return None
    c = df["c"]
    ret5 = c / c.shift(5) - 1
    sigma = float(ret5.iloc[:-1].rolling(WINDOW, min_periods=WINDOW // 2).std().iloc[-1])
    vol5 = df["v"].rolling(5).sum()
    vmed = float(vol5.iloc[:-1].rolling(WINDOW, min_periods=WINDOW // 2).median().iloc[-1])
    move, vol = float(ret5.iloc[-1]), float(vol5.iloc[-1])
    if not (sigma == sigma and vmed == vmed) or sigma <= 0 or vmed <= 0 or sigma > CALM_MAX_SIGMA_PCT / 100:
        return None
    if move > -CALM_THR_PCT / 100 or -move < CALM_SIGMA_X * sigma or vol < VOL_X * vmed:
        return None
    return {"dir": -1, "move_pct": round(move * 100, 2), "sigma_x": round(-move / sigma, 1), "vol_x": round(vol / vmed, 1), "sigma_pct": round(sigma * 100, 3)}


def coin_week_count(w, symbol: str, now: float) -> int:
    """How many legs this wallet opened in `symbol` over the last seven days, open ones included."""
    from experiments.composite import _ts
    rows = w.get_portfolio()["open_trades"] + w.all_trades()["closed"]
    return sum(1 for t in rows if t.get("symbol") == symbol and now - _ts(t.get("opened_at")) <= 7 * 86400)


def pending() -> list[dict]:
    return list(kv.get_sync(PENDING_KEY) or [])


async def tick(now: float | None = None) -> list[dict]:
    """Every minute: test each coin's last closed minute for a burst, queue the rules' entries, fire the ones due."""
    from experiments import books
    now = now or time.time()
    active = [b for b in BOOKS if book_switches.enabled(b)]
    if not books.ENABLED or not active:
        return []
    now_ms = int(now * 1000)
    queue = pending()
    queued = {(q["book"], q["symbol"]) for q in queue}
    syms = await universe(now)
    if not _bars:
        logger.info("Burst book: watching %d coins for %s", len(syms), " and ".join(BOOKS[b]["label"] for b in active))
    for sym in syms:
        try:
            df = await bars_for(sym, now_ms)
        except Exception as e:
            logger.warning("Burst bars for %s unavailable (%s)", sym, e)
            continue
        if not len(df) or _last_eval.get(sym) == int(df.index[-1]):
            continue
        _last_eval[sym] = int(df.index[-1])
        closed_at = int(df.index[-1]) / 1000 + 60
        calm = calm_trigger(df)                                            # the dip book's own trigger (v2, 2026-11-23), its own cooldown
        if calm and "burst_dip" in active and ("burst_dip", sym) not in queued and not kv.get_sync(kv.key("burst", "cd_calm", sym)):
            kv.set_sync(kv.key("burst", "cd_calm", sym), 1, COOLDOWN_MIN * 60)
            queue.append({"book": "burst_dip", "symbol": sym, "trigger_ts": closed_at, "fire_at": closed_at + BOOKS["burst_dip"]["delay_min"] * 60, **calm})
            logger.info("Calm-coin dip on %s: %+.2f%% in 5 min (%.1fσ of %.2f%%, %.1f× volume) — burst_dip queued for +%d min",
                        sym, calm["move_pct"], calm["sigma_x"], calm["sigma_pct"], calm["vol_x"], BOOKS["burst_dip"]["delay_min"])
        hit = trigger(df)
        if not hit or kv.get_sync(kv.key("burst", "cd", sym)):
            continue
        kv.set_sync(kv.key("burst", "cd", sym), 1, COOLDOWN_MIN * 60)
        for book, rule in BOOKS.items():
            if rule["bursts"] != hit["dir"] or rule.get("trigger") == "calm" or book not in active or (book, sym) in queued:
                continue
            queue.append({"book": book, "symbol": sym, "trigger_ts": closed_at, "fire_at": closed_at + rule["delay_min"] * 60, **hit})
            logger.info("Burst on %s: %+.2f%% in 5 min (%.1fσ, %.1f× volume) — %s queued for +%d min", sym, hit["move_pct"], hit["sigma_x"], hit["vol_x"], book, rule["delay_min"])
    from trading import regime_side as _rs
    await _rs.tick(now)                                                    # score the entries the regime gate refused, once their hold has passed
    opened, keep = [], []
    for q in queue:
        if now < q["fire_at"]:
            keep.append(q)
            continue
        book = q["book"]
        w = books.WALLETS[book]
        held = {t["symbol"] for t in w.get_portfolio()["open_trades"]}
        mine = sum(1 for t in opened if t.get("strategy") == book)
        if now - q["fire_at"] > LATE_S or book not in active or q["symbol"] in held or len(held) + mine >= MAX_OPEN:
            continue                                                       # late, off, already held, or the wallet is full
        if BOOKS[book].get("coin_week_cap") and COIN_WEEK_CAP > 0 and coin_week_count(w, q["symbol"], now) >= COIN_WEEK_CAP:
            logger.info("%s %s skipped: %d legs in this coin already this week (cap %d)", book, q["symbol"], COIN_WEEK_CAP, COIN_WEEK_CAP)
            continue
        price = await monitor.live_price(q["symbol"])
        if not price:
            keep.append(q)
            continue
        equity = w.get_portfolio()["total_equity"] or 1
        side = BOOKS[book].get("side", "long"); sgn = 1 if side == "long" else -1
        from trading import regime_side                                                    # 2026-11-27: up-trend → the long books, down-trend → the
        reg = await regime_side.state(now)                                                 # short ones, a range → all four (trading/regime_side.py)
        if regime_side.RULE != "off":
            if not regime_side.allows(reg.get("state"), side):
                logger.info("%s %s skipped: %s", book, q["symbol"],
                            regime_side.refuse(book, q["symbol"], side, now, price, BOOKS[book].get("hold_h", HOLD_H), reg["why"], reg.get("state")))
                continue
        elif side == "short":
            from trading import short_gate                                                 # the short gate (2026-11-20): the burst is dropped, not kept
            gated = await short_gate.shorts_off(now)
            if gated:
                logger.info("%s %s skipped: %s", book, q["symbol"], await short_gate.refuse(book, q["symbol"], now, price, gated))
                continue
        try:
            from experiments import entry_cells
            btc24 = await entry_cells.btc24_pct(now)                                   # the regime at entry, for the later read by trend
        except Exception:
            btc24 = None
        t = w.open_trade(symbol=q["symbol"], direction=side, entry_price=price, stop_loss=price * (1 - sgn * STOP_PCT / 100),
                         take_profit_1=price * 1.5 if sgn > 0 else price / 1.5, take_profit_2=price * 1.9 if sgn > 0 else price / 1.9, notional_usd=equity * LEG_PCT / 100,
                         timeframe="1d" if BOOKS[book].get("hold_h", HOLD_H) >= 24 else "4h", oracle_confidence=0, leverage=LEVERAGE,
                         oracle_reasoning=f"{BOOKS[book]['label']}: {q['move_pct']:+.2f}% in 5 min ({q['sigma_x']}σ, {q['vol_x']}× volume), "
                                          f"entered {BOOKS[book]['delay_min']} min after", hold_duration=f"{BOOKS[book].get('hold_h', HOLD_H):g}h",
                         extra={"strategy": book, "exit_policy": "manual", "shadows": True, "claude_verdict": "skipped", "entry_type": "market",
                                "near_event": __import__("ops.calendar", fromlist=["near_event"]).near_event(q["symbol"]),
                                "burst_move_pct": q["move_pct"], "burst_sigma_x": q["sigma_x"], "burst_vol_x": q["vol_x"],
                                "burst_trigger_ts": q["trigger_ts"], "entry_delay_min": BOOKS[book]["delay_min"], "rule": BOOKS[book].get("rule", "v1"),
                                "burst_sigma_pct": q.get("sigma_pct"), "btc24_pct": btc24, "regime_side": reg.get("state")})
        if t.get("error"):
            logger.info("Burst %s %s refused: %s", book, q["symbol"], t["error"])
            continue
        w.annotate(t["id"], expires_at=now + BOOKS[book].get("hold_h", HOLD_H) * 3600)
        opened.append(t)
        logger.info("%s: %s %s @ %s, %+.2f%% burst %d min ago", BOOKS[book]["label"], side, q["symbol"], price, q["move_pct"], BOOKS[book]["delay_min"])
    if keep or queue:
        kv.set_sync(PENDING_KEY, keep, 86400)
    return opened


def config() -> dict:
    return {"calm": {"thr_pct": CALM_THR_PCT, "sigma_x": CALM_SIGMA_X, "max_sigma_pct": CALM_MAX_SIGMA_PCT, "since": DIP_V2_SINCE}, "coin_week_cap": COIN_WEEK_CAP,
            "thr_pct": THR_PCT, "sigma_x": SIGMA_X, "vol_x": VOL_X, "cooldown_min": COOLDOWN_MIN, "hold_hours": HOLD_H, "leg_pct": LEG_PCT,
            "max_open": MAX_OPEN, "stop_pct": STOP_PCT, "universe_n": UNIVERSE_N, "rules": {b: {k: v for k, v in r.items()} for b, r in BOOKS.items()},
            "universe": list((kv.get_sync(UNIVERSE_KEY) or {}).get("symbols") or []), "pending": pending()}
