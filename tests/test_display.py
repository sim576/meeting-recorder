"""콘솔 표시 변환: 최근 작업 시간, 소리 크기 막대."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from meetrec.display import meter, short_when

KST = timezone(timedelta(hours=9))


def test_short_when_relative_days():
    now = datetime(2026, 12, 7, 11, 0, tzinfo=KST)
    assert short_when(datetime(2026, 12, 7, 9, 32, tzinfo=KST), now) == "오늘 09:32"
    assert short_when(datetime(2026, 12, 6, 20, 10, tzinfo=KST), now) == "어제 20:10"
    assert short_when(datetime(2026, 12, 5, 14, 0, tzinfo=KST), now) == "12/05 14:00"
    assert short_when(datetime(2026, 11, 30, 23, 59, tzinfo=KST), now) == "11/30 23:59"


def test_meter_scale():
    assert meter(0) == 0.0
    assert meter(0.001) == 0.0      # -60dB: 무음 취급
    assert meter(1.0) == 1.0
    assert meter(2.5) == 1.0        # 넘쳐도 가득
    assert 0.55 < meter(0.1) < 0.65  # -20dB → 0.6
