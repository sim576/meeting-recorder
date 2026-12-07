"""BlackHole 방식과 BlackHole 없는 방식(시스템 오디오 탭)을 같은 소리로 동시에 녹음해 비교한다.

  MeetingRecorder.app 실행 파일 --ab-test <결과 폴더>

같은 테스트 음성(한국어·영어)을 맥 스피커로 틀면서 두 방식으로 녹음하고,
음량·파형 일치도·받아쓰기 결과를 <결과 폴더>/result.json에 남긴다. 마이크도 함께 녹음된다.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import audio, audiodev, transcribe
from .config import load_config, setup_environment
from .recorder import DeviceNotFound, Recorder, find_input_device
from .taprecorder import TapRecorder

KO = "안녕하세요. 오늘은 다음 달 프로모션 일정과 예산을 정리하겠습니다. 지난주 매출은 목표 대비 팔십 퍼센트였습니다."
EN = "Thanks everyone for joining. Please share the creator list before Friday, and let's confirm the budget."


def _rms_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9))


def _align_corr(a: np.ndarray, b: np.ndarray, sr: int) -> tuple[float, float]:
    """두 녹음의 시간 차이(초)와 맞춘 뒤의 상관계수 (1.0이면 파형이 같음)."""
    n = min(len(a), len(b))
    a, b = a[:n].astype(np.float64), b[:n].astype(np.float64)
    step = max(1, sr // 4000)  # 4kHz로 줄여 빠르게 지연 찾기
    da, db = a[::step], b[::step]
    max_lag = int(0.5 * len(da) / 2)
    f = np.fft.rfft(da, 2 * len(da))
    g = np.fft.rfft(db, 2 * len(db))
    cc = np.fft.irfft(f * np.conj(g))
    cc = np.concatenate([cc[-max_lag:], cc[: max_lag + 1]])
    lag = (int(np.argmax(cc)) - max_lag) * step
    if lag > 0:
        a2, b2 = a[lag:], b[: n - lag]
    else:
        a2, b2 = a[: n + lag], b[-lag:]
    m = min(len(a2), len(b2))
    corr = float(np.corrcoef(a2[:m], b2[:m])[0, 1]) if m > sr else 0.0
    return lag / sr, corr


def run(out_dir: Path) -> dict:
    setup_environment()
    cfg = load_config()
    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict = {}
    perm = audiodev._run("capture-permission").get("status")
    if perm != "granted":
        perm = audiodev._run("capture-permission", "--request", timeout=130).get("status")
    result["capture_permission"] = perm

    # BlackHole 방식 준비: 통합 기기 + '스피커 + BlackHole' 다중 출력
    before = audiodev.current_output()
    info = audiodev.ensure_input(cfg["input_device"], mic="BuiltInMicrophoneDevice")
    for _ in range(15):  # 새로 만든 통합 기기가 보일 때까지
        try:
            find_input_device(cfg["input_device"])
            break
        except DeviceNotFound:
            time.sleep(0.2)
    audiodev.prepare_output(cfg["output_switch"]["recording_output"], main="BuiltInSpeakerDevice", activate=True)
    mix_bh = dict(cfg["mix"], system_channels=info["system_channels"], mic_channels=info["mic_channels"])
    bh = Recorder(cfg["input_device"], out_dir / "blackhole.pcm", mix_bh)
    tap = TapRecorder(out_dir / "tap.pcm", "BuiltInMicrophoneDevice", cfg["mix"])
    try:
        bh.start()
        tap.start()
        time.sleep(1.0)
        subprocess.run(["say", "-v", "Yuna", KO])
        subprocess.run(["say", "-v", "Samantha", EN])
        time.sleep(1.0)
    finally:
        d_tap = tap.stop()
        d_bh = bh.stop()
        audiodev.set_output(before.get("main_uid") or before["uid"])
        for name, uid in ((cfg["output_switch"]["recording_output"], audiodev.OUTPUT_UID), (cfg["input_device"], audiodev.INPUT_UID)):
            try:
                audiodev.remove(name, uid)
            except audiodev.AudioDevError:
                pass

    for name, rec, dur in (("blackhole", bh, d_bh), ("tap", tap, d_tap)):
        pcm = out_dir / f"{name}.pcm"
        x = np.fromfile(pcm, dtype="<i2").astype(np.float32) / 32767
        wav = audio.pcm_to_wav16k(pcm, rec.samplerate, out_dir / f"{name}.wav")
        segs, tinfo = transcribe.run_whisper(wav, cfg, "녹음 방식 비교")
        result[name] = {
            "seconds": round(dur, 2), "samplerate": rec.samplerate,
            "system_peak": round(rec.system_peak, 4), "mic_peak": round(rec.mic_peak, 4),
            "level_db": round(_rms_db(x), 1), "language": tinfo.get("language"),
            "transcript": " ".join(s["text"] for s in segs),
        }
    a = np.fromfile(out_dir / "blackhole.pcm", dtype="<i2")
    b = np.fromfile(out_dir / "tap.pcm", dtype="<i2")
    if result["blackhole"]["samplerate"] == result["tap"]["samplerate"]:
        lag, corr = _align_corr(a, b, result["tap"]["samplerate"])
        result["offset_sec"], result["waveform_correlation"] = round(lag, 3), round(corr, 4)
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main(argv: list[str]) -> int:
    out = Path(argv[argv.index("--ab-test") + 1]) if len(argv) > argv.index("--ab-test") + 1 else Path.home() / "meetrec-abtest"
    try:
        run(out)
        return 0
    except Exception as e:
        out.mkdir(parents=True, exist_ok=True)
        (out / "result.json").write_text(json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), encoding="utf-8")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
