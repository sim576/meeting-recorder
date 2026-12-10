"""윈도우 녹음의 섞기(Mixer)·리샘플러 — 장치 없이 맥에서도 확인한다."""

from __future__ import annotations

import numpy as np

from meetrec.winrec import LinearResampler, Mixer, to_mono


def test_resampler_keeps_length_and_is_continuous():
    rs = LinearResampler(44100, 48000)
    t = np.arange(44100) / 44100
    x = np.sin(2 * np.pi * 440 * t).astype(np.float32)
    out = np.concatenate([rs.process(x[i:i + 441]) for i in range(0, len(x), 441)])
    assert abs(len(out) - 48000) <= 2
    ref = np.sin(2 * np.pi * 440 * np.arange(len(out)) / 48000)
    assert np.max(np.abs(out - ref)) < 0.01, "블록 경계에서 끊기지 않아야 함"


def test_same_rate_passes_through():
    x = np.random.default_rng(0).normal(size=100).astype(np.float32)
    assert np.array_equal(LinearResampler(48000, 48000).process(x), x)


def test_mic_continues_when_speaker_is_silent():
    """스피커에서 아무 소리가 안 나도(루프백 데이터 없음) 마이크는 그대로 기록된다 (대면 미팅)."""
    m = Mixer(48000)
    mic = np.full(960, 0.25, dtype=np.float32)
    out = np.concatenate([m.mix(mic) for _ in range(50)])
    assert len(out) == 960 * 50
    assert np.all(out == int(0.25 * 32767))
    assert m.mic_peak == 0.25 and m.sys_peak == 0.0


def test_speaker_blocks_out_of_phase_do_not_leave_gaps():
    """스피커·마이크 블록 크기와 타이밍이 달라도, 모아 둔 뒤에는 스피커 소리가 끊기지 않는다."""
    m = Mixer(48000)
    sys_block = np.full(1024, 0.5, dtype=np.float32)
    mic_block = np.zeros(480, dtype=np.float32)
    outs = []
    pushed = 0
    for i in range(400):  # 마이크 480샘플(10ms)마다, 스피커는 1024샘플씩 비슷한 속도로
        while pushed < (i + 1) * 480 + 12000:
            m.push_system(sys_block, 48000)
            pushed += 1024
        outs.append(m.mix(mic_block))
    out = np.concatenate(outs)
    started = np.argmax(out > 0)
    assert np.all(out[started:] == int(0.5 * 32767)), "모으기가 끝난 뒤엔 빈 곳 없이 이어져야 함"


def test_speaker_faster_clock_is_trimmed():
    m = Mixer(48000)
    for _ in range(100):  # 마이크 없이 스피커만 1초 넘게 쌓이면 오래된 것은 버린다
        m.push_system(np.full(480, 0.1, dtype=np.float32), 48000)
    assert m.trimmed > 0
    assert m._buffered <= m.max_lag


def test_speaker_resampled_to_mic_rate_and_mixed():
    m = Mixer(48000, sys_gain=1.0, mic_gain=1.0)
    for _ in range(20):
        m.push_system(np.full(441, 0.2, dtype=np.float32), 44100)
    out = m.mix(np.full(4800, 0.1, dtype=np.float32))
    assert np.max(out) == int(0.3 * 32767) or abs(int(np.max(out)) - int(0.3 * 32767)) <= 1
    assert m.sys_peak > 0.19


def test_clipping_and_downmix():
    m = Mixer(48000)
    for _ in range(20):
        m.push_system(np.full(960, 0.9, dtype=np.float32), 48000)
    out = m.mix(np.full(960, 0.9, dtype=np.float32))
    assert out.max() <= 32767
    stereo = np.array([1000, 3000, -1000, -3000], dtype="<i2").tobytes()
    assert np.allclose(to_mono(stereo, 2), [2000 / 32768, -2000 / 32768])


def test_windows_mic_users_map_to_call_apps():
    from meetrec import callmode, wincall

    users = [
        {"pid": None, "bundle": wincall.bundle_for_exe_key("C:#Program Files#Google#Chrome#Application#chrome.exe")},
        {"pid": None, "bundle": wincall.bundle_for_package("MSTeams_8wekyb3d8bbwe")},
        {"pid": None, "bundle": wincall.bundle_for_exe_key("C:#Users#a#AppData#Local#Programs#MeetingRecorder#MeetingRecorder.exe")},
    ]
    assert callmode.call_apps(users) == ["Google Meet (Chrome)", "Microsoft Teams"]
    assert callmode.detect(users)[0] == "online"
    assert callmode.detect([])[0] == "inperson"


def test_windows_hotkey_parse():
    from meetrec.winhotkey import parse

    assert parse("ctrl+alt+shift+r") == (0x2 | 0x1 | 0x4, ord("R"), "Ctrl+Alt+Shift+R")
    assert parse("ctrl+alt+F9")[1:] == (0x78, "Ctrl+Alt+F9")
