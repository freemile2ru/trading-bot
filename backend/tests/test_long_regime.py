"""The long regime (2026-11-23): longs open while BTC trends up and only then; the side switches are empty; the reversal lane
buys the names it would sell while the regime is bull; the long gate's two dip-only conditions no longer refuse."""
import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_executor import _reversal_setup                          # noqa: E402

from autotrader import engine                                       # noqa: E402
from storage import state as kv                                     # noqa: E402
from trading import long_regime, short_gate                         # noqa: E402

UP = {"btc_trend": "up", "btc_7d_pct": 3.1}
DOWN = {"btc_trend": "down", "btc_7d_pct": -2.0}
UP_WEEK_DOWN = {"btc_trend": "up", "btc_7d_pct": -1.0}
DOWN_WEEK_UP = {"btc_trend": "down", "btc_7d_pct": 1.4}


def test_the_rule_is_the_short_gate_mirrored_and_fails_open_without_btc():
    assert long_regime.decide(UP, "bull")["open"] and long_regime.decide(UP, "bull")["bull"]
    for r in (DOWN, UP_WEEK_DOWN, DOWN_WEEK_UP):                                           # bear, and the two in-between states
        d = long_regime.decide(r, "bull")
        assert not d["open"] and not d["bull"] and d["why"].startswith("longs gated")
    assert long_regime.decide(UP_WEEK_DOWN, "not_bear")["open"] and long_regime.decide(DOWN_WEEK_UP, "not_bear")["open"]
    assert not long_regime.decide(DOWN, "not_bear")["open"]
    assert long_regime.decide(DOWN, "off")["open"]
    assert long_regime.decide(None, "bull")["open"] and long_regime.decide(None, "bull")["bull"] is None   # no reading: not applied, and not a yes for the flip
    assert long_regime.decide({"btc_trend": "up", "btc_7d_pct": None}, "bull")["open"]     # the week unknown: the mean alone decides
    for r in (UP, DOWN, UP_WEEK_DOWN, DOWN_WEEK_UP):                                       # never both sides at once
        assert not (long_regime.decide(r, "bull")["open"] and short_gate.decide(r, "bear")["open"])


def test_the_shipped_defaults_turn_the_long_side_back_on(monkeypatch):
    """What an instance with no environment of its own runs (the tests pin the 11-17 values in conftest)."""
    import importlib
    import subprocess
    code = ("import os\nfor k in ('LONG_REGIME','LONGS_OFF','LONG_GATE_FLAGS','COPY_SIDES','AUTOTRADER_REVERSAL_FLIP'): os.environ.pop(k, None)\n"
            "os.environ['APP_ENV']='production'\n"
            "from trading import long_regime, sides\nfrom experiments import entry_cells, copy_trading\nfrom autotrader import engine\n"
            "print(long_regime.RULE, list(sides.LONGS_OFF), list(entry_cells.GATE_ACTIVE), copy_trading.COPY_SIDES, engine.REVERSAL_FLIP)")
    env = {k: v for k, v in os.environ.items() if k not in ("LONG_REGIME", "LONGS_OFF", "LONG_GATE_FLAGS", "COPY_SIDES", "AUTOTRADER_REVERSAL_FLIP")}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=os.path.dirname(os.path.dirname(__file__)))
    assert out.stdout.strip().splitlines()[-1] == "bull [] ['funding_paid', 'us_open'] both True", out.stderr[-600:]


def test_the_long_gate_no_longer_refuses_a_long_for_strength(monkeypatch):
    from experiments import entry_cells as ec

    async def strong(symbol, direction, now, price):
        return {"fund_pct": 0.0, "btc24_pct": 3.0, "pre4_pct": 2.5, "hour": 8}               # BTC up on the day, the coin up over 4h
    monkeypatch.setattr(ec, "LONG_GATE", True)
    monkeypatch.setattr(ec, "conditions", strong)
    monkeypatch.setattr(ec, "GATE_ACTIVE", ("funding_paid", "us_open"))
    assert asyncio.run(ec.gate_long("auto:weekly", "SOLUSDT", 1_795_000_000.0, 80.0)) is None

    async def paid(symbol, direction, now, price):
        return {"fund_pct": 0.05, "btc24_pct": 3.0, "pre4_pct": 2.5, "hour": 8}
    monkeypatch.setattr(ec, "conditions", paid)
    why = asyncio.run(ec.gate_long("auto:weekly", "SOLUSDT", 1_795_000_000.0, 80.0))
    assert why and why.startswith("long gate: funding_paid (")                                # the conditions that stayed still refuse


def test_a_lane_long_waits_for_the_bull_regime(tmp_path, monkeypatch):
    active = _reversal_setup(tmp_path, monkeypatch)
    monkeypatch.setattr(engine.lanes, "NET_CAP_PCT", 100.0)
    monkeypatch.setattr(long_regime, "RULE", "bull")
    from experiments import entry_cells
    from trading import sides, tape
    refused = []

    async def no_tape(symbol):
        return None

    async def note(book, symbol, now, price, why):
        refused.append((book, symbol, why))
    monkeypatch.setattr(tape, "coin_tape", no_tape)
    monkeypatch.setattr(entry_cells, "refuse_long", note)
    monkeypatch.setattr(sides, "LONGS_OFF", ())

    async def falling():
        return DOWN
    monkeypatch.setattr(engine.regime, "current", falling)
    assert asyncio.run(engine._open_mirror_leg(active, "ZECUSDT", "long", 5.0, 0.5, "weekly mirror", "a week", None, {"lane": "weekly"})) is None
    assert refused == [("auto:weekly", "ZECUSDT", "regime")]

    async def rising():
        return UP
    monkeypatch.setattr(engine.regime, "current", rising)
    leg = asyncio.run(engine._open_mirror_leg(active, "ZECUSDT", "long", 5.0, 0.5, "weekly mirror", "a week", None, {"lane": "weekly"}))
    assert leg and not leg.get("error") and leg["direction"] == "long" and len(refused) == 1


def test_in_a_bull_regime_the_reversal_slot_buys_the_names_it_would_sell(tmp_path, monkeypatch):
    _reversal_setup(tmp_path, monkeypatch)
    for key in kv.get_sync(short_gate._k("index")) or []:
        kv.delete_sync(short_gate._k("refused", key))
    kv.delete_sync(short_gate._k("index"), kv.key("auto", "reversal_slot"))
    monkeypatch.setattr(long_regime, "RULE", "bull")
    seen = {}

    async def rising():
        return UP

    async def not_paused():
        return False
    monkeypatch.setattr(engine.regime, "current", rising)
    monkeypatch.setattr(engine, "is_paused", not_paused)
    monkeypatch.setattr(engine, "REVERSAL_IN_AUTO", True)
    monkeypatch.setattr(engine, "_lane_history", lambda: [])
    scores = {f"C{i}USDT": (i - 6) / 10 for i in range(12)}
    from autotrader import reversal
    from experiments import composite, entry_cells, prop
    from trading import risk_budget
    monkeypatch.setattr(reversal, "score", lambda scans: scores)

    async def prop_mirror(picks, sc, now=None):
        seen["prop"] = list(picks)
        return []

    async def other_mirror(picks, sc, now=None):
        return []

    async def zero(*a, **k):
        return 0

    async def no_boost(now=None):
        return {"x": 1.0, "in_cell": False, "live": False, "btc24_pct": None, "why": "off"}
    monkeypatch.setattr(prop, "mirror_reversal", prop_mirror)
    monkeypatch.setattr(composite, "mirror_reversal", other_mirror)
    monkeypatch.setattr(entry_cells, "shadow_reversal_longs", zero)
    monkeypatch.setattr(entry_cells, "short_boost", no_boost)
    monkeypatch.setattr(risk_budget, "leg_risk", lambda book, now: {"blocked": True, "why": "test stops before the lane's own legs"})
    asyncio.run(engine._reversal_lane([{"symbol": s} for s in scores]))
    sold = sorted(scores, key=scores.get)[: engine.REVERSAL_K]
    assert seen["prop"] == [(s, "long") for s in sold]                                       # the same names, bought
    assert len(short_gate.records()) == engine.REVERSAL_K                                    # and still written down as refused shorts

    kv.delete_sync(kv.key("auto", "reversal_slot"))
    monkeypatch.setattr(engine, "REVERSAL_FLIP", False)                                      # the switch: flat in a bull tape, as before
    asyncio.run(engine._reversal_lane([{"symbol": s} for s in scores]))
    assert seen["prop"] == []
    kv.delete_sync(kv.key("auto", "reversal_slot"))
