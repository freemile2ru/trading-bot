# Daily review — local books (the Mac)

Kept current by the `local` reviewer (docs/review/RUNBOOK.md). Counting from 2026-11-28.

## Summary

- Since 11-28 (read 12-13 at 02:00 UTC): the Mac −$2,796, production +$3,917. On 12-12 production was level
  (−$1); the Mac's books saw nothing for a third day. The books only the Mac runs are −$1,999.
- **Binance has refused the Mac since 01:49 UTC on 12-10** (its location answer, as on 11-03 and 11-19): 72 hours
  at this read and not over. Until the Mac's route is back its books read no bars, open nothing and check no stop
  (none was crossed so far, checked against production's bars). Production is not affected.
- **Nothing can be deployed to production until you renew a token** (found 12-04, unchanged). Production is healthy
  on the 12-02 version. Two fixes wait on branches for it: the reversal index book's late stop read, and the
  24-hour check closing legs at a stale price when the feed is down.
- **The composite book's verdict reads "retire"** (98 legs, −$47 a day against the $150 it needed). The burst gate
  finished at 40 reading "gate stands"; its running line reads "gate wrong" at 59. Both left as they are; both yours.
- Eleven things need you (below): the registry token first, then the composite verdict, the burst gate's verdict,
  the unlock re-opening, the 2% legs, the prop book's reading, the profit lock on production's sell-the-rip, the
  Mentor book's stop-distance check, the loss breaker and the losing-streak guard, the allocator, the stopped
  composite shadow.

## Changes shipped

- **2026-12-11 — built and held, not on `main`: the 24-hour check waits for a price instead of closing at a stale
  one.** When the reversal lane's hold check could read no price it closed the leg at the mark stored on it. While
  Binance refused the Mac on 12-10 it closed two shorts that way: SOL at a price two hours old and HYPE at one ten
  hours old, together about $70 kinder than the market (the two rows are left as booked). Now a leg that is due to
  close with no price waits for the first pass that reads one. Nothing changes while the feed answers. Test added,
  suite passing. Commit `1b557a8` on the branch `held/2026-12-11-hold-check-fresh-price`.
  To put it in: `git merge held/2026-12-11-hold-check-fresh-price` once deploys work. The prop and composite books'
  floor closes fall back to a stored mark the same way and were not touched.
- **2026-12-04 — shipped and reverted the same day: the reversal index book checks its stop every minute.** Its
  stop fills at the index level when it is first read past the stop, and the only read is at the end of a pass that
  takes three to five minutes on the Mac. Both stop-outs on 12-03 were read late (1.4 and 4.5 minutes after the index
  crossed the stop) and lost 1.29 and 1.46 times the leg's risk, about $280 more than the stop stands for; the coin
  legs it is compared with fill at their stop. The fix gives the check its own one-minute loop and changes no rule.
  Commit `783a4a3`, reverted by `8782e57` because its deploy failed (the runbook's rule; the failure was the
  registry token, not the change). It is on the branch `held/2026-12-04-reversal-index-mark-loop`, tests passing.
  To put it back: `git merge held/2026-12-04-reversal-index-mark-loop` once deploys work.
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

- **Renew the registry token on the instance; until then nothing deploys (found 2026-12-04).** The deploy script
  logs the instance in to GitHub's container registry with a token kept in the parameter store
  (`/ai-trader/ghcr-token`). On 12-04 the registry refused it ("denied") on two attempts; the last deploy that worked
  was 12-02. It was most likely created with a 30-day life when the deployment was set up in early November.
  Nothing was pulled or restarted, and production runs on (healthy, the 12-02 version). One side effect to know:
  the script writes the new version's image names into the instance's settings before it logs in, so those now
  name a version the instance does not have; the running containers are not affected, and the next good deploy
  writes them again.
  The review may not touch secrets, so: create a new token (read access to packages), store it in that parameter,
  and re-run the latest Deploy run. Until then the reviewers push notes only and hold code on `held/…` branches.
  Recommendation: give the new token no expiry, or a year.
- **The composite book's verdict is complete and reads "retire" (2026-12-09).** The one-book version of every
  short the lanes open was to be judged at 40 legs and 20 days: promoted at $150 a day or more, retired if at or
  under zero after 60 legs. At 92 legs and 20 days it stands at −$1,027, −$51 a day (7 of 20 days up, best day
  +$1,629, worst −$892). The reversal lane's shorts, 82 of the legs, are flat (−$204); the ten stock-copy shorts
  lost −$824, and that source has been off since 11-28. Without them it is about −$10 a day: still nowhere near
  the bar. It is still trading at a quarter of a percent a leg, $1,325 above its own stop level; the review may
  not retire a book.
  Update 12-10: 98 legs and 21 days, −$987, about −$47 a day.
  Update 12-11: unchanged (the Mac was blind all day).
  Update 12-12: unchanged (blind a second day).
  Update 12-13: unchanged (blind a third day).
  Recommendation: retire it, as its written rule says. It opens the same picks as the autotrader's reversal lane
  and the prop book, so nothing is lost by closing the third copy.
- **The burst gate's verdict changed sign the day after it finished (2026-12-07).** The trend/range gate on the
  burst books was to be judged on 40 refused entries. It reached 40 on 12-05: they averaged −0.78% each, "gate
  stands". The line is recomputed over every later refusal too, and five more on 12-06 (one of them AVAAI, +36.4%
  in four hours) moved the average to +0.05%: "gate wrong". Without that one entry the other 44 average −0.78%.
  The runbook says to switch the gate off on "gate wrong". It was left on: the registered count was 40 and read
  "gate stands", the new reading rests on a single entry, and no code can be deployed at the moment anyway. All 45
  refusals are longs refused in a down-trend.
  Update 12-08: three more refusals settled, all down, and the line reads "gate stands" again: 48 refusals,
  −0.28% each. Three readings in three days (stands, wrong, stands) from a line that was meant to be read once.
  Update 12-09: "gate wrong" again, 52 refusals, +1.44% each. ZETA was refused twice in two and a half hours on
  one move and rose 51% and 55%. Three entries (AVAAI and the two ZETA) sum to +141 points; the other 49 average
  −1.36%, and 30 of the 52 lost. So the refused longs lose a little most of the time and now and then gain 35–55%;
  an average over 40 or 50 of them turns on whether one such entry is inside the count. Left on again.
  Update 12-10: still "gate wrong", by less: 59 refusals, +0.81% each. Five of the seven new ones lost (EDEN
  −20.5%). 35 of the 59 lost, the median refused entry lost 2.4%, and without AVAAI and the two ZETA the other
  56 average −1.68%. Left on.
  Recommendation: keep the gate, take the reading at 40 as the verdict, and have the line fixed at its first 40
  with the later refusals shown beside it. If you would rather keep counting, name the number (say 100) and say
  whether one coin refused twice on the same move counts once.
- **The unlock lane puts a pair back every time its profit lock closes the short (found 2026-12-05).** The lane
  copies the unlock book's pair (short the coin, long BTC) and holds it to the unlock. Since 11-17 the short also
  carries the profit lock. When the lock closes the short, the lane unwinds the hedge, sees that the unlock book
  still holds the position, and opens both legs again on its next pass. On 12-04 RAVE fell 30% and this happened ten
  times between 12:23 and 23:20, one to four minutes after each close. The nine re-opened shorts that closed made
  +$328, the ten BTC hedges bought into the fall lost −$317, the pair open at the read was −$108: about −$97, $31 of
  it fees. Each new pair brings back a hedge that stands for $945 at its stop, and the lane's record now counts
  eleven RAVE shorts for one unlock. It will go on until the unlock on 12-12. The event lane is written the same way.
  Not changed: nothing written says a pair is opened once, so it is a rule and not a defect, and the evidence is one
  pair on one day. The weekly basket's mirror, by contrast, marks a leg that ended on its own "not re-opened while
  the book holds it".
  Update 12-06: seven more pairs on 12-05, and the BTC hedge now also closes on its own profit lock and is put
  back alone (four times). Since the first re-opening: 16 re-opened shorts +$479, 21 hedges −$529, the open pair
  +$18: about −$32, of which about $65 is fees. The lane's record counts eighteen RAVE shorts for one unlock.
  Update 12-07: on 12-06 the re-opened short went to its full stop (−$238), the hedge was closed and put back twice,
  and the pair was opened again at 17:10. Since the first re-opening: about −$124; nineteen RAVE shorts counted.
  Update 12-08: the short held; the hedge was closed by its profit lock (+$51) and put back ten seconds later.
  Since the first re-opening: about −$145, the open pair included.
  Update 12-09: no new pair; about −$103 with the open pair at its current price.
  Update 12-10: the hedge was closed by its profit lock (+$103) and put back a minute later; about −$2 since the
  first re-opening, the open pair included.
  Update 12-11: no movement (the Mac was blind); the unlock is on 12-12.
  Update 12-12: no movement (still blind). The unlock is today; the pair closes when the Mac can read a price again.
  Update 12-13: no movement (still blind). The unlock has passed and the pair is still held.
  Recommendation: do the same here (once the lock has closed the short, the pair is finished for that unlock).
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
  Update 12-04: AAVE and QNT closed in profit (+$124, +$94) and the reversal lane opened six legs once the room was
  free. The unlock lane then opened a MON short at $951 at the stop (+$72).
  Update 12-05: the BTC hedge of the RAVE unlock short, held since 12-01, was unwound at −$352 on 12-04, and ten
  more hedges of the same size were opened that day (see the item above). The weekly basket and the unlock pair are
  −$1,016 on the Mac's autotrader since 11-28; production, with no leg in either, is +$1,587.
  Update 12-06: the two lanes are −$1,077 on the Mac's autotrader since 11-28; production, with no leg in either,
  is +$2,149.
  Update 12-07: Monday's basket opened a TRUMP short with $950 at the stop on the Mac and asked for three more the
  same size (DOT, FIL, PENGU), refused by the limit for all shorts; the reversal lane is left room for about one
  leg. The two lanes are −$1,132 on the Mac's autotrader since 11-28; production, with no leg in either, +$1,676.
  Update 12-08: the TRUMP short is still open (−$73) and the basket was refused DOT, FIL, PENGU and RUNE all day.
  The two lanes are −$1,081 on the Mac's autotrader since 11-28; production, with no leg in either, +$1,987.
  Update 12-09: unchanged on the Mac (TRUMP open at −$17; six basket shorts refused all day); production +$2,347.
  Update 12-10: the Mac's reversal lane is now level since 11-28 (+$70), so the autotrader's whole loss there
  (−$834) is these two lanes: weekly basket −$763, unlock pairs −$215. Production, with no leg in either, +$2,600.
  Update 12-11: no change on the Mac (blind); production's autotrader +$3,293.
  Update 12-12: no change on the Mac (blind); production's autotrader +$3,439.
  Update 12-13: no change on either (the Mac blind; production's short gate shut all day).
  Recommendation: bring every leg of the book under the 1% cap; it is a one-line change.
- **Production's prop book reads "edge shown" (2026-12-04).** 45 closed trades, +$763, +$17 a trade, t 1.9; its
  line was 40 trades. The Mac's copy: 72 trades, +$962, t 1.3, still "extending to 90". The last two days carry it
  (+$564 of the +$763, shorts in a falling market), and five of 12-03's eight closes were made by hand at about +1R,
  not by the book's own exits. Buying the challenge is real money and yours.
  Update 12-05: 52 trades, +$826 on production; the Mac's copy 77 trades, +$834, t 1.1.
  Update 12-06: 61 trades, +$1,127 on production (two more closed by hand, sixteen in all since 11-29); the Mac's
  copy 86 trades, +$918, t 1.2: four from 90.
  Update 12-07: the Mac's copy has reached its count: 94 trades, +$856, +$9 a trade, t 1.05, "inconclusive".
  Production: 70 trades, +$1,085, t 2.2, "edge shown". Same rules, same entries; the difference is fills, a few
  different picks and the sixteen hand closes on production. Together it is a book that makes about $10 a trade
  on $105 at risk, in three weeks of a falling market, not yet told apart from chance on the longer record.
  Update 12-08: the Mac's copy 95 trades, +$911, t 1.1; production 72 trades, +$1,157, t 2.3.
  Update 12-09: the Mac's copy 98 trades, +$823, t 1.0; production 73 trades, +$1,098.
  Update 12-10: the Mac's copy 103 trades, +$804, t 1.0; production 77 trades, +$1,138.
  Update 12-11: production 81 trades, +$1,300 (one more closed by hand); the Mac's copy unchanged.
  Update 12-12: production 83 trades, +$1,405 (one more closed by hand); the Mac's copy unchanged.
  Update 12-13: no trade on either (production's short gate was shut all day; the Mac blind).
  Recommendation: do not buy the challenge yet; read it again after the book has traded through a week in which
  BTC rises.
- **Sell-the-rip on production is not the book you promoted (found 2026-11-30).** Its record on the Mac (+$267 over
  46 trades) is "hold four hours, no profit lock". Production puts the profit lock on every book (your "all our
  trades" switch of 11-05), so there a trade is closed as soon as a small gain slips back: nine wins of about $9 and
  four full stops of about $38 in its first 17 trades, −$137. The Mac's side-by-side record of the lock on the same
  book: +0.01R a trade with the lock, +0.16R held (45 trades, t −1.1: not proven).
  Not changed: it is an exit rule on a production book, on your own switch, and the evidence is not significant.
  Update 12-02: production's version has now passed 40 trades: 50 trades, −$156 (25 small wins averaging +$8, 7
  full stops averaging −$38). The Mac's copy without the lock is about flat over the same days (26 trades, −$2).
  Update 12-03: 58 trades, −$152, and its verdict now reads "no edge". The Mac's copy without the lock: 63 trades, +$348.
  Update 12-04: 71 trades, −$84 (twelve small wins of thirteen on 12-03), verdict "inconclusive". The Mac's copy
  without the lock: 66 trades, +$461.
  Update 12-05: 79 trades, −$79 (56 wins). The Mac's copy without the lock: 68 trades, +$422.
  Update 12-06: 84 trades, −$90 (60 wins). The Mac's copy without the lock: 71 trades, +$328.
  Update 12-07: 89 trades, −$131. The Mac's copy without the lock: 76 trades, +$235 (five losses on 12-06).
  Update 12-08: 102 trades, −$139, verdict "no edge". On 12-07 it took 13 trades to the Mac's 3, because a trade
  locked out on a small gain is followed by another on the same coin: ten gains summing to +$81, three losses
  summing to −$90. The Mac's copy without the lock: 79 trades, +$280.
  Update 12-09: 112 trades, −$203. It went into ZETA five times while the coin rose 50% (three small gains, two
  full stops: −$49). The Mac's copy without the lock: 82 trades, +$185 after two full stops on 12-08.
  Update 12-10: 124 trades, −$243. The Mac's copy without the lock: 88 trades, +$148.
  Update 12-11: 131 trades, −$244. The Mac's copy took no trade (blind).
  Update 12-12: 141 trades, −$345 (three full stops and an expiry at −$30 on 12-11). The Mac's copy: blind.
  Update 12-13: 156 trades, −$346 (fifteen on 12-12: twelve gains of $2–$12, two full stops). The Mac's copy: blind.
  Recommendation: take the lock off the burst books on production so it trades the rule that earned the promotion.
- **The Mentor book refuses trades for a stop it would never use (found 2026-12-03).** It skips an entry whose stop
  is nearer than one bar's average range, but checks that before widening the stop to the 1.5% minimum, after which
  the stop is three or more ranges away. Two entries refused this way so far (AMD 12-01, TSLA 12-02; the TSLA one
  would have lost). The record that scores "the rule the book runs" does not apply the check at all, so it takes
  trades the book does not: 11 trades against the book's 4 since 11-28, about one more apart each session. A third
  entry was refused this way on 12-03 (TSLA), and three more on 12-04 (TSLA, AMD, QQQ): six in four sessions. The
  book has 4 trades since 11-28, the record 15.
  Update 12-08: three more on 12-07 (TSLA, QQQ twice): nine in five sessions. The book 4 trades, the record 16.
  Update 12-09: one more on 12-08 (TSLA; the record took it and lost a full stop): ten in six sessions. The book
  took three trades of its own that day and is at 7, the record at 20.
  Update 12-10: three more on 12-09 (TSLA twice, AMD): thirteen in seven sessions. The record took the TSLA short
  and it reached its target; the book's one trade that day, a QQQ long, lost $174. The book 8, the record 24.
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
| Burst short books (extended to 90 trades) | 88 and 74 on the Mac | burst_rip +$148, t 0.5. burst_down −$144, t −0.5. Production's own burst_rip: 156 trades, −$346 at 12-13 (with the profit lock, see "For your decision") |
| Short gate (40 refused shorts settled) | 37 of 40 on the Mac, **36 of 40 on production** (48 refused) | no new refusal on the Mac since 12-01. Production's gate has been shut since midnight on 12-11 and refused twelve reversal shorts on each of 12-11 and 12-12. The twelve of 12-11 have settled at about +0.4% each (six of twelve would have made money); the next four settle during 12-13, so production's count completes then. The refused shorts would mostly have made money (the Mac 29 of 37, +3.6% average, t 1.4; production 27 of 36, +2.6%, t 2.9). At 40 it will very likely read "gate wrong for this market"; by its own text that is reported, not acted on. 33 of the 37 were refused on two days (11-27, 12-01), so it is nearer two events than 37 |
| Burst trend/range gate (40 refused entries settled) | **finished 12-05 at 40: "gate stands"** (−0.78% each); 59 settled at the 12-10 read | the running line reads "gate wrong", +0.81% each: three entries (AVAAI +36%, ZETA +51% and +55%) sum to +141 points, the other 56 average −1.68%, 35 of 59 lost, the median lost 2.4%. It has read stands, wrong, stands, wrong, wrong on five days. burst_up 51, +1.01%; burst_dip 8, −0.48%. Gate left on, see "For your decision". All 59 were longs refused in a down-trend |
| Composite book (40 legs and 20 days) | **complete on 12-08 at 92 legs, 20 days: "retire"** | at the verdict −$1,027, −$51 a day against the $150 it needed (t −0.4); reversal-lane shorts 82 legs, −$204; stock-copy shorts 10 legs, −$824. At 12-10: 98 legs, 21 days, −$987. Still trading. Retiring it is yours, see "For your decision" |
| Composite wide-floor shadow (40 legs) | **finished at 25 of 40** | the shadow lost 5% of its $50k and stopped on 11-27. The rule written in advance says the wide floor is adopted only if it never goes past that limit, so the 1% floor stays. No change to trading |
| Reversal index leg (40 slots) | 14 of 40 | −$648. A slot: index −0.03R, coin legs +0.05R (t −0.4). No slot taken from 12-06 to 12-09: all shorts stood above its share of the limit for all shorts at each read (most likely refused; not confirmed). About $280 of the loss is the late read on 12-03 (the fix is waiting, see "Changes shipped") |
| Mentor book (40 trades from 11-28) | 8 of 40; its "live rule" record 24 of 40 | the book: one win and seven losses, −$1,166 (a QQQ long on 12-09, −$174). The record: −0.37% a trade, 5 wins. The two differ, see "For your decision" |
| Weekly near-high book | 38 of 40 | no change since 12-08 |
| Stock-copy shorts off (30 refusals with an outcome) | 7 refused on the Mac, 3 with an outcome (at the 12-03 read) | all three would have lost (−4.0%, −2.4%, −2.1%); off since 11-28 |
| Prop (40, extended to 90 on the Mac) | production **83**, the Mac **103** | production +$1,405 at 12-13, "edge shown" at the 12-08 read (t 2.3, not re-read since); the Mac +$804, "inconclusive" (t 1.0). See "For your decision" |
| Production: stock copies | 34 of 40 at the 12-08 read (page not re-read) | +$458 on its page then, t 0.7; two stock-copy longs closed on 12-09 for −$249 (SOXL a full stop, −$216); three on 12-11 for +$31; none on 12-12 |
| Trend-long BTC/ETH | no trades | both coins under their 50-day means |
| Carry books (about 12-27) | day 45 | all legs open |

## Results by book

Closed trades on the Mac. "Last 7 days" is trades closed from 12-06 02:00 (the Mac was blind for the last three of them).

| Book | Trades since 11-28 | Win rate | P&L since 11-28 | Last 7 days | All time |
|---|---|---|---|---|---|
| composite | 57 | 58% | −$150 | 17 trades, −$178 | 98, −$987 |
| reversal_index | 6 | 67% | −$92 | 0 | 14, −$648 |
| auction (Mentor) | 8 | 12% | −$1,166 | 4, −$355 | 13, −$1,504 |
| burst_up | 0 | – | $0 | 0 | 80, +$171 |
| burst_dip | 0 | – | $0 | 0 | 59, −$15 |
| burst_down | 43 | 37% | −$416 | 8, +$19 | 74, −$144 |
| burst_rip | 55 | 47% | −$175 | 17, −$180 | 88, +$148 |
| carry / carry_q | open | – | – | – | open |
| trend_long | 0 | – | $0 | – | – |

The Mac's local copies of production's books since 11-28: auto −$937 (94 trades; two of them closed on 12-10 at
stale prices, about $70 kinder than the market), prop +$452 (55), copy books −$311 (27).

Production, covered here while the cloud reviewer is not running (closed trades):

| Book | Trades since 11-28 | P&L since 11-28 | Last 7 days |
|---|---|---|---|
| auto | 68 | +$3,439 | 28, +$1,290 |
| burst_rip | 156 | −$346 | 72, −$256 |
| prop | 55 | +$1,202 | 22, +$278 |
| copy_trading | 7 | −$244 | 3, −$267 |
| copy_stocks | 18 | −$135 | 7, −$286 |

## Incidents

- 2026-12-13: **the Mac is still without Binance: 72 hours** (from 01:49 UTC on 12-10, still refused at 02:00 on
  12-13). The Mac's ledger did not move on 12-12 either; eighteen reversal slots and two Mentor sessions missed so
  far. No stored stop was crossed (production's bars, every held coin). All ten composite and prop legs are past
  their 72 hours and close when a price is read. Nothing was restarted. Otherwise: the cloud reviewer has still
  not run; production read (read-only, nothing written on the instance this time): healthy, the 12-02 version;
  no deploy since 12-04, so no code went to `main`. Production's short gate was shut all day again and refused
  twelve more shorts. No hand closes on production on 12-12.
- 2026-12-12: **the Mac is still without Binance: 48 hours** (from 01:49 UTC on 12-10, still refused at 02:00 on
  12-12). The Mac's ledger did not move on 12-11: nothing opened or closed in any book, two Mentor sessions and
  twelve reversal slots missed. No stored stop was crossed (production's bars). Nothing was restarted. Otherwise:
  the cloud reviewer has still not run; production read (read-only): healthy, the 12-02 version; no deploy since
  12-04, so no code went to `main`. Production's short gate was shut all day and refused twelve shorts. Three
  hand closes on production on 12-11 (+$222; twenty-seven since 11-29). The production read left a temporary
  file in the instance's `/tmp` for a minute (the output was too long to return directly); it was removed.
- 2026-12-11: **the Mac has been without Binance for more than 24 hours** (from 01:49 UTC on 12-10, still refused
  at 02:01 on 12-11; HTTP 451, its location answer). The backend stayed up; the Mac's books read no bars, opened
  nothing, missed Thursday's Mentor session and checked no stop. No stored stop was crossed in that time (checked
  against production's bars). Two reversal shorts were closed by the 24-hour check at prices from before the
  outage (fix held, see "Changes shipped"). Nothing was restarted: it is the Mac's network route. Otherwise: the
  cloud reviewer has still not run; production read (read-only): healthy, the 12-02 version; no deploy since
  12-04, so no code went to `main`. Six hand closes on production on 12-10 (+$751; twenty-four since 11-29).
- 2026-12-10: **Binance began refusing the Mac at 01:56 UTC** (HTTP 451 on its futures and spot addresses, the
  answer it gives a location it does not serve; the same cause as the outages of 11-03 and 11-19). Still refused
  when the review finished at about 02:05, so its length is for tomorrow's note. The backend itself stayed up; its
  books read no bars meanwhile. Nothing was restarted: it is the Mac's network route, which the review cannot
  change. Production is not affected. Otherwise: the cloud reviewer has still not run; production read
  (read-only): healthy, the 12-02 version; no deploy since the two failures on 12-04, so no code was pushed. One
  hand close on production on 12-09 (the autotrader's ENA short, +$212; eighteen since 11-29).
- 2026-12-09: no outage. The cloud reviewer has still not run; production read (read-only): healthy, the 12-02
  version. No deploy has run since the two failures on 12-04, so no code was pushed. The composite book's verdict
  completed ("retire") and the burst gate's line read "gate wrong" again; both left for the owner (see "For your
  decision"). One hand close on production on 12-08 (the autotrader's STRK short, +$345; seventeen since 11-29).
- 2026-12-08: no outage. The cloud reviewer has still not run; production read (read-only): healthy, the 12-02
  version. No deploy has run since the two failures on 12-04, so no code was pushed. A quiet day; nothing new
  found. No hand closes on production on 12-07.
- 2026-12-07: no outage. The cloud reviewer has still not run; production read (read-only): healthy, the 12-02
  version. No deploy has run since the two failures on 12-04, so no code was pushed. The burst trend/range gate's
  line changed from "gate stands" to "gate wrong" on one refused entry a day after it finished; the gate was left
  on (see "For your decision"). No hand closes on production on 12-06.
- 2026-12-06: no outage. The cloud reviewer has still not run; production read (read-only): healthy, the 12-02
  version. No deploy has run since the two failures on 12-04, so no code was pushed. Two more hand closes on
  production (the ETH shorts on auto and prop, +$542; sixteen since 11-29). The reversal lane shorted STRK at three
  slots in twelve hours and the autotrader lost each time on both machines (Mac −$426, production −$491): each leg
  was a third of its risk in profit, came back and was closed by the trailing stop at a loss. The written exits,
  not a defect.
- 2026-12-05: no outage. The cloud reviewer has still not run; production read (read-only): healthy, the 12-02
  version. No deploy has run since the two failures on 12-04, so no code was pushed. Two of the Mac's pages
  (the target page's data and the guards') did not answer within a minute during the read; the trading loop was
  not affected. One more hand close on production (ALGO short, +$360; fourteen since 11-29). The Mac does not keep
  the backend's console output, so a leg refused yesterday cannot be explained today; worth keeping it in a file.
- 2026-12-04: **the deploy failed, twice** (02:18 and 02:21 UTC), at the registry login on the instance; the change
  was reverted as the runbook requires (`8782e57`), and that push's deploy fails the same way. Production was not
  touched: same containers, healthy, the 12-02 version. No outage on either machine.
- 2026-12-04: the cloud reviewer has still not run; production read (read-only): healthy. Found the reversal index
  book's stop being read late (fix held, see "Changes shipped"). Seven hand closes on production on 12-03 (two
  autotrader shorts at 05:20, five prop shorts at 12:45, +$648); the review did not and cannot make them.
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

- 2026-12-13 — nothing new tested.
- 2026-12-12 — nothing new tested.
- 2026-12-11 — nothing new tested.
- 2026-12-10 — nothing new tested.
- 2026-12-09 — nothing new tested.
- 2026-12-08 — nothing new tested.
- 2026-12-07 — nothing new tested.
- 2026-12-06 — nothing new tested.
- 2026-12-05 — nothing new tested.
- 2026-12-04 — nothing new tested.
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
