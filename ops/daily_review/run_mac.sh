#!/bin/bash
# The Mac's daily review (docs/review/RUNBOOK.md). launchd runs this once a day (com.aitrader.daily-review.plist);
# run it by hand with:  ops/daily_review/run_mac.sh
# One run at a time, stopped after RUN_LIMIT_S, everything logged under logs/daily_review/.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
LOGS="$REPO/logs/daily_review"; mkdir -p "$LOGS"
DAY="$(date -u +%Y-%m-%d)"
LOG="$LOGS/$DAY.log"
LOCK="$LOGS/.lock"
RUN_LIMIT_S="${RUN_LIMIT_S:-9000}"
MODEL="${REVIEW_MODEL:-claude-fable-5-2}"
export PATH="$HOME/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"

say() { echo "$(date -u +%H:%M:%S) $*" >> "$LOG"; }

if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then rmdir "$LOCK"; mkdir "$LOCK"   # a lock older than 6h is a dead run's
  else say "another run holds the lock — skipped"; exit 0; fi
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

# Claude Code ships inside the VS Code extension; take the newest one, or a `claude` on the PATH.
CLAUDE="$(command -v claude || ls -d "$HOME"/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude 2>/dev/null | sort -V | tail -1)"
if [ -z "$CLAUDE" ] || [ ! -x "$CLAUDE" ]; then say "no claude binary found — nothing run"; exit 1; fi

cd "$REPO" || exit 1
say "start: $CLAUDE ($MODEL)"
PROMPT="$(cat "$REPO/ops/daily_review/mac_prompt.md")

Today is $DAY (UTC). Yesterday was $(date -u -v-1d +%Y-%m-%d)."

"$CLAUDE" -p "$PROMPT" --model "$MODEL" --permission-mode acceptEdits \
  --settings "$REPO/ops/daily_review/mac_settings.json" >> "$LOG" 2>&1 &
PID=$!
( sleep "$RUN_LIMIT_S"; kill "$PID" 2>/dev/null && echo "stopped after ${RUN_LIMIT_S}s" >> "$LOG" ) &
TIMER=$!
wait "$PID"; CODE=$?
kill "$TIMER" 2>/dev/null
say "end: exit $CODE"
find "$LOGS" -name "*.log" -mtime +60 -delete 2>/dev/null
exit $CODE
