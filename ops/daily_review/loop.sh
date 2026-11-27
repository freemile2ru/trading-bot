#!/bin/bash
# The Mac's daily review scheduler: runs run_mac.sh once a day at REVIEW_HOUR_UTC (default 02:00 UTC).
# A launchd job cannot do this — macOS refuses background jobs access to ~/Desktop, where the project lives — so this
# is a plain process started from a terminal that has that access (./start.sh starts it; or: ops/daily_review/loop.sh start).
#   loop.sh start | stop | status | run      (run = one review now, in the foreground)
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
LOGS="$REPO/logs/daily_review"; mkdir -p "$LOGS"
PIDF="$LOGS/loop.pid"
HOUR="${REVIEW_HOUR_UTC:-02}"

alive() { [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

case "${1:-start}" in
  status) if alive; then echo "running (pid $(cat "$PIDF")), next run at ${HOUR}:00 UTC"; else echo "not running"; fi ;;
  stop)   alive && kill "$(cat "$PIDF")" && echo "stopped"; rm -f "$PIDF" ;;
  run)    exec "$REPO/ops/daily_review/run_mac.sh" ;;
  start)
    if alive; then echo "already running (pid $(cat "$PIDF"))"; exit 0; fi
    nohup "$0" _loop >> "$LOGS/loop.log" 2>&1 < /dev/null &
    echo $! > "$PIDF"; disown 2>/dev/null
    echo "daily review scheduler started (pid $!), runs at ${HOUR}:00 UTC" ;;
  _loop)
    trap '' HUP
    echo "$(date -u +%FT%TZ) scheduler up, hour ${HOUR} UTC"
    while true; do
      DAY="$(date -u +%F)"
      # At or after the hour, once a day: a Mac that slept through the hour runs when it wakes.
      if [ "$(date -u +%H)" -ge "$HOUR" ] && [ ! -f "$LOGS/.ran-$DAY" ]; then
        touch "$LOGS/.ran-$DAY"
        echo "$(date -u +%FT%TZ) run $DAY"
        "$REPO/ops/daily_review/run_mac.sh"
        echo "$(date -u +%FT%TZ) run $DAY ended ($?)"
        find "$LOGS" -name ".ran-*" -mtime +10 -delete 2>/dev/null
      fi
      sleep 60
    done ;;
esac
