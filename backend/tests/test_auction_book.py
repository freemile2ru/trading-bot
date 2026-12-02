"""The auction book: one closed bar at a time — accept, confirm, gate, enter, exit through the level."""
import asyncio
import sys
import os

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_auction_levels import _bars                       # noqa: E402

from experiments import auction, books                      # noqa: E402
from storage import state as kv                             # noqa: E402
from trading import auction_levels as AL, book_switches, monitor                  # noqa: E402
from trading.paper_trader import PaperWallet                # noqa: E402


@pytest.fixture
def book(tmp_path, monkeypatch):
    w = PaperWallet(str(tmp_path / "a.db"), label="auction", initial_balance=1_000)
    monkeypatch.setitem(books.WALLETS, "auction", w)
    monkeypatch.setattr(books, "ENABLED", True)
    monkeypatch.setattr(book_switches, "enabled", lambda name: True)
    monkeypatch.setattr(auction, "SYMBOLS", ("TESTUSDT",))
    monkeypatch.setattr(auction, "VARIANT", {"min_target_bps": 0, "min_grade": 0, "entry": "next_open", "target_mode": "next"})
    monkeypatch.setattr(auction, "gates", lambda sym, now: None)
    kv.delete_sync(auction._k("state", "TESTUSDT"), auction._k("log"))
    prices = {"px": 101.3}

    async def price(sym):
        return prices["px"]
    monkeypatch.setattr(monitor, "live_price", price)
    return w, prices


def _frame():
    pre = [99.0 + i / 575 for i in range(576)]
    day1 = [100 + i / 90 for i in range(90)]
    night = [98.5 + 2.5 * i / 197 for i in range(198)]
    day2 = [101.0, 101.05, 101.2, 101.3, 101.5, 101.9, 102.3, 102.8, 103.4, 104.0, 104.5, 104.8, 105.0]
    return _bars(pre + day1 + night + day2)


def test_the_book_walks_accept_confirm_enter_and_exits_through_the_level(book):
    w, prices = book
    df = _frame()
    k = len(df) - 13                                           # day 2 starts here (09:30 ET)
    now = float(df.index[k + 2].timestamp()) + 300            # right after the 101.2 bar closes
    ev = asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))
    assert ev and ev["event"] == "accepted" and ev["direction"] == "long" and ev["level_name"] in ("PDH", "ONH")
    ev = asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 4], now + 300))         # 101.3 holds above the level
    assert ev and ev["event"] == "confirmed" and 0 <= ev["grade"] <= 8
    ev = asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 600))         # entry at the live price
    assert ev and ev["event"] == "opened"
    t = w.get_portfolio()["open_trades"][0]
    assert t["symbol"] == "TESTUSDT" and t["direction"] == "long" and t["entry_price"] == pytest.approx(101.3, rel=1e-3)
    assert t["stop_loss"] < t["entry_price"] < t["take_profit_1"] == t["take_profit_2"] and t["expires_at"]
    assert t["notional_usd"] <= 1_000 * auction.MAX_GROSS and t["level_name"] in ("PDH", "ONH")
    # the same bar again: nothing (already decided)
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 601)) is None
    # a later close back through the level: the book closes it
    back = df.iloc[:k + 6].copy()
    back.iloc[-1, back.columns.get_loc("close")] = 100.5
    prices["px"] = 100.5
    ev = asyncio.run(auction.step("TESTUSDT", back, now + 900))
    assert ev and ev["event"] == "exit_through_level" and w.get_portfolio()["open_trades"] == []
    assert w.all_trades()["closed"][0]["close_reason"] == "exit_through_level"
    assert [e["event"] for e in auction.status()["log"]][0] == "opened"


def test_calendar_gate_blocks_the_entry(book, monkeypatch):
    w, prices = book
    monkeypatch.setattr(auction, "gates", lambda sym, now: "macro blackout: FOMC in 1.0h")
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 4], now + 300))
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 600)) is None
    assert w.get_portfolio()["open_trades"] == []
    assert auction.status()["log"][0]["event"] == "gated" and "FOMC" in auction.status()["log"][0]["why"]


def test_tick_only_acts_in_the_session_window():
    # a Saturday afternoon in New York: nothing happens, no feeds are called
    sat = pd.Timestamp("2026-06-06 14:00", tz="America/New_York").timestamp()
    assert asyncio.run(auction.tick(sat)) == []


def test_snapshot_shows_levels_context_grades_and_the_book(book, monkeypatch):
    w, prices = book
    df = _frame()

    async def fake_bars(sym, now):
        return df
    monkeypatch.setattr(auction, "bars", fake_bars)
    auction._snap_cache.update(at=0.0, data=None)
    snap = asyncio.run(auction.snapshot(float(df.index[-1].timestamp()) + 300))
    inst = snap["instruments"][0]
    assert inst["symbol"] == "TESTUSDT" and inst["price"] == 105.0 and inst["in_session"]
    names = {l["name"] for l in inst["levels"]}
    assert {"PDH", "PDL", "ONH", "ONL"} <= names and all("bps" in l for l in inst["levels"])
    assert inst["levels"] == sorted(inst["levels"], key=lambda l: -l["price"])
    assert 0 <= inst["grade_long"]["score"] <= 8 and isinstance(inst["grade_long"]["stand_down"], bool)
    assert inst["next_above"]["price"] > inst["price"] > inst["next_below"]["price"]
    assert snap["book"]["equity"] == 1_000 and snap["verdict"]["status"] == "collecting" and snap["config"]["symbols"] == ["TESTUSDT"]
    assert asyncio.run(auction.snapshot(float(df.index[-1].timestamp()) + 301)) is snap            # cached for a minute


def test_chart_returns_bars_levels_lines_signals_and_trades(book, monkeypatch):
    w, prices = book
    df = _frame()

    async def fake_bars(sym, now):
        return df
    monkeypatch.setattr(auction, "bars", fake_bars)
    out = asyncio.run(auction.chart("TESTUSDT", 400, float(df.index[-1].timestamp()) + 300))      # a window that reaches back past day 2's open
    assert len(out["bars"]) == 400 and set(out["bars"][0]) == {"t", "o", "h", "l", "c", "v", "session"}
    assert len(out["lines"]["vwap"]) == 400 and len(out["levels"]["PDH"]) == 400
    assert any(v is not None for v in out["levels"]["PDH"]) and {"PDH", "PDL", "ONH", "ONL"} <= {l["name"] for l in out["current_levels"]}
    kinds = {e["kind"] for e in out["study_events"]}
    assert {"accept", "confirm", "entry"} <= kinds                       # the synthetic day's acceptance shows up as the study's signal
    assert out["trades"] == []


def test_stock_perps_trade_the_cash_session_and_tag_the_entry_slot(book):
    """2026-11-05: the session ends at the cash close (16:00 ET, not the study's 17:00), the trade expires there, and each
    trade carries the slot it was entered in — the first hour is judged on its own."""
    from trading import auction_levels as AL
    w, prices = book
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    for n, dt in ((3, 0), (4, 300), (5, 600)):
        asyncio.run(auction.step("TESTUSDT", df.iloc[:k + n], now + dt))
    t = w.get_portfolio()["open_trades"][0]
    end = pd.Timestamp(t["expires_at"], unit="s", tz="UTC").tz_convert("America/New_York")
    assert (end.hour, end.minute) == auction.SESSION_END == (16, 0) and t["entry_slot"] == "first_hour"
    assert "16:00 ET" in t["hold_duration"]
    fr = AL.session_frame(_bars([100.0] * 120, start="2026-06-01 19:00"), session_end=auction.SESSION_END)      # 15:00 → 01:00 ET
    hm = fr["et"].dt.hour * 60 + fr["et"].dt.minute
    assert fr["in_session"][(hm >= 15 * 60) & (hm < 16 * 60)].all() and not fr["in_session"][(hm >= 16 * 60) | (hm < 9 * 60)].any()
    assert AL.session_frame(_bars([100.0] * 120, start="2026-06-01 19:00"))["in_session"][hm == 16 * 60 + 30].all()  # the study's own frame keeps 17:00


def test_nothing_is_accepted_or_entered_after_the_entry_cutoff(book, monkeypatch):
    w, prices = book
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    monkeypatch.setattr(auction, "ENTRY_CUTOFF", (9, 40))                       # the breakout bar (09:40) is at the cutoff
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now)) is None
    assert w.get_portfolio()["open_trades"] == [] and not auction._state("TESTUSDT").get("pending")
    # accepted and confirmed before the cutoff, the entry bar lands on it: gated, logged
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    monkeypatch.setattr(auction, "ENTRY_CUTOFF", (9, 50))
    for n, dt in ((3, 0), (4, 300), (5, 600)):
        asyncio.run(auction.step("TESTUSDT", df.iloc[:k + n], now + dt))
    assert w.get_portfolio()["open_trades"] == []
    assert auction.status()["log"][0]["event"] == "gated" and "entry cutoff" in auction.status()["log"][0]["why"]


def test_a_fill_that_ran_past_the_close_is_skipped_and_weekly_levels_are_not_traded(book, monkeypatch):
    w, prices = book
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    prices["px"] = 101.3 * 1.004                                                  # 40 bps above the bar's close (limit 15)
    for n, dt in ((3, 0), (4, 300), (5, 600)):
        asyncio.run(auction.step("TESTUSDT", df.iloc[:k + n], now + dt))
    assert w.get_portfolio()["open_trades"] == []
    assert auction.status()["log"][0]["event"] == "skipped" and "past the bar's close" in auction.status()["log"][0]["why"]
    # a better price than the close is fine
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    prices["px"] = 101.3 * 0.999
    for n, dt in ((3, 0), (4, 300), (5, 600)):
        asyncio.run(auction.step("TESTUSDT", df.iloc[:k + n], now + dt))
    assert len(w.get_portfolio()["open_trades"]) == 1
    # the level the frame breaks here is PDH/ONH; declared skipped, nothing is accepted
    w.close_trade_manually(w.get_portfolio()["open_trades"][0]["id"], 101.3, "test")
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    monkeypatch.setattr(auction, "SKIP_LEVELS", {"WKH", "WKL", "PDH", "ONH"})
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now)) is None
    assert "WKL" in auction.SKIP_LEVELS and "WKH" in auction.SKIP_LEVELS


def test_a_stop_inside_one_atr_and_a_chase_from_the_open_are_refused_and_ib_levels_are_not_accepted(book, monkeypatch):
    """2026-11-05: the stop must sit ≥ 1 ATR from the entry, nothing is accepted once price is > 2% from the session open the
    trade's way, and the initial-balance high/low are targets only."""
    w, prices = book
    assert {"IBH", "IBL", "WKH", "WKL"} <= auction.SKIP_LEVELS
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    # the frame's bars are ±0.05% wide, so a 14-bar ATR is tiny and the default floor passes; raise the floor and the entry is refused
    monkeypatch.setattr(auction, "MIN_STOP_ATR", 1000.0)
    for n, dt in ((3, 0), (4, 300), (5, 600)):
        asyncio.run(auction.step("TESTUSDT", df.iloc[:k + n], now + dt))
    assert w.get_portfolio()["open_trades"] == []
    assert auction.status()["log"][0]["event"] == "skipped" and "ATR away" in auction.status()["log"][0]["why"]
    monkeypatch.setattr(auction, "MIN_STOP_ATR", 1.0)
    # the breakout bar closes 0.2% above the 09:30 open: with the chase limit under that, nothing is accepted
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    monkeypatch.setattr(auction, "MAX_FROM_OPEN_PCT", 0.1)
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now)) is None
    assert not auction._state("TESTUSDT").get("pending")
    assert auction.status()["log"][0]["event"] == "skipped" and "from the open" in auction.status()["log"][0]["why"]
    monkeypatch.setattr(auction, "MAX_FROM_OPEN_PCT", 2.0)
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))["event"] == "accepted"


def test_the_forward_arrangements_score_the_days_real_bars_once(monkeypatch, book):
    # The acceptance-above-PDH tape from test_auction_levels: two quiet days, a session, an overnight, then day 2 runs up.
    pre = [99.0 + i / 575 for i in range(576)]
    day1 = [100 + i / 90 for i in range(90)]
    night = [98.5 + 2.5 * i / 197 for i in range(198)]
    day2 = [101.0, 101.05, 101.2, 101.3, 101.5, 101.9, 102.3, 102.8, 103.4, 104.0, 104.5, 104.8, 105.0] + [105.0] * 60
    df = _bars(pre + day1 + night + day2)
    monkeypatch.setattr(auction, "VARIANTS_FORWARD", {"open0": {"min_grade": 0, "min_target_bps": 0, "entry": "next_open", "target_mode": "next"},
                                                       "grade9": {"min_grade": 9, "min_target_bps": 0, "entry": "next_open", "target_mode": "next"}})
    monkeypatch.setattr(auction, "VARIANTS_SINCE", 0.0)
    kv.delete_sync(auction._k("variants"), auction._k("variants", "day", "2026-06-03"))

    async def bars(sym, now):
        return df
    monkeypatch.setattr(auction, "bars", bars)
    # Day 1 (the grind up) gives the study two longs, at ONH in the first hour and at ORBH after it; day 2's only setup is at
    # IBH, a level the book does not trade, so the gate drops it.
    day1_open = df.index[576]                                                  # 09:30 ET on day 1
    day_et = day1_open.tz_convert(auction.ET).strftime("%Y-%m-%d")
    rows = auction.variant_trades_for_day(df, "TESTUSDT", day_et)
    assert len(rows) == 2 and all(r["variant"] == "open0" for r in rows)       # grade 9 is impossible: that arrangement takes nothing
    t = rows[0]
    assert t["direction"] == "long" and t["level"] == "ONH" and t["slot"] == "first_hour" and rows[1]["slot"] == "later"
    assert t["net_pct"] == pytest.approx(t["pnl_pct"] - 2 * auction.VARIANT_COST_BPS / 100, abs=1e-6)
    day2_et = df.index[576 + 90 + 198].tz_convert(auction.ET).strftime("%Y-%m-%d")
    assert auction.variant_trades_for_day(df, "TESTUSDT", day2_et) == []       # IBH: gated
    after_close = day1_open.timestamp() + 8 * 3600                             # 17:30 ET, past the study's session end: the pass runs
    assert asyncio.run(auction.variants_pass(day1_open.timestamp() + 3600)) == 0     # in the session: not yet
    assert asyncio.run(auction.variants_pass(day1_open.timestamp() + 7 * 3600)) == 0  # 16:30 ET: the book's close, not the study's — not yet
    assert asyncio.run(auction.variants_pass(after_close)) == len(rows)
    assert asyncio.run(auction.variants_pass(after_close + 600)) == 0          # the day is scored once
    fwd = auction.variants_forward()
    assert fwd["variants"]["open0"]["trades"] == len(rows) and fwd["variants"]["open0"]["status"] == "collecting"
    assert fwd["variants"]["grade9"]["trades"] == 0 and fwd["days"] == 1


def test_the_live_rule_is_next_open_without_the_chase_gate_and_the_shadows_keep_the_retest():
    """2026-11-17: retest + the 2% chase gate took 3 trades in ten sessions; the live entry is the next open, the gate is off
    the live path (0), and the scored arrangements still carry retest, grade 6, next open and the gate under fixed keys."""
    import os
    if os.getenv("AUCTION_ENTRY") or os.getenv("AUCTION_MAX_FROM_OPEN_PCT"):
        return
    assert auction.VARIANT["entry"] == "next_open" and auction.MAX_FROM_OPEN_PCT == 0 and auction.CHASE_GATE_PCT == 2.0
    v = auction.VARIANTS_FORWARD
    assert set(v) == {"base", "grade6", "next_open", "chase_gate", "live"}
    assert v["base"]["entry"] == "retest" and v["grade6"]["entry"] == "retest" and v["grade6"]["min_grade"] == 6
    assert v["next_open"]["entry"] == "next_open" and "max_from_open_pct" not in v["next_open"]
    assert v["chase_gate"]["entry"] == "retest" and v["chase_gate"]["max_from_open_pct"] == 2.0 and v["chase_gate"]["since"] == 1794268800.0
    assert all(x.get("label") for x in v.values())


def test_a_skipped_bar_is_walked_so_the_sequence_survives_a_late_cycle(book):
    # 2026-11-27: the tick came last in a long once-a-minute chain and acted only 90 s after a bar; a late cycle dropped
    # the bar and the local book took 4 of the 27 trades its own record showed. Now the missed bars are replayed in order.
    w, prices = book
    df = _frame()
    k = len(df) - 13
    close = lambda n: float(df.index[k + n - 1].timestamp()) + 300          # when the last bar of df.iloc[:k + n] closed
    evs = asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 3], close(3) + 20))
    assert [e["event"] for e in evs] == ["accepted"]
    # the confirmation bar is never seen on time; the next cycle arrives 20 s after the ENTRY bar closed
    evs = asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 5], close(5) + 20))
    assert [e["event"] for e in evs] == ["confirmed", "opened"]
    assert len(w.get_portfolio()["open_trades"]) == 1
    assert asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 5], close(5) + 80)) == []     # the same bar: decided


def test_an_entry_bar_read_too_late_is_logged_as_missed_not_taken(book):
    w, prices = book
    df = _frame()
    k = len(df) - 13
    close = lambda n: float(df.index[k + n - 1].timestamp()) + 300
    asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 3], close(3) + 20))
    asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 4], close(4) + 20))
    assert asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 5], close(5) + auction.ENTRY_LATE_S + 30)) == []
    assert w.get_portfolio()["open_trades"] == []
    log = auction.status()["log"][0]
    assert log["event"] == "missed" and "min after it closed" in log["why"]
    # and a sequence left more than CATCH_UP_BARS behind is dropped, not entered hours later
    kv.delete_sync(auction._k("state", "TESTUSDT"))
    asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 3], close(3) + 20))
    assert auction._state("TESTUSDT")["pending"]
    asyncio.run(auction.walk("TESTUSDT", df.iloc[:k + 3 + auction.CATCH_UP_BARS + 1], close(3 + auction.CATCH_UP_BARS + 1) + 20))
    assert w.get_portfolio()["open_trades"] == []


def test_an_entry_with_the_target_already_reached_at_the_live_price_is_skipped(book, monkeypatch):
    # prod's AMD short of 2026-11-19 opened 0.19% from its target with the stop 8% away
    w, prices = book
    monkeypatch.setattr(auction, "MAX_PAST_BPS", 1e9)
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 4], now + 300))
    target = auction._state("TESTUSDT")["entering"]["target"]
    monkeypatch.setattr(auction, "VARIANT", {"min_target_bps": 50.0, "min_grade": 0, "entry": "next_open", "target_mode": "next"})
    prices["px"] = target * (1 - 0.001)                                      # 10 bps under the target
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 600)) is None
    assert w.get_portfolio()["open_trades"] == []
    assert "at the live price" in auction.status()["log"][0]["why"]


def test_the_forward_record_is_scored_while_the_book_is_paused_and_catches_up_missed_days(monkeypatch, book):
    pre = [99.0 + i / 575 for i in range(576)]
    day1 = [100 + i / 90 for i in range(90)]
    night = [98.5 + 2.5 * i / 197 for i in range(198)]
    day2 = [101.0, 101.05, 101.2, 101.3, 101.5, 101.9, 102.3, 102.8, 103.4, 104.0, 104.5, 104.8, 105.0] + [105.0] * 60
    df = _bars(pre + day1 + night + day2)
    monkeypatch.setattr(auction, "VARIANTS_FORWARD", {"open0": {"min_grade": 0, "min_target_bps": 0, "entry": "next_open", "target_mode": "next"}})
    monkeypatch.setattr(auction, "VARIANTS_SINCE", 0.0)
    day1_open = df.index[576]
    for d in range(-8, 3):
        kv.delete_sync(auction._k("variants", "day", (day1_open + pd.Timedelta(days=d)).tz_convert(auction.ET).strftime("%Y-%m-%d")))
    kv.delete_sync(auction._k("variants"))

    async def bars(sym, now):
        return df
    monkeypatch.setattr(auction, "bars", bars)
    monkeypatch.setattr(book_switches, "enabled", lambda name: False)        # paused, as on prod since 2026-11-20
    # the app was down at day 1's close: the next morning, before the session, the pass still scores day 1
    next_morning = day1_open.timestamp() + 22 * 3600
    assert asyncio.run(auction.tick(next_morning)) == []
    rows = auction._variant_rows()
    assert len(rows) == 2 and {r["day"] for r in rows} == {day1_open.tz_convert(auction.ET).strftime("%Y-%m-%d")}
    asyncio.run(auction.tick(next_morning + 60))
    assert len(auction._variant_rows()) == 2                                 # once


def test_the_us_stock_calendar_closes_holidays_and_shortens_half_days():
    from datetime import date
    from ops import calendar
    assert calendar.us_stock_session(date(2026, 11, 26)) == ("closed", "Thanksgiving")
    assert calendar.us_stock_session(date(2026, 11, 27))[0] == "early" and calendar.us_stock_session(date(2026, 12, 24))[0] == "early"
    assert calendar.us_stock_session(date(2026, 7, 3)) == ("closed", "Independence Day")          # the 4th is a Saturday
    assert calendar.us_stock_session(date(2026, 4, 3)) == ("closed", "Good Friday") and calendar.us_stock_session(date(2026, 11, 30)) is None
    thanksgiving = pd.Timestamp("2026-11-26 11:00", tz="America/New_York").timestamp()
    assert auction.session_today(thanksgiving)["closed"] and asyncio.run(auction.tick(thanksgiving)) == []
    half = auction.session_today(thanksgiving + 86400)
    assert half["closed"] is None and half["end"] == (13, 0) and half["cutoff"] == (11, 0)
    assert auction.session_today(thanksgiving + 4 * 86400)["end"] == auction.SESSION_END


def test_a_third_trade_the_same_direction_is_refused(book, monkeypatch):
    # prod 2026-11-19: three shorts opened inside five minutes and stopped together (−$992)
    w, prices = book
    monkeypatch.setattr(auction, "MAX_SAME_SIDE", 2)
    for sym, px in (("AAAUSDT", 50.0), ("BBBUSDT", 60.0)):
        t = w.open_trade(symbol=sym, direction="long", entry_price=px, stop_loss=px * 0.98, take_profit_1=px * 1.05, take_profit_2=px * 1.05,
                         notional_usd=100, timeframe="5m", leverage=1, oracle_confidence=0, oracle_reasoning="", hold_duration="")
        assert not t.get("error")
    df = _frame()
    k = len(df) - 13
    now = float(df.index[k + 2].timestamp()) + 300
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 4], now + 300))
    assert asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 600)) is None
    assert len(w.get_portfolio()["open_trades"]) == 2
    assert "2 longs already open" in auction.status()["log"][0]["why"]


def test_a_far_target_is_pulled_in_to_one_session_range_live_and_in_the_record(book, monkeypatch):
    w, prices = book
    df = _frame()
    k = len(df) - 13
    d = AL.session_frame(df.iloc[:k + 5], session_end=auction.SESSION_END)
    rng = float(AL.session_range_pct(d)[-1])
    assert 0 < rng < 0.05                                                    # day 1 ran 100 → 101: about 1%
    now = float(df.index[k + 2].timestamp()) + 300
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 3], now))
    asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 4], now + 300))
    st = auction._state("TESTUSDT")
    st["entering"]["target"] = 130.0                                         # a round number 28% away
    auction._set_state("TESTUSDT", st)
    ev = asyncio.run(auction.step("TESTUSDT", df.iloc[:k + 5], now + 600))
    assert ev and ev["event"] == "opened"
    t = w.get_portfolio()["open_trades"][0]
    assert t["target_name"] == "CAP" and t["take_profit_1"] == pytest.approx(prices["px"] * (1 + rng), rel=1e-6)
    # the simulator: the stop floor widens a tight stop, the cap pulls the target in, nothing else changes
    base = AL.simulate(df, "TESTUSDT", min_grade=0)
    live = AL.simulate(df, "TESTUSDT", min_grade=0, min_stop_pct=2.0, max_target_range=0.25)
    assert base and len(live) >= 1
    for t in live:
        assert abs(t.entry - t.stop) / t.entry * 100 >= 2.0 - 1e-9 and abs(t.target / t.entry - 1) <= 0.25 * 0.05 + 1e-9


def test_the_direction_cap_is_applied_to_the_days_scored_trades(monkeypatch):
    monkeypatch.setattr(auction, "VARIANTS_FORWARD", {"live": {"max_same_side": 2}, "next_open": {}})
    mk = lambda v, sym, d, a, b: {"variant": v, "symbol": sym, "direction": d, "entry_ts": a, "exit_ts": b}
    rows = [mk("live", "A", "short", 100, 500), mk("live", "B", "short", 110, 400), mk("live", "C", "short", 120, 300),      # the third: refused
            mk("live", "D", "long", 130, 200), mk("live", "C", "short", 450, 600),                                             # B has closed: taken
            mk("next_open", "A", "short", 100, 500), mk("next_open", "B", "short", 110, 400), mk("next_open", "C", "short", 120, 300)]
    out = auction.same_side_filter(rows)
    assert [(r["symbol"], r["entry_ts"]) for r in out if r["variant"] == "live"] == [("A", 100), ("B", 110), ("D", 130), ("C", 450)]
    assert sum(1 for r in out if r["variant"] == "next_open") == 3


def test_the_tick_runs_on_its_own_loop_and_not_inside_the_watchlist_pass(monkeypatch):
    """2026-12-02: the watchlist pass takes about three minutes on the Mac, an entry is good for 2.5 after its bar closes —
    five of twenty entries were "missed" in the first two sessions of the live record. The tick has its own loop."""
    from scanner import scheduler
    calls = []

    async def tick(now=None):
        calls.append(1)
        return []
    monkeypatch.setattr(auction, "tick", tick)

    async def started():
        monkeypatch.setattr(scheduler, "_tasks", [])
        scheduler.start()
        names = [t.get_name() for t in scheduler._tasks]
        for t in scheduler._tasks:                              # cancelled before any of them has run
            t.cancel()
        await asyncio.gather(*scheduler._tasks, return_exceptions=True)
        return names

    monkeypatch.setattr(auction, "OWN_LOOP", True)
    assert "auction-tick" in asyncio.run(started())
    monkeypatch.setattr(auction, "OWN_LOOP", False)             # the switch: back on the watchlist pass, no loop of its own
    assert "auction-tick" not in asyncio.run(started())

    async def one_loop_pass():
        task = asyncio.create_task(scheduler._loop("auction", auction.TICK_S, auction.tick))
        await asyncio.sleep(0.05)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    asyncio.run(one_loop_pass())
    assert calls == [1]                                         # the loop calls the tick
