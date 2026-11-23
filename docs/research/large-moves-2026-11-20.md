# The cascade day of 2026-11-20 — what the books caught, what they missed, and whether the long side is a regime artefact

The user: "there seems to be a lot of large movements today, and we were able to catch a few. Can you study this? What
we got right? What we can improve? How we can replicate the long versions … is this just because we have been in a
bear market?" Scratchpad: `study_today.py`, `timing.py`, `regime2.py` over both ledgers (local 1,829 rows incl. the
retired books, prod 177), Binance 24h tickers at 17:40 UTC, BTC daily bars (200 days) and hourly bars.

## The day

BTC 61.7k → 59.4k in the 15:00 UTC hour (−3.7%), 59.2k by 17:00; −6.2% on the day, −32% from its 200-day peak. Of 67
liquid crypto perps (> $50M/24h) the median was −8.5%; 77% of all USDT perps fell more than 5%. AKE −35%, ZEC −19%,
INJ −16%, NEAR −14%, TRUMP −13%, PEPE −12%, HYPE −11%, UNI −11%; the stock perps too (TQQQ −16%, MRVL −14%, AVGO −13%).

## What we got right

* **Local +$2,679 closed over 40 trades (open legs −$312 marked); prod +$387 closed, +$143 open.** By book: composite
  +$1,601, prop +$523, the index leg +$394, auto +$201, copy +$145, burst_rip +$127, weekly +$126.
* **Positioned before the cascade, not chasing it.** 17 of the 18 profitable shorts were opened before 15:00 UTC, most
  of them 4–20 hours earlier from the reversal lane's 4-hour slots and the books that mirror them (composite, prop,
  the index leg). Entries sat 2–6% below each name's 48-hour high; the legs captured about half of each name's
  high-to-low move (median 0.51).
* **8 of the top-25 liquid decliners were shorted** (AKE, ZEC, INJ, NEAR, TRUMP, PEPE, HYPE, UNI) plus SOL, XRP, XLM
  and ETH at −6 to −8%.
* **The manual closes were well timed.** The user's closes (INJ, SOL, XRP, XLM, ETH, NEAR, the index leg) sat 1.1–3.5%
  above the lows that followed; two hours later prices were 0.2–2.5% lower still. The two trailing-stop exits gave
  more back: TRUMP closed 14.7% above the low after 8 hours, ANT in the composite 9.8% above it after 24 minutes.
* **The 11-20 exit changes showed.** The prop legs opened 11-17 (ZEC +1.78R, HYPE +0.99R) ran to the 72-hour cap under
  the day-long hold; the floor under the trail held half their peaks.

## What to improve

1. **Seventeen of the top-25 decliners went unshorted, and the reasons are mostly rules, not signals.**
   * The copy book refused 103 copies in 30 hours. Scored against the 24h move: 22 shorts refused for "leader on
     probation" would have been right 18 times (+95% of moves between them); 10 shorts refused by the 10× leverage cap
     right 10 times; 9 "too late" shorts right 9 times. Every refused LONG would have been wrong (0 of 17). The rules
     that refused shorts today cost real money; the rules that refused longs saved it. The probation rule in
     particular is symmetric where the record is not.
   * The stock perps fell as hard as the alts and only two engines touch them: the auction book (paused on prod, two
     trades local) and the stock copies (ANT caught, NVDA/CRWV/PLTR refused by probation and leverage). The lanes'
     universe is crypto only.
   * "Already open" refusals (XRP, NEAR, SOL in prop and the index leg) are not misses — the same coin re-signalled.
2. **The long books fought the tape, about −$600 between them.** Cascade bought the dips (ETH, ZEC, SUI, DOGE longs,
   all flat or down), burst_dip and burst_up −$84, the weekly book's longs −$142 open, the stock copies' longs
   NVDA −$54 and DRAM −$38, an unlock-hedge BTC long −$98. None of them had a regime gate.
3. **Retired books still bleed.** vol_premium's three week-old shorts expired today at −$460; retired books' open legs
   are not flattened on retirement.
4. **Trailing stops gave back more than the manual closes.** The copy trail (65% of peak, no floor) and the composite's
   1-ATR trail on ANT left 10–15% of the move; the user's discretionary closes left 1–3%. Nothing to automate from one
   day, but it is the pattern the exit audits should watch for: on a cascade day the trail is loose, on a quiet day it
   is right.
5. **One signal, many books.** ETH was shorted in three books, INJ in three, ZEC in three. Today that multiplied the
   win; on 11-14's squeeze it would multiply the loss. The composite is meant to be the one book; the others are its
   sources and should be judged, not added.

## Is the missing long edge a bear-market artefact?

No, on the record we have — with one honest gap.

* **The sample is not all bear.** Over the local record (2026-09-04 → 11-20) BTC fell 26%, but 37 of 78 days had BTC
  above its 30-day average and 24 of those a positive week: the run to the peak in September and early October.
* **Longs lost MORE in the up regime.** Swing books (scalper/impulse excluded), by BTC's regime the day before entry:

  | | above the 30d MA | below the 30d MA |
  |---|---|---|
  | longs | n 250, −0.34R, 29% win, t −6.6 | n 433, −0.08R, 42% win, t −2.1 |
  | shorts | n 119, −0.04R, 42% win | n 372, +0.01R local / +0.08R prod (158, t 2.0) |

  By month: longs −0.30R in September, −0.26R in October, −0.08R in November. On days BTC closed up (hindsight), longs
  still lost −0.14R over 466 trades. So the long signals we had failed hardest while BTC was rising, which is the
  opposite of a bear-market excuse.
* **The gap:** the up-regime longs came from the September–October books — the scanner's TA longs (auto_rules,
  signals_rules, signals_claude, the stock trend book), which bought breakouts and were retired for it. The machinery
  that earns now (the sized reversal lane, composite, the index leg, the prop mirror) did not exist in the up regime,
  and its long leg has only been shadowed in the bear leg (84 slots, hedged −0.61%, t −1.4, both halves negative). The
  claim "our reversal signal's long side has no edge" is therefore true for a bear regime and untested for a bull one.
* **The shorts are a regime product too.** Shorts opened on days BTC closed up: −0.23R over 383 (t −7.3); on down days
  +0.12R. The short edge is "the lane is right about the day's direction inside a falling market", which is exactly
  why a long mirror cannot be built by flipping signs.

## What replicating the long side would actually take

1. **Stamp the regime on every forward record** (entry cells, the reversal long shadow, the lane legs): BTC above/below
   its 30-day average and the sign of its week. Costs nothing; when the regime turns, the long-shadow verdict splits
   itself and the question answers itself without a new study.
2. **Keep the long shadow running through the next up-leg** before any long book is built. The literature says the long
   reversal pays in illiquid coins only; our shadow can test that cheaply by splitting slots by the coin's volume.
3. **Regime-gate the long books that exist** (cascade dips, burst longs, weekly longs): off while BTC is below its
   30-day average. Their records are flat-to-negative overall and today shows why. Pre-register it as a shadow, not a
   switch, since a gate on four cuts is how the long gate came to say "no difference".
4. **Fix the asymmetric refusals** before adding anything: the copy probation and leverage rules refusing shorts cost
   more today than any long book could have earned.

Nothing was changed by this study.

## Follow-up: would today's shorts have fired, and paid, in a bull market?

The user: "how would these trades have performed in a bull market? would they have been skipped?"

**They would not have been skipped.** The reversal lane (and the composite, prop and index books that mirror its picks)
has no gate on BTC's direction: every 4 hours it sells the bottom REVERSAL_K of the cross-sectional score whatever BTC is
doing (autotrader/engine.py `_reversal_lane`). The autotrader's `strategy.regime_block` (BTC 30-day volatility > 37%) is
applied to the TA path, not the lane. The only things that stop a slot are the pause switch, the risk budget's day stop
(the sharing books together down $5k on the day) and the sizer's heat cap. Size would not have saved it either: the
allocator sizes a side by its record in the current regime, and a new "up" regime has an empty cell, so it falls back to
the side's record over every regime — the bear record, ×1.2–1.5 — and shrinks to its floor of ×0.5 only after ~20 losing
trades in the up cell (autotrader/sizing.py SHRINK_N 20, MULT_RANGE 0.5–1.5). It never reaches zero. The btc_up_day short
cell would make it worse: once its verdict is in it boosts shorts ×1.5 on days BTC is up ≥ 2% (21 live shorts in that
cell paid +2.4% on the bear record; the panel below says the opposite over a year).

**They would have lost.** Scratchpad `bull_check.py` rebuilds the lane's short rule from the year-long 4h panel
(research/signal_rebuild_lab: 40 coins, 2025-10-19 → 2026-10-23, BTC 115.6k → 80.3k with 995 of 2,351 slots above the
30-day MA): fade the five names ranking highest on 24h and 7d momentum, volume, taker buying and funding, hold 24h, 16 bps
round trip. Raw = the short's own return; hedged = against BTC.

| 5 shorts every 4h, 24h hold | slots | raw %/leg | hedged %/leg |
|---|---|---|---|
| whole year | 2,215 | −0.21 (t −2.1) | −0.30 (t −3.7) |
| BTC above its 30d MA | 995 | −0.23 | −0.22 |
| BTC below its 30d MA | 1,220 | −0.20 | −0.36 |
| BTC up on the week | 1,042 | −0.36 (t −2.7) | −0.38 |
| BTC down on the week | 1,173 | −0.08 | −0.23 |
| **BTC rose during the hold** | 1,117 | **−2.58, 23% hit (t −21)** | −1.09 (t −9.5) |
| **BTC fell during the hold** | 1,098 | **+2.20, 76% hit (t +18)** | +0.51 (t +4.7) |

By month: the bull legs bled — September 2026 (91% of slots above the MA) −2.3%/leg, May −1.6%, August −0.9%, March and
April −0.3 to −0.5%; the paying months were the falls — February 2026 +1.0%, October 2026 +1.7%, and November–December
2025 +0.2%. Plain "short the five strongest 24h movers" tells the same story (−0.11% raw over the year, −2.4% when BTC
rose during the hold, +2.2% when it fell).

So the lane's shorts are a bet on BTC's next 24 hours wearing a cross-sectional score. The score adds something — half a
percent a leg against BTC when BTC falls — but when BTC rises the shorts lose even hedged (−1.1%): the names it sells are
the high-beta, crowded ones that squeeze hardest. The MA regime itself barely matters because the lane holds for a day,
not a month; what matters is the day's direction, which neither the regime label nor the score knows in advance. The live
record agrees: shorts on days BTC closed up −0.23R (t −7.3), down days +0.12R. Today was the best version of the bet; a
bull week would have been the worst, at full size, and the books would have found out only through the day stop.

Caveats: the panel's version of the score lacks the scanner's OI, news and conviction readings, and holds a flat 24h
rather than the lane's 1.5-ATR stop and hold check, so the live lane should do somewhat better than the panel in both
regimes; the panel's one full bull month (September 2026) is a single episode. Nothing was changed by this follow-up.
