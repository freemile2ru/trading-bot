#!/bin/bash
# Install (or reinstall) the Mac's daily review as a launchd job: every day at 03:00 local time.
# Remove it with:  launchctl bootout gui/$(id -u)/com.aitrader.daily-review && rm ~/Library/LaunchAgents/com.aitrader.daily-review.plist
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.aitrader.daily-review.plist"
mkdir -p "$REPO/logs/daily_review"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.aitrader.daily-review</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$REPO/ops/daily_review/run_mac.sh</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>${REVIEW_HOUR:-3}</integer><key>Minute</key><integer>0</integer></dict>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>StandardOutPath</key><string>$REPO/logs/daily_review/launchd.log</string>
  <key>StandardErrorPath</key><string>$REPO/logs/daily_review/launchd.log</string>
  <key>ProcessType</key><string>Background</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/com.aitrader.daily-review" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$PLIST" && echo "installed: $PLIST"
launchctl print "gui/$(id -u)/com.aitrader.daily-review" | grep -E "state|path" | head -4
