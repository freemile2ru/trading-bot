"""The trend-long book — long BTC and ETH while each is above its 50-day mean, flat otherwise (2026-11-23, pre-registered).

Why: the user asked for a system that sees the market's momentum switch and changes direction, after three days of
shorts lost into a rebound. The day's research (research/short_rally_lab.py, research/trend_switch_lab.py) found that no
filter makes the coin shorts pay — on three years the short rule loses about its fees in every slice — and that on seven
years of daily data, after fees and the perps' own funding, following the trend pays on the LONG side and on no short
side at all:

  long while the close is above its 50-day mean        chosen 2020-23            judged 2024-26
    BTC   long leg                                     +44% a year (t 2.6)       +25% a year
    ETH   long leg                                     +41% a year (t 2.5)       +32% a year
    the short leg of the same rule                     +7% / −9% (t 0.5 / −0.6)  not a rule on either

So the supported "flip" is not a short turned into a long on the same coin: it is holding the majors while they trend up
and holding nothing when they do not. This book is that rule as a paper position, nothing added:

  signal     once a UTC day, on the last COMPLETED daily close of each perp: long if it is above the mean of the last
             MA_DAYS completed closes, flat if not
  size       the book's equity split equally across SYMBOLS; each slice × min(MAX_LEV, VOL_TARGET ÷ the 20-day realised
             daily volatility) — one risk a day whatever the market, as in the lab. Sized at entry and left alone (the lab
             re-sized daily; this saves the fees and is the one difference)
  exit       the first completed daily close below the mean ("trend_off"), or the DISASTER_PCT stop the wallet needs
  fees       the paper wallet's taker fees and the perp's funding, as for every book
  verdict    pre-registered. Trades are few (the lab: about eight round trips a coin a year), so the clock is days: after
             VERDICT_DAYS since the first entry AND VERDICT_TRADES closed trades — keep (and put to the user for promotion)
             if the net P&L is positive and the equity never fell RETIRE_DD_PCT below the starting balance; retire the day
             it does. Local only until then.
Nothing here predicts a turn: on 2026-11-23 BTC is under its 50-day mean and the book holds nothing. It is the slow half of
the answer — when the market does turn up for weeks, this is the book that is long.
"""
from __future__ import annotations

import logging
import os
import statistics
import time
from datetime import datetime, timezone

from storage import state as kv

logger = logging.getLogger("experiments.trend_long")

BOOK = "trend_long"
LABEL = "Trend · long BTC & ETH above the 50-day mean"
SYMBOLS = tuple(s.strip() for s in os.getenv("TREND_LONG_SYMBOLS", "BTCUSDT,ETHUSDT").split(",") if s.strip())
MA_DAYS = int(os.getenv("TREND_LONG_MA_DAYS", "50"))
VOL_DAYS = 20
VOL_TARGET = float(os.getenv("TREND_LONG_VOL_TARGET", "0.02"))        # daily, per slice
MAX_LEV = float(os.getenv("TREND_LONG_MAX_LEV", "2"))
DISASTER_PCT = float(os.getenv("TREND_LONG_DISASTER_PCT", "15"))
LEVERAGE = 3                                                          # the wallet's margin setting: liquidation sits beyond the 15% stop
VERDICT_DAYS, VERDICT_TRADES, RETIRE_DD_PCT = 180, 8, 25.0
STATE_KEY = kv.key("trend_long", "state")


def _wallet():
    from experiments import books
    return books.WALLETS[BOOK]


def _ts(s) -> float:
    if isinstance(s, (int, float)):
        return float(s)
    try:
        dt = datetime.fromisoformat(str(s))
        return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()
    except ValueError:
        return 0.0


def read(closes: list[float]) -> dict | None:
    """The signal and the size multiple from completed daily closes (oldest first), or None when there are too few."""
    if len(closes) < max(MA_DAYS, VOL_DAYS + 1):
        return None
    ma = sum(closes[-MA_DAYS:]) / MA_DAYS
    rets = [closes[i] / closes[i - 1] - 1 for i in range(len(closes) - VOL_DAYS, len(closes))]
    vol = statistics.stdev(rets)
    lev = min(MAX_LEV, VOL_TARGET / vol) if vol > 0 else MAX_LEV
    return {"close": closes[-1], "ma": round(ma, 6), "on": closes[-1] > ma, "gap_pct": round((closes[-1] / ma - 1) * 100, 2),
            "vol_pct": round(vol * 100, 2), "lev": round(lev, 3)}


async def signals(now: float) -> dict[str, dict]:
    from data.binance_client import fetch_futures_klines
    out = {}
    for sym in SYMBOLS:
        bars = await fetch_futures_klines(sym, "1d", MA_DAYS + 30)
        done = [b["close"] for b in bars if b["close_time"] / 1000 <= now]          # the bar still forming is not a close
        r = read(done)
        if r:
            out[sym] = r
    return out


async def tick(now: float | None = None, force: bool = False) -> dict:
    """Once a UTC day: close the legs whose trend is off, open the ones whose trend is on."""
    from experiments import books
    from trading import book_switches, monitor
    now = now or time.time()
    if not books.ENABLED:
        return {"skipped": "experiments off"}
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    st = kv.get_sync(STATE_KEY) or {}
    if st.get("day") == day and not force:
        return {"skipped": "done today"}
    sig = await signals(now)
    if len(sig) < len(SYMBOLS):
        return {"skipped": f"daily bars for {len(sig)} of {len(SYMBOLS)}"}             # tried again next minute; the day is not marked done
    w = _wallet()
    port = w.get_portfolio()
    held = {t["symbol"]: t for t in port["open_trades"]}
    retired = bool(st.get("retired"))
    if not retired and port["total_equity"] <= port["initial_balance"] * (1 - RETIRE_DD_PCT / 100):
        retired = True
        logger.warning("Trend-long book retired: equity $%.0f is %s%% under its starting balance", port["total_equity"], RETIRE_DD_PCT)
    closed, opened = [], []
    for sym, s in sig.items():
        t = held.get(sym)
        if t and (not s["on"] or retired):
            px = await monitor.live_price(sym) or s["close"]
            if w.close_trade_manually(t["id"], px, "retired" if retired else "trend_off"):
                closed.append(sym)
                logger.info("Trend-long: closed %s at %.6g — close %.6g under its %d-day mean %.6g", sym, px, s["close"], MA_DAYS, s["ma"])
        elif not t and s["on"] and not retired and book_switches.enabled(BOOK):
            px = await monitor.live_price(sym)
            if not px:
                continue
            notional = round(port["total_equity"] / len(SYMBOLS) * s["lev"], 2)
            tr = w.open_trade(symbol=sym, direction="long", entry_price=px, stop_loss=px * (1 - DISASTER_PCT / 100),
                              take_profit_1=px * 5, take_profit_2=px * 6, notional_usd=notional, leverage=LEVERAGE, timeframe="1d",
                              oracle_confidence=0, oracle_reasoning=f"daily close {s['close']:.6g} is {s['gap_pct']:+.1f}% above its {MA_DAYS}-day mean {s['ma']:.6g}",
                              hold_duration=f"until a daily close under the {MA_DAYS}-day mean",
                              extra={"strategy": BOOK, "exit_policy": "manual", "shadows": False, "claude_verdict": "skipped", "entry_type": "market",
                                     "trend": s, "equity_at_entry": port["total_equity"]})
            if tr.get("error"):
                logger.info("Trend-long: %s refused: %s", sym, tr["error"])
            else:
                opened.append(sym)
                st.setdefault("first_entry_ts", now)
                logger.info("Trend-long: long %s $%.0f at %.6g (%.2f× its slice, daily vol %.2f%%)", sym, notional, px, s["lev"], s["vol_pct"])
    kv.set_sync(STATE_KEY, {**st, "day": day, "at": now, "signals": sig, "retired": retired})
    return {"day": day, "signals": sig, "opened": opened, "closed": closed, "retired": retired}


def status() -> dict:
    w = _wallet()
    port = w.get_portfolio()
    st = kv.get_sync(STATE_KEY) or {}
    closed = w.all_trades()["closed"]
    net = port["total_equity"] - port["initial_balance"]
    first = st.get("first_entry_ts")
    days = (time.time() - first) / 86400 if first else 0.0
    if st.get("retired"):
        verdict = f"retired — the equity fell {RETIRE_DD_PCT:g}% under the starting balance"
    elif not first:
        verdict = "waiting — neither coin has closed above its mean since the book started"
    elif days < VERDICT_DAYS or len(closed) < VERDICT_TRADES:
        verdict = f"measuring — day {days:.0f} of {VERDICT_DAYS}, {len(closed)} of {VERDICT_TRADES} closed trades"
    else:
        verdict = f"keep — net ${net:+,.0f} after {days:.0f} days" if net > 0 else f"no edge shown — net ${net:+,.0f} after {days:.0f} days"
    return {"book": BOOK, "label": LABEL, "symbols": list(SYMBOLS), "ma_days": MA_DAYS, "vol_target_pct": VOL_TARGET * 100, "max_lev": MAX_LEV,
            "equity": port["total_equity"], "initial_balance": port["initial_balance"], "net_pnl": round(net, 2),
            "open": [{k: t.get(k) for k in ("symbol", "entry_price", "notional_usd", "opened_at", "unrealized_pnl")} for t in port["open_trades"]],
            "closed": len(closed), "signals": st.get("signals") or {}, "checked_day": st.get("day"), "days": round(days, 1), "verdict": verdict,
            "evidence": "research/trend_switch_lab.py: above the 50-day mean, long leg, after fees and funding — BTC +44%/yr (t 2.6) on 2020-23 and "
                        "+25%/yr on 2024-26; ETH +41% (t 2.5) and +32%. No short leg of any trend rule passed."}
