"""Seat eligibility and time-derived state for member-organized events."""
from datetime import timedelta

from .api.common import active_member
from .club import audit, notify
from .db import exec_one, fetch_all, fetch_one
from .schedule import booking_open, event_times
from .utils import new_token

EVENT_FIELDS = (
    "title", "format", "venue_id", "court_type_id", "court_number", "open_time", "close_time",
    "max_num", "level_min", "level_max", "booking_status", "fee_min", "fee_max", "fee_note", "description",
)
DETAIL_FIELDS = {"booking_status", "fee_min", "fee_max", "fee_note", "description"}


def event_status(action, now):
    if action["state"] == 6:
        return "canceled"
    times = event_times(action)
    if action["state"] == 5 or (times and now >= times[2]):
        return "ended"
    if times and now >= times[1]:
        return "playing"
    return "open" if booking_open(action, now) else "closed"


def conflicts(conn, uid, action, *, only_member_events=False):
    window = event_times(action)
    if not window:
        return False
    _, start, end = window
    rows = fetch_all(conn, """
        SELECT a.* FROM records r JOIN actions a ON a.id=r.action_id
        WHERE r.user_id=:uid AND a.id<>:aid AND a.state IN (2,3,4)
    """, {"uid": uid, "aid": action.get("id", 0)})
    relevant = (row for row in rows if not only_member_events or row.get("venue_id"))
    return any(times and times[1] < end and start < times[2] for times in map(event_times, relevant))


def level_eligible(action, level):
    if action["level_min"] is None:
        return True
    return level is not None and action["level_min"] <= level <= action["level_max"]


def add_seat(conn, action_id, user_id):
    exec_one(conn, """
        INSERT INTO records(action_id,user_id,sign_code,state) VALUES (:aid,:uid,:code,0)
    """, {"aid": action_id, "uid": user_id, "code": new_token()})


def fill_member_queue(conn, action):
    from .bookings import remove_wait

    params = {"aid": action["id"]}
    count = fetch_one(conn, "SELECT count(*) AS n FROM records WHERE action_id=:aid", params)["n"]
    for entry in fetch_all(conn, """
        SELECT * FROM waiting WHERE action_id=:aid ORDER BY queued_at,id
    """, params):
        if count >= action["max_num"]:
            break
        user = fetch_one(conn, "SELECT id,state,tennis_level,platform_role FROM users WHERE id=:uid",
                         {"uid": entry["user_id"]})
        reason = None
        if not user or not active_member(user):
            reason = "membership-inactive"
        elif not level_eligible(action, user["tennis_level"]):
            reason = "level-ineligible"
        elif conflicts(conn, user["id"], action):
            reason = "time-conflict"
        if reason:
            audit(conn, None, "wait_skipped", action["id"], {"user_id": entry["user_id"], "reason": reason})
            remove_wait(conn, entry, reason)
            continue
        add_seat(conn, action["id"], user["id"])
        remove_wait(conn, entry, "promoted")
        notify(conn, user["id"], "promoted", f"「{action['title']}」候补已补位，请按时到场。", action["id"])
        count += 1
    return count


def notify_event(conn, action, kind, message, *, exclude=0):
    for row in fetch_all(conn, """
        SELECT user_id FROM records WHERE action_id=:aid
        UNION SELECT user_id FROM waiting WHERE action_id=:aid
        UNION SELECT staff_user_id AS user_id FROM actions WHERE id=:aid AND staff_user_id>0
    """, {"aid": action["id"]}):
        if row["user_id"] != exclude:
            notify(conn, row["user_id"], kind, message, action["id"])


def cancel_event(conn, action, actor_id, reason):
    exec_one(conn, "UPDATE actions SET state=6,cancel_reason=:reason,version=version+1 WHERE id=:id",
             {"id": action["id"], "reason": reason})
    audit(conn, actor_id, "event_canceled", action["id"], {"reason": reason})
    notify_event(conn, action, "canceled", f"「{action['title']}」已取消。原因：{reason}")


def signup_deadline(conn, starts):
    rules = fetch_one(conn, "SELECT signup_minutes FROM club_rules WHERE id=1")
    return starts - timedelta(minutes=rules["signup_minutes"])
