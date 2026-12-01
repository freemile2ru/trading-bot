# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Since 11-28 (read 12-01 at 02:00 UTC): the Mac −$521, production −$62. 11-30 itself was −$590 on the Mac and +$171
  on production; one ZEC short lost on five books (−$486 in all).
- The last 7 days on the Mac: composite −$1,015 and the reversal index leg −$194 carry the loss, mostly from before
  composite's legs were cut to a quarter on 11-28; the four small burst books are about flat (−$3 between them).
- Six of production's shorts (five on the autotrader, one on the prop book) were closed by hand on 11-29 and 11-30,
  all in profit (+$719). If that was not you, look at who can reach the site.
- The 11-30 fix (reversal legs held to your 1% per-leg cap) is confirmed working. No trading rule changed by the
  review. Five things need you (below): the profit lock on production's sell-the-rip; the loss breaker and the losing-streak
  guard; the allocator; the 2% legs of the weekly and unlock lanes; the stopped composite shadow.

## Changes shipped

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

- **Sell-the-rip on production is not the book you promoted (found 2026-11-30).** Its record on the Mac (+$267 over
  46 trades) is "hold four hours, no profit lock". Production puts the profit lock on every book (your "all our
  trades" switch of 11-05), so there a trade is closed as soon as a small gain slips back: nine wins of about $9 and
  four full stops of about $38 in its first 17 trades, −$137. The Mac's side-by-side record of the lock on the same
  book: +0.01R a trade with the lock, +0.16R held (45 trades, t −1.1: not proven).
  Not changed: it is an exit rule on a production book, on your own switch, and the evidence is not significant.
  Recommendation: take the lock off the burst books on production so it trades the rule that earned the promotion,
  or accept production's record as a test of the lock version (40 trades will be in by about 12-02).
- **The weekly and unlock lanes risk about 2% of the book a leg (noted 2026-12-01).** Your 1% per-leg cap lives in
  the risk budget and covers the reversal lane and the copy books. The autotrader's weekly-basket shorts and the BTC
  hedge of an unlock short are sized by their own lane rules and have carried $970–$990 at the stop since 11-09 (the
  open TRUMP short: $974 on a stop 30% away). Not a defect and not changed; the cap is yours.
  Recommendation: decide whether the 1% cap is meant for every leg of the book; if so it is a one-line change.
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
| Burst short books (extended to 90 trades) | 52 and 49 on the Mac | burst_rip +$253, 52% wins, t 0.95. burst_down −$26, 41% wins, t −0.1. Production's own burst_rip count: 33 of 40, −$134 (with the profit lock, see "For your decision") |
| Short gate (40 refused shorts settled) | 25 of 40 on the Mac, 14 of 40 on production | unchanged: the refused shorts would mostly have made money (19 of 25, +3.2% average; 11 of 14, +1.5%), not significant. Gate open since the night of 11-27 |
| Burst trend/range gate (40 refused entries settled) | 14 of 40 (15 refused) | the refused longs averaged +2.5%, 8 of 14 up; a few large moves (EVAA +63%, +27%, PORTAL −59%) make the number. BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 48 legs, 12 of 20 days | −$1,071, −$89 a day; needs ≥ $150 a day |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27. The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 9 of 40 | −$441; the last one +$114, no new slot since |
| Mentor book live record (40 trades from 11-28) | 0 of 40 | first session 11-30: no trade; six setups passed over by its own rules, one AMD entry missed because its bar was read five minutes late |
| Weekly near-high book | 32 of 40 | −$138 closed, +$67 open |
| Stock-copy shorts off (30 refusals with an outcome) | 6 refused on the Mac, none with an outcome yet | off since 11-28 |
| Trend-long BTC/ETH | no trades | both coins well under their 50-day means |
| Carry books (about 12-27) | day 33 | +$85 and +$227 open on $8k each |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 11-24.

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 7 | 43% | −$234 | 22 trades, −$1,015 | 48, −$1,071 |
| reversal_index | 1 | 100% | +$114 | 2, −$194 | 9, −$441 |
| auction (Mentor) | 0 | – | $0 | 1, −$135 | 5, −$338 |
| burst_up | 0 | – | $0 | 13, +$100 | 80, +$171 |
| burst_dip | 0 | – | $0 | 3, +$59 | 59, −$15 |
| burst_down | 18 | 22% | −$298 | 29, −$168 | 49, −$26 |
| burst_rip | 19 | 47% | −$69 | 33, +$6 | 52, +$253 |
| carry / carry_q | open | – | – | – | +$85 / +$227 open |
| trend_long | 0 | – | $0 | – | – |

Production, covered here while the cloud reviewer is not running (closed trades):

| Book | Trades since 11-28 | P&L since 11-28 | Last 7 days |
|---|---|---|---|
| auto | 11 | −$79 | 26, −$1 |
| burst_rip | 33 | −$134 | 33, −$134 |
| prop | 4 | +$105 | 14, +$290 |
| copy_trading | 1 | +$45 | 5, +$393 |
| copy_stocks | 0 | $0 | 5, −$285 |

## Incidents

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

- 2026-12-01 — nothing new tested. (Proposal, not built: skip a reversal leg that the lane's heat limit has scaled
  below half its size. Three legs of $0.23–$2.65 at the stop have been opened so far, each counted as a full trade
  in the lane's record. Too few to act on.)
- 2026-11-30 — nothing new tested. (The ×1.25 size for a slot's strongest score has lost more than the weakest since
  11-25 on both machines, but on 6 legs each and mostly two coins; to be read at 20 a side, not acted on.)
- 2026-11-29 — blocking a second go at a coin within 24 hours of a losing exit on the reversal books (the copy
  book's rule): on the ledger such legs do no worse than first entries (auto 29 legs −0.02R against −0.02R; prop
  +0.33R on 5). Not built.

(Earlier work: docs/research/ and the RESULTS block of each lab.)
