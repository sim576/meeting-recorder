"""macOS 알림. NSUserNotification은 최신 macOS에서 불안정해서 osascript를 쓴다."""

from __future__ import annotations

import logging
import subprocess

log = logging.getLogger(__name__)


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def notify(title: str, message: str, subtitle: str = "") -> None:
    script = f'display notification "{_esc(message)}" with title "{_esc(title)}"'
    if subtitle:
        script += f' subtitle "{_esc(subtitle)}"'
    try:
        subprocess.Popen(["osascript", "-e", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:  # 알림 실패는 동작에 영향 없음
        log.exception("notification failed")
