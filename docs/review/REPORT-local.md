# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Since 11-28 (read 11-30 at 02:00 UTC): the Mac −$44, production −$233. 11-29 itself was +$332 on the Mac and −$27
  on production.
- The last 7 days on the Mac: composite −$1,854 and the reversal index leg −$700 carry the loss, nearly all from
  before composite's legs were cut to a quarter on 11-28; the four small burst books made +$88 between them.
- One fix shipped on 11-30: the strongest reversal leg of each slot was risking up to 1.28% of the book against your
  1% per-leg cap. It is now held to the cap, on both machines.
- No trading rule changed by the review.
- Four things need you (below): sell-the-rip on production trades with a profit lock its record never had; the loss
  breaker and the losing-streak guard both miss the books that lose, and the text alert failed; the allocator has
  never run; the stopped composite shadow.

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
| Burst short books (extended to 90 trades) | 46 each on the Mac | burst_rip +$267, 50% wins, t 1.0. burst_down +$15, 43% wins, t 0.1. Production's own burst_rip count: 17 of 40, −$137 (with the profit lock, see "For your decision") |
| Short gate (40 refused shorts settled) | 25 of 40 on the Mac, 14 of 40 on production | unchanged: the refused shorts would mostly have made money (19 of 25, +3.2% average; 11 of 14, +1.5%), not significant. Gate open since the night of 11-27 |
| Burst trend/range gate (40 refused entries settled) | 8 of 40 (10 refused) | the refused longs averaged +3.9%, 5 of 8 up; two EVAA entries (+63%, +27%) and one PORTAL (−59%) make the number. BTC in a down-trend: shorts only |
| Composite book (40 legs and 20 days) | 46 legs, 11 of 20 days | −$1,018, −$89 a day; needs ≥ $150 a day |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27. The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 9 of 40 | −$441; the last one +$114 |
| Mentor book live record (40 trades from 11-28) | 0 of 40 | no session yet (weekend) |
| Weekly near-high book | 32 of 40 | −$138 closed, +$124 open |
| Stock-copy shorts off (30 refusals with an outcome) | none seen yet | off since 11-28 |
| Trend-long BTC/ETH | no trades | both coins well under their 50-day means |
| Carry books (about 12-27) | day 32 | +$48 and +$270 open on $8k each |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 11-23.

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 5 | 40% | −$180 | 26 trades, −$1,854 | 46, −$1,018 |
| reversal_index | 1 | 100% | +$114 | 3, −$700 | 9, −$441 |
| auction (Mentor) | 0 | – | $0 | 2, −$315 | 5, −$338 |
| burst_up | 0 | – | $0 | 16, +$228 | 80, +$171 |
| burst_dip | 0 | – | $0 | 4, +$60 | 59, −$15 |
| burst_down | 15 | 27% | −$256 | 27, −$97 | 46, +$15 |
| burst_rip | 13 | 38% | −$56 | 31, −$103 | 46, +$267 |
| carry / carry_q | open | – | – | – | +$48 / +$270 open |
| trend_long | 0 | – | $0 | – | – |

Production, covered here while the cloud reviewer is not running (closed trades):

| Book | Trades since 11-28 | P&L since 11-28 | Last 7 days |
|---|---|---|---|
| auto | 7 | −$330 | 27, −$416 |
| burst_rip | 17 | −$137 | 17, −$137 |
| prop | 3 | +$189 | 19, +$55 |
| copy_trading | 1 | +$45 | 8, +$132 |
| copy_stocks | 0 | $0 | 6, −$269 |

## Incidents

- 2026-11-30: no outage. The cloud reviewer has still not run; production read once (read-only): healthy. Found that
  reversal legs had been going over the per-leg cap since 11-25 (fixed, see "Changes shipped"). The deploy
  of the fix finished in 12 minutes and production came back healthy.
- 2026-11-29: no outage. The loss breaker tripped on the Mac at 12:38 on 11-28 and its text alert was refused by the
  provider (see "For your decision"). The cloud reviewer has still not run; production read once (read-only): healthy.
- 2026-11-28: no outage. The cloud reviewer has still not run, so production was read once (read-only): healthy.
- 2026-11-28: found that the automatic capital allocator has been refused daily since 11-16 (see "For your decision").
- 2026-11-27: no outage. The cloud reviewer had not started, so production was read once (read-only): healthy.

## Tested and rejected

- 2026-11-30 — nothing new tested. (The ×1.25 size for a slot's strongest score has lost more than the weakest since
  11-25 on both machines, but on 6 legs each and mostly two coins; to be read at 20 a side, not acted on.)
- 2026-11-29 — blocking a second go at a coin within 24 hours of a losing exit on the reversal books (the copy
  book's rule): on the ledger such legs do no worse than first entries (auto 29 legs −0.02R against −0.02R; prop
  +0.33R on 5). Not built.

(Earlier work: docs/research/ and the RESULTS block of each lab.)
