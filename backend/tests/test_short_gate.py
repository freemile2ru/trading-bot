"""The short gate (2026-11-20): no directional short while BTC rises; every refused short written down and scored 24h on."""
import asyncio
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_executor import _reversal_setup                          # noqa: E402

from autotrader import engine                                       # noqa: E402
from storage import state as kv                                     # noqa: E402
from trading import short_gate                                      # noqa: E402

UP = {"btc_trend": "up", "btc_7d_pct": 3.1}
DOWN = {"btc_trend": "down", "btc_7d_pct": -2.0}
DOWN_WEEK_UP = {"btc_trend": "down", "btc_7d_pct": 1.4}


def _clear():
    for key in kv.get_sync(short_gate._k("index")) or []:
        kv.delete_sync(short_gate._k("refused", key))
    kv.delete_sync(short_gate._k("index"))


def test_the_rule_reads_btc_and_fails_open_without_it():
    assert short_gate.RULE == "bear"
    assert short_gate.decide(DOWN)["open"] and "shorts open" in short_gate.decide(DOWN)["why"]
    assert not short_gate.decide(UP)["open"] and "above its 20-day mean" in short_gate.decide(UP)["why"]
    assert not short_gate.decide(DOWN_WEEK_UP)["open"]                                     # below the mean but the week is up: still gated
    assert short_gate.decide(DOWN_WEEK_UP, rule="ma20")["open"]                             # the one-condition rule lets it through
    assert not short_gate.decide(UP, rule="ma20")["open"]
    assert short_gate.decide(UP, rule="off")["open"]
    assert short_gate.decide(None)["open"] and "unavailable" in short_gate.decide(None)["why"]
    assert short_gate.decide({"btc_trend": "down", "btc_7d_pct": None})["open"]             # the week unknown: the mean alone decides


def test_a_thrust_day_shuts_the_shorts_inside_a_bear_tape_and_is_recorded_as_its_own_cause(monkeypatch):
    """2026-11-23: BTC below its mean with the week down, but nearly every large coin up on the day — a rebound the two BTC
    conditions cannot see. The gate shuts on breadth, says so, and the refusal is filed under "thrust"."""
    assert short_gate.BREADTH == 0.0                                                             # off by default: it failed on the unseen years
    monkeypatch.setattr(short_gate, "BREADTH", 0.85)
    quiet, thrust = {**DOWN, "breadth_24h": 0.6}, {**DOWN, "breadth_24h": 0.9}
    d = short_gate.decide(quiet)
    assert d["open"] and d["cause"] is None and "60% of the large coins up" in d["why"]
    d = short_gate.decide(thrust)
    assert not d["open"] and d["cause"] == "thrust" and d["why"].startswith("shorts gated (thrust)") and "BTC below" in d["why"]
    assert short_gate.decide({**DOWN, "breadth_24h": 0.85})["cause"] == "thrust"                 # the line itself counts
    assert short_gate.decide({**DOWN, "breadth_24h": None})["open"]                              # no reading: the BTC conditions alone decide
    assert short_gate.decide({**UP, "breadth_24h": 0.9})["cause"] == "trend"                     # already shut by BTC: the trend owns the refusal
    assert short_gate.decide(thrust, rule="off")["open"]
    monkeypatch.setattr(short_gate, "BREADTH", 0.0)                                              # the switch
    assert short_gate.decide(thrust)["open"]
    monkeypatch.setattr(short_gate, "BREADTH", 0.85)

    _clear()
    from experiments import index_shadow
    now = time.time() - 2 * 86400

    async def price_at(symbol, ts):
        return 104.0                                                                             # the coin rose 4%: the short lost, the flip won
    monkeypatch.setattr(index_shadow, "price_at", price_at)
    asyncio.run(short_gate.refuse("auto:reversal", "SOLUSDT", now, 100.0, short_gate.decide(thrust)["why"]))
    asyncio.run(short_gate.refuse("auto:reversal", "ETHUSDT", now, 100.0, short_gate.decide(thrust)["why"]))
    asyncio.run(short_gate.refuse("auto:reversal", "UNIUSDT", now, 100.0, short_gate.decide(UP)["why"]))
    assert [r["cause"] for r in short_gate.records()] == ["thrust", "thrust", "trend"]
    asyncio.run(short_gate.settle(time.time()))
    rec = short_gate.record()
    assert rec["by_cause"]["thrust"]["n"] == 2 and rec["by_cause"]["trend"]["n"] == 1
    assert rec["last"]["mean_pct"] == pytest.approx(-4.0 - short_gate.FEE_RT_PCT, abs=0.01)
    assert rec["flip"]["mean_pct"] == pytest.approx(4.0 - short_gate.FEE_RT_PCT, abs=0.01)       # bought instead, net of its own round trip
    _clear()


def test_refused_shorts_are_written_once_and_scored_as_shorts(monkeypatch):
    _clear()
    from experiments import index_shadow
    now = time.time() - 2 * 86400

    async def price_at(symbol, ts):
        return {"ZECUSDT": 90.0, "SOLUSDT": 45.0}[symbol]                                    # each coin fell 10%: the short would have made it
    monkeypatch.setattr(index_shadow, "price_at", price_at)
    for _ in range(2):                                                                       # the same quarter hour writes one record
        asyncio.run(short_gate.refuse("auto:reversal", "ZECUSDT", now, 100.0, "shorts gated — test"))
    asyncio.run(short_gate.refuse("weekly_rs", "SOLUSDT", now, 50.0, "shorts gated — test"))
    asyncio.run(short_gate.refuse("burst_rip", "NOPRICEUSDT", now, None, "shorts gated — test"))  # no price: nothing to score, nothing written
    assert len(short_gate.records()) == 2
    assert asyncio.run(short_gate.settle(time.time())) == 2
    rec = short_gate.record()
    assert rec["settled"] == 2 and rec["last"]["mean_pct"] == pytest.approx(10.0 - short_gate.FEE_RT_PCT, abs=0.01)
    assert rec["verdict"].startswith("measuring") and not rec["wrong"]
    assert set(rec["by_book"]) == {"auto:reversal", "weekly_rs"}
    monkeypatch.setattr(short_gate, "BACK_N", 2)                                             # a full record of winners calls the gate wrong
    assert short_gate.record()["wrong"] and "gate wrong" in short_gate.record()["verdict"]

    async def price_up(symbol, ts):
        return 101.0
    _clear()
    monkeypatch.setattr(index_shadow, "price_at", price_up)
    asyncio.run(short_gate.refuse("auto:reversal", "ZECUSDT", now, 100.0, "x"))
    asyncio.run(short_gate.refuse("auto:reversal", "SOLUSDT", now + 1000, 100.0, "x"))
    asyncio.run(short_gate.settle(time.time()))
    assert not short_gate.record()["wrong"] and "gate stands" in short_gate.record()["verdict"]
    _clear()


def test_a_lane_short_is_refused_while_btc_rises_and_opens_once_it_falls(tmp_path, monkeypatch):
    active = _reversal_setup(tmp_path, monkeypatch)
    monkeypatch.setattr(engine.lanes, "NET_CAP_PCT", 100.0)
    _clear()
    from trading import tape

    async def no_tape(symbol):
        return None
    monkeypatch.setattr(tape, "coin_tape", no_tape)
    from trading import coin_lock
    kv.delete_sync(coin_lock._stop_key("ZECUSDT", "short"))

    async def rising():
        return UP
    monkeypatch.setattr(engine.regime, "current", rising)
    leg = asyncio.run(engine._open_mirror_leg(active, "ZECUSDT", "short", 5.0, 0.5, "weekly mirror", "a week", None, {"lane": "weekly"}))
    assert leg is None
    rows = short_gate.records()
    assert len(rows) == 1 and rows[0]["book"] == "auto:weekly" and rows[0]["symbol"] == "ZECUSDT" and rows[0]["price"] == 1248.0
    assert "above its 20-day mean" in rows[0]["why"]

    async def falling():
        return DOWN
    monkeypatch.setattr(engine.regime, "current", falling)
    leg = asyncio.run(engine._open_mirror_leg(active, "ZECUSDT", "short", 5.0, 0.5, "weekly mirror", "a week", None, {"lane": "weekly"}))
    assert leg and not leg.get("error") and leg["direction"] == "short" and len(short_gate.records()) == 1
    _clear()


def test_the_reversal_slot_drops_its_short_picks_before_the_mirrors_see_them(tmp_path, monkeypatch):
    """The prop book, the composite and the index leg take the slot's picks before the lane opens its own legs — so the
    gate acts on the picks themselves, and the mirrors see a slot with no shorts."""
    _reversal_setup(tmp_path, monkeypatch)
    _clear()
    kv.delete_sync(kv.key("auto", "reversal_slot"))
    seen = {"prop": None, "composite": None}

    async def rising():
        return UP
    monkeypatch.setattr(engine.regime, "current", rising)

    async def not_paused():
        return False
    monkeypatch.setattr(engine, "is_paused", not_paused)
    monkeypatch.setattr(engine, "REVERSAL_IN_AUTO", True)
    monkeypatch.setattr(engine, "_lane_history", lambda: [])
    scores = {f"C{i}USDT": (i - 6) / 10 for i in range(12)}
    from autotrader import reversal
    monkeypatch.setattr(reversal, "score", lambda scans: scores)
    from experiments import composite, entry_cells, prop
    from trading import risk_budget

    async def prop_mirror(picks, sc, now=None):
        seen["prop"] = list(picks)
        return []

    async def composite_mirror(picks, sc, now=None):
        seen["composite"] = list(picks)
        return []

    async def no_shadow(*a, **k):
        return 0

    async def no_boost(now=None):
        return {"x": 1.0, "in_cell": False, "live": False, "btc24_pct": None, "why": "off"}
    monkeypatch.setattr(prop, "mirror_reversal", prop_mirror)
    monkeypatch.setattr(composite, "mirror_reversal", composite_mirror)
    monkeypatch.setattr(entry_cells, "shadow_reversal_longs", no_shadow)
    monkeypatch.setattr(entry_cells, "short_boost", no_boost)
    monkeypatch.setattr(risk_budget, "leg_risk", lambda book, now: {"blocked": False, "on": False})
    asyncio.run(engine._reversal_lane([{"symbol": s} for s in scores]))
    assert seen["prop"] == [] and seen["composite"] == []                                   # the slot ran, and the mirrors saw no shorts
    refused = short_gate.records()
    assert len(refused) == engine.REVERSAL_K and all(r["book"] == "auto:reversal" and r["price"] == 1248.0 for r in refused)
    assert {r["symbol"] for r in refused} == set(sorted(scores, key=scores.get)[: engine.REVERSAL_K])
    _clear()
    kv.delete_sync(kv.key("auto", "reversal_slot"))


def test_the_report_carries_the_state_the_rule_and_the_record(monkeypatch):
    _clear()
    from trading import regime

    async def rising():
        return UP
    monkeypatch.setattr(regime, "current", rising)
    rep = asyncio.run(short_gate.report())
    assert rep["rule"] == "bear" and not rep["now"]["open"] and rep["record"]["refused"] == 0 and "measuring" in rep["record"]["verdict"]
    assert "short_regime_lab" in rep["evidence"]
