"""The long regime — longs open while BTC trends up, and only then (2026-11-23, the user: "find solutions/workarounds to
why they were switched off and turn them all back on including prod").

Why the longs were off: 351 research-ledger longs lost −$7,283, the entry study found them random, and from 2026-11-12 to
11-18 every long side was switched off (trading/sides.LONGS_OFF, AUTOTRADER_REVERSAL_SIDES=short, COPY_SIDES=short on
production). research/long_side_lab.py asked whether that was the side or the conditions, on three years of 4h data
(2023-10 → 2026-11; the first two years unseen by any lab, hypotheses written first), long legs at the short labs' rules:

                                    2023-10 → 2025-10 (unseen)        2025-10 → 2026-10
  the dip (bottom of the score — what our long lanes bought)
    while BTC is in the bear state    −0.017R a leg                    −0.050R (t −2.7)
    while BTC is in the bull state    −0.006R                          −0.039R (t −1.7)        ← the dip loses everywhere
  the strongest names (the ones the reversal lane sells)
    bear                              −0.014R                          −0.003R
    bull                              +0.024R (t 1.5, 11,180 legs)     +0.040R (t 1.3, 4,060 legs)
    not bear                          +0.023R (t 1.6)                  +0.026R (t 1.1)
  every coin / BTC, bear              −0.013R / −0.021R                −0.036R / −0.079R (t −3.0)
  the month to 2026-11-22 (all bear)  every long book −0.11 to −0.15R a leg (t −2.5 to −2.7)

Read: (1) no long book reached the pre-set bar (t ≥ 2 on the unseen years) — the long side is turned back on because the
user asked, behind the one condition the data agrees on, not because it is proven; (2) longs taken while BTC is in the bear
state lose in every book and every period, so that is where the old record came from; (3) inside an uptrend the long worth
taking is strength, not the dip — the same sign in both periods; (4) the live long gate (experiments/entry_cells.GATE) refused
longs whenever BTC was up on the day or the coin up over 4h, i.e. it only let dips through: the wrong way round.

So: a long may open only while BTC's last daily close is above its 20-day mean AND its 7-day return is positive ("bull" —
the short gate, mirrored; between the two states neither side opens). Refused longs are written down and scored 24h on
through the existing record (entry_cells.refuse_long, switch "regime"). LONG_REGIME=not_bear relaxes it to "anything but the
bear state"; LONG_REGIME=off opens longs in any tape. With it: the side switches are empty by default, production copies both
sides again, the long gate keeps only its funding and US-open conditions, and the reversal lane BUYS its strongest names
while the regime is bull (autotrader/engine.REVERSAL_FLIP) — the names it sells in a bear tape.
Gated: the autotrader's TA entries and every lane leg, weekly_rs, the crypto copy book's longs. Not gated: stock and
commodity copies (not BTC's tape), hedge legs, the burst and cascade books (their own experiments), the trend-long book
(its own 50-day rule).
"""
from __future__ import annotations

import logging
import os

logger = logging.getLogger("trading.long_regime")

RULE = os.getenv("LONG_REGIME", "bull").strip().lower()             # bull | not_bear | off
WHY = "regime"
RULES = {"bull": "BTC's last daily close above its 20-day mean and its 7-day return > 0",
         "not_bear": "BTC not both below its 20-day mean and down on the week",
         "off": "no regime condition on longs"}


def decide(regime: dict | None, rule: str | None = None) -> dict:
    """Whether longs may open under `regime` (trading/regime.current()). Without BTC data the gate does not apply."""
    rule = rule or RULE
    if rule == "off":
        return {"open": True, "bull": None, "rule": rule, "why": "long regime off"}
    if not regime or not regime.get("btc_trend"):
        return {"open": True, "bull": None, "rule": rule, "why": "BTC data unavailable — long regime not applied"}
    above, r7 = regime["btc_trend"] == "up", regime.get("btc_7d_pct")
    bull = above and (r7 is None or r7 > 0)
    bear = (not above) and (r7 is None or r7 <= 0)
    open_ = bull if rule == "bull" else not bear
    parts = [f"BTC {'above' if above else 'below'} its 20-day mean"] + ([f"week {r7:+.1f}%"] if r7 is not None else [])
    return {"open": open_, "bull": bull, "rule": rule, "why": ("longs open — " if open_ else "longs gated — ") + ", ".join(parts),
            "btc_trend": regime["btc_trend"], "btc_7d_pct": r7}


async def state() -> dict:
    from trading import regime
    try:
        r = await regime.current()
    except Exception as e:
        logger.warning("Long regime: regime unavailable (%s)", e)
        r = None
    return decide(r)


async def longs_off() -> str | None:
    """The reason no long may open now, or None."""
    d = await state()
    return None if d["open"] else d["why"]


async def bull() -> bool:
    """True only when BTC is measurably in the bull state (the reversal lane's flip needs a yes, not a missing reading)."""
    return bool((await state()).get("bull")) and RULE != "off"


async def refuse(book: str, symbol: str, now: float, price: float | None, why: str | None = None) -> str:
    """Write the refused long down (scored 24h on with the other refused longs) and say why. The caller opens nothing."""
    why = why or (await state())["why"]
    if price:
        try:
            from experiments import entry_cells
            await entry_cells.refuse_long(book, symbol, now, price, WHY)
        except Exception as e:
            logger.warning("Refused long %s %s not recorded: %s", book, symbol, e)
    return why


def record() -> dict:
    """The longs the regime refused, scored 24h on: what they would have made."""
    from experiments import entry_cells
    rows = [r for r in entry_cells.gated_records(gate_only=False) if r.get("switch") == WHY]
    pct = [r["result"]["coin_pct"] for r in rows if r.get("result")]
    return {"refused": len(rows), "settled": len(pct), "mean_pct": round(sum(pct) / len(pct), 3) if pct else None, "wins": sum(1 for x in pct if x > 0)}


async def report() -> dict:
    return {"rule": RULE, "rule_text": RULES.get(RULE, RULE), "now": await state(), "record": record(),
            "evidence": "research/long_side_lab.py (three years of 4h legs): every long book loses while BTC is in the bear state; in the bull state "
                        "the strongest names made +0.024R a leg on the unseen 2023-25 data and +0.040R on 2025-26 (t 1.3–1.5 — below the pre-set "
                        "bar), the dip lost in both. Longs are on behind this condition at the user's instruction, to be judged forward."}
