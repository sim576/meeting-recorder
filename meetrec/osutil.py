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
