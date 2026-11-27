"""The daily review's read-only data export (2026-11-27).

The user, leaving for a month: "create a cron or something efficient that reviews the trades data on a daily basis".
One of the two reviewers runs in Anthropic's cloud and can reach neither this machine nor the instance, and the
repository is public, so the trades cannot travel through git. This is the one door it reads through:

  GET /api/ops/review-export?days=N     header X-Review-Token: <token>

It returns what the Trades page shows (every book's open trades and the closed ones of the last N days), each book's
metrics and the watchdog's state. It changes nothing. The Caddy password does not cover this one path (deploy/Caddyfile);
the token does. The token is made by the app on first use and kept in the app's own store — read it on the instance with

  docker compose exec -T backend python -c "from ops import review_export as r; print(r.token())"

and replace it by deleting the key (review_export.rotate()). A wrong or missing token gets a 404, as if the path were not there.
"""
from __future__ import annotations

import hmac
import secrets
import time

from storage import state as kv

_KEY = kv.key("ops", "review_export", "token")          # "state:ops:" is shared across tenants: one token for the instance
MAX_DAYS = 120


def token() -> str:
    t = kv.get_sync(_KEY)
    if not t:
        t = secrets.token_urlsafe(32)
        kv.set_sync(_KEY, t)
    return t


def rotate() -> str:
    kv.delete_sync(_KEY)
    return token()


def allowed(given: str | None) -> bool:
    return bool(given) and hmac.compare_digest(given.encode(), token().encode())


def export(days: int = 2, now: float | None = None) -> dict:
    """Open trades, the closed trades of the last `days` days, each book's metrics and the data watchdog's state."""
    from ops import watchdog
    from trading import overview
    now = now or time.time()
    days = max(1, min(int(days), MAX_DAYS))
    since = now - days * 86400
    rows, _ = overview.all_rows()
    keep = [r for r in rows if r.get("status") == "open" or (r.get("closed_ts") or 0) >= since]
    out: dict = {"as_of": now, "days": days, "trades": keep, "total_rows": len(rows)}
    for name, fn in (("portfolio", overview.portfolio), ("watchdog", watchdog.status)):
        try:
            out[name] = fn()
        except Exception as e:                                   # the trades are the point; a broken summary must not hide them
            out[name] = {"error": str(e)}
    return out
