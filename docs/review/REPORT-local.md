# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Since 11-28 (read 12-03 at 02:00 UTC): the Mac −$2,989, production +$703. 12-02 itself was −$632 on the Mac and
  +$78 on production. Of the Mac's loss, the books only the Mac runs are −$1,554.
- The Mentor book traded for the first time since 11-27 (the 12-02 fix let it read its bars in time) and lost all
  three trades, −$598. Its own rules, 1% of its book each; 3 of the 40 trades its verdict needs.
- The two 2% weekly-basket shorts on the Mac (AAVE, QNT) now fill the book's limit for shorts, and the reversal lane
  has been refused every slot since: the Mac's autotrader opened nothing on 12-02 while production took the same
  picks at a profit.
- No change shipped on 12-03. No hand closes on production on 12-01 or 12-02 (six on 11-29 and 11-30, all in profit;
  if not you, check who can reach the site).
- Six things need you (below): the 2% legs first, then the profit lock on production's sell-the-rip, the Mentor
  book's stop-distance check, the loss breaker and the losing-streak guard, the allocator, the stopped composite shadow.

## Changes shipped

- **2026-12-02 — the Mentor book reads each bar within a minute of its close.** It takes an entry only within 2.5
  minutes of a bar closing, but its check ran inside a pass that takes about three minutes on the Mac. In the first
  two sessions of its live record it logged five of twenty entries as "missed" (read 3–5 minutes late) and took no
  trade. Its check now runs on its own one-minute loop; the book's rules are unchanged.
  Commit `8d1f5be`. Undo: set `AUCTION_OWN_LOOP=false`, or `git revert 8d1f5be`.
- **2026-12-02 — the short gate's record counts a refused short once.** While the gate was shut for twenty hours on
  12-01 the weekly basket kept asking for the same two shorts (AAVE, QNT) and each ask was written down: 166 rows,
  enough to fill the 40-row verdict with two coins. Repeats are now set aside (none deleted); the count is still 25
  of 40. Measurement only, the gate is unchanged. Commit `72c345f`. Undo: `git revert 72c345f`.
  Both went out in one push; the deploy took 11 minutes and production was healthy afterwards.
- **2026-11-30 — reversal legs are held to the 1% per-leg cap after every multiplier.** The cap was applied before
  the ×1.25 for a slot's strongest score, so since the budget went to 4.4× on 11-25 that leg went through it: 6 of 14
  legs on the Mac ($532–$631 against about $490) and 4 of 17 on production ($512–$605 against about $507). The
  strongest leg now risks about $500; nothing else is sized differently and the cap itself is unchanged.
  Commit `57532da`. Undo: `git revert 57532da`. Deployed in 12 minutes, production healthy afterwards.
- **2026-11-28 — the composite page now says the wide-floor shadow is finished.** The shadow stopped at its 5% loss
  limit on 11-27 with 25 of 40 legs, but its line still read "collecting". It now reads "keep the 1% floor", with the
  reason. Wording only, no book trades differently. Commit `ed093bf`. Undo: `git revert ed093bf`.
- **2026-11-27 — the trade debrief now tags the reversal index book's legs.** It was asking Binance for the index's
  made-up symbol and being refused every 15 minutes (3,098 times in four days); no index leg was ever tagged.
  Measurement only, no book trades differently. Commit `ea0a67b`. Undo: `git revert ea0a67b`.

## For your decision

- **The weekly and unlock lanes risk about 2% of the book a leg (noted 2026-12-01; it cost $981 the same day).** Your
  1% per-leg cap lives in the risk budget and covers the reversal lane and the copy books. The autotrader's
  weekly-basket shorts and the BTC hedge of an unlock short are sized by their own lane rules and have carried
  $950–$990 at the stop since 11-09. On 12-01 the Mac's TRUMP short from the weekly basket was stopped for −$981,
  more than half of the Mac's worst day since you left, and the lane then opened two more the same size (AAVE, QNT).
  Production holds no such leg at the moment but runs the same rule. Not a defect and not changed; the cap is yours.
  Update 12-03, a second cost: AAVE and QNT ($948 each) with an older short put $2,142 at the stops against the
  book's $2,362 limit for all shorts, so the reversal lane was refused nine legs over seven slots and the Mac's
  autotrader opened nothing on 12-02. Production, with no weekly leg, took the same picks (PUMP +$59, ADA +$71,
  three more open in profit). The weekly basket's own book is −$216 over 33 trades.
  Recommendation: bring every leg of the book under the 1% cap; it is a one-line change.
- **Sell-the-rip on production is not the book you promoted (found 2026-11-30).** Its record on the Mac (+$267 over
  46 trades) is "hold four hours, no profit lock". Production puts the profit lock on every book (your "all our
  trades" switch of 11-05), so there a trade is closed as soon as a small gain slips back: nine wins of about $9 and
  four full stops of about $38 in its first 17 trades, −$137. The Mac's side-by-side record of the lock on the same
  book: +0.01R a trade with the lock, +0.16R held (45 trades, t −1.1: not proven).
  Not changed: it is an exit rule on a production book, on your own switch, and the evidence is not significant.
  Update 12-02: production's version has now passed 40 trades: 50 trades, −$156 (25 small wins averaging +$8, 7
  full stops averaging −$38). The Mac's copy without the lock is about flat over the same days (26 trades, −$2).
  Update 12-03: 58 trades, −$152, and its verdict now reads "no edge". The Mac's copy without the lock: 63 trades, +$348.
  Recommendation: take the lock off the burst books on production so it trades the rule that earned the promotion.
- **The Mentor book refuses trades for a stop it would never use (found 2026-12-03).** It skips an entry whose stop
  is nearer than one bar's average range, but checks that before widening the stop to the 1.5% minimum, after which
  the stop is three or more ranges away. Two entries refused this way so far (AMD 12-01, TSLA 12-02; the TSLA one
  would have lost). The record that scores "the rule the book runs" does not apply the check at all, so it takes
  trades the book does not: 9 trades against the book's 3 since 11-28, about one more apart each session.
  Not changed: both are counting toward a 40-trade verdict and either fix restarts one of them.
  Recommendation: drop the check from the book (the 1.5% minimum has replaced it) when you next reset the count.
- **The loss breaker tripped on the Mac on 2026-11-28 and is still on.** At 12:38 UTC the seven-day average across
  the Mac's books reached −$507 a day (the line is −$500) and the capital programme paused itself. It stays paused
  until you resume it (the Resume button on the target page, or `POST /api/portfolio/target/resume`). Production is
  not paused (−$55 a day). Two things about it:
  - *Its text alert did not reach you.* The message provider refused it because the sending number does not belong
    to the account. Until that setting is fixed, no alert of any kind arrives by text.
  - *The pause barely bites.* It only shrinks carry, events, unlocks, weekly and the trend book. Composite, auto and
    the index leg, where the loss is, do not listen to it and kept opening legs at full size.
  - *The losing-streak guard has the same gap (found 2026-11-30).* On 11-28 it "halved risk" for the autotrader
    after seven losses in a row, but the halving reaches only the chart-pattern path. The reversal lane, which opens
    nearly all of the book's legs, ignored it: its next four legs risked $319–$560, as before.
  Recommendation: leave it paused while you are away (it costs nothing), fix the sending number when back, and decide
  then whether the breaker and the guard should also reach the books and lanes that actually lose.
- **The automatic capital allocator has never moved money (found 2026-11-28).** Every day at 01:00 it should turn its
  suggestion into the plan. On the Mac it has been refused every day since 11-16, because its suggestion leaves out
  four books the plan holds (weekly_rs, cascade, events, unlocks) and adds up to $258,937 instead of the plan's
  $296,500. If it worked it would cut copy_trading from $32,750 to $500, auto from $50,000 to $37,500 and
  copy_stocks from $32,750 to $24,562, and add $5,600–$9,900 each to carry, carry_q, burst_up and prop.
  Not fixed, because the fix itself moves about $55k between books and capital is yours. Production's allocator runs
  and reports "nothing eligible moved".
  Recommendation: repair it but switch it to suggest-only (`CAPITAL_AUTO=false`) first, read one suggestion, then
  decide whether it runs by itself.
- **Restart the composite wide-floor shadow, or leave it stopped?** It can only restart together with the composite
  book (a reset), and that is yours. Recommendation: leave it; it answered its question.

## Verdicts

| Record | Count | Reading so far |
|---|---|---|
| Burst short books (extended to 90 trades) | 63 and 51 on the Mac | burst_rip +$348, 56% wins, t 1.25. burst_down +$4, 43% wins, t 0.0. Production's own burst_rip: 58 trades, −$152, reads "no edge" (with the profit lock, see "For your decision") |
| Short gate (40 refused shorts settled) | 37 of 40 on the Mac, 24 of 40 on production | the refused shorts would mostly have made money (29 of 37, +3.6% average, t 1.4; production 21 of 24, +3.7%). At 40 it will very likely read "gate wrong for this market"; by its own text that is reported, not acted on. 33 of the 37 were refused on two days (11-27, 12-01), so it is nearer two events than 37 |
| Burst trend/range gate (40 refused entries settled) | 25 of 40 (26 refused) | the refused longs now average −0.5%, 11 of 25 up: so far the gate was right. BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 55 legs, 14 of 20 days | −$1,667, −$119 a day; needs ≥ $150 a day. $1,039 above the level where it stops opening legs |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27. The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 9 of 40 | −$441; no new slot (refused by the short limit the weekly legs fill) |
| Mentor book (40 trades from 11-28) | 3 of 40; its "live rule" record 9 of 40 | the book: three losses on 12-02, −$598. The record: −0.30% a trade, 2 wins. The two differ, see "For your decision" |
| Weekly near-high book | 33 of 40 | −$216 closed, +$82 open |
| Stock-copy shorts off (30 refusals with an outcome) | 7 refused on the Mac, 3 with an outcome | all three would have lost (−4.0%, −2.4%, −2.1%); off since 11-28; none new |
| Production: prop, stock copies | 37 of 40, 26 of 40 | prop +$245; stock copies +$391 |
| Trend-long BTC/ETH | no trades | both coins under their 50-day means |
| Carry books (about 12-27) | day 35 | +$83 and +$219 open on $8k each |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 11-26.

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 14 | 21% | −$829 | 22 trades, −$1,561 | 55, −$1,667 |
| reversal_index | 1 | 100% | +$114 | 1, +$114 | 9, −$441 |
| auction (Mentor) | 3 | 0% | −$598 | 4, −$734 | 8, −$936 |
| burst_up | 0 | – | $0 | 9, +$70 | 80, +$171 |
| burst_dip | 0 | – | $0 | 3, +$59 | 59, −$15 |
| burst_down | 20 | 30% | −$267 | 25, −$171 | 51, +$4 |
| burst_rip | 30 | 57% | +$26 | 37, +$70 | 63, +$348 |
| carry / carry_q | open | – | – | – | +$83 / +$219 open |
| trend_long | 0 | – | $0 | – | – |

The Mac's local copies of production's books since 11-28: auto −$1,672 (12 trades), prop +$239 (14), copy books −$1 (8).

Production, covered here while the cloud reviewer is not running (closed trades):

| Book | Trades since 11-28 | P&L since 11-28 | Last 7 days |
|---|---|---|---|
| auto | 17 | +$389 | 24, +$158 |
| burst_rip | 58 | −$152 | 58, −$152 |
| prop | 9 | +$42 | 14, +$79 |
| copy_trading | 3 | +$407 | 3, +$407 |
| copy_stocks | 5 | +$17 | 7, −$470 |

## Incidents

- 2026-12-03: no outage. The cloud reviewer has still not run; production read once (read-only): healthy, and the
  12-02 deploy behaving. Both 12-02 fixes checked: the Mentor book read every bar within a minute and took its
  first trades; the short gate's count went to 37, not 201.
- 2026-12-02: no outage. The cloud reviewer has still not run; production read (read-only): healthy before and after
  the day's deploy. Found the Mentor book missing entries to late reads and the short gate's record filling with
  repeats (both fixed, see "Changes shipped"). The Mac's per-minute pass over the books takes about three minutes.
- 2026-12-01: no outage. The cloud reviewer has still not run; production read once (read-only): healthy. Three
  more of production's autotrader shorts were closed by hand on 11-30 (six closes in two days with one on the prop
  book, all in profit, +$719); the
  review did not and cannot make them. The Mentor book missed one AMD entry on 11-30 to a late read of its bar.
- 2026-11-30: no outage. The cloud reviewer has still not run; production read once (read-only): healthy. Found that
  reversal legs had been going over the per-leg cap since 11-25 (fixed, see "Changes shipped"). The deploy
  of the fix finished in 12 minutes and production came back healthy.
- 2026-11-29: no outage. The loss breaker tripped on the Mac at 12:38 on 11-28 and its text alert was refused by the
  provider (see "For your decision"). The cloud reviewer has still not run; production read once (read-only): healthy.
- 2026-11-28: no outage. The cloud reviewer has still not run, so production was read once (read-only): healthy.
- 2026-11-28: found that the automatic capital allocator has been refused daily since 11-16 (see "For your decision").
- 2026-11-27: no outage. The cloud reviewer had not started, so production was read once (read-only): healthy.

## Tested and rejected

- 2026-12-03 — nothing new tested.
- 2026-12-02 — nothing new tested.
- 2026-12-01 — nothing new tested. (Proposal, not built: skip a reversal leg that the lane's heat limit has scaled
  below half its size. Three legs of $0.23–$2.65 at the stop have been opened so far, each counted as a full trade
  in the lane's record. Too few to act on.)
- 2026-11-30 — nothing new tested. (The ×1.25 size for a slot's strongest score has lost more than the weakest since
  11-25 on both machines, but on 6 legs each and mostly two coins; to be read at 20 a side, not acted on.)
- 2026-11-29 — blocking a second go at a coin within 24 hours of a losing exit on the reversal books (the copy
  book's rule): on the ledger such legs do no worse than first entries (auto 29 legs −0.02R against −0.02R; prop
  +0.33R on 5). Not built.

(Earlier work: docs/research/ and the RESULTS block of each lab.)
