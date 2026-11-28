"""One book, the short slices with a record — the single system (2026-11-18, the user: "a single auto trader system that
earns $300 to $500 daily with minimal losses. factor in all possible parameters").

What the ledgers said on 2026-11-17 (docs/research/data-review-2026-11-17.md, the replay in its 11-18 addendum): no
long slice has an edge; the short side of the reversal lane, the weekly, factor, unlock and event lanes, the weekly_rs
book and the copy-stocks book carries all of the programme's positive expectancy — 103 trades locally at +0.119R
(t 2.43), 93 on production at +0.096R (t 2.74). Scaled to one risk per trade and run under the floors below, that set
made $219–$345 a calendar day on $50k with a worst day of −$557/−$665 and a drawdown of −$827/−$805. The target is
$300–$500 a day; the record supports the bottom of it, no more, and only from a per-trade risk of 1% of the book.

The book takes every short those sources open, nothing else, each at the same risk:
  risk          RISK_PCT of equity at the source's stop (1% = $500); a leg's notional never more than NOTIONAL_CAP_PCT of
                equity (a tight stop may not buy 70% of the book — the prop book's AMD trade), the book's gross notional
                never more than GROSS_CAP_PCT, MAX_LEGS legs at once, one per symbol
  exit          the source's disaster stop, the ATR trail once the leg is 1% up (1 daily ATR from the best price), and a
                HOLD_H cap — the prop book's exit, which beat the lane's hold_check on the same picks
  floors        today's loss (realised and floating, against the start-of-day EQUITY) halts new legs at
                HALT_DAILY_PCT and flattens everything at FLATTEN_DAILY_PCT (= the user's 1%); a static drawdown from the
                starting balance halts at HALT_DD_PCT and flattens, then stops the book, at FLATTEN_DD_PCT (= 5%)
  verdict       pre-registered: after VERDICT_LEGS legs and VERDICT_DAYS calendar days, promote when the mean $/calendar
                day ≥ PROMOTE_USD_DAY with the daily P&L's t ≥ 2 and the drawdown never past FLATTEN_DD_PCT; retire at
                RETIRE_LEGS legs with nothing to show. Local only until then.
Every leg stamps its source and the source's trade so the exits can be paired later. Nothing here is a new signal: the
book is the programme's record, filtered to what has worked, sized and floored as one account.

2026-11-22, the first 20 legs (the user: "yeah do all"). The daily floor, not the legs' stops, was closing the book: four
or five legs at $500 of stop risk each sit under a $500 daily floor, and they are all alt shorts. Nine of the 20 legs
left on the floor, none at its own stop; held to the stop or 72h instead, the four of 11-19 made +$1,059 against −$582
(hours before the crash), the five of 11-22 were about the same. Two changes and a measurement:
  the day       is measured from the start-of-day EQUITY (was the balance): an open loss carried over midnight was
                counted as today's, and on 11-22 the book halted on the tick the day rolled, $498 down before it began.
                What this gives up: the same legs can now lose 1% on each of two days; the 5% drawdown floor bounds it.
  the shadow    SHADOW ("composite_wide"): the same offers into a second $50k paper wallet whose daily floor halts at
                2% and flattens at 2.5%; everything else identical. Owner only, outside the capital plan, the switches
                and the per-coin room — it is a measurement, not a book. Pre-registered: when the shadow has
                VERDICT_LEGS legs, the wide floor is adopted if its net since its start beats the live book's over the
                same window and its equity never went past the 5% drawdown floor; otherwise the 1% floor stays.
  the controls  the book joins experiments/control.py, so "held instead" is recorded per leg.
The state field is still called sod_balance (the page and the stored state read it); it holds equity from this date.

2026-11-25 → 27, the stock shorts (the user: "We recorded a lot of losses yesterday can you research to see why and make
sure this doesn't happen again"). Of the book's −$1,254 over the three days, −$905 was three stock-copy shorts (SOXL
−$523 in 40 minutes, CRWV −$218, PLTR −$164) taken as US stocks turned up 3-5% (SOXL, a 3× fund, +21% in four hours).
Each was sized at the book's 1% ($500) — three to four times what the copy book itself risked on the same trade ($129,
$165, $83) — and stock legs sit outside the short heat cap. research/stock_copy_lab.py had already ruled on 11-24 that
these shorts are the market's direction, not the leaders' skill ("no larger allocation"); the book was giving them one.
So a stock-copy leg now risks STOCK_RISK_PCT of equity (0.33%, about the copy book's own leg) and the stock legs open
at once may not risk more than STOCK_HEAT_PCT of equity together (1%). At these sizes the three legs lose about $300.
Nothing here predicts the turn — research/momentum_turn_lab.py and research/vol_size_lab.py found no reading that does.
"""
from __future__ import annotations

import functools
import logging
import math
import os
import statistics
import time
from datetime import datetime, timezone

from experiments import books
from storage import state as kv
from trading import book_switches, monitor

logger = logging.getLogger("experiments.composite")

BOOK = "composite"
LABEL = "Composite · one book, the short slices with a record"
SIZE = 50_000.0                                      # the plan's money (trading/capital.py)
RISK_PCT = float(os.getenv("COMPOSITE_RISK_PCT", "0.25"))              # of equity at the stop, every leg. 1.0 until 2026-11-28: the book mirrors legs the
                                                                        # auto book already holds at about $500 (the 4.4× budget), so one wrong coin lost twice at
                                                                        # full size on this machine (NIGHT, 11-28: auto −$321, composite −$384). The user, asked how
                                                                        # far to bring the risk down: "Keep 4.4x, shrink composite only" — $125 a leg. The verdict's
                                                                        # R bar is unchanged; its $150/day bar was written for 1% legs and reads as $37.50 at 0.25%.
NOTIONAL_CAP_PCT = float(os.getenv("COMPOSITE_NOTIONAL_CAP_PCT", "25"))  # of equity, one leg
STOCK_RISK_PCT = float(os.getenv("COMPOSITE_STOCK_RISK_PCT", "0.33"))   # of equity at the stop, a stock-copy leg (2026-11-27: the copy book's own size, not 3-4× it)
STOCK_HEAT_PCT = float(os.getenv("COMPOSITE_STOCK_HEAT_PCT", "1.0"))    # of equity: the open stock-copy legs' risk together (they are outside the short heat cap)
GROSS_CAP_PCT = float(os.getenv("COMPOSITE_GROSS_CAP_PCT", "150"))      # of equity, all legs
MAX_LEGS = int(os.getenv("COMPOSITE_MAX_LEGS", "10"))
LEVERAGE = int(os.getenv("COMPOSITE_LEVERAGE", "5"))
HOLD_H = float(os.getenv("COMPOSITE_HOLD_H", "72"))
TRAIL_ATR = float(os.getenv("COMPOSITE_TRAIL_ATR", "1.0"))
LOCK_ARM_PCT = 0.01
HALT_DAILY_PCT, FLATTEN_DAILY_PCT = 0.75, 1.0        # of the start-of-day equity
HALT_DD_PCT, FLATTEN_DD_PCT = 4.0, 5.0               # of the starting balance, static
SIDES = ("short",)
SOURCES = {"reversal": "auto:reversal", "weekly": "auto:weekly", "factor": "auto:factor", "unlocks": "auto:unlocks",
           "events": "auto:events", "weekly_rs": "weekly_rs", "copy_stocks": "copy_stocks"}
REVERSAL_STOP_PCT = 10.0                             # the lane's disaster stop, on the picks taken straight from the scores
TARGET_USD_DAY = (300.0, 500.0)
VERDICT_LEGS, VERDICT_DAYS, PROMOTE_USD_DAY, RETIRE_LEGS = 40, 20, 150.0, 60
FRESH_S = 30 * 60                                    # an offer older than this (a restart) is not taken
LOG_KEEP = 300
STATE_KEY = kv.key("composite", "state")
LOG_KEY = kv.key("composite", "log")
SHADOW = "composite_wide"                            # the same offers under a wider daily floor (2026-11-22), paper beside the book
SHADOW_ON = os.getenv("COMPOSITE_SHADOW", "true").lower() in ("1", "true", "yes")
DAILY_FLOORS = {BOOK: (HALT_DAILY_PCT, FLATTEN_DAILY_PCT), SHADOW: (2.0, 2.5)}     # halt, flatten — % of the start-of-day equity
_shadow_wallets: dict = {}


def _ts(s) -> float:
    if not s:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def day_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")


def _wallet(book: str = BOOK):
    if book == BOOK:
        return books.WALLETS[BOOK]
    path = books.WALLETS[BOOK].path                                    # beside the book's own ledger
    if path not in _shadow_wallets:
        from trading.paper_trader import PaperWallet
        # tenant=SHADOW: not the owner's news — no trade alerts, no coin lock on its stop-outs, nothing to the subscribers' runner
        _shadow_wallets[path] = PaperWallet(path, label=SHADOW, initial_balance=SIZE, history_cap=3000, min_snapshot_seconds=120, tenant=SHADOW)
    return _shadow_wallets[path]


def _keys(book: str = BOOK) -> tuple[str, str]:
    return (STATE_KEY, LOG_KEY) if book == BOOK else (kv.key(book, "state"), kv.key(book, "log"))


def shadow_on() -> bool:
    """The wide-floor shadow runs beside the owner's book only: a subscriber's composite is their own account."""
    from tenancy import context
    return SHADOW_ON and context.is_owner()


def _log(entry: dict, book: str = BOOK) -> None:
    key = _keys(book)[1]
    rows = (kv.get_sync(key) or []) + [entry]
    kv.set_sync(key, rows[-LOG_KEEP:])


def _fresh(now: float) -> dict:
    return {"started_at": now, "day": day_key(now), "sod_balance": None, "phase": "running", "halted_day": None, "halt_why": None,
            "halts": 0, "flattens": 0, "min_equity": None, "max_equity": None, "stopped": None}


def _state(now: float | None = None, book: str = BOOK) -> dict:
    key = _keys(book)[0]
    st = kv.get_sync(key)
    if not st:
        st = _fresh(now or time.time())
        kv.set_sync(key, st)
    return st


def _save(st: dict, book: str = BOOK) -> None:
    kv.set_sync(_keys(book)[0], st)


def ledger(w, st: dict) -> dict:
    p = w.get_portfolio(closed_limit=5000, history_limit=1)
    closed = [t for t in p["closed_trades"] if _ts(t.get("closed_at")) >= st["started_at"]]
    return {"balance": p["balance"], "equity": p["total_equity"], "open_pnl": p["open_pnl"], "open": p["open_trades"], "closed": closed,
            "gross": p["notional_open"]}


def funding(led: dict) -> bool:
    """The capital plan hasn't filled the wallet to the book's size yet: nothing trades until it has."""
    return not led["closed"] and not led["open"] and led["equity"] < SIZE * 0.98


# ── The floors ─────────────────────────────────────────────────────────────────

def floors(sod_balance: float, book: str = BOOK) -> dict[str, float]:
    halt, flat = DAILY_FLOORS[book]
    return {"halt_daily": sod_balance * (1 - halt / 100), "flatten_daily": sod_balance * (1 - flat / 100),
            "halt_dd": SIZE * (1 - HALT_DD_PCT / 100), "flatten_dd": SIZE * (1 - FLATTEN_DD_PCT / 100)}


def assess(equity: float, sod_balance: float, book: str = BOOK) -> dict:
    """Where the book stands against its four floors: ok / halt / flatten, today's loss and the drawdown in % and in
    % of the limit used, and the dollars of room left. `sod_balance` is the start-of-day equity."""
    HALT_DAILY_PCT, FLATTEN_DAILY_PCT = DAILY_FLOORS[book]
    f = floors(sod_balance, book)
    daily_loss_pct = max(0.0, (sod_balance - equity) / sod_balance * 100) if sod_balance else 0.0
    dd_pct = max(0.0, (SIZE - equity) / SIZE * 100)
    if equity <= f["flatten_daily"] or equity <= f["flatten_dd"]:
        action, why = "flatten", (f"today's loss {daily_loss_pct:.2f}% ≥ {FLATTEN_DAILY_PCT}%" if equity <= f["flatten_daily"]
                                  else f"drawdown {dd_pct:.2f}% ≥ {FLATTEN_DD_PCT}%")
    elif equity <= f["halt_daily"] or equity <= f["halt_dd"]:
        action, why = "halt", (f"today's loss {daily_loss_pct:.2f}% ≥ {HALT_DAILY_PCT}%" if equity <= f["halt_daily"]
                               else f"drawdown {dd_pct:.2f}% ≥ {HALT_DD_PCT}%")
    else:
        action, why = "ok", None
    return {"action": action, "why": why, "daily_loss_pct": round(daily_loss_pct, 3), "dd_pct": round(dd_pct, 3),
            "daily_used_pct": round(daily_loss_pct / FLATTEN_DAILY_PCT * 100, 1), "dd_used_pct": round(dd_pct / FLATTEN_DD_PCT * 100, 1),
            "room_today_usd": round(equity - f["flatten_daily"], 2), "room_total_usd": round(equity - f["flatten_dd"], 2),
            "floors": {k: round(v, 2) for k, v in f.items()}}


# ── Sizing ─────────────────────────────────────────────────────────────────────

def size(equity: float, px: float, stop_px: float, gross_open: float, risk_pct: float | None = None) -> dict:
    """A leg's notional: RISK_PCT of equity at the stop (`risk_pct` for a source with its own size), never more than
    NOTIONAL_CAP_PCT of equity, never past the gross cap. `wanted` is what the risk rule asked for, before the caps."""
    stop_frac = abs(px - stop_px) / px if px else 0.0
    if stop_frac <= 0:
        return {"notional": 0.0, "wanted": 0.0, "risk_usd": 0.0, "bound": None, "stop_frac": 0.0}
    wanted = equity * (RISK_PCT if risk_pct is None else risk_pct) / 100 / stop_frac
    cap = equity * NOTIONAL_CAP_PCT / 100
    room = max(0.0, equity * GROSS_CAP_PCT / 100 - gross_open)
    notional = min(wanted, cap, room)
    bound = "notional_cap" if wanted > cap and cap <= room else "gross_cap" if wanted > room else None
    return {"notional": round(notional, 2), "wanted": round(wanted, 2), "risk_usd": round(notional * stop_frac, 2), "bound": bound,
            "stop_frac": stop_frac}


def stock_heat(book: str = BOOK) -> float:
    """What the book's open stock-copy legs lose together at their stops."""
    w = _wallet(book)
    if w is None:
        return 0.0
    return sum(abs(float(t.get("entry_price") or 0) - float(t.get("stop_loss") or 0)) * float(t.get("quantity") or 0)
               for t in w.get_portfolio()["open_trades"] if t.get("source") == "copy_stocks")


def can_enter(st: dict, led: dict, a: dict, source: str, symbol: str, direction: str) -> str | None:
    """Why the book would refuse a leg now, or None."""
    if source not in SOURCES:
        return f"{source} is not one of the book's sources"
    if direction not in SIDES:
        return f"{direction}s are not taken"
    if st["phase"] != "running":
        return f"the book is {st['phase']}: {(st.get('stopped') or {}).get('why')}"
    if funding(led):
        return "waiting for the capital plan to fund the wallet"
    if st.get("halted_day") == day_key(time.time()):
        return f"halted for the day: {st.get('halt_why')}"
    if a["action"] != "ok":
        return f"{a['action']}: {a['why']}"
    if len(led["open"]) >= MAX_LEGS:
        return f"{MAX_LEGS} legs are on"
    if any(t["symbol"] == symbol for t in led["open"]):
        return f"{symbol} already open"
    return None


# ── Entries ────────────────────────────────────────────────────────────────────

async def offer(source: str, symbol: str, direction: str, px: float, stop_px: float, why: str, extra: dict | None = None,
                now: float | None = None) -> dict | None:
    """A source opened (or picked) a leg: take it the book's way, or write down why not. The wide-floor shadow is
    offered the same leg and decides for itself; what the book did is what is returned."""
    now = now or time.time()
    if not (books.ENABLED and book_switches.enabled(BOOK)):
        return None
    if extra and extra.get("offered_at") and now - extra["offered_at"] > FRESH_S:
        return None
    t = await _take(BOOK, source, symbol, direction, px, stop_px, why, extra, now)
    if shadow_on():
        try:
            await _take(SHADOW, source, symbol, direction, px, stop_px, why, extra, now)
        except Exception as e:
            logger.warning("Composite shadow %s %s failed: %s", symbol, direction, e)
    return t


async def _take(book: str, source: str, symbol: str, direction: str, px: float, stop_px: float, why: str, extra: dict | None,
                now: float) -> dict | None:
    log = functools.partial(_log, book=book)
    w = _wallet(book)
    st = _state(now, book)
    led = ledger(w, st)
    a = assess(led["equity"], st.get("sod_balance") or led["equity"], book)
    refused = can_enter(st, led, a, source, symbol, direction)
    if refused:
        if direction in SIDES:                                       # the longs are not the book's business; no need to log each
            log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction, "why": refused})
        return None
    if direction == "short":
        from trading import short_gate                               # the short gate (2026-11-20): no short while BTC rises, whatever the source
        gated = await short_gate.shorts_off(now)
        if gated:
            if source == "copy_stocks" and book == BOOK:             # the other sources write their own refusals down; the copies are gated only here
                await short_gate.refuse(BOOK, symbol, now, px, gated)
            log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction, "why": gated})
            return None
    stock = source == "copy_stocks"
    sz = size(led["equity"], px, stop_px, led["gross"], min(STOCK_RISK_PCT, RISK_PCT) if stock and STOCK_RISK_PCT > 0 else None)
    if stock and STOCK_HEAT_PCT > 0 and sz["notional"] >= 10:           # the stock legs together (2026-11-27)
        on = stock_heat(book)
        if on + sz["risk_usd"] > led["equity"] * STOCK_HEAT_PCT / 100 + 0.01:
            log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction,
                 "why": f"stock legs already risk ${on:,.0f} of the ${led['equity'] * STOCK_HEAT_PCT / 100:,.0f} allowed ({STOCK_HEAT_PCT:g}% of equity)"})
            return None
    if sz["notional"] < 10:
        log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction, "why": f"size under $10 ({sz['bound']})"})
        return None
    if direction == "short" and source != "copy_stocks" and book == BOOK:   # the shared short heat (2026-11-23); the shadow is a measurement, not capped
        from trading import short_heat
        hot = short_heat.room(BOOK, symbol, sz["risk_usd"], now)
        if hot:
            log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction, "why": hot})
            return None
    s = 1 if direction == "long" else -1
    atr = None
    try:
        from autotrader import sizing
        atr = await sizing.daily_atr_pct(symbol, now)
    except Exception:
        pass
    t = w.open_trade(symbol=symbol, direction=direction, entry_price=px, stop_loss=stop_px, take_profit_1=px * (1 + s * 0.9), take_profit_2=px * (1 + s * 0.95),
                     notional_usd=sz["notional"], leverage=LEVERAGE, timeframe="1d", oracle_confidence=0, oracle_reasoning=why[:200],
                     hold_duration=f"the ATR trail, {HOLD_H:g}h cap",
                     extra={"strategy": book, "source": source, "source_book": SOURCES[source], "exit_policy": "manual_lock", "lock_arm_pct": LOCK_ARM_PCT,
                            "lock_trail_atr": TRAIL_ATR, "atr_pct": atr, "shadows": False, "claude_verdict": "skipped", "entry_type": "market",
                            "risk_pct": min(STOCK_RISK_PCT, RISK_PCT) if stock and STOCK_RISK_PCT > 0 else RISK_PCT, "sizing_cap": {"bound": sz["bound"], "wanted_notional": sz["wanted"], "notional_cap_pct": NOTIONAL_CAP_PCT},
                            "equity_at_entry": led["equity"], "day": day_key(now), **(extra or {})})
    if t.get("error"):
        log({"ts": now, "event": "refused", "source": source, "symbol": symbol, "direction": direction, "why": t["error"][:120]})
        return None
    w.annotate(t["id"], expires_at=now + HOLD_H * 3600)
    log({"ts": now, "event": "opened", "source": source, "symbol": symbol, "direction": direction, "notional": sz["notional"], "risk_usd": sz["risk_usd"],
          "bound": sz["bound"], "stop": stop_px, "equity": led["equity"]})
    logger.info("%s %s %s from %s: $%.0f at %.4g, stop %.4g (%s)", book, direction, symbol, source, sz["notional"], px, stop_px, sz["bound"] or "risk-sized")
    return t


async def mirror_reversal(picks: list[tuple[str, str]], scores: dict[str, float], now: float | None = None) -> list[dict]:
    """The reversal lane's picks of this 4-hour slot, the short ones, at the lane's disaster stop."""
    now = now or time.time()
    out = []
    for sym, direction in picks:
        if direction not in SIDES:
            continue
        px = await monitor.live_price(sym)
        if not px:
            continue
        s = 1 if direction == "long" else -1
        t = await offer("reversal", sym, direction, px, px * (1 - s * REVERSAL_STOP_PCT / 100),
                        f"reversal score {scores.get(sym, 0):+.3f}: {direction} {sym}", {"reversal_score": scores.get(sym)}, now)
        if t:
            out.append(t)
    return out


async def mirror(source: str, t: dict, now: float | None = None) -> dict | None:
    """A source book's trade as it opened: the same symbol, side, entry and stop, the book's size and exit."""
    if not t or t.get("error") or t.get("direction") not in SIDES:
        return None
    return await offer(source, t["symbol"], t["direction"], float(t["entry_price"]), float(t["stop_loss"]),
                       f"{source}: {t.get('oracle_reasoning') or t.get('entry_note') or ''}"[:200],
                       {"source_trade_id": t.get("id"), "offered_at": _ts(t.get("opened_at")) or (now or time.time())}, now)


# ── The clock ──────────────────────────────────────────────────────────────────

async def flatten(reason: str, now: float, book: str = BOOK) -> list[dict]:
    w = _wallet(book)
    out = []
    for t in w.get_portfolio()["open_trades"]:
        price = await monitor.live_price(t["symbol"]) or t.get("current_price") or t["entry_price"]
        done = w.close_trade_manually(t["id"], price, f"composite: {reason}")
        if done:
            out.append({"symbol": t["symbol"], "pnl_usd": done.get("pnl_usd")})
    return out


async def tick(now: float | None = None) -> dict:
    """Every minute: roll the day, read the book against its floors, act — then the same for the wide-floor shadow,
    whose stops, trail and cap are monitored here (the book's own wallet is in experiments/books.monitor_all)."""
    now = now or time.time()
    if not books.ENABLED:
        return {}
    out = await _tick(BOOK, now)
    if shadow_on():
        try:
            await monitor.run(_wallet(SHADOW))
            out["shadow"] = await _tick(SHADOW, now)
        except Exception as e:
            logger.warning("Composite shadow tick failed: %s", e)
    return out


async def _tick(book: str, now: float) -> dict:
    log = functools.partial(_log, book=book)
    w = _wallet(book)
    st = _state(now, book)
    led = ledger(w, st)
    today = day_key(now)
    if st.get("day") != today or st.get("sod_balance") is None:
        # The day starts from equity (2026-11-22): an open loss carried over midnight is yesterday's, not today's.
        st["day"], st["sod_balance"], st["halted_day"], st["halt_why"] = today, led["equity"], None, None
        log({"ts": now, "event": "day", "sod_balance": led["equity"]})
    a = assess(led["equity"], st["sod_balance"], book)
    st["min_equity"] = min(st.get("min_equity") or led["equity"], led["equity"])
    st["max_equity"] = max(st.get("max_equity") or led["equity"], led["equity"])
    acted = None
    if st["phase"] == "running" and not funding(led):
        if a["action"] == "flatten" and led["open"]:
            closed = await flatten(a["why"], now, book)
            st["flattens"] = st.get("flattens", 0) + 1
            acted = {"flattened": closed, "why": a["why"]}
            log({"ts": now, "event": "flatten", "why": a["why"], "closed": closed, "equity": led["equity"]})
        if a["action"] in ("halt", "flatten") and st.get("halted_day") != today:
            st["halted_day"], st["halt_why"] = today, a["why"]
            st["halts"] = st.get("halts", 0) + 1
            log({"ts": now, "event": "halt", "why": a["why"], "equity": led["equity"]})
        if led["equity"] <= a["floors"]["flatten_dd"]:
            st["phase"], st["stopped"] = "stopped", {"ts": now, "why": f"drawdown {a['dd_pct']:.2f}% ≥ {FLATTEN_DD_PCT}%", "equity": led["equity"]}
            log({"ts": now, "event": "stopped", "why": f"{FLATTEN_DD_PCT}% drawdown — the book stops until it is reset", "equity": led["equity"]})
    _save(st, book)
    return {"assess": a, "equity": led["equity"], "acted": acted, "phase": st["phase"]}


async def reset(note: str = "reset") -> dict:
    """Start again from the plan's money: open legs closed, the floors re-based, the record kept on the ledger."""
    now = time.time()
    closed = await flatten(note, now)
    st = _fresh(now)
    _save(st)
    _log({"ts": now, "event": "reset", "note": note, "closed": closed})
    if shadow_on():                                                  # the pair restarts together
        shadow_closed = await flatten(note, now, SHADOW)
        _save(_fresh(now), SHADOW)
        _log({"ts": now, "event": "reset", "note": note, "closed": shadow_closed}, SHADOW)
    return st


# ── The record ─────────────────────────────────────────────────────────────────

def _daily(closed: list[dict], started_at: float, now: float) -> dict:
    by: dict[str, float] = {}
    for t in closed:
        by[day_key(_ts(t["closed_at"]))] = by.get(day_key(_ts(t["closed_at"])), 0.0) + (t.get("pnl_usd") or 0)
    vals = [by[d] for d in sorted(by)]
    cal_days = max(1, int((now - started_at) / 86400))
    cum = pk = mdd = 0.0
    for v in vals:
        cum += v; pk = max(pk, cum); mdd = min(mdd, cum - pk)
    sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    t_stat = (statistics.mean(vals) / (sd / math.sqrt(len(vals)))) if sd and len(vals) > 1 else None
    return {"days": [{"day": d, "pnl": round(by[d], 2)} for d in sorted(by)][-30:], "trading_days": len(vals), "cal_days": cal_days,
            "net": round(sum(vals), 2), "per_cal_day": round(sum(vals) / cal_days, 2), "per_trading_day": round(statistics.mean(vals), 2) if vals else 0.0,
            "median_day": round(statistics.median(vals), 2) if vals else 0.0, "pos_days_pct": round(100 * sum(1 for v in vals if v > 0) / len(vals), 1) if vals else 0.0,
            "worst_day": round(min(vals), 2) if vals else 0.0, "best_day": round(max(vals), 2) if vals else 0.0, "max_dd": round(mdd, 2),
            "t": round(t_stat, 2) if t_stat is not None else None}


def verdict(closed: list[dict], daily: dict, st: dict) -> dict:
    n = len(closed)
    if st["phase"] == "stopped":
        return {"status": "stopped", "note": f"the book hit its {FLATTEN_DD_PCT}% drawdown floor — retire or reset", "legs": n, "days": daily["cal_days"]}
    if n < VERDICT_LEGS or daily["cal_days"] < VERDICT_DAYS:
        return {"status": "collecting", "note": f"{n}/{VERDICT_LEGS} legs, {daily['cal_days']}/{VERDICT_DAYS} days — no verdict before both",
                "legs": n, "days": daily["cal_days"]}
    if daily["per_cal_day"] >= PROMOTE_USD_DAY and (daily["t"] or 0) >= 2:
        return {"status": "promote", "note": f"${daily['per_cal_day']:.0f}/day over {daily['cal_days']} days, t {daily['t']}: the case for production",
                "legs": n, "days": daily["cal_days"]}
    if n >= RETIRE_LEGS and daily["per_cal_day"] <= 0:
        return {"status": "retire", "note": f"${daily['per_cal_day']:.0f}/day after {n} legs", "legs": n, "days": daily["cal_days"]}
    return {"status": "collecting", "note": f"${daily['per_cal_day']:.0f}/day (t {daily['t']}) — short of ${PROMOTE_USD_DAY:.0f}/day with t ≥ 2; retire at {RETIRE_LEGS} legs if ≤ $0",
            "legs": n, "days": daily["cal_days"]}


def shadow_pair() -> dict | None:
    """The wide-floor shadow beside the book, both counted from the shadow's start: legs opened since, their net, and
    how often each floor acted. The pre-registered read is in the module docstring."""
    if not shadow_on():
        return None
    now = time.time()
    sst = kv.get_sync(_keys(SHADOW)[0])
    if not sst:
        return None
    since = sst["started_at"]
    halt, flat = DAILY_FLOORS[SHADOW]
    rows = {}
    for book in (BOOK, SHADOW):
        st = _state(now, book)
        led = ledger(_wallet(book), st)
        closed = [t for t in led["closed"] if _ts(t.get("opened_at")) >= since]
        opened = [t for t in led["open"] if _ts(t.get("opened_at")) >= since]
        net = sum(t.get("pnl_usd") or 0 for t in closed) + sum(t.get("pnl_usd") or 0 for t in opened)
        log = [e for e in (kv.get_sync(_keys(book)[1]) or []) if e.get("ts", 0) >= since]
        rows[book] = {"legs": len(closed), "open": len(opened), "net": round(net, 2), "wins": sum(1 for t in closed if (t.get("pnl_usd") or 0) > 0),
                      "floor_exits": sum(1 for t in closed if str(t.get("close_reason") or "").startswith("composite: ")),
                      "flattens": sum(1 for e in log if e.get("event") == "flatten"), "halts": sum(1 for e in log if e.get("event") == "halt"),
                      "equity": led["equity"], "min_equity": st.get("min_equity") if book == SHADOW else None,
                      "stopped": st.get("phase") == "stopped"}
    wide = rows[SHADOW]
    inside = (wide["min_equity"] or SIZE) > SIZE * (1 - FLATTEN_DD_PCT / 100)
    if wide["stopped"] and wide["legs"] < VERDICT_LEGS:
        # Daily review 2026-11-28: the shadow went through the 5% drawdown floor on 11-27 with 25 legs and stopped, and
        # the line went on saying "25/40 legs — no read before that" about a count that can no longer move. A stopped
        # shadow takes no more legs and has already failed the pre-registered "never past the drawdown floor", so the
        # read is the one the docstring gives for that case. What it says only; no book consults it.
        v = {"status": "keep", "note": f"the wide floor stopped at the {FLATTEN_DD_PCT:g}% drawdown floor after {wide['legs']} of {VERDICT_LEGS} legs "
                                       f"(${wide['net'] - rows[BOOK]['net']:+,.0f} against the book): it can no longer be adopted — the {FLATTEN_DAILY_PCT:g}% floor stays"}
    elif wide["legs"] < VERDICT_LEGS:
        v = {"status": "collecting", "note": f"{wide['legs']}/{VERDICT_LEGS} legs on the wide floor — no read before that"}
    elif wide["net"] > rows[BOOK]["net"] and inside:
        v = {"status": "adopt", "note": f"the wide floor made ${wide['net'] - rows[BOOK]['net']:+,.0f} more over the same window, inside the {FLATTEN_DD_PCT:g}% drawdown: the case for {flat:g}%"}
    else:
        v = {"status": "keep", "note": f"the wide floor made ${wide['net'] - rows[BOOK]['net']:+,.0f} against the book{'' if inside else ' and went past the drawdown floor'}: the {FLATTEN_DAILY_PCT:g}% floor stays"}
    return {"book": SHADOW, "since": since, "days": round((now - since) / 86400, 1), "halt_daily_pct": halt, "flatten_daily_pct": flat,
            "live": rows[BOOK], "wide": wide, "verdict": v}


def status(book: str = BOOK) -> dict:
    now = time.time()
    w = _wallet(book)
    st = _state(now, book)
    led = ledger(w, st)
    sod = st.get("sod_balance") or led["equity"]
    a = assess(led["equity"], sod, book)
    closed = led["closed"]
    daily = _daily(closed, st["started_at"], now)
    by_source = {}
    for src in SOURCES:
        mine = [t for t in closed if t.get("source") == src]
        R = [(t.get("pnl_usd") or 0) / t["risk_usd"] for t in mine if t.get("risk_usd")]
        by_source[src] = {"n": len(mine), "pnl": round(sum(t.get("pnl_usd") or 0 for t in mine), 2), "wins": sum(1 for t in mine if (t.get("pnl_usd") or 0) > 0),
                          "mean_r": round(statistics.mean(R), 3) if R else None, "open": sum(1 for t in led["open"] if t.get("source") == src),
                          "book": SOURCES[src]}
    today_pnl = round(led["equity"] - sod, 2)
    return {
        "label": LABEL if book == BOOK else f"{LABEL} — the wide daily floor (shadow)", "book": book, "shadow": shadow_pair() if book == BOOK else None, "size": SIZE, "phase": "funding" if funding(led) else st["phase"], "started_at": st["started_at"], "days": round((now - st["started_at"]) / 86400, 1),
        "balance": led["balance"], "equity": led["equity"], "open_pnl": led["open_pnl"], "sod_balance": sod, "today": today_pnl,
        "min_equity": st.get("min_equity"), "max_equity": st.get("max_equity"), "stopped": st.get("stopped"),
        "assess": a, "halted_day": st.get("halted_day"), "halt_why": st.get("halt_why"), "halts": st.get("halts", 0), "flattens": st.get("flattens", 0),
        "target": {"low": TARGET_USD_DAY[0], "high": TARGET_USD_DAY[1], "per_cal_day": daily["per_cal_day"],
                   "progress_pct": round(100 * daily["per_cal_day"] / TARGET_USD_DAY[0], 1) if daily["per_cal_day"] > 0 else 0.0},
        "daily": daily, "verdict": verdict(closed, daily, st),
        "rules": {"risk_pct": RISK_PCT, "stock_risk_pct": STOCK_RISK_PCT, "stock_heat_pct": STOCK_HEAT_PCT, "notional_cap_pct": NOTIONAL_CAP_PCT, "gross_cap_pct": GROSS_CAP_PCT, "max_legs": MAX_LEGS, "leverage": LEVERAGE,
                  "hold_h": HOLD_H, "trail_atr": TRAIL_ATR, "halt_daily_pct": DAILY_FLOORS[book][0], "flatten_daily_pct": DAILY_FLOORS[book][1],
                  "halt_dd_pct": HALT_DD_PCT, "flatten_dd_pct": FLATTEN_DD_PCT, "sides": list(SIDES), "sources": SOURCES,
                  "verdict": {"legs": VERDICT_LEGS, "days": VERDICT_DAYS, "promote_usd_day": PROMOTE_USD_DAY, "retire_legs": RETIRE_LEGS},
                  "risk_usd": round(SIZE * RISK_PCT / 100, 2), "notional_cap_usd": round(SIZE * NOTIONAL_CAP_PCT / 100, 2)},
        "open": [{"id": t["id"], "symbol": t["symbol"], "direction": t["direction"], "source": t.get("source"), "notional": t.get("notional_usd"),
                  "risk_usd": t.get("risk_usd"), "entry": t["entry_price"], "stop": t.get("stop_loss"), "pnl_usd": t.get("pnl_usd"), "opened_at": t.get("opened_at"),
                  "bound": (t.get("sizing_cap") or {}).get("bound")} for t in led["open"]],
        "closed_n": len(closed), "closed_pnl": round(sum(t.get("pnl_usd") or 0 for t in closed), 2), "wins": sum(1 for t in closed if (t.get("pnl_usd") or 0) > 0),
        "by_source": by_source,
        "recent": [{"symbol": t["symbol"], "direction": t["direction"], "source": t.get("source"), "pnl_usd": t.get("pnl_usd"), "risk_usd": t.get("risk_usd"),
                    "close_reason": t.get("close_reason"), "closed_at": t.get("closed_at")} for t in closed[-15:]][::-1],
        "log": (kv.get_sync(_keys(book)[1]) or [])[-60:][::-1],
    }


def config() -> dict:
    return status()["rules"]
