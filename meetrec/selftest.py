"""배포용 앱이 혼자서 동작하는지 점검한다 (화면·권한 없이).

  MeetingRecorder.app/Contents/MacOS/MeetingRecorder --selftest <결과.json>

라이브러리 불러오기, 오디오 도우미, 압축·변환(afconvert), GPU(mlx), 받아쓰기(모델이 이미 받아져 있으면)까지 확인한다.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path


def _check(results: dict, name: str, fn) -> None:
    t = time.time()
    try:
        out = fn()
        results[name] = {"ok": True, "detail": out, "sec": round(time.time() - t, 1)}
    except Exception as e:
        results[name] = {"ok": False, "detail": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-800:]}


def run(out_path: Path) -> dict:
    from .config import load_config, setup_environment

    setup_environment()
    r: dict = {"python": sys.version.split()[0], "executable": sys.executable, "frozen": bool(getattr(sys, "frozen", False))}

    def imports():
        import importlib

        for name in ("AppKit", "AVFoundation", "EventKit", "Quartz", "WebKit", "rumps", "sounddevice", "yaml",
                     "googleapiclient.discovery", "google_auth_oauthlib.flow", "huggingface_hub"):
            importlib.import_module(name)
        return "ok"

    def gpu():
        import mlx.core as mx

        x = mx.ones((256, 256)) @ mx.ones((256, 256))
        mx.eval(x)
        return f"mlx {mx.__version__}, device {mx.default_device()}, sum {float(x.sum())}"

    def whisper_import():
        import importlib

        importlib.import_module("mlx_whisper")  # numba·scipy 대체 껍데기 포함
        return "ok"

    def helper():
        from . import audiodev

        b = audiodev.binary()
        return f"{b} · 기기 {len(audiodev.list_devices())}개 · 시스템 오디오 권한 {audiodev._run('capture-permission').get('status')}"

    def google_docs():
        from googleapiclient.discovery_cache import get_static_doc

        return {"gmail": bool(get_static_doc("gmail", "v1")), "calendar": bool(get_static_doc("calendar", "v3"))}

    tmp = Path(tempfile.mkdtemp())

    def audio_pipeline():
        subprocess.run(["say", "-v", "Yuna", "-o", str(tmp / "t.aiff"),
                        "안녕하세요. 미팅 녹취 앱 점검 중입니다. 다음 주 화요일까지 자료를 공유해 주세요."], check=True)
        subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@48000", "-c", "1",
                        str(tmp / "t.aiff"), str(tmp / "t48.wav")], check=True)
        import wave

        with wave.open(str(tmp / "t48.wav")) as w:
            (tmp / "t.pcm").write_bytes(w.readframes(w.getnframes()))
        from . import audio

        m4a = audio.pcm_to_m4a(tmp / "t.pcm", 48000, tmp / "t.m4a")
        audio.pcm_to_wav16k(tmp / "t.pcm", 48000, tmp / "t16.wav")
        return f"m4a {m4a.stat().st_size} bytes, {audio.duration_sec(m4a):.1f}초"

    def transcription():
        from huggingface_hub import try_to_load_from_cache

        cfg = load_config()
        if not try_to_load_from_cache(cfg["whisper"]["model"], "config.json"):
            return "모델이 아직 없어 건너뜀 (처음 실행 때 내려받음)"
        from . import transcribe

        segs, info = transcribe.run_whisper(tmp / "t16.wav", cfg, "점검")
        return {"language": info.get("language"), "text": " ".join(s["text"] for s in segs)}

    for name, fn in [("imports", imports), ("gpu", gpu), ("whisper_import", whisper_import), ("helper", helper),
                     ("google_docs", google_docs), ("audio", audio_pipeline), ("transcribe", transcription)]:
        _check(r, name, fn)
    r["ok"] = all(v.get("ok") for v in r.values() if isinstance(v, dict) and "ok" in v)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    return r


def main(argv: list[str]) -> int:
    i = argv.index("--selftest")
    out = Path(argv[i + 1]) if len(argv) > i + 1 else Path.home() / "meetrec-selftest.json"
    return 0 if run(out).get("ok") else 1
