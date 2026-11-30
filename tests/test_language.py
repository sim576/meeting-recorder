"""전사 언어 자동 판별: 구간별 확률을 합쳐 후보(ko, en) 중에서 고른다."""

from __future__ import annotations

from meetrec import mailer, transcribe
from meetrec.config import load_config
from meetrec.transcribe_worker import choose_language, pick_windows

KO = {"ko": 0.92, "en": 0.05, "ja": 0.03}
EN = {"en": 0.95, "ko": 0.02, "de": 0.03}
JA_NOISE = {"ja": 0.6, "ko": 0.25, "en": 0.15}


def test_english_meeting_with_korean_greeting():
    lang, info = choose_language([KO, EN, EN, EN, EN], ["ko", "en"])
    assert lang == "en" and info["votes"] == {"ko": 1, "en": 4}


def test_korean_meeting_with_english_terms():
    assert choose_language([KO, KO, EN, KO], ["ko", "en"])[0] == "ko"


def test_only_candidates_count():
    # 잡음 구간이 일본어로 보여도 후보(ko, en) 안에서만 고른다
    assert choose_language([JA_NOISE, JA_NOISE], ["ko", "en"])[0] == "ko"
    assert choose_language([JA_NOISE], [])[0] == "ja"


def test_all_silent_falls_back():
    assert choose_language([], ["ko", "en"], fallback="ko")[0] == "ko"


def test_pick_loud_windows_skips_silence():
    rms = [(0, 0.0005), (100, 0.05), (200, 0.2), (300, 0.001), (400, 0.03)]
    assert pick_windows(rms, 2) == [100, 200]
    assert pick_windows(rms, 10) == [100, 200, 400]


def test_prompts_per_language_and_mail_line():
    w = load_config(transcribe.Path("/nonexistent.yaml"))["whisper"]
    assert w["language"] == "auto" and w["languages"] == ["ko", "en"]
    p = transcribe.build_prompts(w, "Jane Doe and Minsu Kim")
    assert p["ko"].endswith("미팅: Jane Doe and Minsu Kim.") and p["en"].startswith("Hello.")
    job = {"meeting": {"title": "x", "attendees": []}, "recording": {"started_at": "2026-11-19T10:00:00+09:00"},
           "transcript": {"language": "en", "auto": True}}
    assert "전사 언어: 영어 (자동 판별)" in mailer.meeting_info_text(job, [])
