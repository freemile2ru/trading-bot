#!/bin/bash
# Start the local app again if its backend is not answering (the daily review calls this; see mac_prompt.md).
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
export PATH="$HOME/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
[ -s "$HOME/.nvm/nvm.sh" ] && . "$HOME/.nvm/nvm.sh" >/dev/null 2>&1
if curl -s -m 10 localhost:8000/health >/dev/null; then echo "backend is up — nothing done"; exit 0; fi
mkdir -p "$REPO/logs/daily_review"
cd "$REPO" && nohup ./start.sh >> "$REPO/logs/daily_review/app-restart.log" 2>&1 &
echo "started ./start.sh (log: logs/daily_review/app-restart.log)"
