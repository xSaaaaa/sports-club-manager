from .bookings import restrict_no_shows
from .db import exec_one


COUNT_ABSENCES = """
    select count(*) as c from records r join actions a on r.action_id=a.ID
    where r.state=0 and a.state=5 and a.checkin_opened=1
"""


def finish_attendance(conn, action: dict) -> None:
    action_id = action["id"]
    exec_one(conn, "update actions set state=5 where ID=:aid", {"aid": action_id})
    if not action["checkin_opened"]:
        return

    exec_one(conn, """
        update users set unsigned_num=unsigned_num+1 where users.state in (1,2)
        and exists(select 1 from records where user_id=users.ID and action_id=:aid and state=0)
    """, {"aid": action_id})
    exec_one(conn, """
        update users set unsigned_num=(select count(*) from actions where staff_user_id=:uid and state=5)
        where ID=:uid
    """, {"uid": action["staff_user_id"]})
    restrict_no_shows(conn, action_id)
