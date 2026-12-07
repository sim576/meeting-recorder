#!/bin/bash
# DMG 배포판 만들기: 파이썬·라이브러리·오디오 도우미를 모두 담은 '미팅 녹취.app' + DMG
#   bash packaging/build_dmg.sh [버전]      → build/dmg/MeetingRecorder-<버전>.dmg
# 필요: Apple Silicon 맥, Homebrew python@3.12, Xcode 명령줄 도구
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:-$(cd "$ROOT" && git describe --tags --always 2>/dev/null | sed 's/^v//' || echo 1.0.0)}"
OUT="$ROOT/build/dmg"
PY="$(brew --prefix python@3.12)/bin/python3.12"
step() { printf "\n\033[1m==> %s\033[0m\n" "$1"; }

step "1/6 빌드용 가상환경 (torch·numba·scipy 없이)"
rm -rf "$OUT"; mkdir -p "$OUT"
"$PY" -m venv "$OUT/venv"
V="$OUT/venv/bin/python"
"$V" -m pip install -q --upgrade pip
"$V" -m pip install -q py2app rumps sounddevice numpy PyYAML \
  google-api-python-client google-auth google-auth-oauthlib google-auth-httplib2 \
  pyobjc-framework-AVFoundation pyobjc-framework-WebKit pyobjc-framework-EventKit pyobjc-framework-Quartz \
  pyobjc-framework-ServiceManagement \
  mlx tiktoken huggingface_hub tqdm more-itertools
"$V" -m pip install -q --no-deps mlx-whisper
SP="$("$V" -c 'import site; print(site.getsitepackages()[0])')"
cp -R "$ROOT/packaging/stubs/numba" "$ROOT/packaging/stubs/scipy" "$SP/"
# Google API 정의 문서는 Gmail·Calendar만 남긴다 (약 100MB 절약)
DOCS="$SP/googleapiclient/discovery_cache/documents"
find "$DOCS" -name '*.json' ! -name 'gmail.v1.json' ! -name 'calendar.v3.json' -delete

step "2/6 오디오 도우미·아이콘"
swiftc -O "$ROOT/tools/audiodev.swift" -o "$OUT/meetrec-audiodev"
(cd "$ROOT" && "$V" -m meetrec.appicon "$OUT/AppIcon.icns" >/dev/null)

step "3/6 앱 빌드 (py2app, 몇 분 걸려요)"
(cd "$ROOT" && MEETREC_VERSION="$VERSION" MEETREC_ICON="$OUT/AppIcon.icns" \
  "$V" packaging/setup_dmg.py py2app --dist-dir "$OUT/dist" --bdist-base "$OUT/bdist" >"$OUT/py2app.log" 2>&1) \
  || { echo "빌드 실패: $OUT/py2app.log" >&2; tail -30 "$OUT/py2app.log" >&2; exit 1; }
APP="$OUT/dist/MeetingRecorder.app"
LIBDIR="$APP/Contents/Resources/lib/python3.12"
for pkg in mlx google tiktoken_ext; do  # 이름공간 패키지는 통째로 (mlx는 GPU 라이브러리·metallib 포함)
  rm -rf "$LIBDIR/$pkg"; cp -R "$SP/$pkg" "$LIBDIR/"
done
mkdir -p "$APP/Contents/Resources/bin"
cp "$OUT/meetrec-audiodev" "$APP/Contents/Resources/bin/"

step "4/6 서명 (ad-hoc — 개발자 계정 없이)"
xattr -cr "$APP"
codesign --force --deep --sign - "$APP"

step "5/6 점검 (화면·권한 없이)"
"$APP/Contents/MacOS/MeetingRecorder" --selftest "$OUT/selftest.json" || { echo "점검 실패: $OUT/selftest.json" >&2; cat "$OUT/selftest.json" >&2; exit 1; }
echo "점검 통과: $OUT/selftest.json"

step "6/6 DMG"
STAGE="$OUT/stage"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/미팅 녹취.app"
ln -s /Applications "$STAGE/Applications"
cp "$ROOT/packaging/처음 여는 방법.txt" "$STAGE/" 2>/dev/null || true
DMG="$OUT/MeetingRecorder-$VERSION.dmg"
hdiutil create -volname "미팅 녹취" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null
du -sh "$APP" "$DMG"
echo "완료: $DMG"
