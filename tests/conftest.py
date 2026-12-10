"""맥 전용 기능(Core Audio 탭·EventKit·오디오 기기 도구) 테스트는 윈도우에서 건너뛴다."""

import sys

collect_ignore = []
if sys.platform != "darwin":
    collect_ignore += ["test_audiodev.py", "test_maccal.py", "test_taprecorder.py"]
