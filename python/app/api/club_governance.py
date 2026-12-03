from datetime import timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..bookings import release_booking, remove_wait
from ..club import ClubToken, Reason, administrator, audit, notify
from ..db import exec_one, fetch_all, fetch_one, tx
from ..member_events import cancel_event, event_status
from ..schedule import club_now, event_times
from .member_events import EVENTS, load_event, summary

router = APIRouter(prefix="/admin/api/club", tags=["球局治理"])


class Explanation(BaseModel):
    reason: Reason


@router.get("/overview")
def dashboard(token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        now = club_now()
        recent = 0
        for row in fetch_all(conn, "SELECT * FROM actions WHERE state IN (2,3,4)"):
            times = event_times(row)
            recent += int(bool(times and times[2] > now and times[1] <= now + timedelta(days=14)))
        return {
            "pending": fetch_one(conn, "SELECT count(*) AS n FROM users WHERE state=-1")["n"],
            "active": fetch_one(conn, "SELECT count(*) AS n FROM users WHERE state IN (2,3,4)")["n"],
            "upcoming": recent,
            "reports": fetch_one(conn, "SELECT count(*) AS n FROM event_reports WHERE resolved_at IS NULL")["n"],
            "unverified_venues": fetch_one(conn, """
                SELECT count(*) AS n FROM venues WHERE active=1 AND (
                    verification<>'verified' OR verified_on IS NULL OR verified_on<:cutoff
                )
            """, {"cutoff": (now.date() - timedelta(days=fetch_one(
                conn, "SELECT price_stale_days FROM club_rules WHERE id=1"
            )["price_stale_days"])).isoformat()})["n"],
        }


@router.get("/events")
def all_events(token: ClubToken, offset: int = Query(0, ge=0), query: str = Query("", max_length=80),
               status: str | None = None):
    with tx() as conn:
        administrator(conn, token)
        now = club_now()
        rows = fetch_all(conn, EVENTS + """
            WHERE a.state IN (2,3,4,5,6) AND (a.title LIKE :text OR a.place LIKE :text)
            ORDER BY a.open_time DESC,a.id DESC
        """, {"uid": 0, "text": f"%{query}%"})
        items = [summary(row, 0, now) for row in rows if not status or event_status(row, now) == status]
        return {"items": items[offset:offset+50], "more": len(items) > offset + 50}


@router.get("/events/{aid}/participants")
def event_participants(aid: int, token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        event = load_event(conn, aid)
        rows = fetch_all(conn, """
            SELECT u.id,u.name,r.state AS signed,'confirmed' AS participation FROM records r JOIN users u ON u.id=r.user_id
            WHERE r.action_id=:aid
            UNION ALL SELECT u.id,u.name,NULL AS signed,'waitlisted' FROM waiting w JOIN users u ON u.id=w.user_id
            WHERE w.action_id=:aid
        """, {"aid": aid})
        ended = event_status(event, club_now()) == "ended"
        for row in rows:
            row["can_resign"] = bool(event["venue_id"] and event["checkin_opened"] and ended and row["signed"] == 0)
            row["can_remove"] = row["id"] != event["staff_user_id"] and event_status(event, club_now()) in ("open", "closed")
        return {"items": rows}


@router.post("/events/{aid}/participants/{uid}/checkin")
def make_up_checkin(aid: int, uid: int, data: Explanation, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        event = load_event(conn, aid)
        now = club_now()
        if not (event["venue_id"] and event["checkin_opened"] and event_status(event, now) == "ended"):
            raise HTTPException(409, "仅已结束并开启签到的球局可补签")
        params = {"aid": aid, "uid": uid}
        if not fetch_one(conn, "SELECT 1 FROM records WHERE action_id=:aid AND user_id=:uid", params):
            raise HTTPException(404, "报名记录不存在")
        if exec_one(conn, """
            UPDATE records SET state=1,sign_time=:now WHERE action_id=:aid AND user_id=:uid AND state=0
        """, {**params, "now": now.isoformat(sep=" ", timespec="seconds")}):
            audit(conn, admin["id"], "checkin_corrected", aid, {"user_id": uid, "reason": data.reason})
        return {"ok": True}


@router.post("/events/{aid}/participants/{uid}/remove")
def remove_participant(aid: int, uid: int, data: Explanation, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        row = load_event(conn, aid)
        now = club_now()
        if row["staff_user_id"] == uid or event_status(row, now) not in ("open", "closed"):
            raise HTTPException(409, "无法移除发起人或修改已开场球局的名单")
        params = {"aid": aid, "uid": uid}
        booking = fetch_one(conn, "SELECT * FROM records WHERE action_id=:aid AND user_id=:uid", params)
        queue = fetch_one(conn, "SELECT * FROM waiting WHERE action_id=:aid AND user_id=:uid", params)
        if booking:
            release_booking(conn, booking, row, now, "admin-removed")
        if queue:
            remove_wait(conn, queue, "admin-removed")
        if booking or queue:
            audit(conn, admin["id"], "participant_removed", aid, {"user_id": uid, "reason": data.reason})
            notify(conn, uid, "removed", f"管理员已移除你在「{row['title']}」的席位。原因：{data.reason}", aid)
        return {"ok": True}


@router.post("/events/{aid}/cancel")
def admin_cancel(aid: int, data: Explanation, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        row = load_event(conn, aid)
        state = event_status(row, club_now())
        if state == "ended":
            raise HTTPException(409, "已结束球局无法取消")
        if state != "canceled":
            cancel_event(conn, row, admin["id"], data.reason)
        return {"status": "canceled"}


@router.get("/reports")
def list_reports(token: ClubToken, offset: int = Query(0, ge=0), resolved: bool = False):
    with tx() as conn:
        administrator(conn, token)
        return {"items": fetch_all(conn, """
            SELECT r.*,a.title FROM event_reports r JOIN actions a ON a.id=r.action_id
            WHERE (r.resolved_at IS NOT NULL)=:resolved ORDER BY r.id DESC LIMIT 50 OFFSET :offset
        """, {"offset": offset, "resolved": resolved})}


@router.post("/reports/{report_id}/resolve")
def resolve_report(report_id: int, data: Explanation, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        report = fetch_one(conn, "SELECT * FROM event_reports WHERE id=:id", {"id": report_id})
        if not report:
            raise HTTPException(404, "举报不存在")
        if not report["resolved_at"]:
            exec_one(conn, "UPDATE event_reports SET resolution=:reason,resolved_at=CURRENT_TIMESTAMP WHERE id=:id",
                     {"id": report_id, "reason": data.reason})
            audit(conn, admin["id"], "report_resolved", report_id, {"reason": data.reason})
            notify(conn, report["user_id"], "report_resolved", f"球局举报已处理。{data.reason}", report["action_id"])
        return {"ok": True}


@router.get("/export")
def export(token: ClubToken):
    with tx() as conn:
        administrator(conn, token, superadmin=True)
        return {
            "venues": fetch_all(conn, "SELECT id,name,district,active FROM venues ORDER BY id"),
            "events": fetch_all(conn, """
                SELECT a.id,a.format,a.venue_id,a.open_time,a.close_time,a.max_num,a.state,
                    (SELECT count(*) FROM records r WHERE r.action_id=a.id) AS confirmed
                FROM actions a WHERE a.state>=2 ORDER BY a.id
            """),
        }
