"""py2app 빌드 설정. install.sh가 별칭 모드(-A)로 빌드한다.

별칭 모드는 소스를 복사하지 않고 참조만 하는 가벼운 .app을 만든다.
.app 형태여야 macOS가 마이크 권한을 이 앱 이름으로 안정적으로 관리한다.
"""

from setuptools import setup

OPTIONS = {
    "argv_emulation": False,
    "iconfile": "resources/AppIcon.icns",  # install.sh가 meetrec/appicon.py로 그려서 만든다
    "plist": {
        "CFBundleName": "MeetingRecorder",
        "CFBundleDisplayName": "미팅 녹취",
        "CFBundleIdentifier": "com.picky.meetingrecorder",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1.0.0",
        "LSUIElement": False,  # Dock에도 아이콘 표시 (클릭 = 녹음 시작/종료)
        # 로그인 시 자동 실행돼도 한글(UTF-8)을 다루도록
        "LSEnvironment": {"LANG": "en_US.UTF-8", "LC_CTYPE": "en_US.UTF-8", "PYTHONUTF8": "1"},
        "NSMicrophoneUsageDescription": "미팅을 녹음하기 위해 마이크(통합 오디오 기기)를 사용합니다.",
    },
}

setup(
    app=["app.py"],
    name="MeetingRecorder",
    options={"py2app": OPTIONS},
)
