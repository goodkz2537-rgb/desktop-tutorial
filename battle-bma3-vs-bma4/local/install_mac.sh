#!/bin/bash
# One-time setup on the Mac: Python packages, Chrome sign-in, and the 12/14/16/18/20/21:00 schedule.
# Run from Terminal:  bash <path to repo>/battle-bma3-vs-bma4/local/install_mac.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.battle.bma.pull.plist"

echo "== 1/4 Python packages (in $HERE/.venv)"
python3 -m venv "$HERE/.venv"
"$HERE/.venv/bin/pip" install -q --upgrade pip playwright
echo "   uses your installed Google Chrome; no extra browser download"

echo "== 2/4 Sign in once to Google and TSM in the Chrome window that opens"
"$HERE/.venv/bin/python" "$HERE/battle_pull.py" --login

echo "== 3/4 Test run now (also lets git ask for your GitHub sign-in once)"
git -C "$REPO" checkout main
"$HERE/.venv/bin/python" "$HERE/battle_pull.py" --force
echo "   LINE text: $HERE/last_line.txt (also copied to the clipboard)"

echo "== 4/4 Schedule: 12:00 14:00 16:00 18:00 20:00 21:00"
mkdir -p "$HOME/Library/LaunchAgents"
{
cat <<P1
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.battle.bma.pull</string>
  <key>ProgramArguments</key><array>
    <string>$HERE/.venv/bin/python</string><string>$HERE/battle_pull.py</string>
  </array>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>StandardOutPath</key><string>$HERE/launchd.log</string>
  <key>StandardErrorPath</key><string>$HERE/launchd.log</string>
  <key>StartCalendarInterval</key><array>
P1
for h in 12 14 16 18 20 21; do echo "    <dict><key>Hour</key><integer>$h</integer><key>Minute</key><integer>0</integer></dict>"; done
cat <<P2
  </array>
</dict></plist>
P2
} > "$PLIST"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Done. To stop the schedule:  launchctl unload $PLIST"
