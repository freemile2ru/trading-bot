"""The burst book: the lab's trigger on the last closed minute, the two rules' delays, the cooldown, the late rule."""
import asyncio
import time

import numpy as np
import pandas as pd
import pytest

from experiments import books, burst
from storage import state as kv
from trading import book_switches, monitor
from trading.paper_trader import PaperWallet

SYM = "TESTUSDT"


def _frame(now: float, last5: list[float], burst_vol: float = 100.0) -> pd.DataFrame:
    """1500 quiet closed minutes (close ≈ 100, volume 10), then five minutes walking to the given closes."""
    end = int(now * 1000) // 60_000 * 60_000 - 60_000                 # the last CLOSED minute's open time
    n = 1500
    t = np.array([end - (n - 1 - i) * 60_000 for i in range(n)])
    rng = np.random.default_rng(3)
    c = 100.0 + np.cumsum(rng.normal(0, 0.02, n)); c -= c[-6] - 100.0   # the close five minutes before the burst is 100
    c[-5:] = last5
    v = np.full(n, 10.0); v[-5:] = burst_vol
    return pd.DataFrame({"o": c, "h": c + 0.05, "l": c - 0.05, "c": c, "v": v}, index=t)


@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setattr(books, "ENABLED", True)
    monkeypatch.setattr(book_switches, "enabled", lambda name: True)
    ws = {b: PaperWallet(str(tmp_path / f"{b}.db"), label=b, initial_balance=5_000) for b in burst.BOOKS}
    monkeypatch.setattr(books, "WALLETS", {**books.WALLETS, **ws})
    frames = {}

    async def universe(now=None):
        return [SYM]

    async def bars_for(symbol, now_ms):
        return frames[symbol]

    async def price(symbol):
        return 106.0
    monkeypatch.setattr(burst, "universe", universe)
    monkeypatch.setattr(burst, "bars_for", bars_for)
    monkeypatch.setattr(monitor, "live_price", price)
    monkeypatch.setattr(burst, "_last_eval", {})
    kv.delete_sync(burst.PENDING_KEY, kv.key("burst", "cd", SYM))
    yield ws, frames
    kv.delete_sync(burst.PENDING_KEY, kv.key("burst", "cd", SYM))


def test_the_trigger_is_the_labs_filter():
    now = time.time()
    hit = burst.trigger(_frame(now, [101, 102.5, 104, 105.5, 106]))
    assert hit and hit["dir"] == 1 and hit["move_pct"] == pytest.approx(6.0, abs=0.01) and hit["sigma_x"] > 4 and hit["vol_x"] > 3
    assert burst.trigger(_frame(now, [101, 102.5, 104, 105.5, 106], burst_vol=20.0)) is None          # on ordinary volume: not a burst
    assert burst.trigger(_frame(now, [100.5, 101, 101.5, 102, 103])) is None                       # 3%: under the threshold
    assert burst.trigger(_frame(now, [99, 97.5, 96, 94.5, 94]))["dir"] == -1


def test_an_up_burst_is_ridden_fifteen_minutes_later_by_the_up_book_and_sold_an_hour_later_by_the_rip_book(book):
    ws, frames = book
    now = time.time()
    frames[SYM] = _frame(now, [101, 102.5, 104, 105.5, 106])
    assert asyncio.run(burst.tick(now)) == []                                         # queued, not traded
    q = burst.pending()
    assert [x["book"] for x in q] == ["burst_up", "burst_rip"] and q[0]["symbol"] == SYM   # the long rule and its short mirror (2026-11-17)
    closed_at = int(frames[SYM].index[-1]) / 1000 + 60
    assert q[0]["fire_at"] == pytest.approx(closed_at + 15 * 60) and q[1]["fire_at"] == pytest.approx(closed_at + 3600)
    assert asyncio.run(burst.tick(now + 60)) == [] and len(burst.pending()) == 2        # the same bar again: not queued twice
    assert asyncio.run(burst.tick(q[0]["fire_at"] - 30)) == []
    opened = asyncio.run(burst.tick(q[0]["fire_at"] + 20))
    assert len(opened) == 1 and opened[0]["direction"] == "long" and opened[0]["symbol"] == SYM and opened[0]["strategy"] == "burst_up"
    t = ws["burst_up"].get_portfolio()["open_trades"][0]
    assert t["notional_usd"] == pytest.approx(5_000 * burst.LEG_PCT / 100, rel=0.01)
    assert t["stop_loss"] == pytest.approx(106 * (1 - burst.STOP_PCT / 100)) and t["expires_at"] == pytest.approx(q[0]["fire_at"] + 20 + burst.HOLD_H * 3600)
    assert t["burst_move_pct"] == pytest.approx(6.0, abs=0.01) and t["entry_delay_min"] == 15
    assert t["exit_policy"] == "manual" and t["shadows"] is True                    # the lab's exit, every policy scored beside it
    assert ws["burst_dip"].get_portfolio()["open_trades"] == [] and [x["book"] for x in burst.pending()] == ["burst_rip"]
    rip = asyncio.run(burst.tick(q[1]["fire_at"] + 20))                               # an hour on: the rip is sold
    assert [(t["strategy"], t["direction"]) for t in rip] == [("burst_rip", "short")]
    r = ws["burst_rip"].get_portfolio()["open_trades"][0]
    assert r["stop_loss"] == pytest.approx(106 * (1 + burst.STOP_PCT / 100)) and r["take_profit_2"] < 106 and burst.pending() == []


def test_a_down_burst_is_bought_an_hour_later_by_the_dip_book(book):
    ws, frames = book
    now = time.time()
    frames[SYM] = _frame(now, [99, 97.5, 96, 94.5, 94])
    asyncio.run(burst.tick(now))
    q = burst.pending()
    assert [x["book"] for x in q] == ["burst_dip", "burst_down"] and q[0]["dir"] == -1
    closed_at = int(frames[SYM].index[-1]) / 1000 + 60
    assert q[0]["fire_at"] == pytest.approx(closed_at + 3600) and q[1]["fire_at"] == pytest.approx(closed_at + 15 * 60)
    down = asyncio.run(burst.tick(q[1]["fire_at"] + 5))                               # 15 minutes on: the down-burst is ridden short
    assert [(t["strategy"], t["direction"]) for t in down] == [("burst_down", "short")]
    d = ws["burst_down"].get_portfolio()["open_trades"][0]
    assert d["stop_loss"] == pytest.approx(106 * (1 + burst.STOP_PCT / 100)) and d["take_profit_2"] < d["entry_price"]   # the stop above a short, off the live price (the fill adds slippage)
    opened = asyncio.run(burst.tick(q[0]["fire_at"] + 5))
    assert [(t["strategy"], t["direction"]) for t in opened] == [("burst_dip", "long")]
    assert ws["burst_up"].get_portfolio()["open_trades"] == [] and ws["burst_rip"].get_portfolio()["open_trades"] == []


def test_a_fire_missed_by_more_than_ten_minutes_is_dropped_and_a_coin_fires_once_an_hour(book):
    ws, frames = book
    now = time.time()
    frames[SYM] = _frame(now, [101, 102.5, 104, 105.5, 106])
    asyncio.run(burst.tick(now))
    fire = burst.pending()[1]["fire_at"]                                                           # the later of the two fires (the rip, +60m)
    assert asyncio.run(burst.tick(fire + burst.LATE_S + 1)) == [] and burst.pending() == []      # the server was down: no late entry
    assert ws["burst_up"].get_portfolio()["open_trades"] == [] and ws["burst_rip"].get_portfolio()["open_trades"] == []
    frames[SYM] = _frame(now + 120, [101, 102.5, 104, 105.5, 106])                                # a fresh bar two minutes on, still bursting
    assert asyncio.run(burst.tick(now + 120)) == [] and burst.pending() == []                      # inside the hour's cooldown: not queued


def test_the_calm_trigger_wants_a_fall_in_a_calm_coin():
    """2026-11-23, the dip book's rule v2: ≥ 1.5% and ≥ 5σ down on 3× volume, in a coin whose five-minute sigma is ≤ 0.4%."""
    now = time.time()
    hit = burst.calm_trigger(_frame(now, [99.6, 99.2, 98.8, 98.4, 98.0]))
    assert hit and hit["dir"] == -1 and hit["move_pct"] == pytest.approx(-2.0, abs=0.01) and hit["sigma_x"] > 5 and hit["sigma_pct"] < 0.4
    assert burst.trigger(_frame(now, [99.6, 99.2, 98.8, 98.4, 98.0])) is None                       # 2% is not a burst for the other three books
    assert burst.calm_trigger(_frame(now, [100.4, 100.8, 101.2, 101.6, 102.0])) is None             # an up-move is not a dip
    assert burst.calm_trigger(_frame(now, [99.8, 99.6, 99.4, 99.2, 99.0])) is None                  # 1%: under the threshold
    assert burst.calm_trigger(_frame(now, [99.6, 99.2, 98.8, 98.4, 98.0], burst_vol=20.0)) is None  # ordinary volume
    wild = _frame(now, [99.6, 99.2, 98.8, 98.4, 98.0])
    rng = np.random.default_rng(5)
    wild.loc[wild.index[:-5], "c"] = 100.0 + np.cumsum(rng.normal(0, 0.45, len(wild) - 5)) * 0 + rng.normal(0, 0.6, len(wild) - 5)   # a coin that swings ~0.8% every five minutes
    assert burst.calm_trigger(wild) is None


def test_a_calm_dip_queues_only_the_dip_book_and_is_held_a_day(book):
    ws, frames = book
    kv.delete_sync(kv.key("burst", "cd_calm", SYM))
    now = time.time()
    frames[SYM] = _frame(now, [99.6, 99.2, 98.8, 98.4, 98.0])
    assert asyncio.run(burst.tick(now)) == []
    q = burst.pending()
    assert [x["book"] for x in q] == ["burst_dip"] and q[0]["sigma_pct"] < 0.4
    fire = q[0]["fire_at"]
    assert fire - q[0]["trigger_ts"] == 60 * 60
    burst._last_eval.clear()
    frames[SYM] = _frame(fire + 5, [100.0] * 5, burst_vol=10.0)
    opened = asyncio.run(burst.tick(fire + 5))
    assert [(t["strategy"], t["direction"], t["rule"]) for t in opened] == [("burst_dip", "long", "v2")]
    t = ws["burst_dip"].get_portfolio()["open_trades"][0]
    assert t["expires_at"] == pytest.approx(fire + 5 + 24 * 3600, abs=2) and t["hold_duration"] == "24h"
    kv.delete_sync(kv.key("burst", "cd_calm", SYM))


def test_the_up_burst_book_takes_two_legs_a_coin_a_week(book):
    ws, _ = book
    now = time.time()
    w = ws["burst_up"]
    for _ in range(2):
        t = w.open_trade(symbol=SYM, direction="long", entry_price=100.0, stop_loss=85.0, take_profit_1=150.0, take_profit_2=190.0, notional_usd=250.0,
                         timeframe="4h", oracle_confidence=0, leverage=2, extra={"strategy": "burst_up"})
        w.close_trade_manually(t["id"], 101.0, "expired")
    assert burst.coin_week_count(w, SYM, now) == 2 and burst.coin_week_count(w, "OTHERUSDT", now) == 0
    kv.set_sync(burst.PENDING_KEY, [{"book": "burst_up", "symbol": SYM, "trigger_ts": now - 900, "fire_at": now - 1, "dir": 1, "move_pct": 6.0, "sigma_x": 9.0, "vol_x": 5.0},
                                    {"book": "burst_rip", "symbol": SYM, "trigger_ts": now - 3600, "fire_at": now - 1, "dir": 1, "move_pct": 6.0, "sigma_x": 9.0, "vol_x": 5.0}], 3600)
    from trading import short_gate

    async def open_(now=None):
        return None
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setattr(short_gate, "shorts_off", open_)
    try:
        opened = asyncio.run(burst.tick(now))
    finally:
        mp.undo()
    assert [t["strategy"] for t in opened] == ["burst_rip"]                                          # the capped book skips the coin; the others are not capped


def test_the_dip_books_verdict_counts_only_the_new_rule():
    from trading import verdicts
    assert verdicts.rule_since("burst_dip") == burst.DIP_V2_SINCE == 1795459800.0
    assert verdicts.rule_since("burst_up") == 0.0 and verdicts.rule_since("burst_rip") == 0.0
    assert burst.BOOKS["burst_dip"]["hold_h"] == 24.0 and burst.config()["calm"]["max_sigma_pct"] == 0.4


def _days(closes):
    import pandas as pd
    idx = pd.date_range("2026-01-01", periods=len(closes), freq="1D", tz="UTC")
    return pd.DataFrame({"h": [c * 1.01 for c in closes], "l": [c * 0.99 for c in closes], "c": closes}, index=idx)


def test_adx_reads_a_steady_rise_as_up_a_steady_fall_as_down_and_a_flat_tape_as_range():
    from trading import regime_side as rs
    up = rs.adx_frame(_days([100 * 1.01 ** i for i in range(80)]))
    dn = rs.adx_frame(_days([100 * 0.99 ** i for i in range(80)]))
    flat = rs.adx_frame(_days([100 + (1 if i % 2 else -1) for i in range(80)]))
    assert up["state"].iloc[-1] == "up" and dn["state"].iloc[-1] == "down" and flat["state"].iloc[-1] == "range"
    assert up["state"].iloc[5] is None                                       # not enough days yet: no reading
    # the trend holds between the two thresholds and ends on a cross of the directional lines
    turn = rs.adx_frame(_days([100 * 1.01 ** i for i in range(60)] + [100 * 1.01 ** 60 * 0.97 ** i for i in range(1, 12)]))
    assert "up" in set(turn["state"].iloc[40:60]) and turn["state"].iloc[-1] in ("range", "down")
    assert rs.allows("up", "long") and not rs.allows("up", "short") and rs.allows("down", "short") and not rs.allows("down", "long")
    assert rs.allows("range", "long") and rs.allows("range", "short") and rs.allows(None, "short")


def test_in_a_trend_only_the_books_on_its_side_open_and_the_refused_entry_is_recorded(book, monkeypatch):
    from trading import regime_side as rs, short_gate
    ws, _ = book
    now = time.time()
    for key in kv.get_sync(rs._k("index")) or []:
        kv.delete_sync(rs._k("refused", key))
    kv.delete_sync(rs._k("index"))
    monkeypatch.setattr(rs, "RULE", "adx")

    def tape(state):
        async def f(now=None):
            return {"state": state, "why": f"BTC is in a {state}"}
        return f

    async def shut(now=None):
        return "shorts gated"
    monkeypatch.setattr(short_gate, "shorts_off", shut)                      # the old gate would refuse the short: it no longer decides here
    queue = lambda: kv.set_sync(burst.PENDING_KEY, [
        {"book": "burst_up", "symbol": SYM, "trigger_ts": now - 900, "fire_at": now - 1, "dir": 1, "move_pct": 6.0, "sigma_x": 9.0, "vol_x": 5.0},
        {"book": "burst_rip", "symbol": SYM, "trigger_ts": now - 3600, "fire_at": now - 1, "dir": 1, "move_pct": 6.0, "sigma_x": 9.0, "vol_x": 5.0}], 3600)
    queue()
    monkeypatch.setattr(rs, "state", tape("down"))
    opened = asyncio.run(burst.tick(now))
    assert [t["strategy"] for t in opened] == ["burst_rip"] and opened[0]["regime_side"] == "down"
    rec = rs.records()
    assert len(rec) == 1 and rec[0]["book"] == "burst_up" and rec[0]["side"] == "long" and rec[0]["hold_h"] == burst.HOLD_H and rec[0]["state"] == "down"
    assert rs.record()["verdict"].startswith("measuring")
    for w in ws.values():
        for t in w.get_portfolio()["open_trades"]:
            w.close_trade_manually(t["id"], t["entry_price"], "test")
    queue()
    monkeypatch.setattr(rs, "state", tape("up"))
    assert [t["strategy"] for t in asyncio.run(burst.tick(now + 1))] == ["burst_up"]
    for w in ws.values():
        for t in w.get_portfolio()["open_trades"]:
            w.close_trade_manually(t["id"], t["entry_price"], "test")
    queue()
    monkeypatch.setattr(rs, "state", tape("range"))
    assert sorted(t["strategy"] for t in asyncio.run(burst.tick(now + 2))) == ["burst_rip", "burst_up"]
