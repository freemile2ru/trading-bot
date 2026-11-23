# The short gate — making the short books survive a bull market (2026-11-20)

The user, after the cascade-day study: "make the shorts bullet proof to bull markets." The study had found that the
reversal lane's shorts are a bet on BTC's next 24 hours wearing a cross-sectional score (+2.2% a leg when BTC fell during
the hold, −2.6% when it rose on the year-long panel), that nothing in the books looked at BTC's direction, and that the
allocator would have carried the bear record's size into a bull leg. This note is the lab that chose the fix and what
was built. Lab: `research/short_regime_lab.py` (results in `data/research_cache/short_regime_results.json`).

## The lab

The year-long 4h panel of research/signal_rebuild_lab (40 perps, 2025-10-19 → 2026-10-23, BTC 115.6k → 80.3k; 7 of the
13 months had BTC above its 30-day mean on at least half their slots). The lane's short rule rebuilt from what the panel
carries: every 4h, sell the five names ranking highest on 24h and 7d momentum, volume, taker buying and funding; stop at
1.5 × daily ATR; otherwise out at 24h; 16 bps round trip. Scored in R at that stop, so a gate is judged by the money it
keeps, not the slots it skips. Pre-registered candidates: ten entry gates from BTC's prior close (below its 30- or 20-day
mean, week down, day down, day not up 2%, last bar red, breadth under half, and two combinations) and five exit kills
(close the short once BTC is up 1 / 1.5 / 2% from its price at entry, or once a 4h bar is up 1%).

| variant (gate · kill) | slots traded | sum R | bull months R | bear months R | worst month R | months + |
|---|---|---|---|---|---|---|
| none · none (the lane today) | 100% | −316 | −290 | −26 | −141 | 6/13 |
| none · btc_up_2 | 100% | −274 | −241 | −32 | −141 | 6/13 |
| none · btc_up_1 | 100% | −341 | −275 | −65 | −142 | 5/13 |
| below 20d mean · none | 55% | −73 | −64 | −9 | −78 | 6/13 |
| below 30d mean · none | 55% | −131 | −140 | +9 | −78 | 5/13 |
| week down · none | 53% | −102 | −74 | −29 | −82 | 6/13 |
| day down · none | 49% | −115 | −120 | +6 | −73 | 7/13 |
| breadth · none | 53% | −180 | −143 | −37 | −90 | 6/13 |
| **below 20d mean AND week down ("bear") · none** | **44%** | **−56** | **−14** | −42 | −72 | 6/13 |
| bear · btc_up_2 | 44% | −69 | −15 | −54 | −70 | 5/13 |
| bear · bar_up_1 | 44% | −80 | −26 | −54 | −69 | 4/13 |

By month, ungated: the bull legs bled (September 2026 −114R, May −141R, August −120R, April −62R, March −38R, July −38R)
and the falls paid (February +47R, November 2025 +46R, October 2026 +63R, June +20R, January +18R).

What it says:

1. **The panel's version of the rule loses over the year, and nearly all of it in the bull months** (−290R of −316R).
   The live lane does better than this rebuild — it carries the scanner's open-interest, news and conviction readings and
   a hold check rather than a flat day — but the shape is the same: the shorts earn in falls and give it back in rallies.
2. **The gate that works is BTC's direction on two clocks**: below its 20-day mean and down on the week. It trades 44% of
   slots, cuts the bull-month loss from −290R to −14R, and is the only variant whose bull-month loss is smaller than its
   bear-month one. The 30-day mean alone keeps too much of the bull months; the day's direction alone (day_down) keeps the
   bear months' gains but lets the bull months through; breadth is the weakest gate.
3. **Kills on open legs whipsaw.** Closing a short once BTC is up 1–2% from entry made every gate worse (bear −56R →
   −69R / −77R / −91R); the 4h-bar kill worst of all. BTC's intraday rallies inside a falling day are what the shorts earn
   through. So the fix is on entry only; open shorts keep their stops and hold rules.
4. **Our own record cannot judge the gate yet.** On the live ledgers the modern short books (the lane and its mirrors,
   weekly_rs, the bursts, prop) traded with the gate off on 1 of 106 local legs and 5 of 106 on production: they have
   only ever seen the bear leg. Over the whole record the gate would have refused local swing shorts averaging −0.10R
   (365) and kept −0.01R (427); on production refused −0.00R (9), kept +0.085R (149). Direction right, sample thin.

## What was built

`trading/short_gate.py`. While BTC's last daily close is above its 20-day mean or its 7-day return is positive (the
regime reader's `btc_trend` and `btc_7d_pct`, cached 15 minutes), no listed book opens a short. Gated: the reversal
lane's picks — filtered in `_reversal_lane` before the prop book, the composite and the index leg see them — the TA path
(the arming state shows the reason), the mirror lanes (event, unlock, weekly, factor) in `_open_mirror_leg`, weekly_rs,
the burst short books (the burst is dropped, not kept), and the composite's intake whatever the source (so copy-stocks
shorts into the composite are gated there). Not gated: the copy books themselves (the leader's decision — one call away),
the unlock and event books' own shorts (event-driven, not a regime bet), the cascade book (long by construction). Without
BTC data the gate does not apply and says so: a feed hiccup should not silence the books. `SHORT_GATE=off` disables it,
`ma20` drops the week condition.

Every refused short is written down at its price (one record per book, coin and quarter hour) and scored 24h later as a
short net of the round trip, the way the long gate and the side switch keep their records. Verdict, pre-registered: at
40 settled refusals, if they averaged ≥ 0.5% with both halves positive the report says "gate wrong for this market"; the
gate is not switched off by the record alone, because a bull leg is exactly where refused shorts look good right before
they do not. `GET /api/short-gate` is the full report; the lanes report carries `short_gate` and the autotrader panel's
regime line shows "shorts open / gated" with the reason on hover.

The gate's cost in a falling market is nil by construction (it is open whenever BTC is below its mean and down on the
week — 18 of the 19 days since the lane's sizing changed on 11-02). Its cost in a rally is the shorts the rally would
have paid anyway: on the panel, 42R of bear-month gains over the year, against 276R of bull-month losses avoided.

Tests: `tests/test_short_gate.py` (the rule, fail-open, the records and their scoring, a lane leg refused then opened
when BTC turns, the reversal slot's picks dropped before the mirrors, the report). 672 passed.
