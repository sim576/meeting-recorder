"""전사 실행(별도 프로세스)과 전사문 정리."""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
from pathlib import Path

from . import proc
from .config import SRC_DIR

log = logging.getLogger(__name__)


class TranscribeError(Exception):
    pass


LANGUAGE_NAMES = {"ko": "한국어", "en": "영어", "ja": "일본어", "zh": "중국어"}


def build_prompts(wcfg: dict, meeting_title: str = "") -> dict[str, str]:
    """언어별 힌트 문장 (자주 쓰는 용어 + 미팅명). 전사할 언어로 하나를 골라 쓴다."""
    ko = (wcfg.get("initial_prompt") or "").strip()
    en = (wcfg.get("initial_prompt_en") or "").strip()
    if meeting_title:
        ko = f"{ko} 미팅: {meeting_title}.".strip()
        en = f"{en} Meeting: {meeting_title}.".strip()
    return {"ko": ko, "en": en}


def _bundled_python() -> bool:
    """파이썬이 앱 번들 안에 들어 있는지 (DMG 배포판). 터미널 설치(별칭 앱)는 False."""
    exe = Path(sys.executable).resolve()
    return bool(getattr(sys, "frozen", False)) and ".app/Contents/" in str(exe)


def run_whisper(wav16k: Path, cfg: dict, meeting_title: str = "") -> tuple[list[dict], dict]:
    """전사 결과 (정리된 구간 목록, {"language", "auto", "detection"})."""
    wcfg = cfg["whisper"]
    language = (wcfg.get("language") or "auto").strip().lower()
    opts = {
        "model": wcfg["model"],
        "language": language,
        "languages": wcfg.get("languages") or ["ko", "en"],
        "prompts": build_prompts(wcfg, meeting_title),
    }
    with tempfile.TemporaryDirectory() as td:
        opts_path = Path(td) / "opts.json"
        out_path = Path(td) / "out.json"
        opts_path.write_text(json.dumps(opts, ensure_ascii=False), encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join([str(SRC_DIR)] + [p for p in sys.path if p])
        if _bundled_python():  # DMG 앱(py2app 독립 번들) 안의 파이썬
            env["PYTHONHOME"] = sys.prefix
            env.pop("PYTHONUTF8", None)
        r = proc.run(  # 잠자기에 들어가면 멈출 수 있게
            [sys.executable, "-m", "meetrec.transcribe_worker", str(wav16k), str(out_path), str(opts_path)],
            cwd=str(SRC_DIR),
            env=env,
        )
        if r.returncode != 0 or not out_path.exists():
            raise TranscribeError(f"전사 실패 (code {r.returncode}): {r.stderr[-1500:]}")
        data = json.loads(out_path.read_text(encoding="utf-8"))
    det = data.get("detection") or {}
    log.info("전사 완료: 구간 %d개, 언어 %s%s", len(data["segments"]), data.get("language"),
             f" (자동 판별 {det.get('scores')}, 구간 {det.get('windows')}개)" if det else "")
    info = {"language": data.get("language"), "auto": language in ("", "auto"), "detection": det}
    return clean_segments(data["segments"], wcfg.get("drop_phrases") or []), info


def _normalize_text(s: str) -> str:
    return "".join(ch for ch in s if ch.isalnum())


def clean_segments(segments: list[dict], drop_phrases: list[str]) -> list[dict]:
    """무음 구간 환각과 연속 반복 문장을 걸러낸다."""
    drops = {_normalize_text(p) for p in drop_phrases}
    out: list[dict] = []
    repeat = 0
    for s in segments:
        text = s["text"].strip()
        if not text:
            continue
        if s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -1.0:
            continue
        if _normalize_text(text) in drops:
            continue
        if out and _normalize_text(out[-1]["text"]) == _normalize_text(text):
            repeat += 1
            if repeat >= 2:  # 같은 문장이 3번 이상 연속이면 버림
                continue
        else:
            repeat = 0
        out.append({**s, "text": text})
    return out


def fmt_ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def segments_to_text(segments: list[dict]) -> str:
    if not segments:
        return "(인식된 발화가 없습니다)"
    return "\n".join(f"[{fmt_ts(s['start'])}] {s['text']}" for s in segments)
