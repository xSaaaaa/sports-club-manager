"""Server-side tennis scheduling. Stored naive datetimes are Asia/Shanghai wall time."""
from datetime import datetime, timedelta, timezone

from .utils import parse_maybe_datetime

CLUB_TZ = timezone(timedelta(hours=8), "Asia/Shanghai")


def club_now() -> datetime:
    return datetime.now(CLUB_TZ).replace(tzinfo=None)


def local_datetime(value) -> datetime | None:
    if isinstance(value, str) and value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = parse_maybe_datetime(value)
    if parsed and parsed.tzinfo is not None:
        return parsed.astimezone(CLUB_TZ).replace(tzinfo=None)
    return parsed


def event_times(action: dict, *, legacy_default=True):
    starts = local_datetime(action.get("open_time"))
    ends = local_datetime(action.get("close_time"))
    deadline_value = action.get("registration_deadline")
    deadline = local_datetime(deadline_value)
    if starts and not deadline_value and legacy_default:
        deadline = starts - timedelta(minutes=30)
    if starts and ends and deadline and deadline <= starts < ends:
        return deadline, starts, ends
    return None


def booking_open(action: dict | None, now: datetime) -> bool:
    times = event_times(action) if action else None
    return bool(times and action["state"] == 2 and now < times[0])


def transfer_open(action: dict | None, now: datetime) -> bool:
    if action and action.get("venue_id") is not None:
        return False
    times = event_times(action) if action else None
    return bool(times and action["state"] in (2, 3) and now < times[1]
                and (action["state"] == 3 or now >= times[0]))


def during_event(action: dict, now: datetime) -> bool:
    times = event_times(action)
    return bool(times and times[1] <= now < times[2])


def effective_state(action: dict, now: datetime) -> int:
    times = event_times(action)
    if action.get("venue_id") is not None and action["state"] in (2, 3, 4) and times and now >= times[2]:
        return 5
    if action["state"] == 2 and not booking_open(action, now):
        return 3
    return action["state"]
