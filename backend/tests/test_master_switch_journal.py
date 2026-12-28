"""2026-12-28: the master pause, close-all, the daily P&L calendar and the journal."""
import asyncio
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from experiments import books
from trading import book_switches, journal, master_switch, monitor, overview
from trading.paper_trader import PaperWallet

UTC = dt.timezone.utc


@pytest.fixture
def client():
    import main
    return TestClient(main.app)


def _ts(s: str) -> float:
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp()


def _row(system, symbol, pnl, closed, opened=None, status="closed", direction="short", reason="trailing_stop"):
    return {"id": f"{system}-{symbol}-{closed}", "system": system, "symbol": symbol, "direction": direction, "status": status,
            "opened_ts": _ts(opened or closed) - 3600, "closed_ts": None if status == "open" else _ts(closed), "hold_min": 60,
            "entry_price": 1.0, "exit_price": 1.0, "risk_usd": 100.0, "net_pnl": pnl, "fees": 1.0, "r": pnl / 100,
            "exit_reason": None if status == "open" else reason, "lane": None}


@pytest.fixture
def ledger(monkeypatch):
    rows = [
        _row("auto", "ETHUSDT", 120.0, "2026-12-02 10:00"), _row("auto", "SOLUSDT", -40.0, "2026-12-02 23:59"),
        _row("prop", "BTCUSDT", 30.0, "2026-12-02 12:00", direction="long"),
        _row("auto", "ENAUSDT", -200.0, "2026-12-04 00:00", reason="stop_loss"),
        _row("auto", "HYPEUSDT", -50.0, "2026-12-04 05:00", reason="stop_loss"),
        _row("auto", "TAOUSDT", 10.0, "2026-12-04 06:00"),
        _row("auto", "WLDUSDT", 5.0, "2026-11-30 06:00"),
        _row("scalper", "BTCUSDT", 999.0, "2026-12-02 06:00"),                       # retired: left out unless asked
        _row("auto", "PUMPUSDT", -15.0, "2026-12-04 07:00", status="open"),           # open: not in a day's figure
    ]
    monkeypatch.setattr(overview, "all_rows", lambda: (rows, {}))
    return rows


def test_calendar_puts_each_trade_on_the_utc_day_it_closed(ledger):
    c = journal.calendar("2026-12", now=_ts("2026-12-28 12:00"))
    assert c["month"] == "2026-12" and len(c["days"]) == 31 and c["weekday_of_first"] == 1      # 2026-12-01 is a Tuesday
    assert c["prev"] == "2026-11" and c["next"] == "2027-01" and c["first_month"] == "2026-11"
    d2, d3, d4 = (c["days"][i] for i in (1, 2, 3))
    assert d2 == {"date": "2026-12-02", "net": 110.0, "trades": 3, "wins": 2, "fees": 3.0,
                  "by_system": [{"system": "prop", "net": 30.0, "trades": 1, "wins": 1}, {"system": "auto", "net": 80.0, "trades": 2, "wins": 1}]}
    assert d3["trades"] == 0 and d3["net"] == 0 and d3["by_system"] == []
    assert d4["net"] == -240.0 and d4["trades"] == 3                                               # midnight belongs to the new day; the open leg is not counted
    t = c["total"]
    assert t["net"] == -130.0 and t["trades"] == 6 and t["days_traded"] == 2 and t["days_up"] == 1
    assert t["best"] == {"date": "2026-12-02", "net": 110.0} and t["worst"] == {"date": "2026-12-04", "net": -240.0}
    assert journal.calendar("2026-12", system="prop")["total"]["net"] == 30.0
    assert journal.calendar("2026-12", include_retired=True)["days"][1]["net"] == 1109.0
    assert journal.calendar("2026-02")["total"] == {"net": 0.0, "trades": 0, "wins": 0, "fees": 0.0, "by_system": [],
                                                     "days_traded": 0, "days_up": 0, "best": None, "worst": None}
    assert journal.calendar("nonsense", now=_ts("2026-12-28 12:00"))["month"] == "2026-12"


def test_journal_days_newest_first_with_running_total_and_notes(ledger):
    j = journal.journal({"2026-12-04": "shorts into a rising tape", "2026-12-03": "sat out"}, days=3)
    assert [e["date"] for e in j["entries"]] == ["2026-12-04", "2026-12-03", "2026-12-02"] and j["more"] and j["next_before"] == "2026-12-02"
    d4, d3, d2 = j["entries"]
    assert d4["net"] == -240.0 and d4["loss_run"] == 2 and d4["note"] == "shorts into a rising tape" and d4["opened"] == 3 and d3["opened"] == 1      # the leg closed at midnight opened the evening before
    assert d4["worst"]["symbol"] == "ENAUSDT" and d4["best"]["symbol"] == "TAOUSDT"
    assert d4["exits"][0] == {"reason": "stop_loss", "trades": 2, "net": -250.0}
    assert d4["sides"] == {"long": {"trades": 0, "net": 0.0}, "short": {"trades": 3, "net": -240.0}}
    assert d3["trades"] == 0 and d3["note"] == "sat out" and d3["running_net"] == 115.0          # a note alone makes an entry
    assert d2["running_net"] == 115.0 and d4["running_net"] == -125.0
    older = journal.journal({}, days=30, before="2026-12-02")
    assert [e["date"] for e in older["entries"]] == ["2026-11-30"] and not older["more"]
    full = journal.day("2026-12-04", "x")
    assert [t["symbol"] for t in full["closed_trades"]] == ["ENAUSDT", "HYPEUSDT", "TAOUSDT"] and full["note"] == "x"
    assert not journal.valid_date("2026-13-40") and not journal.valid_date("12-04") and journal.valid_date("2026-12-04")


def test_journal_routes_and_the_note_round_trip(client, ledger):
    assert client.get("/api/trades/calendar?month=2026-12").json()["total"]["net"] == -130.0
    assert client.get("/api/trades/calendar?month=12-2026").status_code == 422
    assert client.put("/api/trades/journal/2026-12-04", json={"note": "  turned at 00:00  "}).json() == {"date": "2026-12-04", "note": "turned at 00:00"}
    assert client.get("/api/trades/journal?days=1").json()["entries"][0]["note"] == "turned at 00:00"
    assert client.get("/api/trades/journal/2026-12-04").json()["note"] == "turned at 00:00"
    assert client.put("/api/trades/journal/2026-12-04", json={"note": ""}).json()["note"] == ""
    assert client.get("/api/trades/journal/2026-12-04").json()["note"] == ""
    assert client.put("/api/trades/journal/2026-99-99", json={"note": "x"}).status_code == 400
    assert client.put("/api/trades/journal/2026-12-04", json={"note": "x" * 4001}).status_code == 422


def test_master_pause_turns_off_what_was_on_and_resume_restores_only_those(client):
    asyncio.run(book_switches.set_enabled("main", False))            # off before the pause: must stay off after the resume
    try:
        before = client.get("/api/books/master").json()
        assert not before["paused"] and before["on"] >= 1
        s = client.post("/api/books/master/pause", json={"paused": True}).json()
        assert s["paused"] and s["on"] == 0 and "auto" in s["books"] and "main" not in s["books"]
        assert not book_switches.enabled("auto") and not book_switches.enabled("main")
        again = client.post("/api/books/master/pause", json={"paused": True}).json()
        assert again["books"] == s["books"] and again["at"] == s["at"]            # a second press keeps the first list
        r = client.post("/api/books/master/pause", json={"paused": False}).json()
        assert not r["paused"] and r["books"] == [] and r["on"] == before["on"]
        assert book_switches.enabled("auto") and not book_switches.enabled("main")
    finally:
        asyncio.run(master_switch.resume_all())
        asyncio.run(book_switches.set_enabled("main", True))


def test_close_all_needs_the_phrase_then_closes_every_paper_position_and_pauses(client, tmp_path, monkeypatch):
    w = PaperWallet(str(tmp_path / "c.db"), label="copy_trading")
    w.reset_portfolio(50_000)
    monkeypatch.setattr(books, "WALLETS", {**books.WALLETS, "copy_trading": w})

    async def price(symbol):
        return 3.10
    monkeypatch.setattr(monitor, "live_price", price)
    kw = dict(direction="short", stop_loss=3.3124, take_profit_1=1.6, take_profit_2=1.3, notional_usd=5000, timeframe="copy", leverage=5,
              extra={"strategy": "copy_trading", "exit_policy": "manual", "shadows": False, "leader_id": "0xabc", "leader": "x"})
    a = w.open_trade(symbol="NEARUSDT", entry_price=3.184, **kw)
    b = w.open_trade(symbol="SUIUSDT", entry_price=3.20, **kw)
    rows = [{"id": a["id"], "system": "copy_trading", "symbol": "NEARUSDT", "status": "open"},
            {"id": b["id"], "system": "copy_trading", "symbol": "SUIUSDT", "status": "open"},
            {"id": "x1", "system": "auto_live", "symbol": "BTCUSDT", "status": "open"},
            {"id": "x2", "system": "carry", "symbol": "ETHUSDT", "status": "open"},
            {"id": "x3", "system": "copy_trading", "symbol": "OLDUSDT", "status": "closed"}]
    monkeypatch.setattr(overview, "all_rows", lambda: (rows, {}))
    try:
        assert client.post("/api/books/master/close-all", json={"confirm": "close"}).status_code == 400
        assert len(w.get_portfolio()["open_trades"]) == 2                          # nothing happened without the phrase
        r = client.post("/api/books/master/close-all", json={"confirm": "CLOSE ALL"}).json()
        assert sorted(c["symbol"] for c in r["closed"]) == ["NEARUSDT", "SUIUSDT"] and all(c["system"] == "copy_trading" for c in r["closed"])
        assert abs(r["net"] - sum(c["pnl_usd"] for c in r["closed"])) < 0.01
        assert {s["system"] for s in r["skipped"]} == {"auto_live", "carry"} and "Live tab" in next(s["why"] for s in r["skipped"] if s["system"] == "auto_live")
        assert w.get_portfolio()["open_trades"] == [] and {t["close_reason"] for t in w.all_trades()["closed"]} == {"manual"}
        assert r["master"]["paused"] and r["master"]["on"] == 0                    # nothing re-opens behind the close
    finally:
        asyncio.run(master_switch.resume_all())
