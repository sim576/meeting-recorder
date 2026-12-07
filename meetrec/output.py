"""결과(녹음 파일·전사문)를 어디로 보낼지: 내 맥 폴더, Gmail, 또는 둘 다.

delivery 설정
  auto   : Google 계정을 연결했으면 Gmail, 아니면 폴더 (기본값 — 로그인 없이 바로 쓸 수 있게)
  folder : 폴더에만 저장 (~/Documents/미팅녹취/날짜 시각 미팅명/)
  gmail  : Gmail로만 발송 (맥에는 남기지 않음)
  both   : 폴더에 저장하고 Gmail로도 발송
"""

from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path

from .config import CREDENTIALS_PATH, TOKEN_PATH

DEFAULT_DIR = "~/Documents/미팅녹취"


def google_connected() -> bool:
    return TOKEN_PATH.exists() and CREDENTIALS_PATH.exists()


def resolve_delivery(cfg: dict) -> list[str]:
    want = str(cfg.get("delivery", "auto")).strip().lower()
    if want == "folder":
        return ["folder"]
    if want == "gmail":
        return ["gmail"]
    if want == "both":
        return ["folder", "gmail"]
    return ["gmail"] if google_connected() else ["folder"]


def output_dir(cfg: dict) -> Path:
    return Path(os.path.expanduser(str(cfg.get("output_dir") or DEFAULT_DIR)))


def _safe(name: str, limit: int = 60) -> str:
    bad = '\\/:*?"<>|\n\r\t'
    s = "".join(" " if c in bad else c for c in name).strip()
    return " ".join(s.split())[:limit] or "미팅"


def save_to_folder(job_data: dict, m4a: Path, transcript: Path, cfg: dict) -> Path:
    """'날짜 시각 미팅명' 폴더를 만들고 녹음 파일과 전사문을 복사한다. 만든 폴더를 돌려준다."""
    started = datetime.fromisoformat(job_data["recording"]["started_at"])
    title = (job_data.get("meeting") or {}).get("title") or "미팅"
    base = output_dir(cfg)
    folder = base / f"{started:%Y-%m-%d %H%M} {_safe(title)}"
    n = 2
    while folder.exists() and not (folder / ".meetrec").exists():
        folder = base / f"{started:%Y-%m-%d %H%M} {_safe(title)} ({n})"
        n += 1
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".meetrec").write_text(job_data["id"], encoding="utf-8")  # 같은 작업을 다시 저장하면 같은 폴더에
    stem = f"{started:%Y-%m-%d} {_safe(title)}"
    shutil.copy2(m4a, folder / f"{stem}.m4a")
    shutil.copy2(transcript, folder / f"{stem} 전사문.txt")
    return folder


def is_inside_output(path: str, cfg: dict) -> bool:
    """콘솔에서 열 수 있는 경로인지 (결과 폴더 안쪽만)."""
    try:
        return Path(path).resolve().is_relative_to(output_dir(cfg).resolve())
    except (OSError, ValueError):
        return False
