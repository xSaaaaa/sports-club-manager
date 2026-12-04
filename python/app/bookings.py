"""Changes that affect a member, a seat and the queue share one write transaction."""
from .db import exec_one, fetch_all, fetch_one
from .history import archive_row
from .schedule import booking_open, club_now, event_times
from .utils import new_token


def remove_wait(conn, row: dict, reason: str) -> None:
    rank = fetch_one(conn, "select rank from waiting where ID=:id", {"id": row["id"]})["rank"]
    row = {**row, "rank": rank}
    archive_row(conn, "waiting", row, reason)
    exec_one(conn, "delete from waiting where ID=:id", {"id": row["id"]})
    exec_one(conn, "update waiting set rank=rank-1 where action_id=:aid and rank>:rank",
             {"aid": row["action_id"], "rank": row["rank"]})


def remove_transfer(conn, row: dict, reason: str) -> None:
    archive_row(conn, "transfer", row, reason)
    exec_one(conn, "delete from transfer where ID=:id", {"id": row["id"]})


def close_queue(conn, action_id: int) -> None:
    params = {"aid": action_id}
    for row in fetch_all(conn, "select * from waiting where action_id=:aid", params):
        archive_row(conn, "waiting", row, "registration-closed")
    exec_one(conn, "delete from waiting where action_id=:aid", params)


def next_waiter(conn, action: dict) -> dict | None:
    from .member_events import conflicts

    rows = fetch_all(conn, """
        select w.* from waiting w join users u on u.ID=w.user_id
        where w.action_id=:aid and u.state=2
        and not exists(select 1 from records r where r.user_id=w.user_id and r.action_id=w.action_id)
        order by w.`rank`, w.ID
    """, {"aid": action["id"]})
    for row in rows:
        if not conflicts(conn, row["user_id"], action, only_member_events=True):
            return row
        remove_wait(conn, row, "time-conflict")
    return None


def fill_waiting_seats(conn, action: dict) -> int:
    params = {"aid": action["id"]}
    count = fetch_one(conn, "select count(*) as c from records where action_id=:aid", params)["c"]
    for _ in range(max(0, (action["max_num"] or 0) - count)):
        wait = next_waiter(conn, action)
        if not wait:
            break
        exec_one(conn, "insert into records(action_id, user_id, sign_code, borrow, state) values (:aid, :uid, :code, :borrow, 0)",
                 {**params, "uid": wait["user_id"], "code": new_token(), "borrow": wait["borrow"]})
        remove_wait(conn, wait, "promoted")
        if wait["borrow"]:
            exec_one(conn, "update actions set borrow_num=borrow_num+1 where ID=:aid", params)
        count += 1
    return count


def reopen_registration(conn, action: dict) -> None:
    for row in fetch_all(conn, "select t.* from transfer t join records r on r.ID=t.record_id where r.action_id=:aid",
                         {"aid": action["id"]}):
        remove_transfer(conn, row, "registration-reopened")
    fill_waiting_seats(conn, action)


def release_booking(conn, record: dict, action: dict, now, reason: str) -> None:
    archive_row(conn, "records", record, reason)
    params = {"rid": record["id"], "aid": record["action_id"]}
    for row in fetch_all(conn, "select * from transfer where record_id=:rid", params):
        remove_transfer(conn, row, reason)

    if action.get("venue_id") is not None:
        from .member_events import fill_member_queue

        exec_one(conn, "delete from records where ID=:rid", params)
        if booking_open(action, now):
            fill_member_queue(conn, action)
        return

    wait = next_waiter(conn, action) if booking_open(action, now) else None
    if wait:
        exec_one(conn, "update records set sign_code=:code, user_id=:uid, borrow=:borrow, state=0, sign_time=null where ID=:rid",
                 {**params, "code": new_token(), "uid": wait["user_id"], "borrow": wait["borrow"]})
        remove_wait(conn, wait, "promoted")
    else:
        exec_one(conn, "delete from records where ID=:rid", params)

    exec_one(conn, "update actions set borrow_num=(select count(*) from records where action_id=:aid and borrow=1)"
             " where ID=:aid", params)


def apply_membership_change(conn, uid: int, state: int) -> None:
    params = {"uid": uid, "state": state}
    before = fetch_one(conn, "SELECT state FROM users WHERE id=:uid", params)
    exec_one(conn, "update users set state=:state where ID=:uid", params)
    for table in ("tokens", "equipment", "verifycode"):
        exec_one(conn, f"delete from {table} where user_id=:uid", params)
    if before and not (before["state"] == -1 and state in (-3, 2)):
        exec_one(conn, "DELETE FROM club_sessions WHERE user_id=:uid", params)

    if state in (2, 3, 4):
        return

    for row in fetch_all(conn, "select * from waiting where user_id=:uid order by ID", params):
        action = fetch_one(conn, "select * from actions where ID=:aid", {"aid": row["action_id"]})
        if action and action.get("venue_id") is not None:
            from .club import audit

            audit(conn, None, "wait_skipped", row["action_id"], {"user_id": uid, "reason": "membership-inactive"})
        remove_wait(conn, row, "membership-changed")
    if state == 1:
        return  # Restriction applies to new signups; existing confirmed seats and directed transfers remain.

    for row in fetch_all(conn, "select * from transfer where send_user_id=:uid or receive_user_id=:uid", params):
        remove_transfer(conn, row, "membership-changed")

    now = club_now()
    bookings = fetch_all(conn, "select * from records where user_id=:uid and state=0", params)
    for record in bookings:
        action = fetch_one(conn, "select * from actions where ID=:aid", {"aid": record["action_id"]})
        times = event_times(action) if action else None
        if action and action["state"] in (1, 2, 3) and (not times or now < times[1]):
            if action.get("venue_id") is not None and action["staff_user_id"] == uid:
                from .member_events import cancel_event

                cancel_event(conn, action, None, "发起人会员资格已停用")
            else:
                release_booking(conn, record, action, now, "membership-changed")


def restrict_no_shows(conn, action_id: int) -> None:
    missed = fetch_all(conn, """
        select u.ID from users u join records r on u.ID=r.user_id
        where u.state=2 and u.unsigned_num>=3 and r.action_id=:aid and r.state=0
    """, {"aid": action_id})
    for user in missed:
        apply_membership_change(conn, user["id"], 1)
