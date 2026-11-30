"""콘솔에서 고른 값 저장: 받는 사람 목록·기본값, 콘솔에서 만든 미팅.

~/Library/Application Support/MeetingRecorder/console.json
"""

from __future__ import annotations

import json
import logging
import re
import threading
import uuid
from datetime import datetime

from .config import DATA_DIR

log = logging.getLogger(__name__)

PREFS_PATH = DATA_DIR / "console.json"
_EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
_lock = threading.Lock()
MAX_MEETINGS = 30


def valid_email(s: str) -> bool:
    return bool(_EMAIL_RE.match((s or "").strip()))


def parse_emails(text: str) -> list[str]:
    """쉼표·공백·줄바꿈으로 나뉜 메일 주소 목록 (형식이 맞는 것만, 중복 제거)."""
    out: list[str] = []
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().strip("<>").lower()
        if valid_email(part) and part not in out:
            out.append(part)
    return out


def load() -> dict:
    with _lock:
        try:
            data = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        except Exception:
            log.warning("console.json을 읽지 못해 새로 시작합니다", exc_info=True)
            data = {}
    data.setdefault("recipients_known", [])
    data.setdefault("recipients_default", [])
    data.setdefault("meetings", [])
    return data


def save(data: dict) -> None:
    with _lock:
        PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PREFS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(PREFS_PATH)


def recipients(account: str) -> tuple[list[str], list[str]]:
    """(알고 있는 주소들, 기본으로 선택된 주소들). 처음엔 연결된 계정 하나."""
    data = load()
    known = [e for e in data["recipients_known"] if valid_email(e)]
    if account and account not in known:
        known.insert(0, account)
    selected = [e for e in data["recipients_default"] if e in known] or ([account] if account else [])
    return known, selected


def set_default_recipients(selected: list[str]) -> list[str]:
    data = load()
    selected = [e.lower() for e in selected if valid_email(e)]
    for e in selected:
        if e not in data["recipients_known"]:
            data["recipients_known"].append(e)
    data["recipients_default"] = selected
    save(data)
    return selected


def add_recipient(email: str) -> bool:
    email = (email or "").strip().lower()
    if not valid_email(email):
        return False
    data = load()
    if email not in data["recipients_known"]:
        data["recipients_known"].append(email)
        save(data)
    return True


def remove_recipient(email: str) -> None:
    data = load()
    data["recipients_known"] = [e for e in data["recipients_known"] if e != email]
    data["recipients_default"] = [e for e in data["recipients_default"] if e != email]
    save(data)


def meetings() -> list[dict]:
    return load()["meetings"]


def add_meeting(title: str, attendees: list[str]) -> dict:
    data = load()
    m = {
        "id": uuid.uuid4().hex[:10],
        "title": title.strip(),
        "attendees": attendees,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    data["meetings"] = [m] + data["meetings"][: MAX_MEETINGS - 1]
    save(data)
    return m


def delete_meeting(meeting_id: str) -> None:
    data = load()
    data["meetings"] = [m for m in data["meetings"] if m.get("id") != meeting_id]
    save(data)


# ---------------------------------------------------------------- 오디오 기기 (미팅 형태별 마지막 선택)

MODES = ("online", "inperson")  # 비대면 / 대면


def audio_choice(mode: str = "online") -> dict:
    """{"input": {"uid", "name"}, "output": {"uid", "name"}} — 미팅 형태별로 따로 기억한다."""
    data = load()
    by_mode = data.get("audio_modes") or {}
    if mode in by_mode:
        return by_mode[mode] or {}
    return (data.get("audio") or {}) if mode == "online" else {}  # 예전 저장 형식


def set_audio_choice(kind: str, uid: str, name: str, mode: str = "online") -> None:
    if kind not in ("input", "output") or not uid or mode not in MODES:
        return
    data = load()
    modes = data.setdefault("audio_modes", {})
    if mode not in modes:
        modes[mode] = dict(data.get("audio") or {}) if mode == "online" else {}
    modes[mode][kind] = {"uid": uid, "name": name}
    save(data)


def last_mode() -> str:
    m = load().get("last_mode")
    return m if m in MODES else "online"


def set_last_mode(mode: str) -> None:
    if mode in MODES:
        data = load()
        data["last_mode"] = mode
        save(data)
