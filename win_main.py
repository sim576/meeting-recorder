"""윈도우 앱 진입점. PyInstaller가 MeetingRecorder.exe로 묶는다.

MeetingRecorder.exe                    → 트레이 앱 (콘솔 창)
MeetingRecorder.exe --background       → 윈도우를 켤 때 자동 실행 (창 없이 트레이에서 시작)
MeetingRecorder.exe --transcribe-worker <wav> <out.json> <opts.json>  → 전사 전용 프로세스 (앱이 실행)
MeetingRecorder.exe --selftest <out.json> [--model <repo>] [--ui]    → 설치본 점검
"""

from __future__ import annotations

import os
import sys


def _fix_streams() -> None:
    # 창 앱(콘솔 없음)은 stdout/stderr가 없다 → 라이브러리가 진행 표시를 쓰다 멈추지 않게
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def main() -> int:
    _fix_streams()
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    args = sys.argv[1:]
    if args[:1] == ["--transcribe-worker"]:
        from meetrec import transcribe_worker_fw

        sys.argv = [sys.argv[0], *args[1:]]
        return transcribe_worker_fw.main()
    if "--selftest" in args:
        from meetrec import winselftest

        return winselftest.main(args)
    from meetrec import winapp

    return winapp.main(args)


if __name__ == "__main__":
    sys.exit(main())
