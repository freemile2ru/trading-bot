"""Ops: the data watchdog's status (the app's "market data stopped" banner)."""

import asyncio

from fastapi import APIRouter, Header, HTTPException, Query

from ops import watchdog

router = APIRouter(prefix="/ops", tags=["ops"])


@router.get("/watchdog")
async def status():
    return watchdog.status()


@router.get("/review-export")
async def review_export_(days: int = Query(2, ge=1, le=120), x_review_token: str | None = Header(None)):
    """The daily review's read-only export (ops/review_export.py): trades, book metrics, watchdog. Token, not the site password."""
    from ops import review_export
    if not await asyncio.to_thread(review_export.allowed, x_review_token):
        raise HTTPException(404, "Not Found")
    return await asyncio.to_thread(review_export.export, days)


@router.get("/market")
async def market_state():
    """BTC trend, volatility and activity (quiet / normal / volatile) right now — the header's market chip."""
    from trading import regime
    return await regime.current() or {}


@router.get("/calendar")
async def calendar_status():
    """Upcoming FOMC/CPI releases and stock-perp earnings, and whether a blackout is on (the header chip)."""
    from ops import calendar
    return calendar.status()


@router.get("/calendar/page")
async def calendar_page():
    """The Calendar tab: every upcoming release with its rule, BTC's reaction to recent ones, and the near-event trade split."""
    from ops import calendar
    return await calendar.page()
