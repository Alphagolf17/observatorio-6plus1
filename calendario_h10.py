"""Freshness of the archived DTWEXBGS H.10 series, not publication time."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

SERIES = "DTWEXBGS"
POLICY = "h10_board_weekly_schedule_v1"
NY = ZoneInfo("America/New_York")
# Observation week: Reserve Bank holidays, not Board release or exchange calendar.
# https://www.frbservices.org/about/holiday-schedules/
# Rates are based on data collected by New York Fed: https://www.federalreserve.gov/releases/h10/about.htm
# Saturday holidays do not close Reserve Banks on Friday.
HOLIDAYS = {
    2026: {"01-01","01-19","02-16","05-25","06-19","09-07","10-12","11-11","11-26","12-25"},
    2027: {"01-01","01-18","02-15","05-31","07-05","09-06","10-11","11-11","11-25"},
}
H10_URL = "https://www.federalreserve.gov/releases/h10/"
# Official Board monthly statistical-release calendars consulted 2027-01-01,
# https://www.federalreserve.gov/newsevents/2027-january.htm (months analogous;
# August uses /newsevents/august-2027.htm). No extrapolation beyond last release.
RELEASE_DAYS = {
    (2026, 11): (2,9,16,23,30), (2026, 12): (7,14,21,28),
    (2027, 1): (4,11,19,25), (2027, 2): (1,8,16,22),
    (2027, 3): (1,8,15,22,29), (2027, 4): (5,12,19,26),
    (2027, 5): (3,10,17,24), (2027, 6): (1,7,14,21,28),
    (2027, 7): (6,12,19,26), (2027, 8): (2,9,16,23,30),
    (2027, 9): (7,13,20,27), (2027, 10): (4,12,18,25),
    (2027, 11): (1,8,15,22,29), (2027, 12): (6,13,20,27),
}


def business(day):
    if day.year not in HOLIDAYS:
        raise ValueError("Reserve Bank calendar not verified")
    return day.weekday() < 5 and day.strftime("%m-%d") not in HOLIDAYS[day.year]


def release(monday):
    candidates = [monday + timedelta(days=i) for i in range(5)]
    scheduled = [d for d in candidates if d.day in RELEASE_DAYS.get((d.year,d.month), ())]
    if len(scheduled) != 1:
        raise ValueError("H.10 release schedule not verified")
    return datetime.combine(scheduled[0], time(16, 15), NY).astimezone(timezone.utc)


def expected(cutoff):
    if cutoff.utcoffset() is None:
        raise ValueError("Cutoff without timezone")
    day = cutoff.astimezone(NY).date()
    monday = day - timedelta(days=day.weekday())
    if cutoff < release(monday):
        monday -= timedelta(days=7)
    due = release(monday)
    following = release(monday + timedelta(days=7))
    week = [monday - timedelta(days=i) for i in range(3,8)]
    dates = sorted(d.isoformat() for d in week if business(d))
    if not dates:
        raise ValueError("Empty H.10 week")
    return dates, due, following


def metadata(observed, cutoff, observed_dates):
    """Fail closed if schedule not verified; equality at the nominal release is due."""
    result = {"policy": POLICY, "source_url": H10_URL,
              "expected_observation_date": None, "scheduled_release_at_utc": None,
              "next_scheduled_release_at_utc": None, "expected_week_dates": None,
              "missing_week_dates": None}
    try:
        dates, due, following = expected(cutoff)
    except (ValueError, StopIteration, OverflowError):
        return result, "h10_calendar_unverified"
    missing = sorted(set(dates) - set(observed_dates))
    result.update(expected_observation_date=dates[-1], expected_week_dates=dates,
                  missing_week_dates=missing,
                  scheduled_release_at_utc=due.isoformat(),
                  next_scheduled_release_at_utc=following.isoformat())
    if observed is None:
        status = "missing"
    elif observed != dates[-1]:
        status = "h10_unexpected_date"
    elif missing:
        status = "h10_incomplete_week"
    else:
        status = "within_h10_schedule"
    return result, status
