"""The one book (experiments/composite.py): shorts only from the listed sources, one risk a leg under the caps, the
floors halt then flatten, the drawdown stops the book, the record is read against the target."""
import asyncio
import time

import pytest

from experiments import books, composite
from storage import state as kv
from trading import book_switches, monitor
from trading.paper_trader import PaperWallet


@pytest.fixture
def book(tmp_path, monkeypatch):
    w = PaperWallet(str(tmp_path / "composite.db"), label="composite", initial_balance=50_000)
    monkeypatch.setitem(books.WALLETS, "composite", w)
    monkeypatch.setattr(books, "ENABLED", True)
    monkeypatch.setattr(book_switches, "enabled", lambda name: True)
    kv.delete_sync(composite.STATE_KEY, composite.LOG_KEY)
    kv.delete_sync(*composite._keys(composite.SHADOW))
    prices = {"ZECUSDT": 100.0, "TAOUSDT": 400.0, "NEARUSDT": 3.0, "PLTRUSDT": 150.0, "SOLUSDT": 80.0}

    async def price(sym):
        return prices.get(sym)

    async def atr(sym, now=None):
        return 4.0
    monkeypatch.setattr(monitor, "live_price", price)
    import autotrader.sizing as sizing
    monkeypatch.setattr(sizing, "daily_atr_pct", atr)
    return w, prices


def test_sizing_is_one_risk_a_leg_under_the_notional_and_gross_caps():
    s = composite.size(50_000, 100.0, 110.0, 0.0)                      # a 10% stop: 1% of the book = $5,000 of notional
    assert s["notional"] == 5_000.0 and s["risk_usd"] == 500.0 and s["bound"] is None
    s = composite.size(50_000, 100.0, 101.0, 0.0)                      # a 1% stop wants $50k: the 25% notional cap gives $12,500 (0.25% of risk)
    assert s["notional"] == 12_500.0 and s["wanted"] == 50_000.0 and s["bound"] == "notional_cap" and s["risk_usd"] == 125.0
    s = composite.size(50_000, 100.0, 110.0, 72_000.0)                 # $72k already on: $3k of the $75k gross cap is left
    assert s["notional"] == 3_000.0 and s["bound"] == "gross_cap"
    assert composite.size(50_000, 100.0, 100.0, 0.0)["notional"] == 0.0


def test_offers_take_shorts_only_from_the_sources_one_per_symbol(book):
    w, _ = book
    now = time.time()
    opened = asyncio.run(composite.mirror_reversal([("ZECUSDT", "short"), ("TAOUSDT", "long")], {"ZECUSDT": -0.3, "TAOUSDT": 0.4}, now))
    assert [t["symbol"] for t in opened] == ["ZECUSDT"]
    t = opened[0]
    assert t["source"] == "reversal" and t["stop_loss"] == pytest.approx(110.0) and t["notional_usd"] == pytest.approx(5_000.0)
    assert t["risk_usd"] == pytest.approx(500.0, abs=5) and t["exit_policy"] == "manual_lock" and t["lock_trail_atr"] == 1.0 and t["atr_pct"] == 4.0
    stored = next(x for x in w.get_portfolio()["open_trades"] if x["id"] == t["id"])
    assert stored["expires_at"] == pytest.approx(now + 72 * 3600, abs=2)                  # the cap is stamped after the open
    # a source's trade as it opened: the copy-stocks short risks the stock size (0.33% of equity since 2026-11-27), not the book's 1%
    src = {"id": "c1", "symbol": "PLTRUSDT", "direction": "short", "entry_price": 150.0, "stop_loss": 153.0, "opened_at": now, "oracle_reasoning": "leader x"}
    t2 = asyncio.run(composite.mirror("copy_stocks", src, now))
    assert t2 and t2["notional_usd"] == pytest.approx(8_250.0, rel=0.01) and t2["risk_usd"] == pytest.approx(165.0, abs=3) and t2["source_trade_id"] == "c1"
    assert t2["risk_pct"] == composite.STOCK_RISK_PCT and composite.stock_heat() == pytest.approx(165.0, abs=3)
    # the same symbol again, a long, an unknown source, a stale offer: none open
    assert asyncio.run(composite.mirror("copy_stocks", src, now)) is None
    assert asyncio.run(composite.mirror("weekly", {**src, "symbol": "SOLUSDT", "direction": "long", "stop_loss": 147.0}, now)) is None
    assert asyncio.run(composite.offer("cascade", "SOLUSDT", "short", 80.0, 88.0, "x", None, now)) is None
    assert asyncio.run(composite.mirror("weekly", {**src, "symbol": "SOLUSDT", "opened_at": now - 3600}, now)) is None
    s = composite.status()
    assert s["phase"] == "running" and len(s["open"]) == 2 and s["by_source"]["reversal"]["open"] == 1 and s["by_source"]["copy_stocks"]["open"] == 1
    why = [e["why"] for e in s["log"] if e["event"] == "refused"]
    assert any("already open" in x for x in why) and any("not one of the book's sources" in x for x in why)
    assert not any("longs are not taken" in x for x in why)                  # longs are refused quietly


def test_the_floors_halt_then_flatten_and_the_drawdown_stops_the_book(book):
    w, prices = book
    now = time.time()
    asyncio.run(composite.tick(now))
    coins = ["ZECUSDT", "TAOUSDT", "NEARUSDT", "SOLUSDT"]
    for c in coins:
        prices[c] = 100.0
    opened = asyncio.run(composite.mirror_reversal([(c, "short") for c in coins], {}, now))
    assert len(opened) == 4                                                    # 4 × $5,000 at a 10% stop: $500 of risk each
    # +1.6% against the shorts: −$320 = 0.64%, under the 0.75% halt
    w.update_prices({c: 101.6 for c in coins})
    out = asyncio.run(composite.tick(now + 60))
    assert out["assess"]["action"] == "ok" and out["acted"] is None
    # +1.9%: −$380 ≈ 0.78% (fees on top): halt, nothing new opens
    w.update_prices({c: 101.9 for c in coins})
    out = asyncio.run(composite.tick(now + 120))
    assert out["assess"]["action"] == "halt" and composite.status()["halted_day"] == composite.day_key(now + 120)
    prices["PLTRUSDT"] = 150.0
    assert asyncio.run(composite.offer("weekly", "PLTRUSDT", "short", 150.0, 165.0, "x", None, now + 121)) is None
    # +2.6%: −$520 ≥ 1%: everything is flattened
    w.update_prices({c: 102.6 for c in coins})
    prices.update({c: 102.6 for c in coins})
    out = asyncio.run(composite.tick(now + 180))
    assert out["acted"] and len(out["acted"]["flattened"]) == 4 and w.get_portfolio()["open_trades"] == []
    s = composite.status()
    assert s["flattens"] == 1 and s["halts"] == 1 and s["phase"] == "running" and s["assess"]["daily_loss_pct"] >= 1.0
    # a new day: the floors re-base (flat, so equity = balance); four more legs stop out in full (−$2,000) → the 5% drawdown stops the book
    st = composite._state(); st["day"] = "2000-01-01"; composite._save(st)
    asyncio.run(composite.tick(now + 86_400))
    assert composite.status()["assess"]["daily_loss_pct"] == 0.0
    for c in coins:
        prices[c] = 100.0
    assert len(asyncio.run(composite.mirror_reversal([(c, "short") for c in coins], {}, now + 86_401))) == 4
    w.update_prices({c: 110.5 for c in coins})
    prices.update({c: 110.5 for c in coins})
    out = asyncio.run(composite.tick(now + 86_460))
    s = composite.status()
    assert s["phase"] == "stopped" and s["stopped"]["why"].startswith("drawdown") and w.get_portfolio()["open_trades"] == []
    assert asyncio.run(composite.offer("weekly", "PLTRUSDT", "short", 150.0, 165.0, "x", None, now + 86_500)) is None
    # the record: two trading days, both negative, the verdict waits for 40 legs and 20 days
    assert s["daily"]["trading_days"] >= 1 and s["daily"]["net"] < -2_000 and s["verdict"]["status"] == "stopped"
    assert s["closed_n"] == 8 and s["by_source"]["reversal"]["n"] == 8
    # reset: running again from the plan's money, the ledger kept
    st = asyncio.run(composite.reset("test"))
    assert st["phase"] == "running" and composite.status()["closed_n"] == 0            # the record restarts with the floors


def test_the_day_starts_from_equity_so_an_overnight_open_loss_is_not_todays(book):
    """2026-11-22: the book rolled the day $498 down on open legs and halted on that tick, because the day was measured
    from the balance. From equity, the carried loss is yesterday's; only what is lost after the roll counts."""
    w, prices = book
    now = time.time()
    asyncio.run(composite.tick(now))
    coins = ["ZECUSDT", "TAOUSDT", "NEARUSDT", "SOLUSDT"]
    for c in coins:
        prices[c] = 100.0
    assert len(asyncio.run(composite.mirror_reversal([(c, "short") for c in coins], {}, now))) == 4
    w.update_prices({c: 101.4 for c in coins})                               # −$280 open, under the halt
    assert asyncio.run(composite.tick(now + 60))["assess"]["action"] == "ok"
    st = composite._state(); st["day"] = "2000-01-01"; composite._save(st)   # midnight, the legs still open and under water
    out = asyncio.run(composite.tick(now + 120))
    s = composite.status()
    assert out["assess"]["action"] == "ok" and s["halted_day"] is None and s["assess"]["daily_loss_pct"] == 0.0
    assert s["sod_balance"] == s["equity"] < s["balance"]                    # the day's reference is equity, not the untouched balance
    w.update_prices({c: 102.0 for c in coins})                               # another −$120 today: 0.24% of the day's equity, still ok
    assert asyncio.run(composite.tick(now + 180))["assess"]["action"] == "ok"


def test_the_wide_floor_shadow_takes_the_same_legs_and_keeps_them_when_the_book_flattens(book):
    w, prices = book
    now = time.time()
    asyncio.run(composite.tick(now))
    coins = ["ZECUSDT", "TAOUSDT", "NEARUSDT", "SOLUSDT"]
    for c in coins:
        prices[c] = 100.0
    assert len(asyncio.run(composite.mirror_reversal([(c, "short") for c in coins], {}, now))) == 4
    sw = composite._wallet(composite.SHADOW)
    assert sw is not w and sw.label == "composite_wide" and sw.tenant is not None      # its own ledger; no alerts, no coin lock, no runner
    assert len(sw.get_portfolio()["open_trades"]) == 4 and all(t["strategy"] == "composite_wide" for t in sw.get_portfolio()["open_trades"])
    for x in (w, sw):
        x.update_prices({c: 102.6 for c in coins})                           # −$520: past the book's 1%, inside the shadow's 2%
    prices.update({c: 102.6 for c in coins})
    out = asyncio.run(composite.tick(now + 60))
    assert len(out["acted"]["flattened"]) == 4 and w.get_portfolio()["open_trades"] == []
    assert out["shadow"]["assess"]["action"] == "ok" and len(sw.get_portfolio()["open_trades"]) == 4
    for x in (w, sw):
        x.update_prices({c: 105.2 for c in coins})                           # −$1,040 ≥ 2%: the shadow halts; ≥ 2.5% it flattens
    prices.update({c: 105.2 for c in coins})
    assert asyncio.run(composite.tick(now + 120))["shadow"]["assess"]["action"] == "halt"
    for x in (w, sw):
        x.update_prices({c: 106.5 for c in coins})
    prices.update({c: 106.5 for c in coins})
    assert len(asyncio.run(composite.tick(now + 180))["shadow"]["acted"]["flattened"]) == 4
    s = composite.status()
    pair = s["shadow"]
    assert pair["flatten_daily_pct"] == 2.5 and pair["verdict"]["status"] == "collecting"
    assert pair["live"]["legs"] == pair["wide"]["legs"] == 4 and pair["live"]["floor_exits"] == pair["wide"]["floor_exits"] == 4
    assert pair["wide"]["net"] < pair["live"]["net"] < 0                     # here the wide floor only lost more
    wide = composite.status(composite.SHADOW)
    assert wide["rules"]["flatten_daily_pct"] == 2.5 and wide["closed_n"] == 4 and wide["shadow"] is None
    assert s["rules"]["flatten_daily_pct"] == 1.0


def test_a_shadow_stopped_at_the_drawdown_floor_reads_keep_not_a_count_that_cannot_move(book):
    """Daily review 2026-11-28: the wide-floor shadow stopped at its 5% drawdown floor with 25 of 40 legs and its line
    still said "collecting"."""
    w, prices = book
    now = time.time()
    asyncio.run(composite.tick(now))
    assert composite.status()["shadow"]["verdict"]["status"] == "collecting"
    st = composite._state(now, composite.SHADOW)
    st["phase"], st["stopped"], st["min_equity"] = "stopped", {"ts": now, "why": "drawdown 5.21% ≥ 5.0%", "equity": 47390.0}, 47390.0
    composite._save(st, composite.SHADOW)
    s = composite.status()
    v = s["shadow"]["verdict"]
    assert v["status"] == "keep" and "can no longer be adopted" in v["note"] and s["shadow"]["wide"]["stopped"] is True
    assert s["shadow"]["live"]["stopped"] is False and s["phase"] == "running"          # the book itself is untouched


def test_stock_copy_legs_are_capped_together(book, monkeypatch):
    """2026-11-27: three stock shorts at $500 each lost $905 as stocks turned up; the stock legs open at once may risk 1% of equity together."""
    w, prices = book
    prices.update({"SOXLUSDT": 30.0, "CRWVUSDT": 44.0, "NVDAUSDT": 150.0, "AMDUSDT": 100.0})
    now = time.time()
    took = [asyncio.run(composite.mirror("copy_stocks", {"id": f"c{i}", "symbol": s, "direction": "short", "entry_price": px, "stop_loss": px * 1.04,
                                                         "opened_at": now, "oracle_reasoning": "leader"}, now))
            for i, (s, px) in enumerate([("SOXLUSDT", 30.0), ("CRWVUSDT", 44.0), ("NVDAUSDT", 150.0), ("AMDUSDT", 100.0)])]
    assert [bool(t) for t in took] == [True, True, True, False]                              # 3 × 0.33% fits under 1%; the fourth does not
    assert composite.stock_heat() == pytest.approx(495.0, abs=6)
    assert any("stock legs already risk" in (e.get("why") or "") for e in composite.status()["log"])
