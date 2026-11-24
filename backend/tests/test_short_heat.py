"""The shared short heat (2026-11-23): one limit on open short risk across the books that take the same shorts."""
import asyncio
import time

import pytest

from trading import risk_budget, short_heat


class _W:
    def __init__(self, trades):
        self.trades = trades

    def get_portfolio(self, **_):
        return {"open_trades": self.trades, "total_equity": 50_000.0}


def _short(notional, stop_pct, **kw):
    return {"direction": "short", "entry_price": 100.0, "stop_loss": 100.0 * (1 + stop_pct / 100), "notional_usd": notional, **kw}


@pytest.fixture
def books_(monkeypatch):
    wallets = {b: _W([]) for b in short_heat.BOOKS}
    monkeypatch.setattr(short_heat, "_wallet", lambda b: wallets.get(b))
    monkeypatch.setattr(risk_budget, "base_equity", lambda: 50_000.0)
    monkeypatch.setattr(short_heat, "CAP_PCT", 5.0)
    monkeypatch.setattr(short_heat, "OWN_PCT", {})                 # the shared rule; the composite's own cap has its own tests
    return wallets


def test_the_composite_has_its_own_cap_and_is_out_of_the_shared_heat(books_, monkeypatch):
    monkeypatch.setattr(short_heat, "OWN_PCT", {"composite": 4.0})                                 # $2,000 of its own
    books_["auto"].trades = [_short(20_000, 10)]                                                   # $2,000: the shared heat is past the experiments' share
    books_["prop"].trades = [_short(4_000, 10)]
    for n in range(3):
        assert short_heat.room("composite", "SOLUSDT", 500.0) is None                              # the others' legs do not count against it
        books_["composite"].trades.append(_short(5_000, 10))
    books_["composite"].trades.append(_short(12_500, 2, source="copy_stocks"))                     # nor do its stock copies
    assert short_heat.room("composite", "UNIUSDT", 500.0) is None                                  # 1,500 + 500 = its 2,000
    why = short_heat.room("composite", "ETHUSDT", 501.0)
    assert why and "composite's own short heat" in why and "$2,000" in why
    assert short_heat.room("auto", "ETHUSDT", 100.0) is None                                       # 2,400 + 100 of 2,500: the composite's 1,500 is not in it
    assert short_heat.room("reversal_index", "ALTIDX", 100.0)                                      # the index leg is still inside the shared 60%
    rep = short_heat.report()
    assert rep["heat_usd"] == 2_400.0 and rep["by_book"]["composite"] == 1_500.0
    assert rep["limits_usd"]["composite"] == 2_000.0 and rep["limits_usd"]["reversal_index"] == 1_500.0 and rep["own_cap_books"] == ["composite"]


def test_heat_is_the_dollars_at_the_stops_of_the_open_crypto_shorts(books_):
    books_["auto"].trades = [_short(5_000, 10), _short(4_000, 5), {"direction": "long", "entry_price": 100.0, "stop_loss": 90.0, "notional_usd": 9_000}]
    books_["composite"].trades = [_short(5_000, 10), _short(12_500, 2, source="copy_stocks")]      # the stock copy is not this bet
    books_["prop"].trades = [_short(1_000, -1)]                                                    # a stop trailed through the entry risks nothing
    assert short_heat.leg_risk(_short(5_000, 10)) == pytest.approx(500.0)
    assert short_heat.heat() == {"auto": 700.0, "composite": 500.0}
    assert short_heat.cap_usd() == 2_500.0


def test_the_promoted_books_use_the_whole_cap_and_the_experiments_stop_at_sixty_percent(books_):
    books_["auto"].trades = [_short(10_000, 10)]                                                   # $1,000 at the stop
    assert short_heat.room("composite", "SOLUSDT", 500.0) is None                                  # 1,500 of the experiments' 1,500
    books_["composite"].trades = [_short(5_000, 10)]
    why = short_heat.room("composite", "ETHUSDT", 500.0)
    assert why and "shared short heat" in why and "$1,500" in why and "experiment" in why
    assert short_heat.room("reversal_index", "ALTIDX", 409.0)
    assert short_heat.room("auto", "ETHUSDT", 650.0) is None and short_heat.room("prop", "ETHUSDT", 100.0) is None   # 2,150 and 1,600 of 2,500
    books_["auto"].trades.append(_short(8_000, 10))
    assert short_heat.room("auto", "NEARUSDT", 400.0)                                              # 2,300 + 400 > 2,500
    rep = short_heat.report()
    assert rep["heat_usd"] == 2_300.0 and rep["cap_usd"] == 2_500.0 and rep["skipped"] == 3
    assert [r["book"] for r in rep["recent"]] == ["auto", "reversal_index", "composite"] and rep["limits_usd"]["composite"] == 1_500.0


def test_off_unknown_books_and_unreadable_wallets_never_block(books_, monkeypatch):
    books_["auto"].trades = [_short(30_000, 10)]
    assert short_heat.room("weekly_rs", "SOLUSDT", 500.0) is None                                  # not one of the four
    monkeypatch.setattr(short_heat, "CAP_PCT", 0.0)
    assert short_heat.room("auto", "SOLUSDT", 500.0) is None
    monkeypatch.setattr(short_heat, "CAP_PCT", 5.0)

    def boom():
        raise RuntimeError("db")
    monkeypatch.setattr(short_heat, "heat", boom)
    assert short_heat.room("auto", "SOLUSDT", 500.0) is None


def test_the_composite_refuses_a_reversal_short_when_the_heat_is_full_but_takes_a_stock_copy(tmp_path, monkeypatch):
    from experiments import books, composite
    from storage import state as kv
    from trading import book_switches, monitor
    from trading.paper_trader import PaperWallet
    w = PaperWallet(str(tmp_path / "composite.db"), label="composite", initial_balance=50_000)
    monkeypatch.setitem(books.WALLETS, "composite", w)
    monkeypatch.setattr(books, "ENABLED", True)
    monkeypatch.setattr(book_switches, "enabled", lambda name: True)
    monkeypatch.setattr(composite, "SHADOW_ON", False)
    kv.delete_sync(composite.STATE_KEY, composite.LOG_KEY)

    async def price(sym):
        return {"ZECUSDT": 100.0, "PLTRUSDT": 150.0}.get(sym)

    async def atr(sym, now=None):
        return 4.0
    import autotrader.sizing as sizing
    monkeypatch.setattr(monitor, "live_price", price)
    monkeypatch.setattr(sizing, "daily_atr_pct", atr)
    monkeypatch.setattr(short_heat, "CAP_PCT", 5.0)
    monkeypatch.setattr(short_heat, "OWN_PCT", {})                 # SHORT_HEAT_COMPOSITE_PCT=0: the composite inside the shared cap
    monkeypatch.setattr(risk_budget, "base_equity", lambda: 50_000.0)
    monkeypatch.setattr(short_heat, "_wallet", lambda b: _W([_short(12_000, 10)]) if b == "auto" else w if b == "composite" else None)
    now = time.time()
    assert asyncio.run(composite.mirror_reversal([("ZECUSDT", "short")], {"ZECUSDT": -0.3}, now)) == []     # 1,200 + 500 > 1,500
    assert "shared short heat" in (kv.get_sync(composite.LOG_KEY) or [])[-1]["why"]
    src = {"id": "c1", "symbol": "PLTRUSDT", "direction": "short", "entry_price": 150.0, "stop_loss": 153.0, "opened_at": now, "oracle_reasoning": "leader x"}
    assert asyncio.run(composite.mirror("copy_stocks", src, now))                                           # a stock short is not this bet
