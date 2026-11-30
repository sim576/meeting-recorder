#!/bin/bash
# 미팅 녹취 앱 제거
#   ./uninstall.sh          앱·자동 실행만 제거 (설정, 토큰, 미발송 녹음은 보존)
#   ./uninstall.sh --purge  설정·토큰·미발송 녹음까지 모두 삭제
set -euo pipefail
LABEL="com.picky.meetingrecorder"
launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
pkill -f "MeetingRecorder.app/Contents/MacOS/MeetingRecorder" >/dev/null 2>&1 || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
rm -rf "$HOME/Applications/MeetingRecorder.app" "$HOME/.meeting-recorder"
if [ "${1:-}" = "--purge" ]; then
  rm -rf "$HOME/Library/Application Support/MeetingRecorder"
  echo "설정과 데이터까지 삭제했습니다."
else
  echo "앱을 제거했습니다. 설정·미발송 녹음은 ~/Library/Application Support/MeetingRecorder 에 남아 있습니다."
fi
