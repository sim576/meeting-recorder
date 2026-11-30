"""meetrec-audiodev 래퍼: 가짜 도우미 바이너리로 JSON·오류 처리를 확인한다."""

from __future__ import annotations

import pytest

from meetrec import audiodev


def _fake(tmp_path, monkeypatch, stdout: str, code: int = 0):
    script = tmp_path / "fake-audiodev"
    script.write_text(f"#!/bin/sh\necho \"$@\" > {tmp_path}/args\ncat <<'EOF'\n{stdout}\nEOF\nexit {code}\n")
    script.chmod(0o755)
    monkeypatch.setenv("MEETREC_AUDIODEV", str(script))
    return tmp_path / "args"


def test_prepare_output_passes_args_and_parses(tmp_path, monkeypatch):
    args = _fake(tmp_path, monkeypatch, '{"created": true, "main_name": "AirPods", "main_uid": "x", "activated": true}')
    info = audiodev.prepare_output("MeetingRec Output")
    assert info["main_name"] == "AirPods"
    assert args.read_text().split() == [
        "prepare-output", "--name", "MeetingRec", "Output", "--uid", audiodev.OUTPUT_UID, "--activate",
    ]


def test_error_json_raises_with_code(tmp_path, monkeypatch):
    _fake(tmp_path, monkeypatch, '{"error": "BlackHole이 설치돼 있지 않습니다.", "code": "no_blackhole"}', code=1)
    with pytest.raises(audiodev.AudioDevError) as e:
        audiodev.ensure_input("MeetingRec Input")
    assert e.value.code == "no_blackhole" and "BlackHole" in str(e.value)


def test_garbage_output_raises(tmp_path, monkeypatch):
    _fake(tmp_path, monkeypatch, "segfault", code=139)
    with pytest.raises(audiodev.AudioDevError):
        audiodev.list_devices()
