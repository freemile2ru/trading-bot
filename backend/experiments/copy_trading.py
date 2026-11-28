"""Copy trading — mirrors consistent lead traders from Binance's copy-trading board and Hyperliquid, on paper.

Why (2026-10-28): both venues publish traders' records and current positions. A leader chosen for consistency —
not headline ROI — and copied only when the trade hasn't already run is a bet on other people's edge, judged by
the same verdict as our own books.

Two sources, one engine:
  binance      the copy-trading leaderboard (data/copy_trading_client.py): profile stats, daily ROI curve, position
               history with open positions and their open time
  hyperliquid  on-chain wallets (data/hyperliquid_client.py): leaderboard windows, live positions, fills — a record
               that can't be curated. Positions carry no open time, so a position is "new" when it first appears
               between two polls; what a wallet already held when tracking began is never copied.
  lighter       on-chain accounts on Lighter's order-book DEX (data/lighter_client.py): a 100k-account P&L leaderboard
               (30-day P&L, ROI, volume, account value), live positions with entries, every trade, a daily P&L series.
               Its markets span crypto, US stock perps and commodities, so one leader can feed all three copy books.
  (Tested and rejected, 2026-10-30: OKX blanks a lead trader's current instrument, entry and size; Bitget's copy-trading
  endpoints are all private; Bybit's and Gate's leader pages sit behind Akamai bot protection; Aster needs a key for
  another trader's positions; dYdX exposes positions by address but has no leaderboard; Paradex needs a JWT; GMX's
  public GraphQL (gmx.squids.live) does expose ranked accounts and open positions and is the next candidate.)

Choosing leaders (daily, LEADERS_N per venue):
  binance   ≥ MIN_COPIERS copiers, ≥ MIN_AUM, copiers in profit, ≥ MIN_DAYS running, drawdown ≤ MAX_MDD, win rate ≥
            MIN_WIN; own curve: ≥ MIN_WEEKS_POS weeks positive and last 30 days positive
  hyperliquid  equity $50k–$20M (bigger is a market maker), month ROI 5–300% (more is deposits, not trading), week
            and all-time positive, monthly turnover 2–300× equity (more is a bot); then the fills say the rest
  both      a readable profile from closed trades: ≥ 10, median hold ≥ 1h (no scalps), losses on record and win
            rate ≤ 95% (the never-loses shape is a martingale); score = curve Sharpe × positive weeks − drawdown

Mirroring (every POLL_S):
  new       a position the leader opened that we haven't seen → judged before entry against THAT leader's record:
              too late (age)    older than LATE_AGE_FRAC of their median hold
              too late (price)  already moved ≥ LATE_MOVE_FRAC of their median winning move in their favour
              already failing   moved against them by more than their median losing move
            skipped trades are recorded and their outcome filled in when the leader closes — the rule is audited
              not worth the fees what is left of their median win (after the move so far) is under FEE_GATE_X × the
                                round trip's costs — a quick BTC scalp pays its fees and little else
  consensus several leaders (any venue) on the same side of a coin at once → recorded on the copy (CONSENSUS_X is 1.0
            since 2026-11-02: at 1.5× it stacked on the risk budget, and two leaders in one name are one view)
  size      the stop sits at STOP_X × THAT leader's median losing move (never tighter than STOP_PCT_MIN, never wider
            than DISASTER_PCT) and the leg is sized so the stop costs RISK_PCT of the book (floor LEG_PCT, cap
            MAX_LEG_PCT of equity); the leader's leverage capped at MAX_LEVERAGE
  exit      the leader halves → we close REDUCE_FRAC and let the rest ride; the leader closes → we close; the stop;
            or MAX_HOLD_H as a backstop. There is no shorter clock: a copy ends when the leader's position does.
            A leader who drops off the daily selection is still followed out of the copies we hold

Re-ruled 2026-11-02 after the first 20 base copies (−$46 net on −$11 gross): fees were a quarter of all gross
movement, six copies were cut at a 24h clock while the leader still held (and they were the best ones), a halving
leader took us out entirely, and one 4% stop cost more than the three best wins together.

Re-ruled 2026-11-04 after one afternoon cost the book 9% (2026-11-04 12:00–16:00 UTC, the same nine copies on the
research machine and in production): the 2% risk rule at a 1% stop asked for 2× equity a leg, so the 100% cap made
every leg the whole book with a stop one per cent away; six of those at once put the book 5× long and short, and
the $100 profit lock on a $32k leg armed at +0.3% — winners left at +0.1R while the stops cost −1.1R each. Now a
leg risks 0.5% of the book, is never more than a quarter of it, the stop is never tighter than 2%, a book never has
more than 1.5× its equity on, a book that has lost 3% today opens nothing more until tomorrow, and the lock arms no
earlier than one R.

Sized by record (2026-11-04): a leader with LEADER_PROBATION_N closed copies at average R ≤ 0 is not copied for
LEADER_PROBATION_DAYS after their last copy closed; a venue with VENUE_MEASURE_N closed copies at average R ≤ 0 is
copied at VENUE_MEASURE_X size until its record turns. Review rule, set the same day: stops, consensus and the
variants stay as they are until the crypto book has 40 closed copies under the 2026-11-04 sizing.

Second look (2026-11-08, the user's ask after prod's first dozen copies): before a copy is taken, our own read of the tape
(experiments/copy_second_look.py) — an opposite position of ours on the coin, or Claude disagreeing on top of a tape concern,
blocks it (a recorded skip, judged like every skip); one tape concern halves the leg; every copy carries the read so the
views are judged by what they earned. COPY_SECOND_LOOK=record keeps the reads without acting on them.

Sized by pattern (2026-11-06, the user's call after prod's first eight copies, overriding the 40-copy review rule): the
eight split along lines the larger samples had already shown — four of five winners were shorts, both big losers
followed 15–20× leaders, no loser ever reached +0.25R, and one Lighter leader's ZEC shorts were the whole result. So:
  cap       a position whose leader runs above MAX_LEADER_LEVERAGE is not copied; one leader never has more than
            MAX_PER_LEADER copies open across the copy books
  pattern   our own record, the last RECORD_N closed copies per cell, sizes a copy once a cell has PATTERN_N copies:
            the side (long/short), the leader's leverage bucket (≤10× / >10×) and the leader each multiply the leg by
            PATTERN_UP when their average R is above zero and PATTERN_DOWN when it is not (the leader's losing cell is
            probation, a block); the product is bounded and the leg never exceeds the MAX_LEG_PCT cap
  week      the leader's OWN closes this week, as their feed reports them (every closed position we see, kept
            WEEK_DAYS days): WEEK_N or more closes winning ≥ 60% with a positive sum → PATTERN_UP; a losing sum or
            ≤ 40% winners → PATTERN_DOWN; fewer closes or a mixed week → 1. A thin start: on-chain leaders' closes are
            only seen from the moment we track them

Variants (2026-10-30): after two days with nothing copied — every position the leaders held pre-dated tracking or
was past a quarter of their hold — three alternatives run beside the base rule in every market. They had a $611
wallet each until 2026-11-02; since then every rule of a market trades in that market's one book and is judged by
the `variant` tag on its copies (one position still goes to exactly one rule — see route()) (VARIANTS):
  wide   the same bar, WIDE_N leaders a venue instead of LEADERS_N: more positions to see open
  fast   LEADERS_N leaders a venue chosen among those whose median hold is ≤ FAST_HOLD_H: they open more often
  late   the base leaders, but a position up to their whole median hold old is still copied at LATE_SIZE_X size
         when the move so far is small (≤ LATE_SMALL_FRAC of their median win)
The daily selection keeps a pool of every leader that passed (up to WIDE_N a venue, plus fast ones found further
down the board); each variant reads its own list from that pool.
"""
from __future__ import annotations

import logging
import os
import statistics
import time

from storage import state as kv
from experiments import copy_second_look as second_look
from trading import book_switches, coin_lock, monitor, tape

logger = logging.getLogger("experiments.copy_trading")

BOOK = "copy_trading"
LABEL = "Copy trading (Binance & Hyperliquid leaders)"
VENUES = ("binance", "hyperliquid", "lighter")
LEADERS_N = int(os.getenv("COPY_LEADERS_N", "5"))                 # per venue
REFRESH_LEADERS_S = 24 * 3600
POLL_S = int(os.getenv("COPY_POLL_S", "90"))
MIN_COPIERS, MIN_AUM, MIN_DAYS = 50, 100_000.0, 90
MAX_MDD, MIN_WIN, MIN_WEEKS_POS = 30.0, 50.0, 60.0
MIN_HOLD_H, MAX_WIN = 1.0, 95.0
HL_EQUITY = (50_000.0, 20_000_000.0)
HL_MONTH_ROI = (0.05, 3.0)
HL_TURNOVER = (2.0, 300.0)
LT_TURNOVER = (2.0, 60.0)                # Lighter: above ~60× a month the board is market makers filling thousands of times a day
# Sizing by risk (2026-11-01, "real-world P&L numbers"): a copy risks RISK_PCT of the book at its stop, so
# notional = equity × RISK_PCT / stop%. Since 2026-11-02 the stop is STOP_X × the leader's median losing move
# (DISASTER_PCT was the stop before, and at 4% a stop cost three typical wins): on a $20k book, a leader whose median
# loss is 1% gets a 2% stop and a $20k leg, where their typical 1.3% win is ~$260 and the stop −$400.
RISK_PCT = float(os.getenv("COPY_RISK_PCT", "0.5"))                # 0.5 since 2026-11-04 (was 2): see the re-rule note below
LEG_PCT = float(os.getenv("COPY_LEG_PCT", "10"))                  # floor: 10% of equity a copy (25% was the whole rule from 10-29 to 10-31)
from trading import risk_budget as _risk_budget                   # the daily risk budget (2026-11-14) scales the copy caps with it
MAX_LEG_PCT = float(os.getenv("COPY_MAX_LEG_PCT", "100" if _risk_budget.ENABLED else "25"))   # cap: a leg is never more than this share of the book (a quarter until 2026-11-14; a $1.7k risk at a 2% stop is 2.5× a $33k book, so the whole book under the budget)
MAX_GROSS_PCT = float(os.getenv("COPY_MAX_GROSS_PCT", "300" if _risk_budget.ENABLED else "150"))   # everything open in a book together (1.5× its equity until 2026-11-14)
MAX_RISK_PCT = float(os.getenv("COPY_MAX_RISK_PCT", "1"))        # a copy never risks more than this share of the book at its stop, whatever the budget and the record multipliers
                                                                   # say (2026-11-17: a LIT short on the research instance risked $568 = 2.1% of a $29k book — the budget's $358 leg
                                                                   # × 1.25 for the shorts cell × 1.25 for the leader's week — and lost −$605 in 21 minutes; replayed on both
                                                                   # ledgers the cap removes 18 of the research book's 24 legs over $400 and costs prod ~$10 over 45 copies)
DAY_LOSS_HALT_PCT = float(os.getenv("COPY_DAY_LOSS_HALT_PCT", "3"))   # a book that has lost this much of itself today (closed) opens nothing more until the next UTC day
# Sized by record (2026-11-04, the lane allocator's idea applied to the people we copy): on the research machine one
# Hyperliquid wallet cost −$1,789 over 7 copies and the venue −$2,704 over 13, while Lighter's 43 copies lost −$561.
LEADER_PROBATION_N = int(os.getenv("COPY_LEADER_PROBATION_N", "5"))       # a leader with this many closed copies and average R ≤ 0…
LEADER_PROBATION_DAYS = float(os.getenv("COPY_LEADER_PROBATION_DAYS", "7"))   # …is not copied for this long after their last copy closed
VENUE_MEASURE_N = int(os.getenv("COPY_VENUE_MEASURE_N", "10"))           # a venue with this many closed copies and average R ≤ 0 copies at…
VENUE_MEASURE_X = float(os.getenv("COPY_VENUE_MEASURE_X", "0.25"))       # …this fraction of size until its record turns
RECORD_N = 20                                                             # the record is the last this-many closed copies
RULE_SINCE = 1793984400.0                 # 2026-11-06 17:00 UTC: the leverage and per-leader caps and the pattern/week sizing went live;
                                          # copies opened before stay on record, out of the verdict (trading/verdicts.rule_since)
MAX_LEADER_LEVERAGE = float(os.getenv("COPY_MAX_LEADER_LEVERAGE", "10"))   # 2026-11-06: the 15× and 20× leaders were prod's two big losers
MAX_PER_LEADER = int(os.getenv("COPY_MAX_PER_LEADER", "2"))               # open copies of one leader across the copy books
PATTERN_N = int(os.getenv("COPY_PATTERN_N", "8"))                         # a cell sizes once it has this many closed copies
PATTERN_UP, PATTERN_DOWN = 1.25, 0.5                                      # a cell with average R > 0 / ≤ 0
PATTERN_X_RANGE = (0.25, 2.0)
WEEK_N, WEEK_DAYS = 3, 7.0                                                # the leader's own week: closes needed, and how long a close counts
MAX_LEVERAGE = int(os.getenv("COPY_MAX_LEVERAGE", "10"))          # 10× cap since 2026-10-29 (was 5)
MAX_OPEN = int(os.getenv("COPY_MAX_OPEN", "6"))                   # 6 since 2026-11-01 (was 12): at 2% risk a copy, six copies put 12% of the book at risk
LATE_AGE_FRAC, LATE_MOVE_FRAC, ADVERSE_FRAC = 0.25, 0.5, 1.0
CONSENSUS_X = float(os.getenv("COPY_CONSENSUS_X", "1"))           # 1.0 since 2026-11-02: at 1.5 a two-leader SK Hynix long risked 3% of the book and lost −$621 on
                                                                  # its stop; two leaders on one venue in one name is one view, not two, so consensus is recorded, not sized
MAX_LEG_PCT_BY_MARKET = {"stocks": 25.0, "futures": 25.0}         # a single stock or commodity perp: the same quarter (they gap at the home market's open), never above MAX_LEG_PCT
DISASTER_PCT = float(os.getenv("COPY_DISASTER_PCT", "4"))         # the widest stop a copy gets (and the stop for a leader without a loss profile)
STOP_X = float(os.getenv("COPY_STOP_X", "2"))                     # the stop: STOP_X × the leader's median losing move, bounded STOP_PCT_MIN..DISASTER_PCT
from trading import stop_floor as _stop_floor
STOP_PCT_MIN = _stop_floor.MIN_STOP_PCT["crypto"]                 # 2 since 2026-11-04 (was 1): a 1% stop on a crypto perp is intraday noise; the programme's floor since 2026-11-20
FEE_GATE_X = float(os.getenv("COPY_FEE_GATE_X", "3"))             # what is left of the leader's median win must cover the round trip this many times
REDUCE_FRAC = 0.5                                                 # the leader halves → we close this much and ride the rest to their close
MAX_HOLD_H = 7 * 24                                               # the only clock, a backstop: the copy otherwise ends when the leader's position does
BE_PCT = float(os.getenv("COPY_BE_PCT", "2")) or None            # 2026-11-17 the profit floor: a copy that has been this % up never closes at a loss
                                                                  # (trading/exits be_at_pct; 0 switches it off). Set after the NEAR copy of 11-16 went
                                                                  # +$618 → −$420 under a lock that arms at 3%: replayed +$441 (prod, 44) / +$565 (local, 148).
# 2026-11-28 (the user, after a third day of losses led by stock shorts: "build them"): no copy SHORT in the markets of
# SHORTS_OFF — stocks. The stock-copy shorts lost on every bad day from 11-25: SOXL −$523, CRWV twice, PLTR, STRC, and ANT
# shorted twice inside 13 hours on production (−$204, −$283) while it rose 8% in one US session; production −$487 on
# 11-27 alone, the Mac about −$740 with the composite's mirrors. research/stock_copy_lab.py (11-24) had already read
# their record as the stock tape, not leader skill, and nothing gates them on the stock market. Each refused short is
# written down at its price and scored when the leader closes, like every skip; the switch is read again when 30 of
# its refusals have an outcome (back on if they averaged above zero). COPY_SHORTS_OFF= (empty) restores them.
SHORTS_OFF = {m.strip() for m in os.getenv("COPY_SHORTS_OFF", "stocks").split(",") if m.strip()}
# 2026-11-28: no copy of a name for REENTRY_H hours after a copy of it closed at a loss, any copy book, either side.
# The case: production's ANT short stopped at −$204 on 11-27 02:50 and the same short was copied again at 15:20, −$283
# in two hours. One case, so this stops a repeat; it does not claim an edge. COPY_REENTRY_H=0 switches it off.
REENTRY_H = float(os.getenv("COPY_REENTRY_H", "24"))


def recent_loss(wallets: dict, symbol: str, now: float, hours: float | None = None) -> str | None:
    """Why `symbol` may not be copied again yet: a copy of it closed at a loss inside the last REENTRY_H hours (any copy book)."""
    from datetime import datetime
    hours = REENTRY_H if hours is None else hours
    if hours <= 0:
        return None
    for w in {id(w): w for w in wallets.values()}.values():
        for t in w.all_trades()["closed"][-60:]:
            if t.get("symbol") != symbol or (t.get("pnl_usd") or 0) >= 0 or not t.get("closed_at"):
                continue
            ago_h = (now - datetime.fromisoformat(t["closed_at"]).timestamp()) / 3600
            if 0 <= ago_h < hours:
                return f"a copy of {symbol} closed at −${-t['pnl_usd']:,.0f} {ago_h:.0f}h ago (no re-entry for {hours:g}h after a losing exit)"
    return None


COPY_SIDES = os.getenv("COPY_SIDES", "both")                      # 2026-11-23 (the user: "turn them all back on including prod"): both sides everywhere;
                                                                  # a crypto copy long still waits for the long regime (trading/long_regime.py). Was:
                                                                  # 2026-11-17 (the user: "turn off the copy longs in production until we have more
                                                                  # data and winning streaks for local longs"): production copies shorts only; local
                                                                  # keeps both so the long record keeps growing. Each refused long is written down and
                                                                  # scored 24h on (entry_cells.refuse_long → switch_records("side_off")). Pre-registered
                                                                  # way back: the local copy longs' last 20 at ≥ +0.1R with both halves positive.
LONGS_BACK_R, LONGS_BACK_N = 0.1, 20
BE_LIVE = book_switches.PRODUCTION or os.getenv("COPY_BE_LIVE", "false").lower() == "true"
                                                                  # …live on production only (the user, 2026-11-17); locally it runs as the manual_lock_floor
                                                                  # shadow beside every copy and is judged by floor_audit on the bits shadow's terms.
SKIP_KEEP = 300
WIDE_N = int(os.getenv("COPY_WIDE_N", "15"))                      # leaders a venue for the "wide" variant
FAST_HOLD_H = float(os.getenv("COPY_FAST_HOLD_H", "24"))          # "fast" variant: leaders whose median hold is at most this
LATE_AGE_FRAC_LATE, LATE_SMALL_FRAC, LATE_SIZE_X = 1.0, 0.25, 0.5  # "late" variant: up to a whole hold old, move ≤ ¼ of their win, half size
MAX_CANDIDATES = {"binance": 45, "hyperliquid": 80, "lighter": 60}   # how far down each board the selection reads
VARIANTS: dict[str, dict] = {
    "base": {"label": "Base rule", "note": f"{LEADERS_N} leaders a venue; copy within ¼ of their hold and before half their typical win."},
    "wide": {"label": "More leaders", "note": f"The same bar, {WIDE_N} leaders a venue — more positions to catch opening. Since 2026-11-02 no leg against BTC's 24h VWAP tape.", "tape_gate": True},
    "fast": {"label": "Faster traders", "note": f"{LEADERS_N} leaders a venue chosen among those holding ≤ {FAST_HOLD_H:g}h — they open more often."},
    "late": {"label": "Late entries, half size", "note": f"Base leaders; a position up to their whole hold old is still copied at {LATE_SIZE_X:g}× size when it has moved ≤ {LATE_SMALL_FRAC:g} of their typical win."},
}
MARKETS = ("crypto", "stocks", "futures")
# The 40-copy review (2026-11-24; the freeze of 2026-11-04 ended at production's 44th crypto copy). Copies since 11-04, R on
# the leg's own risk — production (44) and the research machine (100):
#   stops       no stop bucket separates on either ledger (the 11-04 hint "2–4% won 8/8" did not repeat): unchanged
#   consensus   shorts with 2+ leaders: +0.03R vs +0.16R alone on production, +0.02R vs −0.24R locally — opposite signs:
#               still recorded, still not sized (CONSENSUS_X 1.0)
#   variants    crypto "fast" −0.67R over 6 (1 won) and −0.44R over 10; "wide" −0.14R over 7 and −0.19R over 53 (−$3,597,
#               most of the local loss); "base" +0.16R over 30 (70% won) and 0.00R over 36. Both lose on both ledgers, so
#               they are OFF for crypto: VARIANTS_OFF. The stock book's variants do not separate and stay.
#   their week  not one of the three, read beside them: copies of a leader whose own week was losing (week ×0.5) made −0.39R
#               over 9 (2 won) and −0.66R over 9 (1 won). Halving them was half an answer; on crypto they are now refused
#               (WEEK_BLOCK). On stocks the same cell is positive (+0.52R over 3, +0.10R over 6) and stays halved.
# What is left — base and late, the leader's week not losing — made +0.20R over 29 on production (t 1.4) and 0.00R over 36
# locally: this stops two losses, it does not show an edge. A refused position is written down with its price and scored
# like every skip; both rules are read again when 30 of their refusals have an outcome.
VARIANTS_OFF: dict[str, set[str]] = {"crypto": {v.strip() for v in os.getenv("COPY_CRYPTO_VARIANTS_OFF", "fast,wide").split(",") if v.strip()}}
WEEK_BLOCK = {m.strip() for m in os.getenv("COPY_WEEK_BLOCK", "crypto").split(",") if m.strip()}    # markets where a leader's losing week refuses the copy

_state = {"last_poll": 0.0}
_perp_cache: dict = {"at": 0.0, "symbols": set(), "market": {}}     # Binance's perps (crypto and TradFi) and each one's asset class

# ── The record (data/copy_trading.db): what every leader held at every poll, the price then, and what we did ──
# Kept so the too-late rule, the leaders' own edge and alternative copy rules can be studied later on real history.
LOG_DB = os.path.join(os.path.dirname(__file__), "..", "data", "copy_trading.db")
LOG_SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    poll_ts REAL NOT NULL, leader_id TEXT NOT NULL, venue TEXT, position_id TEXT NOT NULL, symbol TEXT, side TEXT,
    entry REAL, leverage REAL, remaining REAL, mark REAL, moved_pct REAL, opened_ts REAL, state TEXT,
    PRIMARY KEY (poll_ts, leader_id, position_id));
CREATE INDEX IF NOT EXISTS ix_obs_pos ON observations(leader_id, position_id, poll_ts);
CREATE TABLE IF NOT EXISTS leader_snapshots (ts REAL NOT NULL, leader_id TEXT NOT NULL, venue TEXT, data TEXT NOT NULL, PRIMARY KEY (ts, leader_id));
"""


def _log_con():
    import sqlite3
    con = sqlite3.connect(LOG_DB, timeout=10)
    con.executescript(LOG_SCHEMA)
    return con


def log_observations(now: float, by_leader: dict, venues: dict[str, str]) -> int:
    rows = [(now, lid, venues.get(lid), p.get("position_id"), p["symbol"], p["side"], p.get("entry"), p.get("leverage"), p.get("remaining"),
             p.get("mark"), p.get("moved_pct"), p.get("opened_ts"), p.get("state")) for lid, ps in by_leader.items() for p in ps]
    if not rows:
        return 0
    con = _log_con()
    with con:
        con.executemany("INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.close()
    return len(rows)


def log_leaders(now: float, chosen: list[dict]) -> None:
    import json
    con = _log_con()
    with con:
        con.executemany("INSERT OR IGNORE INTO leader_snapshots VALUES (?,?,?,?)",
                        [(now, L["id"], L.get("venue"), json.dumps({k: v for k, v in L.items() if k != "curve"}, default=str)) for L in chosen])
    con.close()


def log_status() -> dict:
    try:
        con = _log_con()
        n, first, last = con.execute("SELECT COUNT(*), MIN(poll_ts), MAX(poll_ts) FROM observations").fetchone()
        positions = con.execute("SELECT COUNT(DISTINCT leader_id || ':' || position_id) FROM observations").fetchone()[0]
        snaps = con.execute("SELECT COUNT(DISTINCT ts) FROM leader_snapshots").fetchone()[0]
        con.close()
    except Exception as e:
        logger.debug("copy log unavailable: %s", e)
        return {"observations": 0, "positions": 0, "since": None, "through": None, "selections": 0, "db": LOG_DB}
    return {"observations": n, "positions": positions, "since": first, "through": last, "selections": snaps, "db": LOG_DB}


def observations(leader_id: str | None = None, since: float | None = None, limit: int = 5000) -> list[dict]:
    """Rows from the record, oldest first — the input for a later lab."""
    con = _log_con()
    con.row_factory = __import__("sqlite3").Row
    q, args = "SELECT * FROM observations WHERE poll_ts >= ?", [since or 0.0]
    if leader_id:
        q += " AND leader_id = ?"
        args.append(leader_id)
    rows = [dict(r) for r in con.execute(q + " ORDER BY poll_ts LIMIT ?", args + [limit])]
    con.close()
    return rows


def _k(*parts: str) -> str:
    return kv.key("copy", *parts)


async def _perps(now: float) -> set[str]:
    """Binance's USDT perps, crypto and TradFi (stock, commodity) alike — what a leader's position can be mirrored into."""
    if now - _perp_cache["at"] > 3600 or not _perp_cache["symbols"]:
        from data.binance_client import fetch_perpetual_info
        try:
            info = await fetch_perpetual_info()
            _perp_cache.update(at=now, symbols=set(info), market=info)
        except Exception as e:
            logger.debug("perp list unavailable: %s", e)
    return _perp_cache["symbols"]


# ── Leaders ────────────────────────────────────────────────────────────────────

def pool() -> list[dict]:
    """Every leader the last selection passed, best score first, with their profiles."""
    d = kv.get_sync(_k("leaders")) or {}
    return d.get("pool") or d.get("leaders") or []


def leaders(variant: str = "base") -> list[dict]:
    """The leaders a variant follows, read from the pool: base/late = the top LEADERS_N a venue, wide = the top WIDE_N,
    fast = the top LEADERS_N among those holding ≤ FAST_HOLD_H."""
    out = []
    for venue in VENUES:
        Ls = [L for L in pool() if (L.get("venue") or "binance") == venue]
        if variant == "fast":
            Ls = [L for L in Ls if (L.get("profile") or {}).get("median_hold_h") and L["profile"]["median_hold_h"] <= FAST_HOLD_H]
        out += Ls[:WIDE_N if variant == "wide" else LEADERS_N]
    return out


def variants_of(leader_id: str, follows: dict[str, set[str]] | None = None) -> list[str]:
    """Which rules follow a leader; pass `follows` (variant → ids) when asking for many leaders at once."""
    follows = follows if follows is not None else {v: {L["id"] for L in leaders(v)} for v in VARIANTS}
    return [v for v in VARIANTS if leader_id in follows[v]]


def leaders_refreshed_at() -> float | None:
    return (kv.get_sync(_k("leaders")) or {}).get("at")


def markets_traded(symbols: list[str | None]) -> dict[str, int]:
    """How many of a leader's positions (history + open) fall in each of our markets — the Copy tab shows a leader
    under a market only when they actually trade it."""
    out: dict[str, int] = {}
    for sym in symbols:
        if sym:
            m = market_of(sym)
            out[m] = out.get(m, 0) + 1
    return out


def profile_from_history(rows: list[dict]) -> dict:
    """What closed positions say: typical hold and typical price moves. Binance rows carry ROI on margin (÷ leverage
    gives the price move); Hyperliquid episodes carry the move directly."""
    closed = [r for r in rows if r.get("closed_ts") and r.get("opened_ts")]
    if len(closed) < 10:
        return {"n": len(closed), "median_hold_h": None, "win_move_pct": None, "loss_move_pct": None, "win_rate": None}
    holds = [(r["closed_ts"] - r["opened_ts"]) / 3600 for r in closed]
    moves = [r["move_pct"] if "move_pct" in r else r["roi"] / (r.get("leverage") or 1.0) * 100 for r in closed]
    wins, losses = [m for m in moves if m > 0], [-m for m in moves if m <= 0]
    span_days = max((max(r["closed_ts"] for r in closed) - min(r["opened_ts"] for r in closed)) / 86400, 1)
    return {"n": len(closed), "median_hold_h": round(statistics.median(holds), 1),
            "win_move_pct": round(statistics.median(wins), 3) if wins else None,
            "loss_move_pct": round(statistics.median(losses), 3) if losses else None,
            "win_rate": round(100 * len(wins) / len(closed), 1), "trades_per_day": round(len(closed) / span_days, 2)}


def passes(row: dict, stats: dict) -> str | None:
    """Why a Binance leaderboard row fails the consistency bar, or None when it passes."""
    if row["copiers"] < MIN_COPIERS:
        return f"{row['copiers']} copiers"
    if row["aum"] < MIN_AUM:
        return f"AUM ${row['aum']:,.0f}"
    if row["copier_pnl"] <= 0:
        return "copiers losing"
    if row["mdd"] > MAX_MDD:
        return f"drawdown {row['mdd']:.0f}%"
    if row["win_rate"] < MIN_WIN:
        return f"win rate {row['win_rate']:.0f}%"
    return curve_passes(stats)


def curve_passes(stats: dict) -> str | None:
    if (stats.get("days") or 0) < 30:
        return f"{stats.get('days')} days of curve"
    if (stats.get("weeks_positive_pct") or 0) < MIN_WEEKS_POS:
        return f"{stats.get('weeks_positive_pct')}% of weeks positive"
    if (stats.get("last_30d_pct") or 0) <= 0:
        return "last 30 days negative"
    return None


def hl_passes(row: dict) -> str | None:
    """Why a Hyperliquid wallet fails the cheap bar (before its fills are read), or None."""
    eq = row["equity"]
    if not (HL_EQUITY[0] <= eq <= HL_EQUITY[1]):
        return f"equity ${eq:,.0f}"
    m = row["month"]["roi"]
    if not (HL_MONTH_ROI[0] <= m <= HL_MONTH_ROI[1]):
        return f"month ROI {m * 100:.0f}%"
    if row["week"]["roi"] <= 0 or row["all"]["roi"] <= 0 or row["month"]["pnl"] <= 0:
        return "a window negative"
    turn = row["month"]["volume"] / eq if eq else 0
    if not (HL_TURNOVER[0] <= turn <= HL_TURNOVER[1]):
        return f"turnover {turn:.0f}× a month"
    return None


def lighter_passes(row: dict) -> str | None:
    """Why a Lighter leaderboard row fails the cheap bar (the Hyperliquid one: size, month ROI, turnover), or None."""
    eq = row["account_value"]
    if not (HL_EQUITY[0] <= eq <= HL_EQUITY[1]):
        return f"equity ${eq:,.0f}"
    m = row["roi"] / 100
    if not (HL_MONTH_ROI[0] <= m <= HL_MONTH_ROI[1]):
        return f"month ROI {m * 100:.0f}%"
    if row["pnl"] <= 0:
        return "month P&L negative"
    turn = row["volume"] / eq if eq else 0
    if not (LT_TURNOVER[0] <= turn <= LT_TURNOVER[1]):
        return f"turnover {turn:.0f}× a month"
    return None


def profile_passes(prof: dict) -> str | None:
    """Shapes we can't or shouldn't copy: too few closed trades, scalps faster than our poll, or the never-loses
    pattern (every trade a winner, no recorded loss) that marks a grid/martingale that holds losers until it blows up."""
    if (prof.get("n") or 0) < 10:
        return f"{prof.get('n')} closed trades"
    if not prof.get("median_hold_h") or prof["median_hold_h"] < MIN_HOLD_H:
        return f"median hold {prof.get('median_hold_h')}h — scalper"
    if prof.get("loss_move_pct") is None or (prof.get("win_rate") or 0) > MAX_WIN:
        return f"win rate {prof.get('win_rate')}% with no recorded losses — martingale shape"
    return None


def score(stats: dict) -> float:
    return round((stats.get("sharpe") or 0) * (stats.get("weeks_positive_pct") or 0) / 100 - (stats.get("mdd_pct") or 0) / 100, 3)


async def _select_binance(now: float) -> list[dict]:
    from data import copy_trading_client as cc
    pool: dict[str, dict] = {}
    for sort in ("ROI", "PNL", "SHARP_RATIO", "COPIER_PNL"):
        try:
            for r in await cc.leaderboard("90D", sort, 1, 50):
                pool.setdefault(r["id"], r)
        except Exception as e:
            logger.warning("Binance leaderboard %s unavailable: %s", sort, e)
    scored = []
    for r in pool.values():
        stats = cc.curve_stats(r["curve"])
        if passes(r, stats):
            continue
        thin = r["curve"][:: max(1, len(r["curve"]) // 45)]
        scored.append({**{k: v for k, v in r.items() if k != "curve"}, "curve": thin, "stats": stats, "score": score(stats), "venue": "binance"})
    scored.sort(key=lambda x: -x["score"])
    chosen = []
    for r in scored[:MAX_CANDIDATES["binance"]]:
        if _pool_full(chosen):
            break
        try:
            det = await cc.detail(r["id"])
            if (now - det["start_ts"]) / 86400 < MIN_DAYS or det["status"] != "ACTIVE":
                continue
            hist = await cc.positions(r["id"], pages=2)
        except Exception as e:
            logger.debug("Leader %s detail unavailable: %s", r["id"], e)
            continue
        prof = profile_from_history(hist)
        if profile_passes(prof):
            continue
        chosen.append({**r, "nickname_en": det.get("nickname_en"), "days_running": round((now - det["start_ts"]) / 86400),
                       "leverage_tier": det.get("leverage_tier"), "badge": det.get("badge"), "profile": prof,
                       "markets": markets_traded([h.get("symbol") for h in hist])})
    return chosen


MARKET_LEADERS_MIN = 2                   # keep reading a board until at least this many passers trade stock perps, and commodity perps
LT_BOARD_DEPTH = 500                     # Lighter accounts read from the 30-day P&L board (its biggest-position asset says who trades what)


def _pool_full(chosen: list[dict]) -> bool:
    """Enough for every variant and every market: WIDE_N passers, of which LEADERS_N are fast and MARKET_LEADERS_MIN trade
    stocks and commodities — or the board is read to its cap."""
    fast = sum(1 for L in chosen if (L.get("profile") or {}).get("median_hold_h") and L["profile"]["median_hold_h"] <= FAST_HOLD_H)
    stocks = sum(1 for L in chosen if (L.get("markets") or {}).get("stocks"))
    futures = sum(1 for L in chosen if (L.get("markets") or {}).get("futures"))
    return len(chosen) >= WIDE_N and fast >= LEADERS_N and stocks >= MARKET_LEADERS_MIN and futures >= MARKET_LEADERS_MIN


async def _select_hyperliquid(now: float) -> list[dict]:
    from data import copy_trading_client as cc
    from data import hyperliquid_client as hl
    try:
        board = await hl.leaderboard()
    except Exception as e:
        logger.warning("Hyperliquid leaderboard unavailable: %s", e)
        return []
    import asyncio
    cands = [r for r in board if hl_passes(r) is None]
    cands.sort(key=lambda r: -(r["month"]["roi"] * min(r["all"]["roi"], 3.0)))
    chosen = []
    for i, r in enumerate(cands[:MAX_CANDIDATES["hyperliquid"]]):
        if _pool_full(chosen):
            break
        if i:
            await asyncio.sleep(0.6)                      # the public info API rate-limits bursts
        try:
            f = await hl.fills(r["address"], hl.now_ms() - 60 * 86400 * 1000)
        except Exception as e:
            logger.debug("Hyperliquid fills for %s unavailable: %s", r["address"], e)
            continue
        eps = hl.episodes(f)
        prof = profile_from_history(eps)
        if profile_passes(prof):
            continue
        perps = await _perps(now)
        curve = hl.pnl_curve(f, r["equity"])
        stats = cc.curve_stats(curve, active_only=True)
        if curve_passes(stats) or (stats.get("active_weeks") or 0) < 4:
            continue
        chosen.append({"id": r["address"], "venue": "hyperliquid", "nickname": r.get("name") or f"{r['address'][:6]}…{r['address'][-4:]}",
                       "nickname_en": r.get("name"), "roi": round(r["month"]["roi"] * 100, 2), "mdd": stats.get("mdd_pct") or 0.0,
                       "win_rate": prof["win_rate"], "copiers": 0, "aum": r["equity"], "copier_pnl": r["month"]["pnl"],
                       "sharpe": stats.get("sharpe"), "curve": curve[:: max(1, len(curve) // 45)], "stats": stats, "score": score(stats),
                       "days_running": None, "leverage_tier": None, "badge": "on-chain", "profile": prof,
                       "markets": markets_traded([hl.binance_symbol(e["coin"], perps) for e in eps]),
                       "turnover": round(r["month"]["volume"] / r["equity"], 1) if r["equity"] else None})
    chosen.sort(key=lambda x: -x["score"])
    return chosen


async def _select_lighter(now: float) -> list[dict]:
    from data import copy_trading_client as cc
    from data import lighter_client as lt
    import asyncio
    try:
        board = {}
        for off in range(0, LT_BOARD_DEPTH, 100):           # deep enough to reach the accounts whose biggest position is a stock or a commodity
            for r in await lt.leaderboard("30d", "pnl", 100, off):
                board.setdefault(r["address"], r)
            await asyncio.sleep(0.2)
        for r in await lt.leaderboard("30d", "roi", 100):
            board.setdefault(r["address"], r)
    except Exception as e:
        logger.warning("Lighter leaderboard unavailable: %s", e)
        return []
    perps = await _perps(now)
    cands = [r for r in board.values() if r.get("address") and lighter_passes(r) is None]

    def _non_crypto(r: dict) -> bool:
        sym = lt.binance_symbol(r.get("biggest_asset") or "", perps)
        return bool(sym) and market_of(sym) != "crypto"
    # Accounts concentrated in stock or commodity perps go first — the stock and commodity copy books need them most —
    # then everyone else by the month's return; the profile and curve do the rest.
    cands.sort(key=lambda r: (not _non_crypto(r), -r["roi"]))
    chosen = []
    for i, r in enumerate(cands[:MAX_CANDIDATES["lighter"]]):
        if _pool_full(chosen):
            break
        if i:
            await asyncio.sleep(0.3)
        try:
            idx = await lt.account_index(r["address"])
            if idx is None:
                continue
            rows = await lt.trades(idx, int((now - 60 * 86400) * 1000))
            series = await lt.pnl_series(idx, 60)
        except Exception as e:
            logger.debug("Lighter account %s unavailable: %s", r["address"], e)
            continue
        eps = lt.episodes(rows, idx)
        prof = profile_from_history(eps)
        if profile_passes(prof):
            continue
        perps = await _perps(now)
        curve = lt.roi_curve(series, r["account_value"])
        stats = cc.curve_stats(curve, active_only=True)
        if curve_passes(stats) or (stats.get("active_weeks") or 0) < 4:
            continue
        chosen.append({"id": f"lighter:{idx}", "venue": "lighter", "index": idx, "address": r["address"],
                       "nickname": f"{r['address'][:6]}…{r['address'][-4:]}", "nickname_en": None,
                       "roi": round(r["roi"], 2), "mdd": stats.get("mdd_pct") or 0.0, "win_rate": prof["win_rate"], "copiers": 0,
                       "aum": r["account_value"], "copier_pnl": r["pnl"], "sharpe": stats.get("sharpe"),
                       "curve": curve[:: max(1, len(curve) // 45)], "stats": stats, "score": score(stats), "days_running": None,
                       "leverage_tier": None, "badge": "on-chain", "profile": prof,
                       "markets": markets_traded([lt.binance_symbol(e["coin"], perps) for e in eps]),
                       "turnover": round(r["volume"] / r["account_value"], 1) if r["account_value"] else None})
    chosen.sort(key=lambda x: -x["score"])
    return chosen


def remember(L: dict) -> None:
    kv.set_sync(_k("leader", L["id"]), {k: v for k, v in L.items() if k != "curve"}, 30 * 86400)


def remembered(leader_id: str) -> dict | None:
    return kv.get_sync(_k("leader", leader_id))


def leaders_to_poll() -> list[dict]:
    """The current selection plus any past leader whose copies we still hold — they get followed out."""
    Ls, have = [], set()
    for v in VARIANTS:
        for L in leaders(v):
            if L["id"] not in have:
                Ls.append(L)
                have.add(L["id"])
    for w in _unique_wallets():
        for t in w.get_portfolio()["open_trades"]:
            lid = t.get("leader_id")
            if lid and lid not in have:
                L = remembered(lid)
                if L:
                    Ls.append({**L, "retired": True})
                    have.add(lid)
    return Ls


async def select_leaders_off_loop(now: float | None = None) -> list[dict]:
    """Run the daily selection on its own event loop in a worker thread. The selection streams tens of megabytes
    (Hyperliquid's leaderboard) and rebuilds thousands of fills per candidate; on the server's loop that starved every
    request for minutes (2026-10-31). Off the loop it can take as long as it likes."""
    import asyncio
    return await asyncio.to_thread(lambda: asyncio.run(select_leaders(now)))


def _merge_with_previous(fresh: dict[str, list[dict]], previous: list[dict], now: float) -> list[dict]:
    """A venue whose board came back empty keeps its previous leaders (marked stale) — on 2026-11-03 every feed was
    down for one selection and the pool was written empty, which silently stopped every copy book."""
    out: list[dict] = []
    for venue in VENUES:
        if fresh.get(venue):
            out += fresh[venue]
            continue
        kept = [L for L in previous if L.get("venue") == venue]
        if kept:
            logger.warning("Copy trading: %s selection returned nothing — keeping its %d previous leaders", venue, len(kept))
            out += [{**L, "stale_since": L.get("stale_since") or now} for L in kept]
    return out


async def select_leaders(now: float | None = None) -> list[dict]:
    now = now or time.time()
    fresh = {"binance": await _select_binance(now), "hyperliquid": await _select_hyperliquid(now), "lighter": await _select_lighter(now)}
    chosen = _merge_with_previous(fresh, (kv.get_sync(_k("leaders")) or {}).get("pool") or [], now)
    chosen.sort(key=lambda x: -x["score"])
    for L in chosen:
        remember(L)
    kv.set_sync(_k("leaders"), {"at": now, "pool": chosen, "leaders": [L for L in chosen if L["id"] in {x["id"] for x in _top(chosen)}]}, 7 * 86400)
    try:
        log_leaders(now, chosen)
    except Exception as e:
        logger.debug("copy leader log failed: %s", e)
    logger.info("Copy trading: %d leaders in the pool (%s base) — %s", len(chosen), len(_top(chosen)),
                ", ".join(f"{c.get('nickname_en') or c['nickname']} [{c['venue']}, {c['score']}]" for c in chosen))
    return leaders()


def _top(chosen: list[dict]) -> list[dict]:
    out = []
    for venue in VENUES:
        out += [L for L in chosen if L.get("venue") == venue][:LEADERS_N]
    return out


# ── Judging an entry ───────────────────────────────────────────────────────────

def evaluate(pos: dict, profile: dict, mark: float, now: float) -> tuple[bool, str, float, float]:
    """(enter?, reason, price move since the leader's entry in their favour %, age h) — the base rule."""
    ok, why, moved, age_h, _ = judge(pos, profile, mark, now, "base")
    return ok, why, moved, age_h


def judge(pos: dict, profile: dict, mark: float, now: float, variant: str = "base") -> tuple[bool, str, float, float, float]:
    """(enter?, reason, move since the leader's entry in their favour %, age h, size multiplier) under a variant's rule."""
    side = 1 if pos["side"] == "long" else -1
    moved = (mark / pos["entry"] - 1) * side * 100 if pos.get("entry") else 0.0
    age_h = (now - pos["opened_ts"]) / 3600
    hold = profile.get("median_hold_h") or 24.0
    win_move, loss_move = profile.get("win_move_pct") or 1.0, profile.get("loss_move_pct") or 1.0
    if moved <= -ADVERSE_FRAC * loss_move:
        return False, f"already failing: {moved:+.2f}% against them (their median loss {loss_move:.2f}%)", moved, age_h, 0.0
    left = win_move - max(moved, 0.0)                           # what their typical win leaves us after the move so far
    fees = f"not worth the fees: {left:.2f}% of their median win left, the round trip costs {round_trip_pct():.2f}%"
    if age_h > LATE_AGE_FRAC * hold:
        if variant == "late" and age_h <= LATE_AGE_FRAC_LATE * hold and moved <= LATE_SMALL_FRAC * win_move:
            if left < FEE_GATE_X * round_trip_pct():
                return False, fees, moved, age_h, 0.0
            return True, f"late entry at {LATE_SIZE_X:g}× size: {age_h:.1f}h old (hold {hold:.0f}h), only {moved:+.2f}% moved", moved, age_h, LATE_SIZE_X
        return False, f"too late: {age_h:.1f}h old, leader's median hold {hold:.0f}h", moved, age_h, 0.0
    if moved >= LATE_MOVE_FRAC * win_move:
        return False, f"too late: already {moved:+.2f}% in their favour (their median win {win_move:.2f}%)", moved, age_h, 0.0
    if left < FEE_GATE_X * round_trip_pct():
        return False, fees, moved, age_h, 0.0
    return True, f"entered {moved:+.2f}% from the leader's price, {age_h:.1f}h after them", moved, age_h, 1.0


# ── Positions per venue, in one shape ─────────────────────────────────────────
#   {position_id, symbol (Binance perp), side, opened_ts, closed_ts, entry, close_price, leverage, remaining, roi}

async def _binance_rows(L: dict) -> list[dict]:
    from data import copy_trading_client as cc
    return await cc.positions(L["id"], pages=2)             # an open position can sit past the first 50 rows of an active leader


async def _hyperliquid_rows(L: dict, now: float) -> list[dict]:
    from data import hyperliquid_client as hl
    return await _onchain_rows(L, now, await hl.positions(L["id"]), hl.binance_symbol, _k("hl", L["id"]))


async def _lighter_rows(L: dict, now: float) -> list[dict]:
    from data import lighter_client as lt
    return await _onchain_rows(L, now, await lt.positions(int(L["index"])), lt.binance_symbol, _k("lt", L["id"]))


async def _onchain_rows(L: dict, now: float, live: list[dict], to_binance, key: str) -> list[dict]:
    """Live positions of an on-chain account (Hyperliquid, Lighter), with open times from when each first appeared;
    vanished ones come back once as closed."""
    perps = await _perps(now)
    tracked: dict = kv.get_sync(key) or {}
    first_time = not tracked
    out, seen_now = [], {}
    for p in live:
        sym = to_binance(p["coin"], perps)
        if not sym:
            continue
        prev = tracked.get(p["coin"])
        if prev and prev["side"] == p["side"]:
            rec = {**prev, "max_size": max(prev.get("max_size", p["size"]), p["size"]), "size": p["size"]}
        else:
            rec = {"first_seen": now if not first_time else 0.0, "side": p["side"], "entry": p["entry"], "size": p["size"],
                   "max_size": p["size"], "pid": f"{p['coin']}:{int(now)}", "symbol": sym, "leverage": p["leverage"]}
        seen_now[p["coin"]] = rec
        out.append({"position_id": rec["pid"], "symbol": sym, "side": p["side"], "opened_ts": rec["first_seen"] or 0.0, "closed_ts": None,
                    "entry": p["entry"], "close_price": None, "leverage": p["leverage"], "remaining": p["size"] / rec["max_size"] if rec["max_size"] else 0.0,
                    "roi": p["roe"], "status": "Open", "untracked": rec["first_seen"] == 0.0})
    for coin, prev in tracked.items():
        if coin not in seen_now:                                   # gone since last poll → closed
            px = await monitor.live_price(prev["symbol"])
            out.append({"position_id": prev["pid"], "symbol": prev["symbol"], "side": prev["side"], "opened_ts": prev["first_seen"] or 0.0,
                        "closed_ts": now, "entry": prev["entry"], "close_price": px, "leverage": prev.get("leverage"), "remaining": 0.0,
                        "roi": ((px / prev["entry"] - 1) * (1 if prev["side"] == "long" else -1) * (prev.get("leverage") or 1)) if px and prev.get("entry") else 0.0,
                        "status": "All Closed"})
    kv.set_sync(key, seen_now, 30 * 86400)
    return out


async def leader_rows(L: dict, now: float) -> list[dict]:
    venue = L.get("venue")
    if venue == "hyperliquid":
        return await _hyperliquid_rows(L, now)
    if venue == "lighter":
        return await _lighter_rows(L, now)
    return await _binance_rows(L)


# ── Mirroring ──────────────────────────────────────────────────────────────────

# Copies are routed by market (2026-10-29): the leaders' crypto positions go to the crypto book, their stock perps
# (TSLA, SK Hynix, Meta…) to copy_stocks and their commodity perps (gold, silver, oil…) to copy_futures — same
# leaders, same too-late rule and exits, separate capital and verdicts.
BOOKS_BY_MARKET = {"crypto": BOOK, "stocks": "copy_stocks", "futures": "copy_futures"}
# copy_futures retired 2026-11-03 (with the user): zero copies in its week at $21.8k — the leaders' commodity positions
# all pre-dated tracking and new ones are rare. Its capital went to the crypto and stock books. A leader's commodity
# position is now recorded as a skip, not copied.
RETIRED_MARKETS = {"futures"}


def book_name(market: str, variant: str = "base") -> str:
    """Every variant of a market trades in that market's one book (2026-11-02: the nine $611 variant wallets were folded
    into the three market books — fewer books, faster verdicts; a copy carries its `variant` tag, and the per-variant
    record is read from the tag). Tests map variants to separate wallets through ALL_BOOKS."""
    return BOOKS_BY_MARKET[market]


ALL_BOOKS = {(m, v): book_name(m, v) for m in MARKETS for v in VARIANTS}


def market_of(symbol: str) -> str:
    """Which copy book a symbol belongs to: Binance's own asset class when the perp list has been fetched, else the
    Markets tab's lists (TSLA, SK Hynix, gold, oil…)."""
    m = _perp_cache["market"].get(symbol)
    if m:
        return m
    from markets import engine as markets
    for m in ("stocks", "futures"):
        if symbol in markets.MARKETS[m]["symbols"]:
            return m
    return "crypto"


def _wallet(market: str = "crypto", variant: str = "base"):
    from experiments import books
    return books.WALLETS[book_name(market, variant)]


def _wallets() -> dict[str, object]:
    """The book of each live market."""
    return {m: _wallet(m) for m in BOOKS_BY_MARKET if m not in RETIRED_MARKETS}


def _all_wallets() -> dict[tuple[str, str], object]:
    from experiments import books
    return {(m, v): books.WALLETS[ALL_BOOKS[(m, v)]] for m, v in ALL_BOOKS if m not in RETIRED_MARKETS}


def _unique_wallets() -> list:
    """The distinct wallets behind ALL_BOOKS (variants share a market's wallet)."""
    seen, out = set(), []
    for w in _all_wallets().values():
        if id(w) not in seen:
            seen.add(id(w))
            out.append(w)
    return out


def _seen(leader_id: str) -> set[str]:
    return set(kv.get_sync(_k("seen", leader_id)) or [])


def _mark_seen(leader_id: str, ids: set[str]) -> None:
    kv.set_sync(_k("seen", leader_id), sorted(ids)[-300:], 30 * 86400)


def skipped() -> list[dict]:
    return kv.get_sync(_k("skipped")) or []


def _record_skip(entry: dict) -> None:
    kv.set_sync(_k("skipped"), (skipped() + [entry])[-SKIP_KEEP:], 60 * 86400)


ROUTE_N, ROUTE_MIN = 20, 10                  # a book's record: its last ROUTE_N closed copies in that market; at least ROUTE_MIN to count
ROUTE_ORDER = ("base", "fast", "wide", "late")   # with no record to go on, the plainer rule takes the trade


def record_r(w, variant: str = "base", n: int = ROUTE_N) -> tuple[int, float | None]:
    """(copies counted, average net R of this rule's last `n` closed copies in the wallet) — R on the stop's distance."""
    closed = [t for t in w.all_trades()["closed"] if (t.get("variant") or "base") == variant][-n:]
    rs = [t["pnl_usd"] / t["risk_usd"] for t in closed if t.get("risk_usd")]
    return len(rs), (round(sum(rs) / len(rs), 3) if rs else None)


def route(market: str, candidates: list[str], wallets: dict | None = None) -> tuple[str, str]:
    """Which one book takes a position several rules would copy: the candidate with the best recent record in this
    market (≥ ROUTE_MIN copies), else the first in ROUTE_ORDER. Returns (variant, why)."""
    if len(candidates) == 1:
        return candidates[0], "only rule that takes it"
    wallets = wallets or _all_wallets()
    scored = []
    for v in candidates:
        n, avg = record_r(wallets[(market, v)], v)
        if n >= ROUTE_MIN and avg is not None:
            scored.append((avg, n, v))
    if scored:
        avg, n, v = max(scored)
        return v, f"best record here: {avg:+.2f}R over {n} copies"
    v = next((o for o in ROUTE_ORDER if o in candidates), candidates[0])
    return v, "no book has a record yet — the plainer rule takes it"


def round_trip_pct() -> float:
    """What a copy pays to get in and out, as % of notional: taker fee and slippage, both ways."""
    from trading import futures
    return 2 * (futures.TAKER_FEE + futures.SLIPPAGE) * 100


def stop_pct(profile: dict | None) -> float:
    """The stop for a copy of this leader: STOP_X × their median losing move, never tighter than STOP_PCT_MIN nor wider
    than DISASTER_PCT; a leader without a loss profile gets the disaster stop."""
    loss = (profile or {}).get("loss_move_pct")
    if not loss:
        return DISASTER_PCT
    return min(max(STOP_X * loss, STOP_PCT_MIN), DISASTER_PCT)


def leg_notional(equity: float, stop: float | None = None, market: str | None = None, risk_usd: float | None = None) -> float:
    """What one copy puts on: the risk rule (RISK_PCT of equity lost at the stop — or, under the daily risk budget, the
    book's `risk_usd` a leg), floored at LEG_PCT and capped at MAX_LEG_PCT of equity (MAX_LEG_PCT_BY_MARKET for stock
    and commodity perps)."""
    stop = stop or DISASTER_PCT
    cap = min(MAX_LEG_PCT, MAX_LEG_PCT_BY_MARKET.get(market or "", MAX_LEG_PCT))
    by_risk = risk_usd * 100 / stop if risk_usd else equity * RISK_PCT / stop
    return min(max(by_risk, equity * LEG_PCT / 100), equity * cap / 100)


def day_loss(portfolio: dict, now: float) -> float:
    """What the book has lost, closed, since 00:00 UTC today (0 when it is up on the day)."""
    start = now - now % 86400
    pnl = sum(t.get("pnl_usd") or 0 for t in portfolio.get("closed_trades", []) if t.get("closed_at") and _ts(t["closed_at"]) >= start)
    return max(0.0, -pnl)


def leverage_bucket(leverage: float | None) -> str:
    return f"≤{MAX_LEADER_LEVERAGE:g}x" if (leverage or 1) <= MAX_LEADER_LEVERAGE else f">{MAX_LEADER_LEVERAGE:g}x"


def records() -> dict:
    """The record of every leader, venue, side and leader-leverage bucket we have copied: {"leaders": {id: {n, avg_r,
    last_closed}}, "venues": {...}, "sides": {...}, "leverage": {...}}, each over its last RECORD_N closed copies across
    the copy books, R on the stop's distance."""
    closed = [t for w in _unique_wallets() for t in w.all_trades()["closed"] if t.get("leader_id") and t.get("risk_usd")]
    closed.sort(key=lambda t: _ts(t.get("closed_at")) if t.get("closed_at") else 0)
    out = {"leaders": {}, "venues": {}, "sides": {}, "leverage": {}}
    for key, field in (("leaders", lambda t: t.get("leader_id")), ("venues", lambda t: t.get("venue")), ("sides", lambda t: t.get("direction")),
                       ("leverage", lambda t: leverage_bucket(t.get("leader_leverage")))):
        groups: dict[str, list] = {}
        for t in closed:
            if field(t):
                groups.setdefault(field(t), []).append(t)
        for k, ts in groups.items():
            ts = ts[-RECORD_N:]
            rs = [t["pnl_usd"] / t["risk_usd"] for t in ts]
            out[key][k] = {"n": len(rs), "avg_r": round(sum(rs) / len(rs), 3), "last_closed": _ts(ts[-1]["closed_at"]) if ts[-1].get("closed_at") else 0.0}
    return out


def leader_probation(rec: dict, leader_id: str, now: float) -> str | None:
    """Why this leader is not copied right now: LEADER_PROBATION_N or more copies at average R ≤ 0, their last copy
    closed within LEADER_PROBATION_DAYS. After that a copy is allowed again and the record moves on."""
    r = (rec.get("leaders") or {}).get(leader_id)
    if not r or r["n"] < LEADER_PROBATION_N or r["avg_r"] > 0:
        return None
    days = (now - r["last_closed"]) / 86400
    if days > LEADER_PROBATION_DAYS:
        return None
    return f"leader on probation: {r['avg_r']:+.2f}R over their last {r['n']} copies ({LEADER_PROBATION_DAYS - days:.1f} more days)"


def venue_multiplier(rec: dict, venue: str | None) -> tuple[float, str]:
    """The size multiplier for a copy from this venue: VENUE_MEASURE_X while the venue's record (VENUE_MEASURE_N or more
    copies) is at or below zero, else 1."""
    r = (rec.get("venues") or {}).get(venue or "")
    if r and r["n"] >= VENUE_MEASURE_N and r["avg_r"] <= 0:
        return VENUE_MEASURE_X, f"{venue} at measuring size: {r['avg_r']:+.2f}R over its last {r['n']} copies"
    return 1.0, f"{venue}: {r['avg_r']:+.2f}R over {r['n']} copies" if r else f"{venue}: no record yet"


def pattern_multiplier(rec: dict, side: str, leader_leverage: float | None, leader_id: str) -> tuple[float, str]:
    """The size multiplier from our own record: the side's cell, the leader-leverage bucket's cell and the leader's cell
    each say PATTERN_UP (average R > 0) or PATTERN_DOWN (≤ 0) once they hold PATTERN_N copies. One cell decides — the
    one with the most copies (ties: side, then leverage, then leader) — except that any cell at PATTERN_DOWN wins:
    caution is never averaged away. Until 2026-11-09 the cells were multiplied: with a dozen copies the shorts cell,
    the ≤10× cell and a venue's cell were the same trades counted three times, and ×1.25³ = ×1.95 put $8k on an AMD
    short that lost $178 at its stop. The leader's losing cell is probation (a block), not a size."""
    cells = []
    for cell, label in (((rec.get("sides") or {}).get(side), f"{side}s"),
                        ((rec.get("leverage") or {}).get(leverage_bucket(leader_leverage)), f"{leverage_bucket(leader_leverage)} leaders"),
                        ((rec.get("leaders") or {}).get(leader_id), "this leader")):
        if not cell or cell["n"] < PATTERN_N:
            continue
        if cell["avg_r"] > 0:
            cells.append((PATTERN_UP, cell["n"], f"{label} {cell['avg_r']:+.2f}R over {cell['n']} → ×{PATTERN_UP:g}"))
        elif label != "this leader":
            cells.append((PATTERN_DOWN, cell["n"], f"{label} {cell['avg_r']:+.2f}R over {cell['n']} → ×{PATTERN_DOWN:g}"))
    if not cells:
        return 1.0, f"no cell has {PATTERN_N} copies yet"
    down = [c for c in cells if c[0] <= 1.0]
    x, _n, why = down[0] if down else max(cells, key=lambda c: c[1])          # max is stable: the first of equal n (side, leverage, leader) wins
    x = min(max(x, PATTERN_X_RANGE[0]), PATTERN_X_RANGE[1])
    return x, why + (f" (one cell decides; {len(cells) - 1} other{'s' if len(cells) > 2 else ''} agree)" if len(cells) > 1 else "")


def _week_key(leader_id: str) -> str:
    return _k("week", leader_id)


def note_close(leader_id: str, row: dict, now: float) -> None:
    """A closed position in the leader's feed goes on their week: the move as a price % (ROE over leverage), kept WEEK_DAYS."""
    if not row.get("closed_ts") or row.get("position_id") is None:
        return
    rows = [x for x in (kv.get_sync(_week_key(leader_id)) or []) if now - x["closed_ts"] <= WEEK_DAYS * 86400]
    if any(x["pid"] == row["position_id"] for x in rows):
        return
    roi = float(row.get("roi") or 0.0)
    lev = float(row.get("leverage") or 1.0) or 1.0
    rows.append({"pid": row["position_id"], "closed_ts": float(row["closed_ts"]), "symbol": row.get("symbol"), "side": row.get("side"),
                 "move_pct": round(roi / lev * 100, 3), "roi": round(roi, 4)})
    kv.set_sync(_week_key(leader_id), rows[-100:], (WEEK_DAYS + 1) * 86400)


def leader_week(leader_id: str, now: float) -> dict:
    """The leader's own closes over the last WEEK_DAYS as their feed reported them: count, winners, sum of moves."""
    rows = [x for x in (kv.get_sync(_week_key(leader_id)) or []) if now - x["closed_ts"] <= WEEK_DAYS * 86400]
    wins = sum(1 for x in rows if x["move_pct"] > 0)
    return {"n": len(rows), "wins": wins, "win_pct": round(100 * wins / len(rows), 0) if rows else None,
            "sum_move_pct": round(sum(x["move_pct"] for x in rows), 2), "closes": rows[-10:]}


def week_multiplier(leader_id: str, now: float) -> tuple[float, str]:
    """PATTERN_UP on a strong week (WEEK_N+ closes, ≥ 60% winners, positive sum), PATTERN_DOWN on a losing one (a negative
    sum or ≤ 40% winners), else 1."""
    wk = leader_week(leader_id, now)
    if wk["n"] < WEEK_N:
        return 1.0, f"their week: {wk['n']} close(s) seen, under {WEEK_N}"
    desc = f"their week: {wk['wins']}/{wk['n']} won, {wk['sum_move_pct']:+.1f}% summed"
    if wk["win_pct"] >= 60 and wk["sum_move_pct"] > 0:
        return PATTERN_UP, f"{desc} → ×{PATTERN_UP:g}"
    if wk["sum_move_pct"] < 0 or wk["win_pct"] <= 40:
        return PATTERN_DOWN, f"{desc} → ×{PATTERN_DOWN:g}"
    return 1.0, desc


def week_block(leader_id: str, market: str, now: float) -> str | None:
    """Why a leader's new position is not copied in this market: their own week is losing (2026-11-24, WEEK_BLOCK)."""
    if market not in WEEK_BLOCK:
        return None
    x, why = week_multiplier(leader_id, now)
    return f"leader's week is losing — {why.split(' → ')[0]} (not copied on {market} since 2026-11-24)" if x < 1.0 else None


def leader_room(leader_id: str, open_copies: list[dict]) -> str | None:
    """Why another copy of this leader is refused: MAX_PER_LEADER of theirs already open across the copy books."""
    n = sum(1 for t in open_copies if t.get("leader_id") == leader_id)
    return f"leader already has {n} copies open (cap {MAX_PER_LEADER})" if n >= MAX_PER_LEADER else None


def leverage_block(row: dict) -> str | None:
    lev = row.get("leverage") or 0
    return f"leader at {lev:g}× — above the {MAX_LEADER_LEVERAGE:g}× leader-leverage cap" if lev > MAX_LEADER_LEVERAGE else None


def book_room(w, now: float) -> str | None:
    """Why this book cannot take another copy right now: full, over the gross cap, or halted for the day. None when it can."""
    p = w.get_portfolio(closed_limit=200)
    open_ = p["open_trades"]
    if len(open_) >= MAX_OPEN:
        return "book full"
    equity = p.get("total_equity") or 0
    if not equity:
        return None
    gross = sum((t.get("quantity") or 0) * (t.get("entry_price") or 0) for t in open_)
    if gross >= equity * MAX_GROSS_PCT / 100:
        return f"gross cap ({gross / equity * 100:.0f}% of the book already on)"
    lost = day_loss(p, now)
    from trading import risk_budget
    rb = risk_budget.leg_risk(getattr(w, "label", "") or "", now)
    limit = max(equity * DAY_LOSS_HALT_PCT / 100, rb.get("share_usd") or 0.0)      # under the budget, the book's own halt is its share of the day
    if lost >= limit:
        return f"halted for the day (−${lost:,.0f} closed today against ${limit:,.0f})"
    return None


def consensus(rows_by_leader: dict[str, list[dict]]) -> dict[tuple[str, str], int]:
    """How many leaders hold each (symbol, side) right now."""
    out: dict[tuple[str, str], set] = {}
    for lid, rows in rows_by_leader.items():
        for r in rows:
            if r["closed_ts"] is None and r["remaining"] > 0:
                out.setdefault((r["symbol"], r["side"]), set()).add(lid)
    return {k: len(v) for k, v in out.items()}


async def mirror(now: float | None = None) -> dict:
    from experiments import books
    now = now or time.time()
    opened, closed = [], []
    wallets = _all_wallets()
    ours = {(t.get("leader_position_id"), t.get("variant") or "base"): (ww, t) for ww in _unique_wallets()
            for t in ww.get_portfolio()["open_trades"] if t.get("leader_position_id")}
    follows = {v: {L["id"] for L in leaders(v)} for v in VARIANTS}
    all_rows: dict[str, dict] = {}
    rows_by_leader: dict[str, list[dict]] = {}
    Ls = leaders_to_poll()
    for L in Ls:
        if not L.get("retired"):
            remember(L)                                     # so a leader dropped tomorrow is still followed out
        try:
            rows_by_leader[L["id"]] = await leader_rows(L, now)
        except Exception as e:
            logger.debug("Positions for %s unavailable: %s", L["id"], e)
    agree = consensus(rows_by_leader)
    kv.set_sync(_k("consensus"), [{"symbol": s, "side": d, "leaders": n} for (s, d), n in agree.items() if n >= 2], 3600)
    tape_ = await tape.btc_tape(now) if any(v.get("tape_gate") for v in VARIANTS.values()) else None
    rec = records()
    for L in Ls:
        rows = rows_by_leader.get(L["id"])
        if rows is None:
            continue
        probation = leader_probation(rec, L["id"], now)
        for r in rows:
            all_rows[r["position_id"]] = {**r, "leader_id": L["id"]}
            if r.get("closed_ts"):
                note_close(L["id"], r, now)
        seen = _seen(L["id"])
        name = L.get("nickname_en") or L["nickname"]
        for r in rows:
            if r["closed_ts"] is not None or r["remaining"] <= 0 or r["position_id"] in seen:
                continue
            seen.add(r["position_id"])
            if r.get("untracked") or L.get("retired") or not books.ENABLED:
                continue                                     # held before we were watching, or an ex-leader
            market = market_of(r["symbol"])
            if market in RETIRED_MARKETS:
                _record_skip(dict(ts=now, leader=name, venue=L.get("venue"), symbol=r["symbol"], side=r["side"], position_id=r["position_id"], variant="base",
                                  reason=f"{market} copies retired 2026-11-03 — no book takes commodity perps", mark=None))
                continue
            why_block = (probation or coin_lock.recent_stop_out(r["symbol"], r["side"]) or leverage_block(r)
                         or leader_room(L["id"], [t for _, t in ours.values()] + opened) or week_block(L["id"], market, now))
            if market == "stocks" and not why_block:
                from ops import calendar
                why_block = calendar.earnings_block(r["symbol"])
            mark = None if why_block else await monitor.live_price(r["symbol"])
            n_agree = agree.get((r["symbol"], r["side"]), 1)
            # One position, one book (2026-10-31): every rule that would take it is a candidate; the best-scoring candidate
            # takes it and the others record why they didn't. No trade is held in two books at once.
            candidates: list[tuple[str, tuple]] = []
            for variant in VARIANTS:
                book = book_name(market, variant)
                w = wallets[(market, variant)]
                if L["id"] not in follows[variant] or any(k[0] == r["position_id"] for k in ours) or not book_switches.enabled(book):
                    continue
                skip = dict(ts=now, leader=name, venue=L.get("venue"), symbol=r["symbol"], side=r["side"], position_id=r["position_id"], variant=variant)
                if variant in VARIANTS_OFF.get(market, ()):                    # the 40-copy review (2026-11-24); written down so the rule can be read again
                    if L["id"] not in follows.get("base", ()):                 # a base leader's position is the base rule's to take: not a refusal
                        _record_skip({**skip, "reason": why_block or f"the {VARIANTS[variant]['label']} rule is off for {market} since 2026-11-24 (it lost on both ledgers)",
                                      "mark": mark, "leader_entry": r["entry"], "consensus": n_agree})
                    continue
                if why_block:
                    _record_skip({**skip, "reason": why_block, "mark": None})
                    continue
                if not mark:
                    _record_skip({**skip, "reason": "no price feed", "mark": None})
                    continue
                ok, why, moved, age_h, size_x = judge(r, L.get("profile") or {}, mark, now, variant)
                fights = tape.against_tape(r["side"], tape_) if ok and VARIANTS[variant].get("tape_gate") and market == "crypto" else None   # BTC's VWAP gates crypto copies only (2026-11-20: it had refused NVDA, PLTR and CRWV shorts)
                room = book_room(w, now) if ok and not fights else None
                if not ok or fights or room:
                    _record_skip({**skip, "reason": why if not ok else (fights or room), "mark": mark, "leader_entry": r["entry"],
                                  "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree})
                    continue
                candidates.append((variant, (why, moved, age_h, size_x)))
            if not candidates:
                continue
            variant, routed_why = route(market, [v for v, _ in candidates], wallets)
            why, moved, age_h, size_x = dict(candidates)[variant]
            for other, _ in candidates:
                if other != variant:
                    _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                                  "variant": other, "reason": f"routed to the {VARIANTS[variant]['label']} book ({routed_why})", "mark": mark, "routed": True})
            book = book_name(market, variant)
            w = wallets[(market, variant)]
            look = await second_look.look(r["symbol"], r["side"], {"name": name, "venue": L.get("venue"), "leverage": r.get("leverage"), "consensus": n_agree,
                                                                  "week": leader_week(L["id"], now), "record": rec["leaders"].get(L["id"])}, now)
            if look["view"] == "disagree" and second_look.MODE == "veto":
                _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                              "variant": variant, "reason": f"second look: {look['why']}", "mark": mark, "leader_entry": r["entry"],
                              "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree, "second_look": {k: look[k] for k in ("view", "concerns", "claude")}})
                logger.info("Copy %s %s vetoed by the second look: %s", r["side"], r["symbol"], look["why"])
                continue
            off_why = (f"copy shorts are off in {market} since 2026-11-28 (they lost on every bad day; read again at 30 scored refusals)"
                       if r["side"] == "short" and market in SHORTS_OFF else recent_loss(wallets, r["symbol"], now))
            if off_why:
                _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                              "variant": variant, "reason": off_why, "mark": mark, "leader_entry": r["entry"],
                              "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree,
                              "rule": "shorts_off" if r["side"] == "short" and market in SHORTS_OFF else "reentry"})
                logger.info("Copy %s %s skipped: %s", r["side"], r["symbol"], off_why)
                continue
            if r["side"] == "long" and COPY_SIDES != "short" and market == "crypto":
                from trading import long_regime                              # the long regime (2026-11-23): crypto longs only while BTC trends up
                off = await long_regime.longs_off()
                if off:
                    await long_regime.refuse(book, r["symbol"], now, mark, off)
                    _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                                  "variant": variant, "reason": f"long regime: {off}", "mark": mark})
                    logger.info("Copy long %s skipped: %s", r["symbol"], off)
                    continue
            if r["side"] == "long" and COPY_SIDES == "short":
                from experiments import entry_cells
                await entry_cells.refuse_long(book, r["symbol"], now, mark, "side_off")
                _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                              "variant": variant, "reason": "copy longs are off on this instance (2026-11-17) until the local long record earns them back", "mark": mark,
                              "leader_entry": r["entry"], "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree})
                logger.info("Copy long %s skipped: longs are off on this instance", r["symbol"])
                continue
            if r["side"] == "long":
                from experiments import entry_cells                                                      # the live long gate (2026-11-14)
                gated = await entry_cells.gate_long(book, r["symbol"], now, mark)
                if gated:
                    _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                                  "variant": variant, "reason": gated, "mark": mark, "leader_entry": r["entry"],
                                  "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree})
                    logger.info("Copy long %s skipped: %s", r["symbol"], gated)
                    continue
            if True:
                s = 1 if r["side"] == "long" else -1
                equity = w.get_portfolio()["total_equity"]
                size_x *= CONSENSUS_X if n_agree >= 2 else 1.0
                size_x *= look["x"]
                venue_x, venue_why = venue_multiplier(rec, L.get("venue"))
                pattern_x, pattern_why = pattern_multiplier(rec, r["side"], r.get("leverage"), L["id"])
                week_x, week_why = week_multiplier(L["id"], now)
                size_x *= venue_x * pattern_x * week_x
                boost = None
                if r["side"] == "short":
                    from experiments import entry_cells                                                  # the BTC-up-day cell (2026-11-16)
                    boost = await entry_cells.short_boost(now)
                    size_x *= boost["x"]
                stop = stop_pct(L.get("profile"))
                cap = min(MAX_LEG_PCT, MAX_LEG_PCT_BY_MARKET.get(market, MAX_LEG_PCT))
                from trading import risk_budget
                rb = risk_budget.leg_risk(book, now)                                                    # the day's budget share per copy (2026-11-14)
                size_x_full = size_x
                if rb.get("on") and size_x > 1.0:                                                      # under the budget the record multipliers only shrink (2026-11-17): the
                    size_x = 1.0                                                                       # budget already sized the leg by the record, ×1.56 on top double-counted it
                if rb.get("blocked"):
                    _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                                  "variant": variant, "reason": rb["why"], "mark": mark, "leader_entry": r["entry"],
                                  "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree})
                    logger.info("Copy %s %s skipped: %s", r["side"], r["symbol"], rb["why"])
                    continue
                risk_cap_notional = equity * MAX_RISK_PCT / stop                                        # the stop costs at most MAX_RISK_PCT of the book (2026-11-17)
                wanted = min(leg_notional(equity, stop, market, rb.get("risk_usd")) * size_x, equity * cap / 100)   # sized up, never past the cap
                notional = min(wanted, risk_cap_notional)
                risk_cap = {"pct": MAX_RISK_PCT, "bound": wanted > risk_cap_notional, "wanted_notional": round(wanted, 2), "size_x_full": round(size_x_full, 2)}
                from ops import calendar
                from trading import capital
                room = capital.coin_room(r["symbol"], r["side"], notional, book)
                if room["notional"] <= 0:
                    _record_skip({"ts": now, "leader": name, "venue": L.get("venue"), "symbol": r["symbol"], "side": r["side"], "position_id": r["position_id"],
                                  "variant": variant, "reason": room["why"], "mark": mark, "leader_entry": r["entry"],
                                  "moved_pct": round(moved, 3), "age_h": round(age_h, 1), "consensus": n_agree})
                    logger.info("Copy %s %s skipped: %s", r["side"], r["symbol"], room["why"])
                    continue
                notional = room["notional"]
                t = w.open_trade(symbol=r["symbol"], direction=r["side"], entry_price=mark, stop_loss=mark * (1 - s * stop / 100),
                                 take_profit_1=mark * (1 + s * 0.5), take_profit_2=mark * (1 + s * 0.6), notional_usd=notional,
                                 timeframe="copy", leverage=max(1, min(int(r.get("leverage") or 1), MAX_LEVERAGE)),
                                 extra={"strategy": book, "market": market, "variant": variant, "routed_from": [v for v, _ in candidates], "routed_why": routed_why,
                                        "exit_policy": "manual", "shadows": False, "claude_verdict": "skipped", "risk_budget": rb if rb.get("on") else None, "btc_boost": boost,
                                        "be_at_pct": BE_PCT if BE_LIVE else None,
                                        "leader_id": L["id"], "leader": name, "venue": L.get("venue"), "leader_position_id": r["position_id"],
                                        "leader_entry": r["entry"], "leader_leverage": r.get("leverage"), "moved_pct_at_entry": round(moved, 3),
                                        "age_h_at_entry": round(age_h, 1), "consensus": n_agree, "size_x": round(size_x, 2), "stop_pct": stop, "entry_note": why, "risk_cap": risk_cap,
                                        "venue_x": venue_x, "venue_why": venue_why, "pattern_x": pattern_x, "pattern_why": pattern_why,
                                        "week_x": week_x, "week_why": week_why,
                                        "second_look_view": look["view"], "second_look_why": look["why"], "second_look_x": look["x"],
                                        "coin_cap": room["why"], "coin_held": room["held"], "near_event": calendar.near_event(r["symbol"]),
                                        "second_look_claude": (look.get("claude") or {}).get("view"), "second_look_tape": look.get("features")})
                if t.get("error"):
                    logger.info("Copy %s %s refused in %s: %s", r["side"], r["symbol"], book, t["error"])
                else:
                    opened.append(t)
                    logger.info("Copied %s [%s] into %s: %s %s @ %.6g (%d leader(s) agree) — %s", name, L.get("venue"), book, r["side"], r["symbol"], mark, n_agree, why)
                    if book == "copy_stocks":
                        try:
                            from experiments import composite                     # the one book mirrors the stock-perp short (2026-11-18)
                            await composite.mirror("copy_stocks", t)
                        except Exception as e:
                            logger.warning("Composite book copy_stocks mirror failed: %s", e)
        _mark_seen(L["id"], seen)
    # exits: the leader closed (we close), the leader halved (we close REDUCE_FRAC once and ride the rest), the backstop clock
    for (pid, _variant), (w, t) in ours.items():
        r = all_rows.get(pid)
        L = next((x for x in Ls if x["id"] == t.get("leader_id")), None)
        age_h = (now - _ts(t.get("opened_at"))) / 3600
        _floor_stamp(w, t)
        reason = None
        if L is None:
            reason = "leader_dropped"
        elif L["id"] not in rows_by_leader:
            reason = None                                       # feed down this poll — hold
        elif r is None:
            # Fell off their list. Once could be paging or a hiccup; twice in a row is a close. Counted per copy, so
            # several variants holding the same leader position don't advance one another's count within a poll.
            miss = kv.get_sync(_k("missing", pid, _variant)) or 0
            if miss >= 1:
                reason = "leader_closed"
            else:
                kv.set_sync(_k("missing", pid, _variant), miss + 1, 3600)
        elif r["closed_ts"] or r["remaining"] <= 0:
            reason = "leader_closed"
        elif r["remaining"] < 0.5 and not t.get("reduced"):
            # They took half off. Before 2026-11-02 this closed the whole copy — and leader_reduced exits averaged a
            # +0.2% move: we left as they started taking profit. Now we take REDUCE_FRAC and the rest rides to their close.
            px = await monitor.live_price(t["symbol"]) or t.get("current_price")
            if px and (t.get("quantity") or 0) > 0 and w.split_close(t["id"], t["quantity"] * REDUCE_FRAC, px, "leader_reduced"):
                w.annotate(t["id"], reduced=True, reduced_at=now, reduced_remaining=r["remaining"])
                closed.append({**t, "quantity": t["quantity"] * REDUCE_FRAC, "close_reason": "leader_reduced", "partial": True})
        elif age_h > MAX_HOLD_H:
            reason = "max_hold"
        if r is not None:
            kv.delete_sync(_k("missing", pid, _variant))
        if reason:
            px = await monitor.live_price(t["symbol"]) or t.get("current_price")
            if px and w.close_trade_manually(t["id"], px, reason):
                closed.append({**t, "close_reason": reason})
    # what each leader holds right now, and what we did about it — for the Copy tab
    ours_now = {t.get("leader_position_id") for ww in _unique_wallets() for t in ww.get_portfolio()["open_trades"] if t.get("leader_position_id")}
    sk_by_pid = {e["position_id"]: e for e in skipped() if e.get("position_id") and (e.get("variant") or "base") == "base"}
    snapshot = {}
    for L in Ls:
        live_rows = []
        for r in rows_by_leader.get(L["id"]) or []:
            if r["closed_ts"] is not None or r["remaining"] <= 0:
                continue
            mark = await monitor.live_price(r["symbol"])
            side = 1 if r["side"] == "long" else -1
            if r["position_id"] in ours_now:
                state = "copied"
            elif r.get("untracked"):
                state = "held before tracking"
            elif r["position_id"] in sk_by_pid:
                state = "skipped: " + sk_by_pid[r["position_id"]]["reason"]
            else:
                state = "seen"
            live_rows.append({"position_id": r["position_id"], "symbol": r["symbol"], "market": market_of(r["symbol"]), "side": r["side"], "entry": r["entry"], "leverage": r.get("leverage"),
                              "opened_ts": r["opened_ts"] or None, "remaining": round(r["remaining"], 2), "mark": mark,
                              "moved_pct": round((mark / r["entry"] - 1) * side * 100, 3) if mark and r.get("entry") else None, "state": state})
        snapshot[L["id"]] = live_rows
    kv.set_sync(_k("positions"), {"at": now, "by_leader": snapshot}, 3600)
    try:
        log_observations(now, snapshot, {L["id"]: L.get("venue") for L in Ls})
    except Exception as e:
        logger.debug("copy log write failed: %s", e)
    # what the skipped trades went on to do
    sk, changed = skipped(), False
    for e in sk:
        if e.get("outcome_pct") is not None or not e.get("mark"):
            continue
        r = all_rows.get(e["position_id"])
        if r and r["closed_ts"] and r.get("close_price"):
            s = 1 if e["side"] == "long" else -1
            e["outcome_pct"] = round((r["close_price"] / e["mark"] - 1) * s * 100, 3)
            e["leader_roi"] = r.get("roi")
            changed = True
    if changed:
        kv.set_sync(_k("skipped"), sk[-SKIP_KEEP:], 60 * 86400)
    return {"opened": opened, "closed": closed}


def _ts(iso) -> float:
    from datetime import datetime, timezone
    try:
        d = datetime.fromisoformat(iso)
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (TypeError, ValueError):
        return time.time()


async def tick(now: float | None = None) -> dict:
    from experiments import books
    if not books.ENABLED:
        return {}
    now = now or time.time()
    if now - (leaders_refreshed_at() or 0) >= REFRESH_LEADERS_S and not _state.get("selecting"):
        import asyncio
        _state["selecting"] = True

        async def _run():
            try:
                await select_leaders_off_loop(now)
            except Exception as e:
                logger.warning("Leader selection failed: %s", e)
            finally:
                _state["selecting"] = False
        asyncio.create_task(_run())                   # minutes of HTTP and parsing — in a worker thread, never on the mirror's loop
    if now - _state["last_poll"] < POLL_S:
        return {}
    _state["last_poll"] = now
    return await mirror(now)


# ── Reporting ──────────────────────────────────────────────────────────────────

def _book_summary(w, market: str, variant: str | None = None) -> dict:
    """A market's book (variant None: every rule together) or one rule's record within it (by the copies' `variant` tag)."""
    p = w.get_portfolio(closed_limit=40)
    tag = lambda t: (t.get("variant") or "base")                                           # noqa: E731
    closed_all = [t for t in w.all_trades()["closed"] if variant is None or tag(t) == variant]
    open_ = [t for t in p["open_trades"] if variant is None or tag(t) == variant]
    recent = [t for t in p["closed_trades"] if variant is None or tag(t) == variant]
    wins = [t for t in closed_all if (t.get("pnl_usd") or 0) > 0]
    week = [t for t in closed_all if _ts(t.get("closed_at")) > time.time() - 7 * 86400]
    v = variant or "base"
    return {"market": market, "variant": v, "book": book_name(market, v), "label": VARIANTS[v]["label"], "note": VARIANTS[v]["note"],
            "shared_wallet": variant is not None,
            "enabled": book_switches.enabled(book_name(market, v)), "equity": p["total_equity"], "initial": p["initial_balance"],
            "per_day_7d": round(sum(t.get("pnl_usd") or 0 for t in week) / 7, 2), "trades_7d": len(week),
            "open": len(open_), "closed": len(closed_all),
            "win_rate": round(100 * len(wins) / len(closed_all), 1) if closed_all else None,
            "net_pnl": round(sum(t.get("pnl_usd") or 0 for t in closed_all), 2),
            "recent": [{"symbol": t["symbol"], "direction": t["direction"], "leader": t.get("leader"), "venue": t.get("venue"), "pnl_usd": t.get("pnl_usd"),
                        "roe_pct": t.get("roe_pct"), "close_reason": t.get("close_reason"), "opened_at": t.get("opened_at"),
                        "closed_at": t.get("closed_at"), "moved_pct_at_entry": t.get("moved_pct_at_entry")} for t in recent]}


def _floor_stamp(w, t: dict) -> None:
    """A running copy takes the floor where it is live (its peak has been tracked since entry) and loses the stamp where
    it is not — so an instance switched between the two settles on its own rule within a poll. A stop already moved to
    breakeven stays where it is."""
    if BE_LIVE and BE_PCT and t.get("be_at_pct") is None:
        w.annotate(t["id"], be_at_pct=BE_PCT)
    elif not BE_LIVE and t.get("be_at_pct"):
        w.annotate(t["id"], be_at_pct=None)


def _copy_shadow_audit(policy: str) -> dict:
    """A copy exit shadow against every closed copy it ran beside, paired in R — the lock shadows' terms
    (autotrader/lanes.tight_lock_verdict): adopt after 40 copies only if it beats the live exit by ≥ 0.03R a copy with
    paired t ≥ 2 and both halves positive."""
    from autotrader import lanes
    closed, results = [], []
    for w in _unique_wallets():
        closed += [t for t in w.all_trades()["closed"] if t.get("leader_id") and t.get("risk_usd")]
        try:
            results += w.shadow_report()["results"]
        except Exception as e:
            logger.debug("shadow report for %s unavailable: %s", getattr(w, "label", "?"), e)
    return lanes.tight_lock_verdict(closed, results, policy)


def longs_switch() -> dict:
    """The copy-long switch: which sides this instance copies, the record the longs must earn to come back (the local copy
    longs' last LONGS_BACK_N at ≥ LONGS_BACK_R with both halves positive), and the longs the switch refused, scored 24h on."""
    from experiments import entry_cells
    closed = [t for w in _unique_wallets() for t in w.all_trades()["closed"] if t.get("leader_id") and t.get("risk_usd") and t.get("direction") == "long"]
    closed.sort(key=lambda t: _ts(t.get("closed_at")) if t.get("closed_at") else 0)
    rs = [t["pnl_usd"] / t["risk_usd"] for t in closed[-LONGS_BACK_N:]]
    half = len(rs) // 2
    earned = len(rs) >= LONGS_BACK_N and sum(rs) / len(rs) >= LONGS_BACK_R and half and sum(rs[:half]) > 0 and sum(rs[half:]) > 0
    return {"sides": COPY_SIDES, "longs_on": COPY_SIDES != "short", "needed_n": LONGS_BACK_N, "needed_r": LONGS_BACK_R,
            "long_record": {"n": len(rs), "avg_r": round(sum(rs) / len(rs), 3) if rs else None, "halves_r": [round(sum(rs[:half]) / half, 3) if half else None, round(sum(rs[half:]) / (len(rs) - half), 3) if len(rs) - half else None], "earned": bool(earned)},
            "refused": entry_cells.switch_records("side_off")}


def bits_audit() -> dict:
    """The "bits" shadow (trading/exits manual_lock_bits): half out at +2%, half back at the entry."""
    return _copy_shadow_audit("manual_lock_bits")


def floor_audit() -> dict:
    """The profit-floor shadow (trading/exits manual_lock_floor) where the floor is not live (local): the live lock plus
    the stop to breakeven once +2% up. On production the floor is live and this shadow does not run."""
    return {**_copy_shadow_audit("manual_lock_floor"), "live": BE_LIVE}


def oversized_copies(book: str) -> list[dict]:
    """Closed copies sized before the 1%-of-book risk cap (2026-11-18: no `risk_cap` stamp) that the cap, or the budget's
    own figure with the record multipliers at ×1.0, would have made smaller — each with the factor that restates it to
    today's rule. The book's equity at entry is read back from the leg's own share of it (size_pct)."""
    from experiments import books
    w = books.WALLETS.get(book)
    if w is None:
        return []
    out = []
    for t in w.all_trades()["closed"]:
        if t.get("risk_cap") or t.get("rescaled") or not t.get("notional_usd") or not t.get("size_pct") or not t.get("stop_pct"):
            continue
        equity = t["notional_usd"] / (t["size_pct"] / 100)
        stop = float(t["stop_pct"])
        want = [equity * MAX_RISK_PCT / stop]                                                  # the cap: 1% of the book at the stop
        rb = t.get("risk_budget") or {}
        if rb.get("on") and rb.get("risk_usd"):
            want.append(rb["risk_usd"] / (stop / 100))                                         # the budget's figure, multipliers ×1.0
        target = min(want)
        f = target / t["notional_usd"]
        if f < 0.999:
            out.append({"id": t["id"], "symbol": t["symbol"], "direction": t["direction"], "closed_at": t.get("closed_at"),
                        "equity_at_entry": round(equity, 2), "stop_pct": stop, "size_x": t.get("size_x"),
                        "notional_usd": t["notional_usd"], "target_notional": round(target, 2), "factor": round(f, 4),
                        "risk_usd": t.get("risk_usd"), "risk_after": round((t.get("risk_usd") or 0.0) * f, 2),
                        "pnl_usd": t.get("pnl_usd"), "pnl_after": round((t.get("pnl_usd") or 0.0) * f, 2)})
    return out


def restate_oversized(book: str, ids: set[str] | None = None) -> dict:
    """Restate those copies at today's size (trading/paper_trader.rescale_closed_trades, the P&L difference leaves the
    book): the user, 2026-11-19, after the NEAR copy sized ×1.56 over the budget and uncapped lost $723 on a $32.75k book —
    "rescale the results from the lost trade so our data isn't soiled by it". `ids` limits it to some of them."""
    from experiments import books
    rows = [r for r in oversized_copies(book) if ids is None or r["id"] in ids]
    if not rows:
        return {"rescaled": 0, "pnl_shift": 0.0, "rows": []}
    out = books.WALLETS[book].rescale_closed_trades({r["id"]: r["factor"] for r in rows}, "restated to the 1%-of-book risk cap (2026-11-19)")
    if out.get("pnl_shift"):
        from trading import capital
        capital.note_adjustment(book, out["pnl_shift"], f"restated {out['rescaled']} copies to the 1%-of-book risk cap")   # the day's P&L leaves it out
    return {**out, "rows": rows}


def status() -> dict:
    wallets = _wallets()
    all_w = _all_wallets()
    books_ = {m: _book_summary(ww, m) for m, ww in wallets.items()}
    variants = {m: {v: _book_summary(all_w[(m, v)], m, v) for v in VARIANTS} for m in MARKETS if m not in RETIRED_MARKETS}
    open_ = [t for ww in _unique_wallets() for t in ww.get_portfolio()["open_trades"]]
    sk = skipped()
    judged = [e for e in sk if e.get("outcome_pct") is not None and (e.get("variant") or "base") == "base"]
    snap = kv.get_sync(_k("positions")) or {}
    by_leader = snap.get("by_leader") or {}
    follows = {v: {L["id"] for L in leaders(v)} for v in VARIANTS}
    rec, now_ = records(), time.time()
    return {"leaders": [{**{k: L.get(k) for k in ("id", "venue", "nickname", "nickname_en", "roi", "mdd", "win_rate", "copiers", "aum", "copier_pnl",
                                                    "score", "days_running", "leverage_tier", "badge", "profile", "stats", "curve", "turnover", "retired", "markets")},
                         "variants": variants_of(L["id"], follows), "positions": by_leader.get(L["id"], []),
                         "record": rec["leaders"].get(L["id"]), "probation": leader_probation(rec, L["id"], now_),
                         "week": leader_week(L["id"], now_), "week_x": week_multiplier(L["id"], now_)[0]} for L in leaders_to_poll()],
            "records": {"sides": rec["sides"], "leverage": rec["leverage"], "venues": rec["venues"]},
            "variants": variants, "variant_info": {v: {"label": d["label"], "note": d["note"]} for v, d in VARIANTS.items()},
            "pool": len(pool()),
            "positions_at": snap.get("at"),
            "why_not": _why_not(by_leader, open_),
            "log": log_status(),
            "leaders_refreshed_at": leaders_refreshed_at(),
            "consensus": kv.get_sync(_k("consensus")) or [],
            "book": {k: v for k, v in books_["crypto"].items() if k not in ("market", "book")},      # the crypto book (as before)
            "books": books_,                                                                          # every market's book
            "open": [{"symbol": t["symbol"], "direction": t["direction"], "market": t.get("market") or market_of(t["symbol"]), "variant": t.get("variant") or "base",
                      "leader": t.get("leader"), "venue": t.get("venue"), "entry": t["entry_price"], "size_x": t.get("size_x"),
                      "leader_entry": t.get("leader_entry"), "moved_pct_at_entry": t.get("moved_pct_at_entry"), "age_h_at_entry": t.get("age_h_at_entry"),
                      "consensus": t.get("consensus"), "pnl_usd": t.get("pnl_usd"), "opened_at": t.get("opened_at"),
                      "second_look_view": t.get("second_look_view"), "second_look_why": t.get("second_look_why"), "second_look_x": t.get("second_look_x")} for t in open_],
            "second_look": second_look.audit([t for ww in _unique_wallets() for t in ww.get_portfolio(closed_limit=400)["closed_trades"]], sk),
            "skipped": [{**e, "market": market_of(e["symbol"]), "variant": e.get("variant") or "base"} for e in sk[-120:][::-1]],
            "skip_rule": {"judged": len(judged), "avg_outcome_pct": round(sum(e["outcome_pct"] for e in judged) / len(judged), 3) if judged else None,
                          "would_have_won_pct": round(100 * sum(e["outcome_pct"] > 0 for e in judged) / len(judged), 1) if judged else None},
            "bits": bits_audit(), "floor": floor_audit(), "longs": longs_switch(),
            "config": config()}


def _why_not(by_leader: dict, open_: list[dict]) -> dict:
    """Plain-words account of why the leaders' current positions aren't (all) copied."""
    counts = {"total": 0, "copied": 0, "pre_tracking": 0, "too_late_age": 0, "too_late_price": 0, "already_failing": 0, "no_feed": 0, "book_full": 0, "other": 0}
    for rows in by_leader.values():
        for p in rows:
            counts["total"] += 1
            s = p["state"]
            if s == "copied":
                counts["copied"] += 1
            elif s == "held before tracking":
                counts["pre_tracking"] += 1
            elif "old" in s:
                counts["too_late_age"] += 1
            elif "in their favour" in s:
                counts["too_late_price"] += 1
            elif "against them" in s:
                counts["already_failing"] += 1
            elif "no price feed" in s:
                counts["no_feed"] += 1
            elif "book full" in s:
                counts["book_full"] += 1
            else:
                counts["other"] += 1
    parts = []
    if counts["pre_tracking"]:
        parts.append(f"{counts['pre_tracking']} were already open when we started watching that leader — a position is only copied when we see it open")
    if counts["too_late_age"]:
        parts.append(f"{counts['too_late_age']} were too old by the time we saw them (older than a quarter of that leader's typical hold)")
    if counts["too_late_price"]:
        parts.append(f"{counts['too_late_price']} had already run half of that leader's typical win")
    if counts["already_failing"]:
        parts.append(f"{counts['already_failing']} were already moving against the leader")
    if counts["no_feed"]:
        parts.append(f"{counts['no_feed']} are on pairs we have no price feed for")
    if counts["book_full"]:
        parts.append(f"{counts['book_full']} came when the book was full")
    if counts["other"]:
        parts.append(f"{counts['other']} were seen while the book was switched off")
    if counts["total"] == 0:
        text = "The leaders hold nothing at the moment — there is nothing to copy."
    elif counts["copied"] == counts["total"]:
        text = "Every position the leaders hold is copied."
    else:
        text = f"Of the {counts['total']} positions the leaders hold, {counts['copied']} are copied; " + "; ".join(parts) + "."
    text += " Copies happen the moment a leader opens a NEW position that passes the checks — the poll runs every 90 seconds."
    return {**counts, "text": text}


def config() -> dict:
    return {"leaders_n": LEADERS_N, "wide_n": WIDE_N, "max_leader_leverage": MAX_LEADER_LEVERAGE, "max_per_leader": MAX_PER_LEADER, "pattern_n": PATTERN_N,
            "variants_off": {m: sorted(v) for m, v in VARIANTS_OFF.items()}, "week_block": sorted(WEEK_BLOCK), "pattern_up": PATTERN_UP, "pattern_down": PATTERN_DOWN, "week_n": WEEK_N, "week_days": WEEK_DAYS, "fast_hold_h": FAST_HOLD_H, "late_size_x": LATE_SIZE_X, "venues": list(VENUES), "leg_pct": LEG_PCT, "risk_pct": RISK_PCT, "max_risk_pct": MAX_RISK_PCT, "max_leverage": MAX_LEVERAGE, "max_open": MAX_OPEN, "disaster_pct": DISASTER_PCT,
            "stop_x": STOP_X, "stop_pct_min": STOP_PCT_MIN, "max_leg_pct": MAX_LEG_PCT, "max_gross_pct": MAX_GROSS_PCT, "day_loss_halt_pct": DAY_LOSS_HALT_PCT,
            "leader_probation_n": LEADER_PROBATION_N, "leader_probation_days": LEADER_PROBATION_DAYS, "venue_measure_n": VENUE_MEASURE_N, "venue_measure_x": VENUE_MEASURE_X, "max_leg_pct_by_market": MAX_LEG_PCT_BY_MARKET, "fee_gate_x": FEE_GATE_X, "round_trip_pct": round(round_trip_pct(), 3), "reduce_frac": REDUCE_FRAC,
            "late_age_frac": LATE_AGE_FRAC, "late_move_frac": LATE_MOVE_FRAC, "adverse_frac": ADVERSE_FRAC, "max_hold_h": MAX_HOLD_H, "consensus_x": CONSENSUS_X, "be_pct": BE_PCT, "be_live": BE_LIVE, "sides": COPY_SIDES,
            "second_look": {"mode": second_look.MODE, "claude": second_look.CLAUDE_ON, "doubt_x": second_look.DOUBT_X, "parabolic_pct": second_look.PARABOLIC_PCT,
                            "chase_pct": second_look.CHASE_PCT, "extreme_pct": second_look.EXTREME_PCT},
            "bar": {"min_copiers": MIN_COPIERS, "min_aum": MIN_AUM, "min_days": MIN_DAYS, "max_mdd": MAX_MDD, "min_win": MIN_WIN, "min_weeks_pos": MIN_WEEKS_POS,
                    "hl_equity": list(HL_EQUITY), "hl_month_roi": list(HL_MONTH_ROI), "hl_turnover": list(HL_TURNOVER)}}
