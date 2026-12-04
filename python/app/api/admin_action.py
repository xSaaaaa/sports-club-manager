from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..attendance import finish_attendance
from ..bookings import close_queue, remove_transfer, reopen_registration
from ..db import exec_one, fetch_all, fetch_one, tx
from ..member_events import conflicts
from ..response import vo
from ..schedule import booking_open, club_now, event_times
from .common import session_parameter, token_verify_admin

router = APIRouter(prefix="/admin/api/action", tags=["admin-action"])


def _action_to_dict(row: dict) -> dict:
    keys = {
        "id",
        "title",
        "place",
        "time_range",
        "date",
        "max_num",
        "state",
        "open_time",
        "close_time",
        "registration_deadline",
        "staff_user_id",
        "wechat_url",
        "borrow_num",
        "format",
        "level",
        "fee",
        "description",
        "rules",
    }
    return {k: row.get(k) for k in keys}


@router.post("/create")
def create_action(
    token: str = session_parameter,
    title: str = Query("", max_length=80),
    place: str = Query("", max_length=80),
    time_range: str = Query(""),
    date: str = Query(""),
    max_num: int = Query(..., ge=1, le=40),
    open_time: str = Query("", max_length=40),
    close_time: str = Query("", max_length=40),
    registration_deadline: str = Query("", max_length=40),
    staff_user_id: int = Query(0),
    wechat_url: str = Query("", max_length=255),
    format: str = Query("", max_length=16),
    level: str = Query("", max_length=40),
    fee: str = Query("", max_length=60),
    description: str = Query("", max_length=500),
    rules: str = Query("", max_length=250),
):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        times = event_times({"open_time": open_time, "close_time": close_time,
                             "registration_deadline": registration_deadline})
        if not title.strip() or not place.strip() or not times:
            raise HTTPException(422, "请填写球局名称、场地及有效的起止和报名截止时间")
        deadline, start, end = times
        if format not in ("", "单打", "双打", "自由练球"):
            raise HTTPException(422, "请选择有效的球局类型")
        staff = fetch_one(conn, "select * from users where ID=:id", {"id": staff_user_id})
        if not staff:
            return vo(-1, "User Not Exist")
        if int(staff.get("state") or 0) != 3:
            return vo(0, "User State Not Match")

        exec_one(
            conn,
            "insert into actions(title, place, time_range, `date`, max_num, state, open_time, close_time, wechat_url, staff_user_id, format, level, fee, description, rules, registration_deadline)"
            " values (:title, :place, :time_range, :date, :max_num, :state, :open_time, :close_time, :wechat_url, :staff_user_id, :format, :level, :fee, :description, :rules, :deadline)",
            {
                "title": title,
                "place": place,
                "time_range": time_range,
                "date": date,
                "max_num": max_num,
                "state": 1,
                "open_time": start,
                "close_time": end,
                "wechat_url": wechat_url,
                "format": format,
                "level": level,
                "fee": fee,
                "description": description,
                "rules": rules,
                "deadline": deadline,
                "staff_user_id": staff_user_id,
            },
        )
        return vo(1, "Successful!")


@router.post("/queryActions")
def query_actions(
    token: str = session_parameter,
    name: str = Query(""),
    state: int = Query(0),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1)
):
    with tx() as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2)

        offset = (page_number - 1) * page_size
        title_pattern = f"%{name}%"
        if state == 0:
            count = fetch_one(conn, "select count(*) as c from actions where title like :t_pattern", {"t_pattern": title_pattern})
            rows = fetch_all(
                conn,
                "select * from actions where title like :t_pattern order by id DESC limit :ps offset :off",
                {"t_pattern": title_pattern, "ps": page_size, "off": offset},
            )
        else:
            count = fetch_one(conn, "select count(*) as c from actions where title like :t_pattern and state=:s", {"t_pattern": title_pattern, "s": state})
            rows = fetch_all(
                conn,
                "select * from actions where title like :t_pattern and state=:s order by id DESC limit :ps offset :off",
                {"t_pattern": title_pattern, "s": state, "ps": page_size, "off": offset},
            )

        return vo(int(count["c"]) if count else 0, [_action_to_dict(r) for r in rows])


@router.post("/deleteAction")
def delete_action(token: str = session_parameter, action_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action or action.get("venue_id"):
            return vo(-1, "Action Not Exist")

        if int(action["state"]) != 1:
            return vo(0, "只有草稿球局可以删除")
        exec_one(conn, "delete from actions where ID=:id", {"id": action_id})
        return vo(1, "Successfully")


@router.post("/update")
def update_action(
    token: str = session_parameter,
    id: int = Query(...),
    title: str = Query("", max_length=80),
    place: str = Query("", max_length=80),
    time_range: str = Query(""),
    date: str = Query(""),
    max_num: int = Query(..., ge=1, le=40),
    open_time: str = Query("", max_length=40),
    close_time: str = Query("", max_length=40),
    registration_deadline: str = Query("", max_length=40),
    staff_user_id: int = Query(0),
    wechat_url: str = Query("", max_length=255),
    format: str = Query("", max_length=16),
    level: str = Query("", max_length=40),
    fee: str = Query("", max_length=60),
    description: str = Query("", max_length=500),
    rules: str = Query("", max_length=250),
):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        action1 = fetch_one(conn, "select * from actions where ID=:id", {"id": id})
        if not action1:
            return vo(-1, "Action Not Exist")

        if action1.get("venue_id"):
            return vo(0, "请从球局治理处理会员发起的球局")
        state = int(action1.get("state") or 0)
        if state > 1:
            if (
                (action1.get("title") != title)
                or (action1.get("place") != place)
                or (action1.get("date") != date)
                or (action1.get("time_range") != time_range)
                or int(action1.get("max_num") or 0) != int(max_num)
            ):
                return vo(0, "Can't change Base Inf")

        if state > 3:
            return vo(1, "Can't change Inf")

        times = event_times({"open_time": open_time, "close_time": close_time,
                             "registration_deadline": registration_deadline})
        if not title.strip() or not place.strip() or not times:
            raise HTTPException(422, "请填写球局名称、场地及有效的起止和报名截止时间")
        deadline, start, end = times
        if format not in ("", "单打", "双打", "自由练球"):
            raise HTTPException(422, "请选择有效的球局类型")
        staff = fetch_one(conn, "select * from users where ID=:id", {"id": staff_user_id})
        if not staff:
            return vo(2, "User Not Exist")
        if int(staff.get("state") or 0) != 3:
            return vo(3, "User State Not Match")

        updated = {**action1, "open_time": start, "close_time": end, "registration_deadline": deadline}
        prior_times = event_times(action1)
        if state in (2, 3) and (not prior_times or prior_times[1:] != (start, end)):
            bookings = fetch_all(conn, "select user_id from records where action_id=:id", {"id": id})
            if any(conflicts(conn, row["user_id"], updated, only_member_events=True) for row in bookings):
                raise HTTPException(409, "改期会与已报名会员的自主球局重叠")

        exec_one(
            conn,
            "update actions set title=:title, place=:place, date=:date, max_num=:max_num, state=:state, open_time=:open_time, close_time=:close_time, staff_user_id=:staff_user_id, wechat_url=:wechat_url, time_range=:time_range, format=:format, level=:level, fee=:fee, description=:description, rules=:rules, registration_deadline=:deadline where ID=:id",
            {
                "id": id,
                "title": title,
                "place": place,
                "date": date,
                "max_num": max_num,
                "state": state,
                "open_time": start,
                "close_time": end,
                "staff_user_id": staff_user_id,
                "wechat_url": wechat_url,
                "format": format,
                "level": level,
                "fee": fee,
                "description": description,
                "rules": rules,
                "deadline": deadline,
                "time_range": time_range,
            },
        )
        now = club_now()
        if booking_open(updated, now) and not booking_open(action1, now):
            reopen_registration(conn, updated)
        return vo(4, "Successful!")


@router.post("/releaseAction")
def release_action(token: str = session_parameter, action_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action or action.get("venue_id"):
            return vo(-1, "No Action")

        times = event_times(action)
        if not times or club_now() >= times[0]:
            return vo(0, "报名截止时间已过或球局时间无效")
        if action["state"] == 2:
            return vo(1, "Action Has Opened")

        if int(action.get("state") or 0) not in (1, 3):
            return vo(0, "Action State Error")

        exec_one(conn, "update actions set state = :state where ID = :id", {"state": 2, "id": action_id})
        reopen_registration(conn, action)
        return vo(2, "Successful!")


@router.post("/stopRegisterAction")
def stop_register_action(token: str = session_parameter, action_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action or action.get("venue_id"):
            return vo(-1, "No Action")

        if int(action.get("state") or 0) != 2:
            return vo(0, "Action State Error")

        close_queue(conn, action_id)
        exec_one(conn, "update actions set state = :state where ID = :id", {"state": 3, "id": action_id})
        return vo(1, "Successful!")


@router.post("/stopAction")
def stop_action(token: str = session_parameter, action_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": action_id})
        if not action or action.get("venue_id"):
            return vo(-1, "No Action")

        if action["state"] not in (2, 3, 4):
            return vo(0, "Action State Error")
        times = event_times(action)
        if not times or club_now() < times[2]:
            return vo(0, "球局尚未结束")

        close_queue(conn, action_id)
        for row in fetch_all(conn, "select t.* from transfer t join records r on r.ID=t.record_id where r.action_id=:aid", {"aid": action_id}):
            remove_transfer(conn, row, "event-ended")
        finish_attendance(conn, action)
        return vo(1, "Successful!")


@router.post("/reSign")
def resign(token: str = session_parameter, record_id: int = Query(...), sign_code: str = Query("")):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        record = fetch_one(conn, "select * from records where ID = :rid and sign_code = :sc", {"rid": record_id, "sc": sign_code})
        if not record:
            return vo(-1, "Not Find")

        if int(record.get("state") or 0) == 1:
            return vo(0, "Signed")

        action = fetch_one(conn, "select * from actions where ID=:id", {"id": record["action_id"]})
        if not action or action.get("venue_id") or action["state"] not in (4, 5):
            return vo(1, "Action State Error")

        exec_one(conn, "update records set state=:s where id=:rid", {"s": 1, "rid": record_id})
        if action and action["state"] == 5 and action["checkin_opened"] and record["state"] == 0:
            params = {"uid": record["user_id"]}
            reduced = exec_one(conn, "update users set unsigned_num=unsigned_num-1 where ID=:uid and state in (0,1,2) and unsigned_num>0", params)
            if reduced:
                exec_one(conn, "update users set state=2 where ID=:uid and state=1 and unsigned_num<3", params)

        return vo(2, "Successful")


@router.post("/queryActionMembers")
def query_action_members(token: str = session_parameter, action_id: int = Query(...)):
    with tx() as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2)

        rows = fetch_all(conn, "select * from staff_member_view where action_id=:aid", {"aid": action_id})
        return vo(1, rows)


@router.post("/queryRecords")
def query_records(
    token: str = session_parameter,
    name: str = Query(""),
    title: str = Query("", max_length=80),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1)
):
    with tx() as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        offset = (page_number - 1) * page_size
        name_pattern = f"%{name}%"
        title_pattern = f"%{title}%"
        count = fetch_one(
            conn,
            "select count(*) as c from record_view where account_name like :name_pattern and action_title like :title_pattern",
            {"name_pattern": name_pattern, "title_pattern": title_pattern},
        )
        rows = fetch_all(
            conn,
            "select * from record_view where account_name like :name_pattern and action_title like :title_pattern order by id DESC limit :ps offset :off",
            {"name_pattern": name_pattern, "title_pattern": title_pattern, "ps": page_size, "off": offset},
        )
        for r in rows:
            r["sign_code"] = "隱私字段，不予顯示"
        return vo(int(count["c"]) if count else 0, rows)


@router.post("/queryWorkRecords")
def query_work_records(
    token: str = session_parameter,
    name: str = Query(""),
    title: str = Query("", max_length=80),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1)
):
    with tx() as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        offset = (page_number - 1) * page_size
        name_pattern = f"%{name}%"
        title_pattern = f"%{title}%"
        count = fetch_one(
            conn,
            "select count(*) as c from staff_action_view where staff_name like :name_pattern and action_title like :title_pattern",
            {"name_pattern": name_pattern, "title_pattern": title_pattern},
        )
        rows = fetch_all(
            conn,
            "select * from staff_action_view where staff_name like :name_pattern and action_title like :title_pattern order by id DESC limit :ps offset :off",
            {"name_pattern": name_pattern, "title_pattern": title_pattern, "ps": page_size, "off": offset},
        )
        return vo(int(count["c"]) if count else 0, rows)
