"""윈도우: 지금 마이크를 쓰는 앱 (화상회의 중인지 판단용).

윈도우 '개인 정보 → 마이크' 기록(레지스트리 CapabilityAccessManager)에서 LastUsedTimeStop이 0인 앱 = 지금 사용 중.
callmode.detect()가 읽는 형식({"pid", "bundle"})으로 돌려준다 — 맥 번들 ID와 같은 이름을 붙여 같은 판단을 쓴다.
"""

from __future__ import annotations

import logging

from .osutil import IS_WINDOWS

log = logging.getLogger(__name__)

_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"

# 실행 파일 이름 → callmode.CALL_APPS의 이름표
EXE_BUNDLE = {
    "chrome.exe": "com.google.Chrome",
    "msedge.exe": "com.microsoft.edgemac",
    "whale.exe": "com.naver.Whale",
    "firefox.exe": "org.mozilla.firefox",
    "brave.exe": "com.brave.Browser",
    "ms-teams.exe": "com.microsoft.teams",
    "teams.exe": "com.microsoft.teams",
    "zoom.exe": "us.zoom",
    "slack.exe": "com.tinyspeck.slackmacgap",
    "kakaotalk.exe": "com.kakao.KakaoTalkMac",
    "webexhost.exe": "com.cisco.webex",
    "ciscocollabhost.exe": "com.cisco.webex",
    "atmgr.exe": "com.cisco.webex",
}
# 스토어 앱(패키지) 이름 앞부분 → 이름표
PACKAGE_BUNDLE = {
    "msteams": "com.microsoft.teams",
    "microsoftteams": "com.microsoft.teams",
    "zoom": "us.zoom",
}


def bundle_for_exe_key(key_name: str) -> str:
    """'C:#Program Files#Google#Chrome#Application#chrome.exe' → 'com.google.Chrome'."""
    exe = key_name.replace("\\", "#").split("#")[-1].lower()
    return EXE_BUNDLE.get(exe, exe)


def bundle_for_package(name: str) -> str:
    low = name.lower()
    for prefix, bundle in PACKAGE_BUNDLE.items():
        if low.startswith(prefix):
            return bundle
    return low


def _in_use(key) -> bool:
    import winreg

    try:
        stop, _ = winreg.QueryValueEx(key, "LastUsedTimeStop")
        start, _ = winreg.QueryValueEx(key, "LastUsedTimeStart")
    except OSError:
        return False
    return int(stop) == 0 and int(start) > 0


def mic_users() -> list[dict] | None:
    """지금 마이크를 쓰는 앱들 [{"pid": None, "bundle": ..., "exe": ...}]. 확인할 수 없으면 None."""
    if not IS_WINDOWS:
        return None
    import winreg

    users: list[dict] = []
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, _KEY)
    except OSError:
        return None
    try:
        i = 0
        while True:
            try:
                name = winreg.EnumKey(root, i)
            except OSError:
                break
            i += 1
            with winreg.OpenKey(root, name) as sub:
                if name == "NonPackaged":
                    j = 0
                    while True:
                        try:
                            app = winreg.EnumKey(sub, j)
                        except OSError:
                            break
                        j += 1
                        with winreg.OpenKey(sub, app) as k:
                            if _in_use(k):
                                users.append({"pid": None, "bundle": bundle_for_exe_key(app), "exe": app})
                elif _in_use(sub):
                    users.append({"pid": None, "bundle": bundle_for_package(name), "exe": name})
    finally:
        winreg.CloseKey(root)
    return users
