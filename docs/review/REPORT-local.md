# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Since 11-28 (read 11-29 at 02:00 UTC): the Mac −$354, production −$175. One NIGHT short lost on three books
  (−$997 together); the local prop copy made +$517.
- The last 7 days on the Mac: composite −$2,610 and the reversal index leg −$1,071 carry the loss; the four small
  burst books made +$470 between them. Composite legs are a quarter of the size since your change of 11-28.
- Both burst short books reached 40 trades: sell-the-rip +$362, the down-burst book +$84. Their rule says keep
  collecting to 90; nothing changed.
- No trading rule changed by the review. Two measurement fixes shipped on 11-27 and 11-28.
- Three things need you (below): the loss breaker tripped on the Mac and its text alert failed; the automatic
  allocator has never run; the stopped composite shadow.

## Changes shipped

- **2026-11-28 — the composite page now says the wide-floor shadow is finished.** The shadow stopped at its 5% loss
  limit on 11-27 with 25 of 40 legs, but its line still read "collecting". It now reads "keep the 1% floor", with the
  reason. Wording only, no book trades differently. Commit `ed093bf`. Undo: `git revert ed093bf`.
- **2026-11-27 — the trade debrief now tags the reversal index book's legs.** It was asking Binance for the index's
  made-up symbol and being refused every 15 minutes (3,098 times in four days); no index leg was ever tagged.
  Measurement only, no book trades differently. Commit `ea0a67b`. Undo: `git revert ea0a67b`.

## For your decision

- **The loss breaker tripped on the Mac on 2026-11-28 and is still on.** At 12:38 UTC the seven-day average across
  the Mac's books reached −$507 a day (the line is −$500) and the capital programme paused itself. It stays paused
  until you resume it (the Resume button on the target page, or `POST /api/portfolio/target/resume`). Production is
  not paused (−$55 a day). Two things about it:
  - *Its text alert did not reach you.* The message provider refused it because the sending number does not belong
    to the account. Until that setting is fixed, no alert of any kind arrives by text.
  - *The pause barely bites.* It only shrinks carry, events, unlocks, weekly and the trend book. Composite, auto and
    the index leg, where the loss is, do not listen to it and kept opening legs at full size.
  Recommendation: leave it paused while you are away (it costs nothing), fix the sending number when back, and decide
  then whether the breaker should also stop the books that actually lose.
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
| Burst short books (40 trades each) | **both reached 40 on 11-28** | burst_rip +$362, 52% wins, t 1.46: "extend to 90". burst_down +$84, 42% wins, t 0.33: "inconclusive, extend to 90". No action called for. Production's own burst_rip count: 2 of 40 |
| Short gate (40 refused shorts settled) | 25 of 40 on the Mac, 14 of 40 on production | the refused shorts would mostly have made money (19 of 25, +3.2% average; 11 of 14, +1.5%), not significant. Gate open since the night of 11-27 |
| Burst trend/range gate (40 refused entries settled) | 2 of 40 | one refused long +1.2%, one a coin that then fell 59%; BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 42 legs, 10 of 20 days | −$1,222, −$122 a day; needs ≥ $150 a day |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27. The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 8 of 40 | −$555; one short open, +$41 |
| Mentor book live record (40 trades from 11-28) | 0 of 40 | no session yet (weekend) |
| Stock-copy shorts off (30 refusals with an outcome) | none seen yet | off since 11-28 |
| Trend-long BTC/ETH | no trades | both coins well under their 50-day means |
| Carry books (about 12-27) | day 31 | +$53 and +$226 open on $8k each |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 11-22.

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 1 | 0% | −$384 | 27 trades, −$2,610 | 42, −$1,222 |
| reversal_index | 0 | – | $0 | 3, −$1,071 | 8, −$555 |
| auction (Mentor) | 0 | – | $0 | 2, −$315 | 5, −$338 |
| burst_up | 0 | – | $0 | 21, +$144 | 80, +$171 |
| burst_dip | 0 | – | $0 | 11, +$31 | 59, −$15 |
| burst_down | 9 | 11% | −$187 | 30, +$27 | 40, +$84 |
| burst_rip | 7 | 43% | +$40 | 29, +$268 | 40, +$362 |
| carry / carry_q | open | – | – | – | +$53 / +$226 open |
| trend_long | 0 | – | $0 | – | – |

Production, covered here while the cloud reviewer is not running (closed trades):

| Book | Trades since 11-28 | P&L since 11-28 | Last 7 days |
|---|---|---|---|
| auto | 2 | −$198 | 27, −$560 |
| prop | 1 | +$32 | 17, −$103 |
| burst_rip | 2 | −$9 | 2, −$9 |
| copy_trading | 0 | $0 | 8, +$194 |
| copy_stocks | 0 | $0 | 6, −$269 |

## Incidents

- 2026-11-29: no outage. The loss breaker tripped on the Mac at 12:38 on 11-28 and its text alert was refused by the
  provider (see "For your decision"). The cloud reviewer has still not run; production read once (read-only): healthy.
- 2026-11-28: no outage. The cloud reviewer has still not run, so production was read once (read-only): healthy.
- 2026-11-28: found that the automatic capital allocator has been refused daily since 11-16 (see "For your decision").
- 2026-11-27: no outage. The cloud reviewer had not started, so production was read once (read-only): healthy.

## Tested and rejected

- 2026-11-29 — blocking a second go at a coin within 24 hours of a losing exit on the reversal books (the copy
  book's rule): on the ledger such legs do no worse than first entries (auto 29 legs −0.02R against −0.02R; prop
  +0.33R on 5). Not built.

(Earlier work: docs/research/ and the RESULTS block of each lab.)
