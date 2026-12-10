"""build/icon.ico 만들기 (실행 파일·설치 파일 아이콘)."""

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from meetrec import winicon  # noqa: E402

os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
winicon.save_ico(os.path.join(ROOT, "build", "icon.ico"))
print("build/icon.ico")
