"""What day it is at the club.

The server runs in UTC and the gym is in Mitcham, so from midnight until 10 or
11am Melbourne time the two disagree about the date. Anything that decides
"today" from UTC is therefore wrong every morning: the day's session shows
yesterday's, a member logging their weight before work files it under
yesterday, and streaks break a day early.

Timestamps stay UTC - an instant is an instant. Only the calendar day is local,
because that is what a member means by "today".

  CLUB_TZ   override the zone (a second site, or the club moves)
"""
import logging
import os
from datetime import date, datetime, timezone

logger = logging.getLogger("hyperfit.clock")

TZ_NAME = os.environ.get("CLUB_TZ") or "Australia/Melbourne"


def _zone():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(TZ_NAME)
    except Exception:
        # No tzdata on this machine. UTC is wrong by a few hours; refusing to
        # start over a timezone database would be worse.
        logger.error("timezone %s unavailable, falling back to UTC", TZ_NAME)
        return timezone.utc


ZONE = _zone()


def now() -> datetime:
    """The current time at the club, timezone-aware."""
    return datetime.now(ZONE)


def today() -> date:
    return now().date()


def today_str() -> str:
    """The club's calendar day, the form every daily record is keyed by."""
    return today().strftime("%Y-%m-%d")


def weekday() -> int:
    """Monday is 0, matching datetime.weekday() and the DAYS list."""
    return today().weekday()
