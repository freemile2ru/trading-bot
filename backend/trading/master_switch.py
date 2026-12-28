"""One switch over every book (2026-12-28).

The user's list of 2026-12-28: "A pause kill switch for all systems" and "Kill switch for all open trades". Until now
there was a switch per book (trading/book_switches.py), a pause on the autotrader, "close all" per experiment book and
a kill switch for live orders only (live/control.py): to stop everything took one click per book.

  pause_all()    turns every book that is on and can be switched to "no new entries" and remembers which ones it
                 turned off. Open positions keep being managed (stops, targets, trailing), as with a single switch.
  resume_all()   turns back on exactly the books pause_all() turned off: a book that was already off before the
                 pause stays off.

Closing every open trade is the other half and lives with the routes (api/books_routes.py): it goes through the same
close the Trades tab uses for one position, so each book books it the way it always does. It never touches a live
ledger: real positions are closed from the Live tab's own kill switch.

State sits beside the book switches, so it is per tenant: a subscriber pauses their own books.
"""
from __future__ import annotations

import time

from storage import state as kv
from trading import book_switches

_KEY = kv.key("book", "master_pause")


def state() -> dict:
    """Whether the master pause is on, when it was set and which books it turned off."""
    s = kv.get_sync(_KEY) or {}
    switchable = [b["name"] for b in book_switches.BOOKS if book_switches.unavailable(b["name"]) is None]
    return {"paused": bool(s), "at": s.get("at"), "books": s.get("books", []),
            "on": sum(1 for n in switchable if book_switches.enabled(n)), "switchable": len(switchable)}


async def pause_all() -> dict:
    """No new entries in any book. Returns the state; calling it twice keeps the first list of books."""
    turned_off = []
    for b in book_switches.BOOKS:
        name = b["name"]
        if book_switches.unavailable(name) is not None or not book_switches.enabled(name):
            continue
        await book_switches.set_enabled(name, False)
        turned_off.append(name)
    before = kv.get_sync(_KEY) or {}
    kv.set_sync(_KEY, {"at": before.get("at") or time.time(), "books": list(dict.fromkeys(before.get("books", []) + turned_off))})
    return state()


async def resume_all() -> dict:
    """Turn back on the books the master pause turned off (and only those)."""
    s = kv.get_sync(_KEY) or {}
    for name in s.get("books", []):
        if book_switches.unavailable(name) is None:
            await book_switches.set_enabled(name, True)
    kv.delete_sync(_KEY)
    return state()
