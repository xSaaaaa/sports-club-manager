from __future__ import annotations

from fastapi import APIRouter, Query

from ..bookings import close_queue, remove_transfer, restrict_no_shows
from ..db import exec_one, fetch_all, fetch_one, tx
from ..response import vo
from ..schedule import club_now, during_event, effective_state, event_times
from .common import token_verify_member

router = APIRouter(prefix="/api/staff", tags=["staff"])


@router.post("/queryAction")
def query_action(token: str = Query("")):
    with tx() as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2)
        if int(user.get("state") or 0) != 3:
            return vo(-1)

        rows = fetch_all(conn, "select * from staff_action_view where staff_id=:sid order by ID DESC", {"sid": user["id"]})
        now = club_now()
        for row in rows:
            row["action_state"] = effective_state({**row, "state": row["action_state"]}, now)
        return vo(1, rows)


@router.post("/queryActionMember")
def query_action_member(token: str = Query(""), action_id: int = Query(...)):
    with tx() as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2)
        if int(user.get("state") or 0) != 3:
            return vo(-1)

        action = fetch_one(conn, "select staff_user_id from actions where ID=:id", {"id": action_id})
        if not action or action["staff_user_id"] != user["id"]:
            return vo(-1)
        rows = fetch_all(conn, "select * from staff_member_view where action_id=:aid", {"aid": action_id})
        return vo(1, rows)


@router.post("/startSign")
def start_sign(token: str = Query(""), action_id: int = Query(...)):
    with tx(write=True) as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2, "Login Error")
        if int(user.get("state") or 0) != 3:
            return vo(-1, "No Staff")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action:
            return vo(0, "No Action")
        if action["state"] not in (2, 3):
            return vo(1, "Action State Error")
        if int(action.get("staff_user_id") or 0) != int(user["id"]):
            return vo(2, f"Staff No Match:{user['id']}/{action.get('staff_user_id')}")

        if not during_event(action, club_now()):
            return vo(3, "Time Exceed")

        close_queue(conn, action_id)
        for row in fetch_all(conn, "select t.* from transfer t join records r on r.ID=t.record_id where r.action_id=:aid", {"aid": action_id}):
            remove_transfer(conn, row, "event-started")
        exec_one(conn, "update actions set state = :state where ID = :aid", {"state": 4, "aid": action_id})
        return vo(4, "Successful!")


@router.post("/stopAction")
def stop_action(token: str = Query(""), action_id: int = Query(...)):
    with tx(write=True) as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2, "Login Error")
        if int(user.get("state") or 0) < 3:
            return vo(-1, "No Staff")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action:
            return vo(0, "No Action")
        if int(action.get("state") or 0) != 4:
            return vo(1, "Action State Error")
        if int(action.get("staff_user_id") or 0) != int(user["id"]):
            return vo(2, f"Staff No Match:{user['id']}/{action.get('staff_user_id')}")

        times = event_times(action)
        if not times or club_now() < times[2]:
            return vo(3, "Time Exceed")

        exec_one(
            conn,
            "update users set unsigned_num = unsigned_num + 1 where users.state in (1,2) and exists(select * from records where user_id = users.id and action_id = :aid and state = 0)",
            {"aid": action_id},
        )
        exec_one(conn, "update actions set state = :state where ID = :aid", {"state": 5, "aid": action_id})
        exec_one(
            conn,
            "update users set unsigned_num = (select count(*) from actions where staff_user_id = :uid and state = 5) where ID = :uid",
            {"uid": user["id"]},
        )
        restrict_no_shows(conn, action_id)
        return vo(4, "Successful!")


@router.post("/querySign")
def query_sign(token: str = Query(""), sign_code: str = Query("")):
    with tx() as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2)
        if int(user.get("state") or 0) != 3:
            return vo(-1)

        record = fetch_one(conn, "select * from records where sign_code=:code", {"code": sign_code})
        if not record:
            return vo(0)

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": record["action_id"]})
        if not action or action["staff_user_id"] != user["id"]:
            return vo(2)
        mem = fetch_one(conn, "select name,student_id from user_view where ID=:id and state in (1,2)", {"id": record["user_id"]})

        if not mem and record["state"] != 1:
            return vo(0)
        if not mem:
            mem = fetch_one(conn, "select name,student_id from user_view where ID=:id", {"id": record["user_id"]})
        if not mem:
            return vo(0)

        values = {
            "mem_inf": mem,
            "act_inf": action,
            "borrow": record.get("borrow"),
            "signed": record.get("state"),
        }

        if int(record.get("state") or 0) == 1:
            st = 1
        elif action and int(action.get("state") or 0) < 4:
            st = 3
        elif not during_event(action, club_now()) or action["state"] == 5:
            st = 4
        else:
            st = 5

        return vo(st, values)


@router.post("/finishSign")
def finish_sign(token: str = Query(""), sign_code: str = Query("")):
    with tx(write=True) as conn:
        status, user = token_verify_member(conn, token)
        if status <= 0 or not user:
            return vo(-2, "Sign Error")
        if int(user.get("state") or 0) != 3:
            return vo(-1, "Identify No Match")

        record = fetch_one(conn, "select * from records where sign_code=:code", {"code": sign_code})
        if not record:
            return vo(0, "No Record")
        action = fetch_one(conn, "select * from actions where ID=:id", {"id": record["action_id"]})
        if not action or int(action.get("staff_user_id") or 0) != int(user["id"]):
            return vo(2, "Staff Not Match")
        if record["state"] == 1:
            return vo(1, "Finished Sign")
        if not fetch_one(conn, "select 1 from users where ID=:uid and state in (1,2)", {"uid": record["user_id"]}):
            return vo(0, "Member is no longer eligible")
        if action and int(action.get("state") or 0) < 4:
            return vo(3, "Action no Begin")
        if not during_event(action, club_now()) or action["state"] == 5:
            return vo(4, "Finished Action")

        exec_one(conn, "update records set state=:state where id=:rid", {"state": 1, "rid": record["id"]})
        exec_one(conn, "update records set sign_time=:t where id=:rid", {"t": club_now(), "rid": record["id"]})
        return vo(5, "Successful")
