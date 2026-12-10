"""맥·윈도우 차이를 한곳에: 운영체제 구분, 파일·링크 열기, 화면에 쓰는 컴퓨터 이름."""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

# 화면·알림에 쓰는 이름 ("내 맥 폴더" / "내 PC 폴더")
COMPUTER = "PC" if IS_WINDOWS else "맥"


def documents_dir() -> Path:
    """'문서' 폴더. 윈도우는 OneDrive로 옮겨져 있을 수 있어 시스템에 묻는다."""
    if IS_WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

            fid = GUID()  # FOLDERID_Documents
            ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"), ctypes.byref(fid))
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
                path = out.value
                ctypes.windll.ole32.CoTaskMemFree(out)
                if path:
                    return Path(path)
        except Exception:
            pass
    return Path.home() / "Documents"


def open_path(path: str | Path) -> None:
    """파일·폴더를 기본 앱(Finder/탐색기, 메모장 등)으로 연다."""
    if IS_WINDOWS:
        os.startfile(str(path))  # noqa: S606 (사용자 폴더 안의 경로만 넘긴다)
    else:
        subprocess.run(["open", str(path)], check=False)


def open_text(path: str | Path) -> None:
    """설정 파일처럼 글자로 열어야 하는 파일."""
    if IS_WINDOWS:
        subprocess.Popen(["notepad.exe", str(path)])
    else:
        subprocess.run(["open", "-t", str(path)], check=False)


def open_url(url: str) -> None:
    if IS_WINDOWS:
        webbrowser.open(url)
    else:
        subprocess.run(["open", url], check=False)
