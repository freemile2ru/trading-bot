"""The Books tab: every trading book with its on/off switch."""

import asyncio

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from trading import book_switches, master_switch

router = APIRouter(prefix="/books", tags=["books"])


class Switch(BaseModel):
    enabled: bool


@router.get("")
async def books(ledger: str = Query("both", pattern="^(both|paper|live)$")):
    return await asyncio.to_thread(book_switches.catalog, ledger)


class MasterPause(BaseModel):
    paused: bool


class CloseAll(BaseModel):
    confirm: str
    pause: bool = True


CLOSE_ALL_PHRASE = "CLOSE ALL"


@router.get("/master")
async def master():
    """The master pause's state (trading/master_switch.py)."""
    return await asyncio.to_thread(master_switch.state)


@router.post("/master/pause")
async def master_pause(req: MasterPause):
    """Pause every book's NEW entries in one go, or turn back on the ones the pause turned off."""
    return await (master_switch.pause_all() if req.paused else master_switch.resume_all())


@router.post("/master/close-all")
async def master_close_all(req: CloseAll):
    """Close every open paper position in every book at the live price, each through the close the Trades tab uses for
    one position. Pauses every book first unless told not to, so nothing re-opens behind it. Live ledgers are never
    touched here (the Live tab has its own kill switch) and pair books keep their own ledgers: both come back as skipped."""
    if req.confirm.strip() != CLOSE_ALL_PHRASE:
        raise HTTPException(400, f'type "{CLOSE_ALL_PHRASE}" to confirm')
    from api import positions_routes
    from trading import overview
    state = await master_switch.pause_all() if req.pause else await asyncio.to_thread(master_switch.state)
    rows, _ = await asyncio.to_thread(overview.all_rows)
    closed, skipped = [], []
    for r in [r for r in rows if r.get("status") == "open"]:
        system, tid = r["system"], r["id"]
        if system.endswith("_live"):
            skipped.append({"system": system, "symbol": r["symbol"], "why": "a live position — use the Live tab's kill switch"})
            continue
        try:
            done = await positions_routes.close(system, tid)
            closed.append({"system": system, "symbol": done["symbol"], "direction": done["direction"], "pnl_usd": done["pnl_usd"]})
        except HTTPException as e:
            skipped.append({"system": system, "symbol": r["symbol"], "why": str(e.detail)})
    return {"closed": closed, "skipped": skipped, "net": round(sum(c["pnl_usd"] or 0.0 for c in closed), 2), "master": state}


@router.post("/{name}")
async def switch(name: str, req: Switch):
    """Turn a book's NEW entries on or off. Open positions are still managed either way."""
    try:
        await book_switches.set_enabled(name, req.enabled)
    except KeyError:
        raise HTTPException(404, f"no book called {name}")
    except PermissionError as e:
        raise HTTPException(409, f"{name} can't be switched here: {e}")
    return next(b for b in (await asyncio.to_thread(book_switches.catalog))["books"] if b["name"] == name)
