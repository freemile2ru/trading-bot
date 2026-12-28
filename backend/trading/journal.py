"""The trading journal and the daily P&L calendar (2026-12-28).

The user's list of 2026-12-28: "Create a journal tab that logs and displays daily trading journal", "Calendar that
keeps track of daily PNL and option to click and expand to view breakdown by system" and "Add a calendar feature that
reflects PNLs from each days (returns) in the trade tab".

Both read the same rows the Trades tab shows (trading/overview.all_rows) and change nothing. A day is a UTC day and a
trade belongs to the day it CLOSED on, so a day's figure is the realised, net-of-costs P&L booked that day: the same
number the closed-trades table sums to for that date range. Open positions are not in a day's figure.

  calendar(month)   every day of the month: net, trades, wins and the split by system; the month's totals.
  journal(days)     the last days with any activity, newest first: what closed and opened, by system and by exit,
                    the best and worst trade, the running total, and the note written for that day.
  day(date)         one day in full, with its trades.

The note is the only thing stored (one text per day, per tenant). Retired and signal books are left out unless asked
for, as on the Trades tab.
"""
from __future__ import annotations

import calendar as _cal
import datetime as dt
import re

from storage import state as kv
from trading import overview

UTC = dt.timezone.utc
NOTES_KEY = kv.key("journal", "notes")
NOTE_MAX = 4000
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH = re.compile(r"^\d{4}-\d{2}$")


def _day(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d")


def _bounds(date: str) -> tuple[float, float]:
    d = dt.datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
    return d.timestamp(), (d + dt.timedelta(days=1)).timestamp()


def valid_date(date: str) -> bool:
    if not _DATE.match(date or ""):
        return False
    try:
        dt.datetime.strptime(date, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _rows(system: str | None = None, mode: str | None = None, include_retired: bool = False) -> list[dict]:
    rows, _ = overview.all_rows()
    asked = system in overview.STANDALONE_SYSTEMS
    f = {"system": system, "mode": mode, "include_retired": include_retired}
    return [r for r in rows if overview.matches(r, f)
            and (include_retired or r["system"] not in overview.STANDALONE_SYSTEMS or asked)]


def _summary(closed: list[dict]) -> dict:
    net = sum(r["net_pnl"] or 0.0 for r in closed)
    by: dict[str, dict] = {}
    for r in closed:
        s = by.setdefault(r["system"], {"system": r["system"], "net": 0.0, "trades": 0, "wins": 0})
        s["net"] += r["net_pnl"] or 0.0
        s["trades"] += 1
        s["wins"] += (r["net_pnl"] or 0) > 0
    for s in by.values():
        s["net"] = round(s["net"], 2)
    return {"net": round(net, 2), "trades": len(closed), "wins": sum(1 for r in closed if (r["net_pnl"] or 0) > 0),
            "fees": round(sum(r.get("fees") or 0.0 for r in closed), 2),
            "by_system": sorted(by.values(), key=lambda s: s["net"])}


def calendar(month: str | None = None, system: str | None = None, mode: str | None = None,
             include_retired: bool = False, now: float | None = None) -> dict:
    """Each UTC day of `month` (YYYY-MM, default the current one) with its realised net P&L and the split by system."""
    today = dt.datetime.fromtimestamp(now, UTC) if now else dt.datetime.now(UTC)
    if not month or not _MONTH.match(month):
        month = today.strftime("%Y-%m")
    y, m = int(month[:4]), int(month[5:])
    if not 1 <= m <= 12:
        y, m, month = today.year, today.month, today.strftime("%Y-%m")
    start = dt.datetime(y, m, 1, tzinfo=UTC)
    n_days = _cal.monthrange(y, m)[1]
    end = start + dt.timedelta(days=n_days)
    per: dict[str, list[dict]] = {}
    first = None
    for r in _rows(system, mode, include_retired):
        c = r.get("closed_ts")
        if r["status"] != "closed" or not c:
            continue
        first = c if first is None else min(first, c)
        if start.timestamp() <= c < end.timestamp():
            per.setdefault(_day(c), []).append(r)
    days = []
    for i in range(n_days):
        date = (start + dt.timedelta(days=i)).strftime("%Y-%m-%d")
        days.append({"date": date, **_summary(per.get(date, []))})
    traded = [d for d in days if d["trades"]]
    pick = lambda d: d and {"date": d["date"], "net": d["net"]}
    return {
        "month": month, "weekday_of_first": start.weekday(),       # 0 = Monday
        "prev": (start - dt.timedelta(days=1)).strftime("%Y-%m"), "next": end.strftime("%Y-%m"),
        "today": today.strftime("%Y-%m-%d"), "first_month": _day(first)[:7] if first else None,
        "days": days,
        "total": {**_summary([r for rs in per.values() for r in rs]),
                  "days_traded": len(traded), "days_up": sum(1 for d in traded if d["net"] > 0),
                  "best": pick(max(traded, key=lambda d: d["net"], default=None)),
                  "worst": pick(min(traded, key=lambda d: d["net"], default=None))},
    }


def _trade(r: dict) -> dict:
    return {k: r.get(k) for k in ("id", "system", "symbol", "direction", "opened_ts", "closed_ts", "hold_min", "entry_price",
                                  "exit_price", "risk_usd", "net_pnl", "r", "exit_reason", "lane")}


def _entry(date: str, closed: list[dict], opened: list[dict], note: str | None, full: bool = False) -> dict:
    s = _summary(closed)
    exits: dict[str, dict] = {}
    for r in closed:
        e = exits.setdefault(r["exit_reason"] or "other", {"reason": r["exit_reason"] or "other", "trades": 0, "net": 0.0})
        e["trades"] += 1
        e["net"] = round(e["net"] + (r["net_pnl"] or 0.0), 2)
    ranked = sorted(closed, key=lambda r: r["net_pnl"] or 0.0)
    sides = {d: {"trades": sum(1 for r in closed if r["direction"] == d),
                 "net": round(sum(r["net_pnl"] or 0.0 for r in closed if r["direction"] == d), 2)} for d in ("long", "short")}
    # The longest run of losses in the order the trades closed: the day's "it turned" marker.
    run = worst_run = 0
    for r in sorted(closed, key=lambda r: r["closed_ts"]):
        run = run + 1 if (r["net_pnl"] or 0) <= 0 else 0
        worst_run = max(worst_run, run)
    out = {"date": date, **s, "opened": len(opened), "sides": sides,
           "exits": sorted(exits.values(), key=lambda e: e["net"]),
           "best": _trade(ranked[-1]) if ranked and (ranked[-1]["net_pnl"] or 0) > 0 else None,
           "worst": _trade(ranked[0]) if ranked and (ranked[0]["net_pnl"] or 0) < 0 else None,
           "loss_run": worst_run, "note": note or ""}
    if full:
        out["closed_trades"] = [_trade(r) for r in sorted(closed, key=lambda r: r["closed_ts"])]
        out["opened_trades"] = [_trade(r) for r in sorted(opened, key=lambda r: r["opened_ts"] or 0)]
    return out


def _group(rows: list[dict]) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    closed: dict[str, list[dict]] = {}
    opened: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("opened_ts"):
            opened.setdefault(_day(r["opened_ts"]), []).append(r)
        if r["status"] == "closed" and r.get("closed_ts"):
            closed.setdefault(_day(r["closed_ts"]), []).append(r)
    return closed, opened


def journal(notes: dict, days: int = 30, before: str | None = None, system: str | None = None, mode: str | None = None,
            include_retired: bool = False) -> dict:
    """The last `days` days that had a trade open or close (or carry a note), newest first, older than `before` if given."""
    closed, opened = _group(_rows(system, mode, include_retired))
    dates = sorted(set(closed) | set(opened) | {d for d, n in notes.items() if n and valid_date(d)}, reverse=True)
    if before and valid_date(before):
        dates = [d for d in dates if d < before]
    page = dates[:max(1, min(int(days), 120))]
    entries = [_entry(d, closed.get(d, []), opened.get(d, []), notes.get(d)) for d in page]
    # The running total to the end of each day, over everything shown by these filters.
    total_to: dict[str, float] = {}
    acc = 0.0
    for d in sorted(closed):
        acc += sum(r["net_pnl"] or 0.0 for r in closed[d])
        total_to[d] = acc
    last = 0.0
    running = {}
    for d in sorted(set(dates)):
        last = total_to.get(d, last)
        running[d] = round(last, 2)
    for e in entries:
        e["running_net"] = running.get(e["date"], 0.0)
    return {"entries": entries, "more": len(dates) > len(page), "next_before": page[-1] if len(dates) > len(page) else None}


def day(date: str, note: str | None, system: str | None = None, mode: str | None = None, include_retired: bool = False) -> dict:
    lo, hi = _bounds(date)
    rows = _rows(system, mode, include_retired)
    closed = [r for r in rows if r["status"] == "closed" and r.get("closed_ts") and lo <= r["closed_ts"] < hi]
    opened = [r for r in rows if r.get("opened_ts") and lo <= r["opened_ts"] < hi]
    return _entry(date, closed, opened, note, full=True)


async def notes() -> dict:
    return await kv.hgetall(NOTES_KEY)


async def set_note(date: str, text: str) -> str:
    text = (text or "").strip()[:NOTE_MAX]
    if text:
        await kv.hset(NOTES_KEY, date, text)
    else:
        await kv.hdel(NOTES_KEY, date)
    return text
