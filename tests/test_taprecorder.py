"""TapRecorder: 가짜 녹음 도우미로 '소리가 안 들어오는 채 다시 시작' 횟수 세기를 확인한다."""

from __future__ import annotations

import time

from meetrec.taprecorder import TapRecorder

# started 뒤 0.2초마다 진행 보고. FRAMES가 0이면 소리가 안 들어오는 상태(멈춘 도우미)를 흉내 낸다.
FAKE = """#!/bin/sh
echo '{"event": "started", "sr": 48000, "mic": "MacBook Air 마이크"}'
n=0
while true; do
  if [ "$FRAMES" = "0" ]; then f=0; else n=$((n + 4800)); f=$n; fi
  echo "{\\"event\\": \\"progress\\", \\"frames\\": $f, \\"sr\\": 48000, \\"sys_peak\\": 0, \\"mic_peak\\": 0}"
  sleep 0.2
done
"""


def _recorder(tmp_path, monkeypatch, frames: str) -> TapRecorder:
    script = tmp_path / "fake-audiodev"
    script.write_text(FAKE)
    script.chmod(0o755)
    monkeypatch.setenv("MEETREC_AUDIODEV", str(script))
    monkeypatch.setenv("FRAMES", frames)
    return TapRecorder(tmp_path / "rec.pcm", "BuiltInMicrophoneDevice", {})


def test_restarts_without_audio_counts_up_when_silent(tmp_path, monkeypatch):
    rec = _recorder(tmp_path, monkeypatch, "0")
    rec.start()
    try:
        for _ in range(3):
            assert rec.restart_stream()
        assert rec.restarts == 3
        assert rec.restarts_without_audio == 3
        assert rec.got_audio is False
    finally:
        rec.stop()


def test_audio_resets_count(tmp_path, monkeypatch):
    rec = _recorder(tmp_path, monkeypatch, "1")
    rec.start()
    try:
        assert rec.restart_stream()
        time.sleep(0.6)  # 프레임이 늘어나는 보고를 받는다
        assert rec.got_audio is True
        assert rec.restarts_without_audio == 0
        assert rec.stalled_for < 1
    finally:
        rec.stop()
