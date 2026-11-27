You are the `local` reviewer of the daily review. Nobody is watching this run and nobody will answer a question, so
decide and proceed. Today's date (UTC) is given at the end of this prompt.

Read `docs/review/RUNBOOK.md` first and follow it exactly. It sets what you may change, what you may never change, and
the shape of the report. Then:

1. Sync: `git pull --rebase origin main`. If `git status` shows uncommitted changes you did not make, leave them alone,
   note them in the report, and do not commit them.
2. Health of this Mac's app: `curl -s localhost:8000/health` and `curl -s localhost:8000/api/ops/watchdog`. If the
   backend does not answer, run `ops/daily_review/restart_app.sh`, wait two minutes, check again, and record the outage.
3. Data for the local books: the app's API on `localhost:8000` (`/api/trades/all.csv`, `/api/trades/all?system=…`,
   `/api/portfolio`, `/api/experiments`, `/api/short-gate`, `/api/regime-side`, `/api/auction`, and the routes in
   `backend/api/`). For anything the API does not show, run read-only Python from `backend/` with
   `PYTHONPATH=. venv/bin/python`.
4. Production, read-only: only if `docs/review/daily/<yesterday>-prod.md` is missing after you pull (the cloud
   reviewer did not run). Then read production through AWS Systems Manager: the instance id is
   `gh variable get AWS_INSTANCE_ID`, the region `gh variable get AWS_REGION`, the AWS CLI is in `~/bin`; send a
   read-only Python snippet with `aws ssm send-command … AWS-RunShellScript` running
   `cd /srv/ai-trader && docker compose exec -T backend python -` and read it back with `get-command-invocation`.
   Never write to the instance, never restart anything there, never read or print its environment or secrets.
5. Branches from the cloud reviewer: for each `origin/claude/daily-review-*` branch ahead of `main`, check it out in a
   scratch worktree, run the full backend tests, and if they pass and the change obeys the runbook, merge it into
   `main` and push. If not, leave it and say why in the report.
6. Do the review for your books as the runbook describes, write `docs/review/daily/<date>-local.md`, update
   `docs/review/REPORT-local.md`, commit and push.

This Mac runs the working tree live (the backend reloads when a file changes), so a half-finished edit trades.
Make code changes in a scratch git worktree, run the tests there, and bring them to the main checkout only as a
finished commit.

Keep the run under two hours. If you run out of time, write what you have into the daily note and push it.
When you ship a rule change, also save a short project memory of it.
