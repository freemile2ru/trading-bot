# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Day 1 (2026-11-28, read at 02:00 UTC): two small trades on the Mac, −$28; nothing closed on production. Both
  machines up, prices fresh.
- Going in, the last 7 days on the Mac: composite −$1,884 and the reversal index leg −$1,156 carry the loss; the three
  small burst books made +$516 between them.
- The composite wide-floor test is over early: the shadow hit its own 5% loss limit and stopped. The 1% floor stays.
- Two measurement fixes shipped. No trading rule changed.
- One thing needs you: the automatic capital allocator has been failing every day since 11-16 (below).

## Changes shipped

- **2026-11-28 — the composite page now says the wide-floor shadow is finished.** The shadow stopped at its 5% loss
  limit on 11-27 with 25 of 40 legs, but its line still read "collecting". It now reads "keep the 1% floor", with the
  reason. Wording only, no book trades differently. Commit `ed093bf`. Undo: `git revert ed093bf`.
- **2026-11-27 — the trade debrief now tags the reversal index book's legs.** It was asking Binance for the index's
  made-up symbol and being refused every 15 minutes (3,098 times in four days); no index leg was ever tagged.
  Measurement only, no book trades differently. Commit `ea0a67b`. Undo: `git revert ea0a67b`.

## For your decision

- **The automatic capital allocator has never moved money (found 2026-11-28).** Every day at 01:00 it should turn its
  suggestion into the plan. On the Mac it has been refused every day since 11-16, because its suggestion leaves out
  four books the plan holds (weekly_rs, cascade, events, unlocks) and adds up to $258,937 instead of the plan's
  $296,500. If it worked today it would cut copy_trading from $32,750 to $500, auto from $50,000 to $37,500 and
  copy_stocks from $32,750 to $24,562, and add $5,600–$9,900 each to carry, carry_q, burst_up and prop.
  Not fixed, because the fix itself moves about $55k between books and capital is yours.
  Recommendation: repair it but switch it to suggest-only (`CAPITAL_AUTO=false`) first, read one suggestion, then
  decide whether it runs by itself. Whether production's allocator has the same fault was not checked.
- **Restart the composite wide-floor shadow, or leave it stopped?** It can only restart together with the composite
  book (a reset), and that is yours. Recommendation: leave it; it answered its question.

## Verdicts

| Record | Count | Reading so far |
|---|---|---|
| Short gate (40 refused shorts settled) | 2 of 40 on the Mac (25 refused), 2 of 40 on production (14 refused) | the two settled on the Mac would have won; far too few. Gate open again since the night of 11-27 |
| Burst trend/range gate (40 refused entries settled) | 1 of 40 (1 refused) | the one refused long would have made +1.2%; BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 41 legs, 9 of 20 days | −$837, −$93 a day; needs ≥ $150 a day |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27 (−$2,634 against the book's −$1,674 over the same window). The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 8 of 40 | −$555 |
| Mentor book live record (40 trades from 11-28) | 0 of 40 | starts 11-28 |
| Burst short books (40 trades each) | burst_down 31, burst_rip 34 | +$272 and +$314, not yet significant |
| Trend-long BTC/ETH | no trades | both coins about 20% under their 50-day means |
| Carry books (about 12-27) | day 30 | +0.65% and +2.7% on $8k each |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 11-21.

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 0 | – | $0 | 30 trades, −$1,884 | 41, −$837 |
| reversal_index | 0 | – | $0 | 4, −$1,156 | 8, −$555 |
| auction (Mentor) | 0 | – | $0 | 2, −$315 | 5, −$338 |
| burst_up | 0 | – | $0 | 23, +$67 | 80, +$171 |
| burst_dip | 0 | – | $0 | 13, −$45 | 59, −$15 |
| burst_down | 0 | – | $0 | 22, +$268 | 31, +$272 |
| burst_rip | 1 | 0% | −$8 | 24, +$181 | 34, +$314 |
| carry / carry_q | open | – | – | – | +$53 / +$219 open |
| trend_long | 0 | – | $0 | – | – |

## Incidents

- 2026-11-28: no outage. The cloud reviewer has still not run, so production was read once (read-only): healthy,
  nothing closed since the 11-27 read.
- 2026-11-28: found that the automatic capital allocator has been refused daily since 11-16 (see "For your decision").
- 2026-11-27: no outage. The cloud reviewer had not started, so production was read once (read-only): healthy.

## Tested and rejected

Nothing new. (Earlier work: docs/research/ and the RESULTS block of each lab.)
