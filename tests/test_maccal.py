"""맥 캘린더(EventKit) 일정 → 미팅 정보 변환 (실제 EventKit 없이 흉내 낸 객체로)."""

from __future__ import annotations

from datetime import datetime, timezone

from meetrec import maccal


class _URL:
    def __init__(self, s): self.s = s
    def absoluteString(self): return self.s


class _P:
    def __init__(self, email, name="", status=2, ptype=1, me=False):
        self.e, self.n, self.st, self.t, self.me = email, name, status, ptype, me
    def URL(self): return _URL(f"mailto:{self.e}") if self.e else None
    def name(self): return self.n
    def participantStatus(self): return self.st
    def participantType(self): return self.t
    def isCurrentUser(self): return self.me


class _D:
    def __init__(self, iso): self.ts = datetime.fromisoformat(iso).timestamp()
    def timeIntervalSince1970(self): return self.ts


class _E:
    def __init__(self, title="주간 리뷰", attendees=(), all_day=False, status=1, organizer=None, location=""):
        self.t, self.a, self.ad, self.st, self.o, self.l = title, list(attendees), all_day, status, organizer, location
    def isAllDay(self): return self.ad
    def status(self): return self.st
    def attendees(self): return self.a
    def organizer(self): return self.o
    def eventIdentifier(self): return "EV1"
    def calendarItemIdentifier(self): return "CI1"
    def title(self): return self.t
    def startDate(self): return _D("2026-12-07T14:00:00+09:00")
    def endDate(self): return _D("2026-12-07T15:00:00+09:00")
    def location(self): return self.l


def test_event_to_meeting():
    ev = _E(attendees=[_P("Me@Picky.com", "나", me=True), _P("kim@abc.co.kr", "김대리", status=4),
                       _P("room@resource.calendar.google.com", "회의실", ptype=2)],
            organizer=_P("kim@abc.co.kr", "김대리"), location="강남 사무실")
    m = maccal.to_meeting(ev)
    assert m["title"] == "주간 리뷰" and m["source"] == "calendar" and m["event_id"] == "EV1"
    assert [a["email"] for a in m["attendees"]] == ["me@picky.com", "kim@abc.co.kr"]  # 회의실 제외
    assert m["attendees"][1]["response"] == "tentative" and m["organizer"]["email"] == "kim@abc.co.kr"
    assert datetime.fromisoformat(m["start"]).astimezone(timezone.utc).hour == 5  # 14시 KST


def test_skip_all_day_cancelled_and_declined():
    assert maccal.to_meeting(_E(all_day=True)) is None
    assert maccal.to_meeting(_E(status=3)) is None
    assert maccal.to_meeting(_E(attendees=[_P("me@x.com", me=True, status=3)])) is None


def test_no_permission_returns_nothing(monkeypatch):
    monkeypatch.setattr(maccal, "status", lambda: "not_determined")
    now = datetime.now().astimezone()
    assert maccal.list_events(now, now) == []
