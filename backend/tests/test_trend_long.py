"""The trend-long book (2026-11-23): long BTC and ETH above the 50-day mean, flat below, once a UTC day."""
import asyncio
import time

import pytest

from experiments import books, trend_long
from storage import state as kv
from trading import book_switches, monitor
from trading.paper_trader import PaperWallet


def _closes(last: float, n: int = 70, base: float = 100.0) -> list[float]:
    return [base * (1 + 0.01 * ((i % 2) * 2 - 1)) for i in range(n - 1)] + [last]          # ±1% around the base, then the last close


def test_the_reading_is_the_close_against_its_mean_and_a_size_from_volatility():
    assert trend_long.read([100.0] * 30) is None                                            # too few completed days
    up, down = trend_long.read(_closes(106.0)), trend_long.read(_closes(94.0))
    assert up["on"] and up["gap_pct"] > 5 and not down["on"]
    assert up["lev"] <= trend_long.MAX_LEV and up["lev"] == pytest.approx(min(2.0, 0.02 / (up["vol_pct"] / 100)), abs=0.01)
    calm = trend_long.read([100.0 + 0.01 * i for i in range(70)])                           # a quiet market is capped at 2×
    assert calm["on"] and calm["lev"] == trend_long.MAX_LEV


@pytest.fixture
def book(tmp_path, monkeypatch):
    w = PaperWallet(str(tmp_path / "trend.db"), label="trend_long", initial_balance=10_000)
    monkeypatch.setitem(books.WALLETS, "trend_long", w)
    monkeypatch.setattr(books, "ENABLED", True)
    monkeypatch.setattr(book_switches, "enabled", lambda name: True)
    kv.delete_sync(trend_long.STATE_KEY)
    sig = {"BTCUSDT": trend_long.read(_closes(106.0)), "ETHUSDT": trend_long.read(_closes(94.0))}

    async def signals(now):
        return sig

    async def price(sym):
        return {"BTCUSDT": 106.0, "ETHUSDT": 94.0}[sym]
    monkeypatch.setattr(trend_long, "signals", signals)
    monkeypatch.setattr(monitor, "live_price", price)
    return w, sig


def test_it_buys_what_is_above_its_mean_once_a_day_and_sells_on_a_close_below(book):
    w, sig = book
    now = time.time()
    out = asyncio.run(trend_long.tick(now))
    assert out["opened"] == ["BTCUSDT"] and out["closed"] == []
    t = w.get_portfolio()["open_trades"][0]
    assert t["direction"] == "long" and t["notional_usd"] == pytest.approx(5_000 * sig["BTCUSDT"]["lev"], rel=0.01)
    assert t["stop_loss"] == pytest.approx(106.0 * 0.85) and t["exit_policy"] == "manual"
    assert asyncio.run(trend_long.tick(now + 60)) == {"skipped": "done today"}              # one decision a UTC day
    assert "waiting" not in trend_long.status()["verdict"] and trend_long.status()["verdict"].startswith("measuring")
    sig["BTCUSDT"] = trend_long.read(_closes(95.0))                                          # the next day closes under the mean
    sig["ETHUSDT"] = trend_long.read(_closes(105.0))
    out = asyncio.run(trend_long.tick(now + 86400))
    assert out["closed"] == ["BTCUSDT"] and out["opened"] == ["ETHUSDT"]
    assert w.all_trades()["closed"][0]["close_reason"] == "trend_off"


def test_missing_bars_do_not_spend_the_day_and_a_deep_drawdown_retires_the_book(book, monkeypatch):
    w, sig = book

    async def partial(now):
        return {"BTCUSDT": sig["BTCUSDT"]}
    monkeypatch.setattr(trend_long, "signals", partial)
    now = time.time()
    assert "daily bars" in asyncio.run(trend_long.tick(now))["skipped"] and not kv.get_sync(trend_long.STATE_KEY)

    async def full(now):
        return sig
    monkeypatch.setattr(trend_long, "signals", full)
    asyncio.run(trend_long.tick(now))
    monkeypatch.setattr(w, "get_portfolio", lambda **_: {**PaperWallet.get_portfolio(w), "total_equity": 7_000.0})
    out = asyncio.run(trend_long.tick(now + 86400))
    assert out["retired"] and out["closed"] == ["BTCUSDT"] and out["opened"] == []
    assert trend_long.status()["verdict"].startswith("retired")
