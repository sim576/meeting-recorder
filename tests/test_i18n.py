"""화면 언어(EN/KR): 새 문구를 넣고 영어를 빠뜨리면 여기서 걸린다."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from meetrec import i18n, notify, prefs

ROOT = Path(__file__).resolve().parents[1]
HANGUL = re.compile(r"[가-힣]")

# 화면에 문구를 내보내는 파일
UI_FILES = [
    "app.py", "meetrec/winapp.py", "meetrec/dialogs.py", "meetrec/console.py", "meetrec/jobs.py", "meetrec/devices.py",
    "meetrec/callmode.py", "meetrec/display.py", "meetrec/recorder.py", "meetrec/taprecorder.py", "meetrec/winrec.py",
    "meetrec/audiodev.py", "meetrec/audio.py", "meetrec/google_auth.py", "meetrec/hotkey.py", "meetrec/winhotkey.py",
]
# 화면 문구가 아니거나, 다른 문구의 조각이라 합친 모양으로 따로 확인하는 것
NOT_UI = {
    "맥", "마이크 소리", "문서", "한국어", "처리 대기", "비대면", "대면",
    "_전사문.txt", "{}_전사문.txt", "(없음)", ", 새로 만듦", "미팅 {} (복구됨)", "작업을 멈췄습니다",
    ", 재시도 대기 {}건", " — 재시도 대기 {}건", " ({}통)", " — 메일함을 확인하세요.", " · 처리 대기 {}건", "{} · 처리 대기 {}건",
    "{} — 재시도 대기 {}건", "{} — 녹음 중 {}",
    "{}: 전사문을 보관 폴더에 저장하지 못했어요. ", "'문서' 폴더에 저장할 수 있는지 확인해 주세요.",
    "시스템 설정 → 개인정보 보호 및 보안 → 파일 및 폴더에서 '문서' 접근을 허용해 주세요.",
    "앱을 다시 열었어요", "콘솔을 열었어요",  # 로그에만 남는 이유
    "미팅 {}", "처리 대기 {}건{}", "녹음 시작{}", "녹음 종료{}", "{}{} ({}) 전사 후 메일로 보냅니다.", "{}{} ({}) 전사 후 보내요.",
}


@pytest.fixture(autouse=True)
def _back_to_korean():
    yield
    i18n.set_lang("ko")


def _ui_strings(path: Path) -> set[str]:
    """로그·설명(docstring)을 뺀 한국어 문구. f-string의 값 자리는 {}."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skip.add(id(node.value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") == "log":
            skip.update(id(n) for n in ast.walk(node))
        if isinstance(node, ast.JoinedStr):
            skip.update(id(v) for v in node.values)
    out = set()
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.add(node.value)
        elif isinstance(node, ast.JoinedStr):
            out.add("".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values))
    return {s for s in out if HANGUL.search(s)}


@pytest.mark.parametrize("name", UI_FILES)
def test_every_ui_string_has_english(name):
    i18n.set_lang("en")
    left = []
    for s in sorted(_ui_strings(ROOT / name) - NOT_UI):
        out = i18n.tr(s.replace("{}", "X1")).replace("'미팅 녹취", "").replace("미팅녹취", "").replace("설정.md", "")
        if HANGUL.search(out):
            left.append(s)
    assert not left, f"영어가 없는 문구: {left}"


@pytest.mark.parametrize("ko, en", [
    ("녹음 종료  (⌃⌥⌘R)", "Stop recording  (⌃⌥⌘R)"),
    ("처리 중: 주간 회의 (2차) (전사 중)", "Processing: 주간 회의 (2차) (Transcribing)"),
    ("처리 대기 3건, 재시도 대기 1건", "3 in the queue, 1 waiting to retry"),
    ("미팅 녹취 — 재시도 대기 2건", "Meeting Recorder — 2 waiting to retry"),
    ("미팅 녹취 — 녹음 중 01:02", "Meeting Recorder — recording 01:02"),
    ("노트북을 닫아 녹음을 종료했어요 — 주간 회의 (12:34) 전사 후 메일로 보냅니다.",
     "Stopped because the lid was closed — 주간 회의 (12:34) will be transcribed and emailed."),
    ("A — B (12:34) 전사 후 메일로 보냅니다.", "A — B (12:34) will be transcribed and emailed."),
    ("주간 회의 (2통) — 메일함을 확인하세요.", "주간 회의 (2 emails) — check your inbox."),
    ("지난번 마이크(에어팟)가 연결돼 있지 않아 MacBook Pro 마이크를 써요",
     "Your last mic (에어팟) isn't connected, so MacBook Pro 마이크 is used"),
    ("미팅 14:05", "Meeting 14:05"),
])
def test_values_stay_and_only_app_words_change(ko, en):
    assert i18n.tr(ko) == ko
    i18n.set_lang("en")
    assert i18n.tr(ko) == en


def _state(**over) -> dict:
    row = {"when": "오늘 09:32", "title": "마이크", "status": "발송 완료", "error": "", "recipients": ["a@example.com"]}
    bad = {"when": "어제 10:00", "title": "(미팅 확인 중)", "status": "자동 재시도 멈춤",
           "error": "RuntimeError: 첨부 용량 초과 (30.1MB)", "recipients": ["내 맥 폴더"]}
    return {
        "warning": None, "mode_reason": "", "mode_hint": "Google Meet 켜짐", "processing": "주간 회의 · 전사 중",
        "audio": {"notes": []}, "meetings": {"events": [{"title": "(제목 없음)"}, {"title": "선택"}], "events_note": "불러오는 중…"},
        "recording": None, "jobs": [row, bad], **over,
    }


def test_localize_state_keeps_meeting_names():
    i18n.set_lang("en")
    s = i18n.localize_state(_state())
    assert s["lang"] == "en" and s["processing"] == "주간 회의 · Transcribing" and s["mode_hint"] == "Google Meet is on"
    assert [m["title"] for m in s["meetings"]["events"]] == ["(No title)", "선택"]  # 사람이 지은 이름은 그대로
    ok, bad = s["jobs"]
    assert (ok["when"], ok["title"], ok["status"]) == ("Today 09:32", "마이크", "Sent")
    assert bad["error"] == "RuntimeError: The attachment is too big (30.1MB)" and bad["recipients"] == ["Folder on this Mac"]
    s = i18n.localize_state(_state(processing="노트북을 닫아 처리를 멈췄어요 · 처리 대기 2건"))
    assert s["processing"] == "Paused: the lid was closed · 2 in the queue"


def test_korean_state_is_unchanged():
    assert i18n.localize_state(_state()) == {**_state(), "lang": "ko"}


def test_notification_follows_language():
    got = []
    notify.set_handler(lambda t, m: got.append((t, m)))
    try:
        i18n.set_lang("en")
        notify.notify("녹음 종료", "주간 회의 (12:34) 전사 후 보내요.")
        i18n.set_lang("ko")
        notify.notify("녹음 종료", "주간 회의 (12:34) 전사 후 보내요.")
    finally:
        notify.set_handler(None)
    assert got == [("Recording stopped", "주간 회의 (12:34) will be transcribed and sent."),
                   ("녹음 종료", "주간 회의 (12:34) 전사 후 보내요.")]


def test_language_is_remembered(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "PREFS_PATH", tmp_path / "console.json")
    assert prefs.language() == "ko"
    prefs.set_group("#team-room", ["a@example.com"])
    prefs.set_language("en")
    assert prefs.language() == "en" and prefs.groups()  # 다른 설정은 그대로
    assert i18n.set_lang("??") == "ko"


def test_console_page_has_english_for_every_phrase():
    html = (ROOT / "meetrec/console.html").read_text(encoding="utf-8")
    body, script = html[html.index("<main>"):].split("<script>", 1)
    table = script[script.index("const EN = {"):script.index("const T =")]
    keys = set(re.findall(r'"((?:[^"\\]|\\.)*)": "', table))
    code = re.sub(r"(?m)(^|\s)//.*$|/\*.*?\*/", "", script.replace(table, ""))
    used = {k for k in re.findall(r'"([^"\n]*[가-힣][^"\n]*)"', code) if "${" not in k and not k.startswith(">")}
    assert used - keys - {"미팅 녹취"} == set()
    page = re.sub(r'<p class="(ko|en)">.*?</p>|<!--.*?-->|<button data-lang.*?</button>', "", body, flags=re.S)
    texts = {t.strip() for t in re.findall(r">([^<]*[가-힣][^<]*)<", page)}
    texts |= set(re.findall(r'(?:title|placeholder)="([^"]*[가-힣][^"]*)"', page))
    assert texts - keys == set()
