# Daily review runbook

The owner is away from 2026-11-28 for about a month and asked for a daily, unattended review of the trades that finds
improvements, implements the ones that pass, and leaves a report to read on return. Two reviewers run once a day:

| Reviewer | Where | Books it owns | Report |
|---|---|---|---|
| `prod` | Anthropic cloud scheduled task | the six books production runs: `main`, `auto`, `copy_trading`, `copy_stocks`, `prop`, `burst_rip` (promoted 2026-11-28) | `docs/review/REPORT-prod.md` |
| `local` | the owner's Mac (`ops/daily_review/loop.sh` → `run_mac.sh`) | every book that runs only on the Mac (the other three burst books, composite, reversal index, the Mentor/auction book, carry, trend-long, all shadows) | `docs/review/REPORT-local.md` |

Each reviewer edits only its own report and its own daily notes. If the other reviewer's note for yesterday is
missing, say so in your report; the `local` reviewer then also covers production for that day.

Everything here is paper trading. This repository is **public**: never write a token, password, account id, email
address or personal detail into any file, commit message or branch.

## Orientation

- `backend/` Python + FastAPI, `frontend/` React. Tests: `cd backend && python -m pytest tests -q` (the Mac: `venv/bin/python`).
- Books and wallets: `backend/experiments/books.py`, `backend/trading/`. Verdict rules: `backend/trading/verdicts.py`.
- Every rule carries its history in its module docstring: who asked, the evidence, the date. Read it before touching the rule.
- Research already done: `docs/research/*.md` and the `RESULTS` block in each `backend/research/*_lab.py`. **Search these
  before proposing anything.** Most obvious ideas (faster gates, tighter stops, bounce filters, size-by-tape, adding to
  winners, limit entries, news fades) were tested and rejected, several more than once.
- A push to `main` that touches code deploys to production in about 12 minutes (`.github/workflows/deploy.yml`).
  Pushes that touch only `docs/**` or `ops/daily_review/**` do not deploy.
- Production runs only `PROMOTED_BOOKS` (`docker-compose.yml`). Experiments stay on the Mac.

## Each day

1. Read your own report file and yesterday's notes, so you continue instead of starting over.
2. Get the data (your prompt says how). If the data cannot be read, write that down and stop; do not guess.
3. Health first: did the app run all day, are prices fresh, did any book stop trading or throw errors, did yesterday's
   deploy (if any) behave?
4. The day: per book, trades opened and closed, P&L, fees, stop-outs, refusals by each gate, anything unusual.
5. The running picture: per book since 2026-11-28 and the last 30 days. Look for what the owner cares about: where the
   loss comes from (book, side, coin, hour, exit reason, leader), whether size sits where the edge is, and whether
   any forward verdict has completed.
6. Decide, using the rules below. Most days the right decision is "no change".
7. Write the daily note and update the report. Commit and push.

## What you may change

| Kind | Bar | Where it goes |
|---|---|---|
| **Bug fix** (the code does not do what its own docstring says) | reproduced, a regression test added, full suite passes | `main` |
| **Measurement** (a shadow record, a report field, a lab) | cannot change what any book trades; tests pass | `main` |
| **A completed forward verdict** | the pre-registered count is reached; do exactly what the verdict text says | `main` |
| **A rule change** (entries, exits, gates, size inside the existing caps) | all of the list below | `main` |

A rule change ships only when all of these hold:

1. A lab in `backend/research/` whose hypotheses, data, periods and pass bar are written in the docstring and
   **committed before the lab is run**. The results go in a later commit.
2. It passes on data the idea was not found on, and on the most recent period, both net of costs. The bar is the one
   the labs here already use: mean > 0 with a daily t-statistic ≥ 2 on the unseen period and the same sign on the
   recent one. "Passes on the last month only" is a fail.
3. The result does not rest on one or two trades or one day. Remove the best two and it must keep its sign.
4. It sits behind an environment setting whose `off` value restores today's behaviour exactly.
5. The full test suite passes, with a new test for the change.
6. No forward verdict is still counting on the rule being changed (see "Do not disturb").

If any of these fails, write the idea up as a proposal in the report and build at most a measure-only shadow.
A change that only reduces risk (pausing a losing cell, a tighter gate) still needs points 3 to 6 and at least 20
closed trades in the cell.

Pace: at most one rule change per book per week, and one code push per reviewer per day. A change made yesterday is
not re-tuned today.

## What you may never change

These are the owner's. `backend/tests/test_review_export.py` pins the first group; never edit that test.

- Capital, leverage, the daily risk budget, the day stop, the per-leg cap, the per-coin cap, the daily target.
- Which books production runs (`PROMOTED_BOOKS`), un-pausing the auction book on production, retiring a book.
- Real execution of any kind: `LIVE_TRADING_ALLOWED`, `PROP_EXEC`, exchange keys, tenant mirroring.
- `infra/`, Terraform, GitHub workflows, secrets, the Caddyfile, accounts, tenancy, billing, pricing.
- Stored data: no deleting, resetting or restating a wallet, ledger, record or verdict count.
- Git history: no force-push, no rebase of pushed commits, no deleting branches you did not create.
- Outside the repository: no email, messages, calendar, documents or any other account of the owner's.

If an improvement needs one of these, put it in the report under "For your decision" with the evidence.

## Do not disturb

These forward records are still counting. Changing the rule they measure throws the count away, so leave the rule
alone and report the count. When one completes, apply its verdict.

- Short gate: 40 refused shorts settled (`trading/short_gate.py`).
- Burst trend/range gate: 40 refused entries settled (`trading/regime_side.py`). If it says "gate wrong", set the
  `BURST_REGIME` default to `off`.
- Copy filters: 30 scored refusals. Stock-copy forward record: 30 legs a side.
- Stock-copy shorts are off since 2026-11-28 (`COPY_SHORTS_OFF`, `experiments/copy_trading.py`): read again at 30
  refusals with an outcome; back on only if they averaged above zero. The 24h no-re-entry rule (`COPY_REENTRY_H`) stays.
- Composite book and its wide-floor shadow: 40 legs (and 20 days at ≥ $150/day for the book).
- Reversal index leg: 40 slots. Mentor book "live" record: counts from 2026-11-28, verdict at 40 trades.
- Carry books: about 2026-12-27.

## Shipping

1. `git pull --rebase origin main` before you start and again before you push.
2. Commit in the repository's style: one long descriptive subject, a body that gives the evidence and says
   "daily review, <date>, <reviewer>", ending with the Co-Authored-By line.
3. Push to `main`. If you cannot push to `main`, push to a branch named `claude/daily-review-<date>`; the `local`
   reviewer merges those branches after running the tests.
4. After a code push, watch the deploy to the end if you can (`gh run watch`). If it fails, or the app is unhealthy
   afterwards, `git revert` your commit, push, and record what happened. Never leave `main` broken.
5. The next day, check that yesterday's change did what it was meant to.

## The report

`REPORT-<reviewer>.md` is what the owner reads on return: plain language, short, no jargon, newest first within each
section. Keep it current every day instead of appending a diary:

1. **Summary** — five lines at most: how the books did since 2026-11-28, what changed, what needs a decision.
2. **Changes shipped** — date, what, why (the evidence in two lines), commit, how to undo.
3. **For your decision** — things that need the owner, with a recommendation.
4. **Verdicts** — each forward record's count and current reading.
5. **Results by book** — a table: trades, win rate, P&L since 2026-11-28, last 7 days.
6. **Incidents** — outages, failed deploys, data gaps.
7. **Tested and rejected** — one line each, so nobody retests it.

The day's working notes go in `docs/review/daily/<date>-<reviewer>.md`.
