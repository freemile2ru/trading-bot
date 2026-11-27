# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- The count starts 2026-11-28; the 11-27 run was the baseline. The Mac's app was up all day with fresh prices.
- Going in, the last 7 days on the Mac: composite −$1,885 and the reversal index leg −$1,156 carry the loss; the three
  small burst books made +$525 between them.
- One fix shipped (the trade debrief could not read the index book's legs). No trading rule changed.
- Nothing needs a decision yet.

## Changes shipped

- **2026-11-27 — the trade debrief now tags the reversal index book's legs.** It was asking Binance for the index's
  made-up symbol and being refused every 15 minutes (3,098 times in four days); no index leg was ever tagged.
  Measurement only, no book trades differently. Commit `ea0a67b`. Undo: `git revert ea0a67b`.

## For your decision

Nothing yet.

## Verdicts

| Record | Count | Reading so far |
|---|---|---|
| Short gate (40 refused shorts settled) | 2 of 40 on the Mac (23 refused), 0 of 40 on production (12 refused) | the two settled would have won; far too few |
| Burst trend/range gate (40 refused entries settled) | 0 of 40 (1 refused) | BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 41 legs, 9 of 20 days | −$837, −$93 a day; needs ≥ $150 a day |
| Composite wide-floor shadow (40 legs) | 25 of 40 | wide floor −$2,634 against the book's −$1,674 over the same window: the 1% floor is ahead |
| Reversal index leg (40 slots) | 8 of 40 | −$555 |
| Mentor book live record (40 trades from 11-28) | 0 of 40 | starts 11-28 |
| Burst short books (40 trades each) | burst_down 31, burst_rip 33 | +$272 and +$322, not yet significant |
| Trend-long BTC/ETH | no trades | both coins about 20% under their 50-day means |
| Carry books (about 12-27) | day 30 | +0.65% and +2.7% on $8k each |

## Results by book

Since 2026-11-28 there is nothing yet. Baseline at the end of 11-27 (closed trades on the Mac):

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days (to 11-27) | All time (to 11-27) |
|---|---|---|---|---|---|
| composite | 0 | – | $0 | 30 trades, −$1,885 | 41, −$837 |
| reversal_index | 0 | – | $0 | 4, −$1,156 | 8, −$555 |
| auction (Mentor) | 0 | – | $0 | 2, −$315 | 5, −$338 |
| burst_up | 0 | – | $0 | 23, +$67 | 80, +$171 |
| burst_dip | 0 | – | $0 | 13, −$45 | 59, −$15 |
| burst_down | 0 | – | $0 | 22, +$268 | 31, +$272 |
| burst_rip | 0 | – | $0 | 23, +$190 | 33, +$322 |
| carry / carry_q | open | – | – | – | +$52 / +$219 open |
| trend_long | 0 | – | $0 | – | – |

## Incidents

- 2026-11-27: no outage. The cloud reviewer had not started, so production was read once (read-only): healthy.

## Tested and rejected

Nothing new. (Earlier work: docs/research/ and the RESULTS block of each lab.)
