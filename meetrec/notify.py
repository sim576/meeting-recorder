"""알림. 맥은 osascript(NSUserNotification은 최신 macOS에서 불안정), 윈도우는 트레이 아이콘 알림."""

from __future__ import annotations

import logging
import subprocess
from typing import Callable

from .i18n import tr, tr_title
from .osutil import IS_WINDOWS

log = logging.getLogger(__name__)

# 윈도우: 앱이 트레이 아이콘을 만든 뒤 set_handler로 알림 함수를 넘긴다 (title, message).
_handler: Callable[[str, str], None] | None = None


def set_handler(fn: Callable[[str, str], None] | None) -> None:
    global _handler
    _handler = fn


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def notify(title: str, message: str, subtitle: str = "") -> None:
    title, message, subtitle = tr_title(title), tr(message), tr(subtitle)
    if IS_WINDOWS or _handler is not None:
        if _handler is None:
            log.info("알림(표시 안 됨): %s — %s", title, message)
            return
        try:
            _handler(title, f"{subtitle} — {message}" if subtitle else message)
        except Exception:  # 알림 실패는 동작에 영향 없음
            log.exception("notification failed")
        return
    script = f'display notification "{_esc(message)}" with title "{_esc(title)}"'
    if subtitle:
        script += f' subtitle "{_esc(subtitle)}"'
    try:
        subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:  # 알림 실패는 동작에 영향 없음
        log.exception("notification failed")
