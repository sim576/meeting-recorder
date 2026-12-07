"""미팅 형태 자동 판단: 화상회의 앱이 마이크를 쓰면 비대면, 아니면 대면."""

from __future__ import annotations

from meetrec.callmode import detect


def test_no_call_is_inperson():
    assert detect([])[0] == "inperson"
    assert detect(None)[0] == "inperson"  # 확인할 수 없으면 기본값(대면)


def test_google_meet_in_chrome_is_online():
    mode, why = detect([{"pid": 10, "bundle": "com.google.Chrome.helper"}])
    assert mode == "online" and "Google Meet (Chrome)" in why


def test_teams_and_meet_pwa_are_online():
    assert detect([{"pid": 11, "bundle": "com.microsoft.teams2"}])[0] == "online"
    assert detect([{"pid": 12, "bundle": "com.google.Chrome.app.kjgfgldnnfoeklkmfkjfagphfepbbdan"}])[0] == "online"
    assert detect([{"pid": 13, "bundle": "com.apple.WebKit.GPU"}])[0] == "online"  # Safari로 Meet


def test_other_mic_apps_and_own_process_ignored():
    # 녹음 앱 자신, 음성 받아쓰기 등 화상회의가 아닌 앱은 대면 판단에 영향 없음
    assert detect([{"pid": 99, "bundle": "com.google.Chrome.helper"}], own_pids={99})[0] == "inperson"
    assert detect([{"pid": 20, "bundle": "com.apple.SpeechRecognitionCore"}])[0] == "inperson"
    assert detect([{"pid": 21, "bundle": "org.python.python"}])[0] == "inperson"


def test_call_apps_and_short_reason():
    from meetrec.callmode import call_apps, short_reason

    users = [{"pid": 10, "bundle": "com.google.Chrome.helper"}, {"pid": 11, "bundle": "us.zoom.xos"},
             {"pid": 12, "bundle": "com.google.Chrome.helper.renderer"}]
    assert call_apps(users) == ["Google Meet (Chrome)", "Zoom"]  # 같은 앱은 한 번만
    assert call_apps(None) is None
    # 녹음 중: 우리 앱과 녹음 도우미(자식 프로세스)는 빼고 판단
    assert call_apps([{"pid": 50, "bundle": ""}], own_pids={50}) == []
    assert short_reason(users) == "Google Meet, Zoom 켜짐"
    assert short_reason([]) == "화상회의 없음"
    assert short_reason(None) == "확인 불가"
