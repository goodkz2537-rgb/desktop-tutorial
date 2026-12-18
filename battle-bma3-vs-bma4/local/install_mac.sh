#!/bin/bash
# One-time setup on the Mac: Python packages, Chrome sign-in, and the 12/14/16/18/20/21:00 schedule.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.battle.bma.pull.plist"
PY="$HERE/.venv/bin/python"

echo "== 1/4 ติดตั้ง Python packages (รอสักครู่)"
python3 -m venv "$HERE/.venv"
"$HERE/.venv/bin/pip" install -q --upgrade pip playwright

echo "== 2/4 ล็อกอิน Google และ TSM (ครั้งเดียว)"
"$PY" "$HERE/battle_pull.py" --login

echo "== 3/4 ทดลองดึงยอด 1 รอบ"
"$PY" "$HERE/battle_pull.py" --force --no-push
echo "   ข้อความ LINE ถูกคัดลอกแล้ว (อยู่ในไฟล์ $HERE/last_line.txt ด้วย)"
if GIT_TERMINAL_PROMPT=0 git -C "$REPO" push --dry-run origin HEAD:main >/dev/null 2>&1; then
  echo "   GitHub: push ได้"; PUSH_OK=1
else
  echo "   GitHub: ยัง push ไม่ได้ (ยังไม่ได้ล็อกอิน GitHub ในเครื่องนี้) ดึงยอดจะทำงานปกติ แต่หน้าเว็บจะยังไม่อัปเดต"; PUSH_OK=0
fi

echo "== 4/4 ตั้งเวลา 12:00 14:00 16:00 18:00 20:00 21:00"
mkdir -p "$HOME/Library/LaunchAgents"
{
cat <<P1
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.battle.bma.pull</string>
  <key>ProgramArguments</key><array>
    <string>$PY</string><string>$HERE/battle_pull.py</string>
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
echo "ตั้งเวลาเรียบร้อย (หยุดได้ด้วย: launchctl unload $PLIST)"
echo "PUSH_OK=$PUSH_OK" > "$HERE/setup_result.txt"
