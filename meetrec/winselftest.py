"""윈도우 설치본 점검 — 빌드 서버(GitHub Actions)와 문제 확인용.

MeetingRecorder.exe --selftest <out.json> [--model <repo>] [--ui]
- 필수: 라이브러리 불러오기, Gmail·캘린더 API 문서(오프라인), 오디오 변환(PyAV), 섞기
- --model: 그 모델로 전사 프로세스(--transcribe-worker)를 실제로 실행해 본다
- --ui: 콘솔 창을 띄워 화면이 앱과 메시지를 주고받는지 확인한다
- 참고(실패해도 통과): 오디오 장치·기본 출력 기기·마이크 사용 앱 (빌드 서버에는 장치가 없다)
"""

from __future__ import annotations

import json
import math
import tempfile
import threading
import time
import traceback
import wave
from pathlib import Path

import numpy as np


def _arg(args: list[str], name: str, default: str | None = None) -> str | None:
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def _imports() -> dict:
    import av
    import ctranslate2
    import faster_whisper
    import googleapiclient
    import PIL
    import pyaudiowpatch
    import pystray  # noqa: F401
    import webview
    import yaml  # noqa: F401

    from meetrec import __version__

    return {"app": __version__, "av": av.__version__, "ctranslate2": ctranslate2.__version__,
            "faster_whisper": faster_whisper.__version__, "googleapiclient": googleapiclient.__version__,
            "pillow": PIL.__version__, "pyaudiowpatch": getattr(pyaudiowpatch, "__version__", "?"),
            "webview": getattr(webview, "__version__", "?")}


def _google_docs() -> str:
    from google.auth.credentials import AnonymousCredentials
    from googleapiclient.discovery import build

    build("gmail", "v1", credentials=AnonymousCredentials(), static_discovery=True, cache_discovery=False)
    build("calendar", "v3", credentials=AnonymousCredentials(), static_discovery=True, cache_discovery=False)
    return "gmail v1, calendar v3"


def _tone_pcm(path: Path, sr: int, sec: float) -> None:
    t = np.arange(int(sr * sec)) / sr
    (0.2 * np.sin(2 * math.pi * 220 * t) * 32767).astype("<i2").tofile(path)


def _audio(td: Path) -> dict:
    from meetrec import audio

    pcm = td / "a.pcm"
    _tone_pcm(pcm, 48000, 3.0)
    wav = audio.pcm_to_wav16k(pcm, 48000, td / "a16k.wav")
    with wave.open(str(wav), "rb") as w:
        rate, frames = w.getframerate(), w.getnframes()
    assert rate == 16000 and abs(frames - 48000) < 400, (rate, frames)
    m4a = audio.pcm_to_m4a(pcm, 48000, td / "a.m4a", "32k", True)
    dur = audio.duration_sec(m4a)
    assert 2.5 < dur < 3.5, dur
    return {"backend": audio.BACKEND, "wav16k_frames": frames, "m4a_sec": round(dur, 2)}


def _mixer() -> str:
    from meetrec.winrec import Mixer

    m = Mixer(48000)
    for _ in range(20):
        m.push_system(np.full(960, 0.2, dtype=np.float32), 44100)
    out = m.mix(np.full(4800, 0.1, dtype=np.float32))
    assert out.max() > 0
    return "ok"


def _devices() -> dict:
    from meetrec import winrec

    return {"inputs": [d["name"] for d in winrec.list_devices()], "default_output": winrec.default_output_id()}


def _mic_users() -> list:
    from meetrec import wincall

    return wincall.mic_users() or []


def _paths() -> dict:
    from meetrec import output, osutil
    from meetrec.config import DATA_DIR, load_config

    cfg = load_config()
    return {"data": str(DATA_DIR), "documents": str(osutil.documents_dir()), "output": str(output.output_dir(cfg)),
            "model": cfg["whisper"]["model"], "hotkey": cfg["hotkey"]}


def _transcribe(td: Path, model: str) -> dict:
    from meetrec import transcribe
    from meetrec.config import load_config

    cfg = load_config()
    cfg["whisper"]["model"] = model
    wav = td / "t16k.wav"
    t = np.arange(16000 * 4) / 16000
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((0.2 * np.sin(2 * math.pi * 220 * t) * 32767).astype("<i2").tobytes())
    started = time.time()
    segments, info = transcribe.run_whisper(wav, cfg, "점검")
    return {"segments": len(segments), "language": info.get("language"), "sec": round(time.time() - started, 1),
            "command": transcribe.worker_command(["…"])[0][:2]}


def _ui() -> dict:
    """콘솔 창을 띄워 화면 스크립트가 'ready'를 보내고, 상태를 그려도 오류가 없는지 확인한다."""
    import webview

    from meetrec.winapp import HTML_PATH

    got: list[dict] = []
    ready = threading.Event()

    class Api:
        def post(self, msg):
            data = json.loads(msg)
            got.append(data)
            if data.get("action") == "ready":
                ready.set()
            return True

    result: dict = {}
    window = webview.create_window("selftest", html=HTML_PATH.read_text(encoding="utf-8"), js_api=Api(), width=560, height=700)

    def drive():
        try:
            result["ready"] = ready.wait(30)
            state = {
                "platform": "windows", "computer": "PC", "mode": "inperson", "mode_auto": True, "mode_reason": "",
                "mode_hint": "", "warning": None, "volume": None,
                "audio": {"inputs": [{"uid": "m", "name": "마이크"}], "outputs": [], "input": "m", "output": "", "notes": [], "in_use": None},
                "hotkey": "Ctrl+Alt+Shift+R", "can_record": True, "recording": None, "processing": "",
                "meetings": {"events": [], "events_note": "", "console": []},
                "recipients": {"known": ["me@example.com"], "selected": ["me@example.com"]},
                "team": {"email": "", "enabled": True}, "jobs": [], "failing": 0, "gave_up": 0, "label_root": "미팅녹취",
                "per_client": False, "account": "me@example.com", "google": False, "delivery": ["folder"],
                "output_dir": "C:\\\\x", "archive_dir": "C:\\\\x\\\\전사문", "calendar": {"source": "none", "mac_status": ""},
                "capture": "wasapi", "model": {"state": "ready", "percent": 100, "error": ""}, "capture_permission": "granted",
            }
            window.evaluate_js(f"window.render({json.dumps(state, ensure_ascii=False)})")
            time.sleep(1)
            result["state_text"] = window.evaluate_js("document.getElementById('stateText').textContent")
            result["pc_word"] = window.evaluate_js("document.querySelector('.pc').textContent")
        except Exception as e:
            result["error"] = repr(e)
        finally:
            result["js_errors"] = [m for m in got if m.get("action") == "js_error"]
            window.destroy()

    webview.start(drive, gui="edgechromium", private_mode=True)
    assert result.get("ready"), f"화면이 준비 신호를 보내지 않음: {result}"
    assert not result.get("js_errors") and not result.get("error"), result
    assert result.get("state_text") == "대기 중" and result.get("pc_word") == "PC", result
    return result


def main(args: list[str]) -> int:
    out = Path(_arg(args, "--selftest", "selftest.json"))
    model = _arg(args, "--model")
    report: dict = {"checks": {}, "info": {}}

    def run(name: str, fn, required: bool = True) -> None:
        bucket = report["checks" if required else "info"]
        try:
            bucket[name] = {"ok": True, "result": fn()}
        except Exception as e:  # 점검 결과로 남긴다
            bucket[name] = {"ok": False, "error": repr(e), "trace": traceback.format_exc()[-2000:]}

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        run("imports", _imports)
        run("google_api_docs", _google_docs)
        run("audio", lambda: _audio(td))
        run("mixer", _mixer)
        run("paths", _paths)
        run("devices", _devices, required=False)
        run("mic_users", _mic_users, required=False)
        if model:
            run("transcribe", lambda: _transcribe(td, model))
        if "--ui" in args:
            run("ui", _ui)
    report["ok"] = all(c["ok"] for c in report["checks"].values())
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0 if report["ok"] else 1
