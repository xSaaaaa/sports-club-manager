from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from ..bookings import release_booking, remove_wait
from ..club import ClubToken, Level, Reason, RequestKey, audit, member, notify, replay
from ..db import exec_one, fetch_all, fetch_one, tx
from ..member_events import (
    DETAIL_FIELDS, EVENT_FIELDS, add_seat, cancel_event, conflicts, event_status,
    fill_member_queue, level_eligible, notify_event, signup_deadline,
)
from ..schedule import CLUB_TZ, booking_open, club_now, event_times, local_datetime
from .common import active_member

router = APIRouter(prefix="/api/club/events", tags=["球局"])
Format = Literal["单打", "双打", "对拉", "训练", "其他"]
EventStatus = Literal["open", "closed", "playing", "ended", "canceled"]
Category = Literal["organized", "confirmed", "waitlisted", "history"]
Money = Annotated[int, Field(ge=0, le=1000000)]


class EventForm(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    format: Format
    venue_id: int = Field(gt=0)
    court_type_id: int | None = Field(default=None, gt=0)
    court_number: str = Field(default="", max_length=40)
    open_time: datetime
    close_time: datetime
    max_num: int = Field(default=4, ge=2, le=16)
    level_min: Level | None = None
    level_max: Level | None = None
    booking_status: Literal["pending", "confirmed"] = "pending"
    fee_min: Money | None = None
    fee_max: Money | None = None
    fee_note: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def ranges(self):
        for lo, hi in ((self.level_min, self.level_max), (self.fee_min, self.fee_max)):
            if (lo is None) != (hi is None) or (lo is not None and lo > hi):
                raise ValueError("范围需成对填写且上限不能低于下限")
        return self


class EventUpdate(EventForm):
    version: int = Field(ge=1)


class Join(BaseModel):
    accept_auto_promotion: bool = False


class Manage(BaseModel):
    version: int = Field(ge=1)
    operation: Literal["close", "reopen", "cancel"]
    deadline: datetime | None = None
    reason: Reason | None = None


EVENTS = """
    SELECT a.*,v.name AS venue_name,v.district,
      (SELECT count(*) FROM records r WHERE r.action_id=a.id) AS confirmed,
      (SELECT count(*) FROM waiting w WHERE w.action_id=a.id) AS queued,
      (SELECT id FROM records r WHERE r.action_id=a.id AND r.user_id=:uid) AS my_record,
      (SELECT rank FROM waiting w WHERE w.action_id=a.id AND w.user_id=:uid) AS my_queue,
      (SELECT 1 FROM club_history h WHERE h.kind IN ('records','waiting')
       AND h.reason IN ('member-cancelled','membership-changed')
       AND json_extract(h.payload,'$.action_id')=a.id AND json_extract(h.payload,'$.user_id')=:uid
       LIMIT 1) AS my_past
    FROM actions a LEFT JOIN venues v ON v.id=a.venue_id
"""


def iso(value):
    parsed = local_datetime(value)
    return parsed.replace(tzinfo=CLUB_TZ).isoformat() if parsed else None


def summary(row, uid, now):
    result = {k: row[k] for k in EVENT_FIELDS}
    for key in ("open_time", "close_time"):
        result[key] = iso(result[key])
    status = event_status(row, now)
    owner = row["staff_user_id"] == uid
    return {
        **result, "id": row["id"], "venue_name": row["venue_name"] or row["place"],
        "district": row["district"], "confirmed": row["confirmed"], "status": status,
        "legacy": row["venue_id"] is None, "owner": owner, "my_queue": row["my_queue"],
        "my_confirmed": row["my_record"] is not None, "version": row["version"],
        "deadline": iso(row["registration_deadline"]), "cancel_reason": row["cancel_reason"],
        "has_other_participants": owner and bool(row["queued"] or row["confirmed"] > 1),
        "legacy_fee": row["fee"] if row["venue_id"] is None else None,
        "legacy_level": row["level"] if row["venue_id"] is None else None,
    }


def load_event(conn, aid):
    row = fetch_one(conn, "SELECT * FROM actions WHERE id=:id AND state IN (2,3,4,5,6)", {"id": aid})
    if not row:
        raise HTTPException(404, "球局不存在")
    return row


def managed(conn, aid, uid, version, now):
    row = load_event(conn, aid)
    if row["staff_user_id"] != uid:
        raise HTTPException(403, "仅发起人可管理球局")
    if row["venue_id"] is None or event_status(row, now) not in ("open", "closed"):
        raise HTTPException(409, "当前球局无法修改")
    if row["version"] != version:
        raise HTTPException(409, "球局已更新，请刷新后重试")
    return row


def form_values(conn, data, uid, now, current=None):
    values = data.model_dump(include=set(EVENT_FIELDS))
    original = current or {}
    start, end = map(local_datetime, (data.open_time, data.close_time))
    values.update(open_time=start, close_time=end)
    schedule_changed = not current or any(values[key] != local_datetime(original[key]) for key in ("open_time", "close_time"))
    if start is None or end is None or (schedule_changed and (
        not now + timedelta(minutes=30) <= start <= now + timedelta(days=90)
        or not timedelta(minutes=30) <= end - start <= timedelta(hours=6)
    )):
        raise HTTPException(422, "开始时间须在30分钟至90天内，球局时长须为30分钟至6小时")
    if values["venue_id"] != original.get("venue_id") or values["court_type_id"] != original.get("court_type_id"):
        venue = fetch_one(conn, "SELECT name FROM venues WHERE id=:id AND active=1", {"id": data.venue_id})
        court = data.court_type_id
        if not venue or (court and not fetch_one(conn, """
            SELECT 1 FROM court_types WHERE id=:id AND venue_id=:venue AND active=1
        """, {"id": court, "venue": data.venue_id})):
            raise HTTPException(422, "请选择已上架的场馆和场地类型")
        values["place"] = venue["name"]
    else:
        values["place"] = current["place"]
    values["date"] = start.date().isoformat()
    values["time_range"] = f"{start:%H:%M} – {end:%H:%M}"
    values["registration_deadline"] = signup_deadline(conn, start) if (
        not current or start != local_datetime(current["open_time"])
    ) else local_datetime(current["registration_deadline"])
    if schedule_changed and conflicts(conn, uid, {**values, "id": original.get("id", 0)}):
        raise HTTPException(409, "与已报名的其他球局时间重叠")
    return {key: value.isoformat(sep=" ", timespec="seconds") if isinstance(value, datetime) else value
            for key, value in values.items()}


@router.get("")
def list_events(token: ClubToken, category: Category | None = None, day: date | None = None,
                district: str | None = None, format: Format | None = None, level: Level | None = None,
                status: EventStatus | None = None, offset: int = Query(0, ge=0)):
    with tx() as conn:
        uid = member(conn, token)["id"]
        now = club_now()
        rows = fetch_all(conn, EVENTS + """
            WHERE a.state IN (2,3,4,5,6) ORDER BY a.open_time,a.id
        """, {"uid": uid})
        items = []
        for row in rows:
            times = event_times(row)
            state = event_status(row, now)
            history = row["venue_id"] is None or state in ("ended", "canceled")
            owned = row["staff_user_id"] == uid
            confirmed = row["my_record"] is not None
            queued = row["my_queue"] is not None
            if category:
                included = {
                    "organized": owned and not history, "confirmed": confirmed and not history,
                    "waitlisted": queued and not history,
                    "history": ((owned or confirmed or queued) and history)
                        or (bool(row["my_past"]) and not (owned or confirmed or queued)),
                }[category]
            else:
                included = bool(not history and times and now < times[1] and (status == state if status else state == "open"))
            if (included and (not day or times and times[1].date() == day)
                    and (not district or row["district"] == district)
                    and (not format or row["format"] == format)
                    and (level is None or level_eligible(row, level))):
                items.append(summary(row, uid, now))
        if category == "history":
            items.reverse()
        return {"items": items[offset:offset + 50], "more": len(items) > offset + 50}


@router.get("/{aid}")
def detail(aid: int, token: ClubToken):
    with tx() as conn:
        uid = member(conn, token)["id"]
        row = fetch_one(conn, EVENTS + " WHERE a.id=:aid AND a.state IN (2,3,4,5,6)", {"uid": uid, "aid": aid})
        if not row:
            raise HTTPException(404, "球局不存在")
        now = club_now()
        info = summary(row, uid, now)
        info["organizer"] = fetch_one(conn, "SELECT name,tennis_level FROM users WHERE id=:id",
                                     {"id": row["staff_user_id"]})
        info["participants"] = fetch_all(conn, """
            SELECT u.name,u.tennis_level FROM records r JOIN users u ON r.user_id=u.id
            WHERE r.action_id=:aid ORDER BY r.id
        """, {"aid": aid})
        if info["owner"]:
            info["queue"] = fetch_all(conn, """
                SELECT u.name,u.tennis_level FROM waiting w JOIN users u ON w.user_id=u.id
                WHERE w.action_id=:aid ORDER BY w.queued_at,w.id
            """, {"aid": aid})
        times = event_times(row)
        info["late_leave"] = bool(times and times[1] - timedelta(hours=2) < now < times[1])
        info["checkin_opened"] = row["checkin_opened"] == 1
        if info["checkin_opened"] and not info["legacy"] and row["my_record"]:
            record = fetch_one(conn, """
                SELECT sign_code,state FROM records WHERE id=:id AND user_id=:uid AND action_id=:aid
            """, {"id": row["my_record"], "uid": uid, "aid": aid})
            if not record:
                return info
            info["checkin_code"] = record["sign_code"] if record["state"] == 0 and info["status"] == "playing" else None
            info["checked_in"] = record["state"] == 1
        return info


class Checkin(BaseModel):
    code: str = Field(default="", max_length=128)


@router.post("/{aid}/checkin")
def checkin(aid: int, data: Checkin, token: ClubToken):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]
        row = load_event(conn, aid)
        now = club_now()
        if row["staff_user_id"] != uid:
            raise HTTPException(403, "仅发起人可办理签到")
        if not row["venue_id"] or event_status(row, now) != "playing":
            raise HTTPException(409, "仅球局进行期间可办理签到")
        if not data.code:
            if not row["checkin_opened"]:
                exec_one(conn, "UPDATE actions SET checkin_opened=1 WHERE id=:id", {"id": aid})
                audit(conn, uid, "checkin_opened", aid, {})
            return {"ok": True}
        if not row["checkin_opened"]:
            raise HTTPException(409, "请先开启签到")
        record = fetch_one(conn, """
            SELECT r.id,r.state,u.state AS member_state,u.platform_role FROM records r JOIN users u ON u.id=r.user_id
            WHERE r.action_id=:aid AND r.sign_code=:code
        """, {"aid": aid, "code": data.code.strip()})
        if not record or not active_member({"state": record["member_state"], "platform_role": record["platform_role"]}):
            raise HTTPException(404, "签到码无效")
        if not record["state"]:
            exec_one(conn, "UPDATE records SET state=1,sign_time=:now WHERE id=:id",
                     {"id": record["id"], "now": now.isoformat(sep=" ", timespec="seconds")})
            audit(conn, uid, "checked_in", aid, {"record_id": record["id"]})
        return {"ok": True}


@router.post("", status_code=201)
def create_event(data: EventForm, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]

        def create():
            fields = form_values(conn, data, uid, club_now())
            columns = ",".join(fields)
            bound = ",".join(f":{field}" for field in fields)
            exec_one(conn, f"INSERT INTO actions({columns},staff_user_id,state) VALUES ({bound},:uid,2)",
                     {**fields, "uid": uid})
            aid = fetch_one(conn, "SELECT last_insert_rowid() AS id")["id"]
            add_seat(conn, aid, uid)
            audit(conn, uid, "event_created", aid, {})
            return {"id": aid, "confirmed": 1, "max_num": data.max_num}

        return replay(conn, uid, "event.create", key, data.model_dump(mode="json"), create)


@router.put("/{aid}")
def edit_event(aid: int, data: EventUpdate, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]

        def update():
            now = club_now()
            row = managed(conn, aid, uid, data.version, now)
            fields = form_values(conn, data, uid, now, row)
            changed = {k for k in EVENT_FIELDS if fields[k] != row[k]}
            if not changed:
                return {"id": aid, "version": row["version"]}
            if changed - DETAIL_FIELDS and fetch_one(conn, """
                SELECT 1 FROM records WHERE action_id=:aid AND user_id<>:uid
                UNION ALL SELECT 1 FROM waiting WHERE action_id=:aid LIMIT 1
            """, {"aid": aid, "uid": uid}):
                raise HTTPException(409, "已有其他报名或候补，关键条件变更需取消后重发")
            setters = ",".join(f"{field}=:{field}" for field in fields)
            exec_one(conn, f"UPDATE actions SET {setters},version=version+1 WHERE id=:id", {**fields, "id": aid})
            audit(conn, uid, "event_updated", aid, {"fields": sorted(changed)})
            notify_event(conn, row, "updated", f"「{row['title']}」的球局信息已更新。", exclude=uid)
            return {"id": aid, "version": row["version"] + 1}

        return replay(conn, uid, f"event.edit.{aid}", key, data.model_dump(mode="json"), update)


@router.post("/{aid}/registration")
def manage_event(aid: int, data: Manage, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]

        def manage():
            now = club_now()
            row = managed(conn, aid, uid, data.version, now)
            deadline, start, _ = event_times(row)
            if data.operation == "cancel":
                if not data.reason:
                    raise HTTPException(422, "请填写取消原因")
                cancel_event(conn, row, uid, data.reason)
                return {"status": "canceled", "version": row["version"] + 1}
            state = 3
            if data.operation == "reopen":
                deadline = local_datetime(data.deadline) if data.deadline else deadline
                if not now < deadline <= start:
                    raise HTTPException(422, "请设置晚于现在且不晚于开场的报名截止时间")
                state = 2
            exec_one(conn, """
                UPDATE actions SET state=:state,registration_deadline=:deadline,version=version+1 WHERE id=:id
            """, {"id": aid, "state": state, "deadline": deadline.isoformat(sep=" ", timespec="seconds")})
            if state == 2:
                fill_member_queue(conn, row)
            audit(conn, uid, data.operation, aid, {"deadline": iso(deadline)})
            return {"status": "open" if state == 2 else "closed", "version": row["version"] + 1}

        return replay(conn, uid, f"event.manage.{aid}", key, data.model_dump(mode="json"), manage)


@router.post("/{aid}/join")
def join_event(aid: int, data: Join, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        user = member(conn, token)
        uid = user["id"]

        def join():
            row = load_event(conn, aid)
            if row["venue_id"] is None:
                raise HTTPException(409, "请使用历史球局入口")
            params = {"aid": aid, "uid": uid}
            if fetch_one(conn, "SELECT id FROM records WHERE action_id=:aid AND user_id=:uid", params):
                return {"participation": "confirmed"}
            if fetch_one(conn, "SELECT id FROM waiting WHERE action_id=:aid AND user_id=:uid", params):
                return {"participation": "waitlisted"}
            now = club_now()
            if not booking_open(row, now):
                raise HTTPException(409, "球局已停止报名")
            if not level_eligible(row, user["tennis_level"]):
                raise HTTPException(409, "自评水平不符合本场要求")
            if conflicts(conn, uid, row):
                raise HTTPException(409, "与已报名的其他球局时间重叠")
            count = fill_member_queue(conn, row)
            if count < row["max_num"]:
                add_seat(conn, aid, uid)
                notify(conn, uid, "joined", f"已报名「{row['title']}」。", aid)
                return {"participation": "confirmed"}
            if not data.accept_auto_promotion:
                raise HTTPException(409, "球局已满，需同意自动补位才能候补")
            exec_one(conn, """
                INSERT INTO waiting(user_id,action_id,rank,queued_at) VALUES
                (:uid,:aid,(SELECT count(*)+1 FROM waiting WHERE action_id=:aid),:now)
            """, {**params, "now": now.isoformat(timespec="microseconds")})
            notify(conn, uid, "waitlisted", f"已加入「{row['title']}」候补。", aid)
            return {"participation": "waitlisted"}

        return replay(conn, uid, f"event.join.{aid}", key, data.model_dump(), join)


@router.post("/{aid}/leave")
def leave_event(aid: int, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]

        def leave():
            now = club_now()
            row = load_event(conn, aid)
            if row["venue_id"] is None or event_status(row, now) not in ("open", "closed"):
                raise HTTPException(409, "当前球局无法退出")
            if row["staff_user_id"] == uid:
                raise HTTPException(409, "发起人可取消球局")
            params = {"aid": aid, "uid": uid}
            booking = fetch_one(conn, "SELECT * FROM records WHERE action_id=:aid AND user_id=:uid", params)
            if booking:
                release_booking(conn, booking, row, now, "member-cancelled")
            wait = fetch_one(conn, "SELECT * FROM waiting WHERE action_id=:aid AND user_id=:uid", params)
            if wait:
                remove_wait(conn, wait, "member-cancelled")
            return {"late": bool(booking and event_times(row)[1] - now < timedelta(hours=2))}

        return replay(conn, uid, f"event.leave.{aid}", key, {}, leave)


class Report(BaseModel):
    reason: Reason


@router.post("/{aid}/report")
def report_event(aid: int, data: Report, token: ClubToken, key: RequestKey):
    with tx(write=True) as conn:
        uid = member(conn, token)["id"]
        load_event(conn, aid)

        def report():
            written = exec_one(conn, """
                INSERT OR IGNORE INTO event_reports(action_id,user_id,reason) VALUES (:aid,:uid,:reason)
            """, {"aid": aid, "uid": uid, "reason": data.reason})
            if written:
                audit(conn, uid, "event_reported", aid, {})
            return {"reported": True}

        return replay(conn, uid, f"event.report.{aid}", key, data.model_dump(), report)
