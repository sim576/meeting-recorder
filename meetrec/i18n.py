"""화면 언어 (한국어·영어).

코드 안의 문구는 한국어 그대로 두고, 화면으로 나가는 곳(알림·대화상자·메뉴·콘솔 상태)에서만 tr()로 바꾼다.
그래서 이미 저장해 둔 문구(경고, 실패 이유 등)도 언어를 바꾸면 바로 따라 바뀐다.
콘솔 화면(console.html)에 직접 적힌 문구는 그 파일의 EN 표가 맡는다.

메일·전사문 파일의 내용은 바꾸지 않는다 (받는 사람과 라벨 정리가 한국어 제목 형식을 쓴다).
"""

from __future__ import annotations

import re

LANGS = ("ko", "en")
_lang = "ko"
_HANGUL = re.compile(r"[가-힣]")

# 한국어 → 영어. 왼쪽의 {}는 그대로 넣을 값, {t}는 그 값도 번역할 자리. 오른쪽의 {0}, {1}은 왼쪽 자리의 순서.
# 자리가 있는 문구는 위에서부터 맞춰 보므로 더 구체적인 것을 먼저 적는다.
EN: dict[str, str] = {
    # ---- 메뉴
    "미팅 녹취": "Meeting Recorder",
    "콘솔 열기…": "Open Meeting Recorder…",
    "콘솔 열기": "Open Meeting Recorder",
    "녹음 시작": "Start recording",
    "녹음 종료": "Stop recording",
    "녹음 시작  ({})": "Start recording  ({0})",
    "녹음 종료  ({})": "Stop recording  ({0})",
    "녹음 시작 ({})": "Start recording ({0})",
    "녹음 종료 ({})": "Stop recording ({0})",
    "녹음 시작/종료": "Start/stop recording",
    "대기 중": "Idle",
    "처리 대기 없음": "Nothing in the queue",
    "처리 대기 {}건, 재시도 대기 {}건": "{0} in the queue, {1} waiting to retry",
    "처리 대기 {}건": "{0} in the queue",
    "녹음 중: 일정 확인 중…": "Recording: checking your calendar…",
    "녹음 중: {}": "Recording: {0}",
    "처리 중: {} ({t})": "Processing: {0} ({1})",
    "실패한 작업 지금 다시 시도": "Retry failed items now",
    "Google 계정 연결…": "Connect Google account…",
    "Google 계정 다시 연결…": "Reconnect Google account…",
    "설정 파일 열기…": "Open settings file…",
    "설정 파일 열기": "Open settings file",
    "작업 폴더 열기": "Open work folder",
    "로그 보기": "View log",
    "종료": "Quit",
    "미팅 녹취 종료": "Quit Meeting Recorder",
    "미팅 녹취 — 녹음 중 {}": "Meeting Recorder — recording {0}",
    "미팅 녹취 — 재시도 대기 {}건": "Meeting Recorder — {0} waiting to retry",

    # ---- 콘솔: 상태
    "불러오는 중…": "Loading…",
    "일정 확인 중…": "Checking your calendar…",
    "Google 계정을 다시 연결해 주세요": "Please reconnect your Google account",
    "일정을 불러오지 못했어요": "Couldn't load your calendar",
    "녹음 중": "Recording",
    "미팅명 입력 대기": "Waiting for a name",
    "미팅 이름 확인 중": "Waiting for a name",
    "처리 중": "Processing",
    "준비 중": "Preparing",
    "전사 중": "Transcribing",
    "저장·발송 중": "Saving & sending",
    "정리 중": "Finishing up",
    "받아쓰기 모델 내려받는 중": "Downloading the transcription model",
    "자동 재시도 멈춤": "Stopped retrying",
    "대기 (노트북 닫힘)": "Paused (lid closed)",
    "재시도 대기 ({}회째)": "Waiting to retry (#{0})",
    "처리 대기": "In the queue",
    "발송 완료 ({}통)": "Sent ({0} emails)",
    "발송 완료": "Sent",
    "저장 완료": "Saved",
    "내 맥 폴더": "Folder on this Mac",
    "내 PC 폴더": "Folder on this PC",
    "(미팅 확인 중)": "(Checking the meeting)",
    "(미팅명 미정)": "(Untitled)",
    "(제목 없음)": "(No title)",
    "캘린더 일정": "Calendar event",
    "콘솔에서 만든 미팅": "Added by hand",
    "직접 입력": "Type a name",
    "확인 중": "Checking",
    "오늘 {}": "Today {0}",
    "어제 {}": "Yest. {0}",
    "화면이 꺼진 상태에서 앱이 시작돼 처리를 멈췄어요": "Paused: the app started while the display was off",
    "노트북을 닫아 처리를 멈췄어요": "Paused: the lid was closed",

    # ---- 콘솔: 미팅 형태·기기
    "Slack 허들": "Slack huddle",
    "카카오톡 통화": "KakaoTalk call",
    "화상회의 여부를 확인할 수 없어 대면으로 골랐어요": "Can't tell if you're on a video call, so In person is selected",
    "{t}이(가) 마이크를 쓰고 있어 비대면으로 골랐어요": "{0} is using the mic, so Online is selected",
    "화상회의(Google Meet·Teams·Zoom)가 켜져 있지 않아 대면으로 골랐어요":
        "No video call (Google Meet, Teams, Zoom) is running, so In person is selected",
    "확인 불가": "can't tell",
    "{t} 켜짐": "{0} is on",
    "화상회의 없음": "no video call",
    "마이크": "mic",
    "듣는 기기": "output device",
    "지난번 기기({})가 연결돼 있지 않아 {}를 써요": "Your last device ({0}) isn't connected, so {1} is used",
    "지난번 {t}({})가 연결돼 있지 않아 {}를 써요": "Your last {0} ({1}) isn't connected, so {2} is used",

    # ---- 콘솔: 짧은 안내
    "고른 미팅을 찾지 못했어요. 다시 골라 주세요.": "Couldn't find that meeting. Please pick it again.",
    "'{}' 미팅을 만들었어요": "Added '{0}'",
    "녹음 중에는 바뀌지 않아요. 다음 녹음부터 이 기기를 써요.": "This device will be used from the next recording.",
    "녹음 중에는 바뀌지 않아요. 다음 녹음부터 이 마이크를 써요.": "This mic will be used from the next recording.",
    "{} 그룹 저장 ({}명)": "Saved group {0} ({1} people)",
    "'#채널이름' 뒤에 메일 주소들을 붙여 넣어 주세요": "Paste email addresses after '#channel-name'",
    "메일 주소 형식이 아니에요": "That's not a valid email address",
    "받는 메일은 하나 이상 골라야 해요": "Keep at least one recipient selected",
    "외부 미팅 전사문을 {}에도 보내요": "External meeting transcripts will also go to {0}",
    "팀 계정 발송을 껐어요": "Team account sending is off",
    "시스템 설정에서 '미팅 녹취'의 캘린더 접근을 '전체 접근'으로 켜 주세요.":
        "In System Settings, set calendar access for '미팅 녹취' (Meeting Recorder) to Full Access.",
    "파일을 읽을 수 없어요. 받은 Google 연결 파일(.json)을 골라 주세요.":
        "Couldn't read that file. Choose the Google connection file (.json) you were sent.",
    "Google 연결 파일이 아니에요. '데스크톱 앱'용 파일을 골라 주세요.":
        "That's not a Google connection file. Choose the one for a 'Desktop app'.",

    # ---- 녹음 경고·알림
    "녹음에 소리가 들어오지 않고 있어요. 녹음을 종료하고 다시 시작해 주세요.":
        "No sound is being recorded. Please stop and start the recording again.",
    "녹음이 잠깐 끊겨 다시 연결했어요. 녹음은 계속됩니다.": "The recording dropped for a moment and reconnected. It's still going.",
    "녹음 기기 연결이 끊겼어요. 녹음을 종료하고 다시 시작해 주세요.":
        "The recording device disconnected. Please stop and start the recording again.",
    "마이크에 연결하지 못하고 있어요. 마이크 연결을 확인해 주세요.": "Can't connect to the mic. Please check that it's plugged in.",
    "마이크 소리가 전혀 들어오지 않아요. 윈도우 설정 → 개인 정보 및 보안 → 마이크에서 "
    "'마이크 액세스'와 '데스크톱 앱이 마이크에 액세스하도록 허용'을 켜 주세요.":
        "No sound from the mic. In Windows Settings → Privacy & security → Microphone, turn on "
        "'Microphone access' and 'Let desktop apps access your microphone'.",
    "소리 출력이 바뀌어 상대방 소리가 녹음되지 않고 있어요 ({t})":
        "The sound output changed, so the other side isn't being recorded ({0})",
    "소리 출력을 {}(으)로 바꿨어요. 녹음은 계속됩니다. 볼륨은 콘솔에서 조절하세요.":
        "Switched the sound output to {0}. Still recording. Adjust the volume in the app window.",
    "단축키를 등록하지 못했습니다: {t}. 메뉴바 아이콘으로 녹음하세요.":
        "Couldn't set the shortcut: {0}. Use the menu bar icon to record.",
    "단축키를 등록하지 못했어요 ({t}). 트레이 아이콘이나 콘솔에서 녹음하세요.":
        "Couldn't set the shortcut ({0}). Record from the tray icon or the app window.",
    "처리를 기다리는 녹음이 {}건 있어요. Dock의 🎙를 눌러 앱을 열면 이어서 처리합니다.":
        "{0} recording(s) are waiting. Click 🎙 in the Dock to continue.",
    "SwitchAudioSource가 없어 출력 기기를 자동 전환하지 못했습니다 (brew install switchaudio-osx).":
        "Couldn't switch the output device: SwitchAudioSource is missing (brew install switchaudio-osx).",
    "출력 기기 '{}'로 전환하지 못했습니다. 상대방 소리가 녹음되지 않을 수 있어요.":
        "Couldn't switch the output to '{0}'. The other side may not be recorded.",
    "{t} 상대방 소리가 녹음되지 않을 수 있어요.": "{0} The other side may not be recorded.",
    "캘린더를 확인하지 못했습니다: {}": "Couldn't check your calendar: {0}",
    "캘린더를 확인하지 못했어요: {}": "Couldn't check your calendar: {0}",
    "녹음을 취소하고 파일을 지웠습니다.": "Recording canceled and deleted.",
    "녹음 저장 중 오류: {t}": "Couldn't save the recording: {0}",
    "{}초 미만 녹음이라 저장하지 않고 지웠어요.": "Shorter than {0} seconds, so the recording was deleted.",
    "{t} — {} ({}) 전사 후 메일로 보냅니다.": "{0} — {1} ({2}) will be transcribed and emailed.",
    "{} ({}) 전사 후 메일로 보냅니다.": "{0} ({1}) will be transcribed and emailed.",
    "{t} — {} ({}) 전사 후 보내요.": "{0} — {1} ({2}) will be transcribed and sent.",
    "{} ({}) 전사 후 보내요.": "{0} ({1}) will be transcribed and sent.",
    "노트북을 닫아 녹음을 종료했어요": "Stopped because the lid was closed",
    "앱을 종료해 녹음을 저장했어요": "Saved because the app was closed",
    "대기 중인 작업을 다시 시도합니다.": "Retrying waiting items.",
    "이미 실행 중입니다. 메뉴바의 🎙 아이콘을 확인하세요.": "Already running. Look for 🎙 in the menu bar.",

    # ---- 처리 결과 알림
    "콘솔에서 'Google 계정 연결'을 눌러 주세요. 연결되면 이어서 발송합니다.":
        "Reconnect Google in the app window. Sending continues once connected.",
    "Google 계정 연결 필요": "Google account needed",
    "미팅 녹취 처리 실패": "Couldn't process the recording",
    "{}: 자동 재시도를 멈췄어요. 파일은 보관 중이며, 콘솔을 열거나 '다시 시도'를 누르면 이어서 처리합니다.":
        "{0}: stopped retrying. The file is safe. Open the app window or press Retry to continue.",
    "{}: 전사문을 보관 폴더에 저장하지 못했어요. '문서' 폴더에 저장할 수 있는지 확인해 주세요.":
        "{0}: couldn't save the transcript. Check that the Documents folder is writable.",
    "{}: 전사문을 보관 폴더에 저장하지 못했어요. "
    "시스템 설정 → 개인정보 보호 및 보안 → 파일 및 폴더에서 '문서' 접근을 허용해 주세요.":
        "{0}: couldn't save the transcript. Allow access to Documents in "
        "System Settings → Privacy & Security → Files and Folders.",
    "미팅 녹취 발송 완료": "Transcript sent",
    "{} ({}통) — 메일함을 확인하세요.": "{0} ({1} emails) — check your inbox.",
    "{} — 메일함을 확인하세요.": "{0} — check your inbox.",
    "미팅 녹취 저장 완료": "Transcript saved",
    "{} — 문서 > 미팅녹취 폴더에 전사문을 저장했어요.": "{0} — saved in Documents > 미팅녹취.",

    # ---- 대화상자
    "확인": "OK",
    "취소": "Cancel",
    "미팅명을 입력하세요": "Name this meeting",
    "지금 진행 중인 캘린더 일정이 없습니다. 녹음은 이미 시작됐어요.": "Nothing is on your calendar right now. Recording has already started.",
    "캘린더에 일정이 없어요. 미팅 이름을 입력해 주세요.": "Nothing is on your calendar right now. Name this meeting.",
    "미팅 {}:{}": "Meeting {0}:{1}",
    "녹음 취소": "Cancel recording",
    "어떤 미팅을 녹음하나요?": "Which meeting are you recording?",
    "지금 진행 중인 일정이 여러 개입니다.": "Several events are happening now.",
    "선택": "Select",
    "{}  (참석자 {}명)": "{0}  ({1} attendees)",
    "콘솔을 열 수 없습니다": "Couldn't open the app window",
    "마이크 권한이 꺼져 있습니다": "Microphone access is off",
    "시스템 설정 → 개인정보 보호 및 보안 → 마이크에서 '미팅 녹취(MeetingRecorder)'를 켜 주세요.":
        "Turn on '미팅 녹취 (MeetingRecorder)' in System Settings → Privacy & Security → Microphone.",
    "설정 열기": "Open Settings",
    "녹음을 시작할 수 없습니다": "Can't start recording",
    "녹음을 시작할 수 없어요: {t}": "Can't start recording: {0}",
    "녹음을 시작할 수 없어요": "Can't start recording",
    "녹음용 오디오 기기를 준비하지 못했습니다": "Couldn't set up the recording device",
    "{t}\n\ndocs/1_BlackHole_설정.md를 확인해 주세요.": "{0}\n\nSee docs/1_BlackHole_설정.md.",
    "{t}\n\nBlackHole이 설치돼 있는지 확인해 주세요 (docs/1_BlackHole_설정.md).":
        "{0}\n\nCheck that BlackHole is installed (docs/1_BlackHole_설정.md).",
    "Google Cloud에서 받은 OAuth 클라이언트 JSON 파일을 선택하세요": "Choose the Google connection file (.json) you were sent",
    "Google 연결 파일 (*.json)": "Google connection file (*.json)",
    "파일을 읽을 수 없습니다": "Couldn't read that file",
    "Google Cloud 콘솔에서 받은 JSON 파일을 선택해 주세요.": "Choose the Google connection file (.json) you were sent.",
    "OAuth 클라이언트 유형이 다릅니다": "That's a different type of file",
    "애플리케이션 유형을 '데스크톱 앱'으로 만든 OAuth 클라이언트의 JSON 파일이 필요합니다.":
        "You need the JSON file of an OAuth client made as a 'Desktop app'.",
    "Google 계정 다시 연결": "Reconnect Google account",
    "기존 연결을 지우고 다시 승인할까요?": "Remove the current connection and sign in again?",
    "다시 연결": "Reconnect",
    "브라우저에서 Google 계정을 선택하고 권한을 허용해 주세요.": "Choose your Google account in the browser and allow access.",
    "브라우저에서 Google 계정을 고르고 권한을 허용해 주세요.": "Choose your Google account in the browser and allow access.",
    "Google 계정 연결 완료": "Google account connected",
    "Google 계정 연결 실패": "Couldn't connect Google",
    "녹음 중입니다": "Recording in progress",
    "녹음을 저장하고 종료할까요? 다음 실행 때 이어서 처리합니다.": "Save the recording and quit? It will be processed next time you open the app.",
    "저장 후 종료": "Save and quit",

    # ---- 오류 이유
    "입력 기기 '{}'를 찾을 수 없습니다. 현재 입력 기기: {}": "Can't find the input device '{0}'. Available: {1}",
    "채널 수가 바뀌었습니다 ({} → {})": "The number of channels changed ({0} → {1})",
    "오디오 도우미(meetrec-audiodev)가 설치되지 않았습니다. 설치 스크립트를 다시 실행해 주세요.":
        "The audio helper (meetrec-audiodev) is missing. Please reinstall the app.",
    "오디오 도우미(meetrec-audiodev)가 설치되지 않았습니다. ./install.sh를 다시 실행해 주세요.":
        "The audio helper (meetrec-audiodev) is missing. Please run ./install.sh again.",
    "녹음 도우미가 시작되지 않았습니다.": "The recording helper didn't start.",
    "오디오 도우미가 응답하지 않습니다.": "The audio helper isn't responding.",
    "오디오 도우미 오류: {}": "Audio helper error: {0}",
    "알 수 없는 오류": "Unknown error",
    "마이크를 찾지 못했어요. 마이크가 연결돼 있는지 확인해 주세요.": "No mic found. Please check that one is connected.",
    "녹음 파일이 없습니다: {}": "The recording file is missing: {0}",
    "첨부 용량 초과 ({}MB)": "The attachment is too big ({0}MB)",
    "{}/{}번 메일의 발송·라벨을 확인하지 못했습니다": "Couldn't confirm email {0}/{1} was sent and labeled",
    "오디오 변환 실패: {}": "Audio conversion failed: {0}",
    "길이를 알 수 없습니다: {}": "Can't read the length: {0}",
    "오디오를 첨부 한도 이하로 나누지 못했습니다": "Couldn't split the audio below the attachment limit",
    "전사 실패 (code {}): {}": "Transcription failed (code {0}): {1}",
    "Google 계정 연결이 필요합니다": "A Google account is needed",
    "OAuth 클라이언트 파일이 없습니다: {}": "The Google connection file is missing: {0}",
    "승인이 완료되지 않았습니다": "Access wasn't granted",
    "연결이 완료되었습니다. 이 창을 닫아도 됩니다.": "Connected. You can close this window.",
    "알 수 없는 키: {}": "Unknown key: {0}",
    "단축키는 수정키(ctrl/alt/cmd/shift) 하나 이상과 일반 키 하나가 필요합니다":
        "A shortcut needs at least one of ctrl/alt/cmd/shift plus one other key",
    "단축키는 수정키(ctrl·alt·shift)와 키 하나가 필요해요: {}": "A shortcut needs ctrl, alt or shift plus one other key: {0}",
    "InstallEventHandler 실패 ({})": "InstallEventHandler failed ({0})",
    "단축키 등록 실패 ({}) — 다른 앱이 같은 조합을 쓰고 있을 수 있습니다":
        "Couldn't set the shortcut ({0}). Another app may be using it",
    "{}는 다른 앱이 이미 쓰고 있어요": "{0} is already used by another app",
}


def _compile() -> list[tuple[re.Pattern, list[bool], str]]:
    out = []
    for ko, en in EN.items():
        if "{" not in ko:
            continue
        parts = re.split(r"(\{t?\})", ko)
        slots = [p == "{t}" for p in parts[1::2]]
        # {}는 길게 잡는다: 미팅명에 괄호가 있어도 '처리 중: 회의 (2차) (전사 중)'의 마지막 괄호가 단계가 되도록
        pattern = "".join({"{}": "(.+)", "{t}": "(.+?)"}.get(p, re.escape(p)) for p in parts)
        out.append((re.compile(f"^{pattern}$", re.S), slots, en))
    return out


_PATTERNS = _compile()


def lang() -> str:
    return _lang


def set_lang(code: str | None) -> str:
    """화면 언어를 정한다. 모르는 값이면 한국어."""
    global _lang
    _lang = code if code in LANGS else "ko"
    return _lang


def tr(text: str) -> str:
    """지금 화면 언어로 바꾼 문구. 표에 없으면(미팅명, 메일 주소 등) 그대로."""
    if _lang == "ko" or not text or not _HANGUL.search(text):
        return text
    if text in EN:
        return EN[text]
    for pattern, slots, en in _PATTERNS:
        m = pattern.match(text)
        if m:
            values = [tr(v) if translate else v for v, translate in zip(m.groups(), slots)]
            return re.sub(r"\{(\d)\}", lambda s: values[int(s.group(1))], en)
    return text


def tr_name(text: str) -> str:
    """미팅명 자리: '(제목 없음)'처럼 앱이 넣은 말만 바꾸고 사람이 지은 이름은 건드리지 않는다."""
    fixed = text.startswith("(") or text.endswith("…")
    return EN.get(text, text) if _lang != "ko" and fixed else text


def tr_title(text: str) -> str:
    """알림 제목. '녹음 종료'는 메뉴에서는 누르는 말, 알림에서는 끝났다는 말이라 따로 옮긴다."""
    return "Recording stopped" if _lang == "en" and text == "녹음 종료" else tr(text)


def tr_error(text: str) -> str:
    """'RuntimeError: 이유' 형식의 실패 기록에서 이유만 바꾼다."""
    kind, sep, reason = text.partition(": ")
    return f"{kind}{sep}{tr(reason)}" if sep and kind.isidentifier() else tr(text)


def localize_state(state: dict) -> dict:
    """콘솔로 보내는 상태에서 앱이 만든 문구를 화면 언어로 바꾼다 (맥·윈도우 공통). 이름·주소·경로는 그대로."""
    state["lang"] = _lang
    if _lang == "ko":
        return state
    for key in ("warning", "toast", "mode_reason", "mode_hint"):
        if state.get(key):
            state[key] = tr(state[key])
    head, sep, tail = (state.get("processing") or "").rpartition(" · ")  # '미팅명 · 전사 중', '멈춘 이유 · 처리 대기 2건'
    if sep:
        head = tr(head) if tail.startswith("처리 대기") else tr_name(head)
        state["processing"] = f"{head}{sep}{tr(tail)}"
    state["audio"]["notes"] = [tr(n) for n in state["audio"].get("notes") or []]
    meetings = state["meetings"]
    meetings["events_note"] = tr(meetings.get("events_note") or "")
    for m in meetings["events"]:
        m["title"] = tr_name(m["title"])
    rec = state.get("recording")
    if rec:
        rec["title"] = tr_name(rec["title"])
        rec["source_label"] = tr(rec["source_label"])
        rec["mode_detected"] = ", ".join(tr(a) for a in rec["mode_detected"].split(", "))
    for job in state["jobs"]:
        job["when"], job["status"] = tr(job["when"]), tr(job["status"])
        job["title"], job["error"] = tr_name(job["title"]), tr_error(job["error"])
        job["recipients"] = [EN.get(r, r) for r in job["recipients"]]
    return state
