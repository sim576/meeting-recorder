#!/bin/bash
# 미팅 녹취 앱 설치 스크립트
#   ./install.sh               설치(또는 업데이트) 후 바로 실행, 로그인 시 자동 실행 등록
#   SKIP_MODEL=1 ./install.sh  Whisper 모델 미리 받기를 건너뜀 (첫 전사 때 자동으로 받음)
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
RUNTIME="$HOME/.meeting-recorder"
DATA="$HOME/Library/Application Support/MeetingRecorder"
APP_DEST="$HOME/Applications/MeetingRecorder.app"
LABEL="com.picky.meetingrecorder"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

step() { printf "\n\033[1m==> %s\033[0m\n" "$1"; }

if [ "$(uname -m)" != "arm64" ]; then
  echo "이 앱은 Apple Silicon 맥(M1 이후)에서만 동작합니다 (받아쓰기에 Apple 칩 전용 Whisper를 씁니다)." >&2
  exit 1
fi

step "1/6 Homebrew 패키지 확인 (python@3.12, ffmpeg)"
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew가 필요합니다. 터미널에서 아래를 실행한 뒤 다시 설치해 주세요:" >&2
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"' >&2
  exit 1
fi
if ! command -v swiftc >/dev/null 2>&1; then
  echo "Xcode 명령줄 도구가 필요합니다. 뜨는 설치 창에서 '설치'를 누르고, 끝나면 다시 실행해 주세요." >&2
  xcode-select --install >/dev/null 2>&1 || true
  exit 1
fi
for pkg in python@3.12 ffmpeg; do
  brew list --versions "$pkg" >/dev/null 2>&1 || brew install "$pkg"
done
PY="$(brew --prefix python@3.12)/bin/python3.12"
# macOS 14.2 이상은 BlackHole 없이 시스템 소리를 녹음한다. 그보다 낮을 때만 BlackHole을 설치.
OSV="$(sw_vers -productVersion)"; OS_MAJOR="${OSV%%.*}"; OS_MINOR="$(echo "$OSV" | cut -d. -f2)"
if [ "$OS_MAJOR" -lt 14 ] || { [ "$OS_MAJOR" -eq 14 ] && [ "${OS_MINOR:-0}" -lt 2 ]; }; then
  brew list --versions switchaudio-osx >/dev/null 2>&1 || brew install switchaudio-osx
  if ! brew list --cask blackhole-2ch >/dev/null 2>&1; then
    echo "이 macOS($OSV)에서는 BlackHole(상대방 목소리를 녹음하는 가상 오디오 장치)이 필요해 설치합니다. 맥 비밀번호를 물으면 여기 터미널에 입력하세요."
    brew install --cask blackhole-2ch
  fi
  if ! system_profiler SPAudioDataType 2>/dev/null | grep -qi blackhole; then
    echo "BlackHole을 인식시키려고 오디오 시스템을 다시 시작합니다 (소리가 1~2초 끊겼다 돌아와요). 비밀번호를 물으면 입력하세요."
    sudo killall coreaudiod || echo "⚠️  오디오 시스템을 다시 시작하지 못했어요. 설치가 끝나면 맥을 재시동해 주세요."
  fi
else
  echo "macOS $OSV: BlackHole 없이 녹음합니다 (처음 녹음 때 '시스템 오디오 녹음' 권한을 한 번 허용해 주세요)."
fi

step "2/6 앱 파일 복사 → $RUNTIME/src"
mkdir -p "$RUNTIME"
rsync -a --delete \
  --exclude .git --exclude .pytest_cache --exclude build --exclude dist --exclude __pycache__ --exclude .venv --exclude tests --exclude '*.pyc' \
  "$SRC/" "$RUNTIME/src/"

step "2.5/6 오디오 도우미 빌드 (녹음용 기기를 자동으로 만드는 프로그램)"
mkdir -p "$RUNTIME/bin"
if command -v swiftc >/dev/null 2>&1; then
  swiftc -O "$RUNTIME/src/tools/audiodev.swift" -o "$RUNTIME/bin/meetrec-audiodev" >"$RUNTIME/audiodev-build.log" 2>&1 \
    && echo "meetrec-audiodev 빌드 완료" \
    || echo "⚠️  오디오 도우미 빌드 실패($RUNTIME/audiodev-build.log). 기기를 직접 만들어야 합니다 (docs/1_BlackHole_설정.md 부록)."
else
  echo "⚠️  swiftc가 없습니다. 'xcode-select --install' 후 다시 실행하거나, 기기를 직접 만들어 주세요."
fi

step "3/6 Python 가상환경과 패키지 설치"
[ -x "$RUNTIME/venv/bin/python" ] || "$PY" -m venv "$RUNTIME/venv"
VPY="$RUNTIME/venv/bin/python"
"$VPY" -m pip install -q --upgrade pip
"$VPY" -m pip install -q -r "$RUNTIME/src/requirements.txt" py2app

mkdir -p "$DATA"
[ -f "$DATA/config.yaml" ] || cp "$RUNTIME/src/config.example.yaml" "$DATA/config.yaml"

if [ "${SKIP_MODEL:-0}" != "1" ]; then
  step "4/6 Whisper 모델 미리 받기 (처음 한 번, 약 1.6GB)"
  (cd "$RUNTIME/src" && "$VPY" -c "
from meetrec.config import load_config
from huggingface_hub import snapshot_download
m = load_config()['whisper']['model']
print('모델:', m)
snapshot_download(m)
")
else
  step "4/6 Whisper 모델 다운로드 건너뜀"
fi

step "5/6 앱 빌드 → $APP_DEST"
launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
pkill -f "MeetingRecorder.app/Contents/MacOS/MeetingRecorder" >/dev/null 2>&1 || true
(
  cd "$RUNTIME/src"
  "$VPY" -m meetrec.appicon resources/AppIcon.icns >/dev/null || echo "(아이콘 생성 실패 — 기본 아이콘 사용)"
  rm -rf build dist
  "$VPY" setup.py py2app -A >"$RUNTIME/build.log" 2>&1 || { echo "빌드 실패. $RUNTIME/build.log 확인" >&2; exit 1; }
)
mkdir -p "$HOME/Applications"
rm -rf "$APP_DEST"
cp -R "$RUNTIME/src/dist/MeetingRecorder.app" "$APP_DEST"
codesign --force --deep -s - "$APP_DEST" >/dev/null 2>&1 || echo "(서명 생략)"

step "6/6 로그인 시 자동 실행 등록"
mkdir -p "$HOME/Library/LaunchAgents"
cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/open</string>
    <string>-a</string>
    <string>$APP_DEST</string>
  </array>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
EOF
launchctl bootstrap "gui/$(id -u)" "$PLIST"

cat <<MSG

✅ 설치 완료. 메뉴바에 🎙 아이콘이 나타납니다.
   - 설정 파일:  $DATA/config.yaml
   - 작업·로그:  $DATA/jobs, $DATA/logs
   - 처음 녹음할 때 마이크 권한을 허용해 주세요.
   - Google 연결: 메뉴바 🎙 → 'Google 계정 연결…' (docs/2_Google_OAuth_설정.md)
MSG
