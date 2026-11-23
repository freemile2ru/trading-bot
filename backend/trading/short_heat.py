"""The shared short heat — one limit on open short risk across the books that take the same shorts (2026-11-23).

The reversal lane's picks are handed to three other books before the lane sizes its own legs: the prop book, the
composite and the index leg. They are side-by-side expressions of one signal, and every coin in them is an alt with the
same beta, so a slot is one bet held four times. On 2026-11-23 08:00 UTC the four books together had about $4,900 at
their stops, all short, into a rebound: the 11-21 → 11-23 loss of about $2,800 was that one bet, multiplied. The daily
risk budget (trading/risk_budget.py) counts only the lane's share of it; the mirrors sat on top, uncounted.

The rule (the user's choice of three, 2026-11-23: "Shared risk cap"):
  heat        the dollars the open crypto shorts of BOOKS would lose at their current stops, summed across the books
              (a stop already past entry counts as zero; the composite's stock-copy shorts are not this bet and are left out)
  cap         CAP_PCT of the base ledger's equity (the autotrader's $50k → $2,500 at 5%)
  a new short opens only if heat + its own risk fits inside cap × LIMIT[book]. The promoted books (auto, prop) may use the
              whole cap; the experiments (composite, the index leg) stop at 60% of it, so a measuring book never takes
              the room the promoted one would have used. A leg that does not fit is skipped, not cut, and written down.
What this costs: the composite and the index leg take fewer legs while the cap is full, so their 40-leg verdicts arrive
later, and the composite's record is no longer "every short the sources open". SHORT_HEAT_PCT=0 turns it off.
Not capped: longs, hedges, the autotrader's TA entries (counted in the heat once open), the copy books (the leader's
decision), the burst books and weekly_rs (their own small wallets), composite_wide (a measurement beside the composite).
"""
from __future__ import annotations

import logging
import os
import time

from storage import state as kv

logger = logging.getLogger("trading.short_heat")

CAP_PCT = float(os.getenv("SHORT_HEAT_PCT", "5"))
BOOKS = ("auto", "prop", "composite", "reversal_index")
LIMIT = {"auto": 1.0, "prop": 1.0, "composite": 0.6, "reversal_index": 0.6}
KEEP = 200
SKIP_KEY = kv.key("short_heat", "skipped")


def _wallet(book: str):
    from trading import risk_budget
    return risk_budget._wallet(book)


def leg_risk(t: dict) -> float:
    """What an open short loses at its current stop, in dollars (0 once the stop is at or through the entry)."""
    entry, stop = float(t.get("entry_price") or 0.0), float(t.get("stop_loss") or 0.0)
    if entry <= 0 or stop <= entry:
        return 0.0
    return float(t.get("notional_usd") or 0.0) * (stop / entry - 1)


def counts(t: dict) -> bool:
    return t.get("direction") == "short" and t.get("source") != "copy_stocks"


def heat() -> dict[str, float]:
    """Open short risk at the stop, by book."""
    out: dict[str, float] = {}
    for book in BOOKS:
        w = _wallet(book)
        if w is None:
            continue
        total = sum(leg_risk(t) for t in w.get_portfolio(closed_limit=1, history_limit=1)["open_trades"] if counts(t))
        if total:
            out[book] = round(total, 2)
    return out


def cap_usd() -> float:
    from trading import risk_budget
    return risk_budget.base_equity() * CAP_PCT / 100


def room(book: str, symbol: str, risk_usd: float, now: float | None = None) -> str | None:
    """Why a new short of `risk_usd` at its stop may not open in `book` now, or None. A refusal is written down. The cap
    never blocks a leg it cannot measure."""
    if CAP_PCT <= 0 or book not in LIMIT:
        return None
    try:
        held, cap = heat(), cap_usd()
    except Exception as e:
        logger.warning("short heat unavailable (%s): %s %s not capped", e, book, symbol)
        return None
    if cap <= 0:
        return None
    total, limit = sum(held.values()), cap * LIMIT[book]
    if total + risk_usd <= limit:
        return None
    who = ", ".join(f"{b} ${v:,.0f}" for b, v in held.items()) or "nothing"
    why = (f"shared short heat: ${total:,.0f} already at the stops ({who}) + ${risk_usd:,.0f} > ${limit:,.0f}"
           + (f" ({LIMIT[book]:.0%} of the ${cap:,.0f} cap for an experiment book)" if LIMIT[book] < 1 else f" ({CAP_PCT:g}% of the base ledger)"))
    try:
        rows = kv.get_sync(SKIP_KEY) or []
        kv.set_sync(SKIP_KEY, (rows + [{"ts": now or time.time(), "book": book, "symbol": symbol, "risk_usd": round(risk_usd, 2),
                                         "heat_usd": round(total, 2), "limit_usd": round(limit, 2)}])[-KEEP:])
    except Exception as e:
        logger.warning("short heat skip not recorded: %s", e)
    return why


def report() -> dict:
    held, cap = heat(), cap_usd()
    skipped = kv.get_sync(SKIP_KEY) or []
    return {"on": CAP_PCT > 0, "cap_pct": CAP_PCT, "cap_usd": round(cap, 2), "heat_usd": round(sum(held.values()), 2), "by_book": held,
            "limits_usd": {b: round(cap * x, 2) for b, x in LIMIT.items()}, "skipped": len(skipped), "recent": skipped[-15:][::-1]}
