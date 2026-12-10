"""윈도우 전역 단축키 (RegisterHotKey). 등록한 조합이 눌렸을 때만 알림이 온다 — 키 입력을 감시하지 않는다.

콜백은 단축키 전용 스레드에서 호출된다 (앱이 받아서 자기 스레드로 넘긴다).
"""

from __future__ import annotations

import logging
import threading
from typing import Callable

log = logging.getLogger(__name__)

_MODS = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
_MOD_LABEL = [(0x2, "Ctrl"), (0x1, "Alt"), (0x4, "Shift"), (0x8, "Win")]
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


def parse(combo: str) -> tuple[int, int, str]:
    """'ctrl+alt+shift+r' → (수정키, 가상 키 코드, 'Ctrl+Alt+Shift+R')."""
    mods, vk, key_label = 0, 0, ""
    for part in [p.strip().lower() for p in combo.split("+") if p.strip()]:
        if part in _MODS:
            mods |= _MODS[part]
        elif len(part) == 1 and part.isalnum():
            vk, key_label = ord(part.upper()), part.upper()
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 12:
            vk, key_label = 0x70 + int(part[1:]) - 1, part.upper()
        elif part == "space":
            vk, key_label = 0x20, "Space"
        else:
            raise ValueError(f"알 수 없는 키: {part}")
    if not mods or not vk:
        raise ValueError(f"단축키는 수정키(ctrl·alt·shift)와 키 하나가 필요해요: {combo}")
    label = "+".join([n for m, n in _MOD_LABEL if mods & m] + [key_label])
    return mods, vk, label


class GlobalHotKey:
    def __init__(self, combo: str, callback: Callable[[], None]):
        self.mods, self.vk, self.label = parse(combo)
        self.callback = callback
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._ready = threading.Event()
        self._error = ""

    def register(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="hotkey", daemon=True)
        self._thread.start()
        self._ready.wait(5)
        if self._error:
            raise RuntimeError(self._error)

    def _loop(self) -> None:
        import ctypes
        from ctypes import wintypes

        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        if not user32.RegisterHotKey(None, 1, self.mods | MOD_NOREPEAT, self.vk):
            self._error = f"{self.label}는 다른 앱이 이미 쓰고 있어요"
            self._ready.set()
            return
        self._ready.set()
        log.info("전역 단축키 등록: %s", self.label)
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    try:
                        self.callback()
                    except Exception:
                        log.exception("단축키 처리 실패")
        finally:
            user32.UnregisterHotKey(None, 1)

    def unregister(self) -> None:
        if self._thread_id:
            import ctypes

            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
