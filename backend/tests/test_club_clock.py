"""The club's day, not the server's.

Render runs in UTC; the gym is in Mitcham. From midnight until 10 or 11am
Melbourne time those are different dates, so a server that decides "today" in
UTC shows yesterday's session all morning, files a member's weigh-in under
yesterday, and breaks streaks a day early.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clock  # noqa: E402

TIMEOUT = 30


class TestClubClock:
    def test_the_zone_is_the_club_s(self):
        assert clock.TZ_NAME == "Australia/Melbourne"

    def test_melbourne_is_ahead_of_utc(self):
        """Ten or eleven hours, depending on daylight saving - never behind."""
        offset = clock.now().utcoffset().total_seconds() / 3600
        assert offset in (10, 11), f"unexpected offset {offset}"

    def test_the_morning_gap_is_the_bug_this_fixes(self):
        """8am in Melbourne is still the previous day in UTC."""
        from zoneinfo import ZoneInfo
        morning = datetime(2026, 9, 26, 8, 0, tzinfo=ZoneInfo("Australia/Melbourne"))
        assert morning.astimezone(timezone.utc).strftime("%Y-%m-%d") == "2026-09-25"
        assert morning.strftime("%Y-%m-%d") == "2026-09-26"

    def test_today_is_a_plain_iso_day(self):
        today = clock.today_str()
        assert len(today) == 10 and today[4] == "-" and today[7] == "-"
        assert today == clock.now().strftime("%Y-%m-%d")

    def test_weekday_matches_the_days_list(self):
        assert 0 <= clock.weekday() <= 6
        assert clock.weekday() == clock.today().weekday()


class TestServerUsesIt:
    """The server's own idea of today has to be the club's."""

    def test_daily_screens_report_the_club_day(self, api, member_auth):
        expected = clock.today_str()
        for path in ("/member/health-tracking", "/member/recovery/daily"):
            d = requests.get(f"{api}{path}", headers=member_auth["headers"], timeout=TIMEOUT).json()
            assert d["date"] == expected, f"{path} says {d['date']}, the club says {expected}"

    def test_todays_session_is_todays(self, api, member_auth):
        """The home screen's session comes from the club's weekday."""
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        home = requests.get(f"{api}/member/home", headers=member_auth["headers"], timeout=TIMEOUT).json()
        day = home["today"]["day"]
        if day not in days:
            pytest.skip("no session scheduled today, so nothing to compare")
        # Either it is today's, or the schedule has nothing today and the app
        # offered the next one up - never yesterday's.
        assert days.index(day) >= clock.weekday() or day != days[clock.weekday() - 1]
