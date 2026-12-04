from __future__ import annotations

from fastapi import APIRouter, Query

from ..attendance import COUNT_ABSENCES
from ..bookings import apply_membership_change
from ..club import audit, notify
from ..db import exec_one, fetch_all, fetch_one, tx
from ..response import vo
from ..utils import EMAIL_PATTERN, hash_password, password_error
from ..settings import settings
from .common import session_parameter, replace_password, staff_admin, token_verify_admin

router = APIRouter(prefix="/admin/api/member", tags=["admin-member"])


def _user_to_view(row: dict) -> dict:
    # Match Java UserView fields
    keys = {"id", "username", "name", "phone", "state", "wechat_id", "email", "student_id", "card_id", "unsigned_num"}
    return {k: row.get(k) for k in keys}


@router.post("/queryMembers")
def query_members(
    token: str = session_parameter,
    name: str = Query(""),
    student_id: str = Query(""),
    state: int = Query(-1),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1),
):
    with tx() as conn:
        ok, _ = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        offset = (page_number - 1) * page_size
        name_pattern = f"%{name}%"
        sid_pattern = f"%{student_id}%"
        if state == -1:
            count = fetch_one(
                conn,
                "select count(*) as c from users where name like :name_pattern and student_id like :sid_pattern and state >= 0",
                {"name_pattern": name_pattern, "sid_pattern": sid_pattern},
            )
            rows = fetch_all(
                conn,
                "select * from users where name like :name_pattern and student_id like :sid_pattern and state >= 0 limit :ps offset :off",
                {"name_pattern": name_pattern, "sid_pattern": sid_pattern, "ps": page_size, "off": offset},
            )
        else:
            count = fetch_one(
                conn,
                "select count(*) as c from users where name like :name_pattern and student_id like :sid_pattern and state = :state",
                {"name_pattern": name_pattern, "sid_pattern": sid_pattern, "state": state},
            )
            rows = fetch_all(
                conn,
                "select * from users where name like :name_pattern and student_id like :sid_pattern and state = :state limit :ps offset :off",
                {"name_pattern": name_pattern, "sid_pattern": sid_pattern, "state": state, "ps": page_size, "off": offset},
            )

        return vo(int(count["c"]) if count else 0, [_user_to_view(r) for r in rows])


@router.post("/queryReviewMembers")
def query_review_members(
    token: str = session_parameter,
    name: str = Query(""),
    student_id: str = Query(""),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1),
):
    with tx() as conn:
        ok, _ = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        offset = (page_number - 1) * page_size
        name_pattern = f"%{name}%"
        sid_pattern = f"%{student_id}%"
        count = fetch_one(
            conn,
            "select count(*) as c from users where name like :name_pattern and student_id like :sid_pattern and state = -1",
            {"name_pattern": name_pattern, "sid_pattern": sid_pattern},
        )
        rows = fetch_all(
            conn,
            "select * from users where name like :name_pattern and student_id like :sid_pattern and state = -1 limit :ps offset :off",
            {"name_pattern": name_pattern, "sid_pattern": sid_pattern, "ps": page_size, "off": offset},
        )
        return vo(int(count["c"]) if count else 0, [_user_to_view(r) for r in rows])


@router.post("/queryUnsignedMembers")
def query_unsigned_members(
    token: str = session_parameter,
    name: str = Query(""),
    student_id: str = Query(""),
    page_size: int = Query(10, ge=1, le=100),
    page_number: int = Query(1, ge=1),
):
    with tx() as conn:
        ok, _ = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        offset = (page_number - 1) * page_size
        name_pattern = f"%{name}%"
        sid_pattern = f"%{student_id}%"
        count = fetch_one(
            conn,
            "select count(*) as c from users where state >= 0 and state < 3 and name like :name_pattern and student_id like :sid_pattern",
            {"name_pattern": name_pattern, "sid_pattern": sid_pattern},
        )
        rows = fetch_all(
            conn,
            "select * from users where state >= 0 and state < 3 and name like :name_pattern and student_id like :sid_pattern "
            "order by unsigned_num DESC, id ASC limit :ps offset :off",
            {"name_pattern": name_pattern, "sid_pattern": sid_pattern, "ps": page_size, "off": offset},
        )
        return vo(int(count["c"]) if count else 0, [_user_to_view(r) for r in rows])


@router.post("/updateUserInf")
def update_user_inf(
    token: str = session_parameter,
    id: int = Query(...),
    username: str = Query(""),
    state: int = Query(..., ge=-1, le=4),
    name: str = Query(""),
    student_id: str = Query(""),
    card_id: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
    email: str = Query(""),
):
    with tx(write=True) as conn:
        ok, admin = token_verify_admin(conn, token)
        if ok <= 0 or not admin:
            return vo(-2, "Login Error")

        if int(admin["id"]) == int(id) and int(state) != int(admin.get("state") or 0):
            return vo(-1, "Banned Update Myself")

        username = username.strip()
        name = name.strip()
        email = email.strip()
        if (not username or len(username) > 30 or not name or len(name) > 40 or len(email) > 100
                or (email and not EMAIL_PATTERN.fullmatch(email)) or len(phone) > 20
                or len(student_id) > 32 or len(card_id) > 32 or len(wechat_id) > 50):
            return vo(0, "会员资料格式无效")

        existing = fetch_one(conn, "select * from users where username=:u", {"u": username})
        if existing and int(existing.get("id") or 0) != int(id):
            return vo(0, "Username Repeated")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": id})
        if not user:
            return vo(1, "User Not Exist")
        if state == 4 or staff_admin(user) or user.get("platform_role") in ("admin", "superadmin"):
            return vo(-1, "请在俱乐部维护中管理平台权限")

        # state transitions logic
        if int(user.get("state") or 0) == 3 and int(state) != 3:
            in_charge = fetch_one(conn, "select count(*) as c from actions where staff_user_id=:uid and state != 5", {"uid": id})
            if in_charge and int(in_charge["c"]) > 0:
                return vo(2, "User Actions Exists")
            exec_one(conn, "update users set unsigned_num=:num where id=:uid", {"num": 0, "uid": id})

        if int(user["state"]) != state:
            apply_membership_change(conn, id, state)
            if settings.is_sqlite:
                audit(conn, admin["id"], "membership_changed", id, {"from": user["state"], "to": state})
                if user["state"] == -1 and state in (2, 3):
                    notify(conn, id, "approve", "入会申请已通过。")
            if state == 3:
                finished = fetch_one(conn, "select count(*) as c from actions where staff_user_id=:uid and state=5", {"uid": id})
                exec_one(conn, "update users set unsigned_num=:num where ID=:uid", {"num": finished["c"], "uid": id})
        if (user.get("email") or "").casefold() != email.casefold():
            exec_one(conn, "delete from verifycode where user_id=:uid", {"uid": id})

        exec_one(
            conn,
            "update users set username=:username, name=:name, card_id=:card_id, phone=:phone, state=:state, wechat_id=:wechat_id, email=:email, student_id=:student_id where ID=:id",
            {
                "id": id,
                "username": username,
                "state": state,
                "name": name,
                "card_id": card_id,
                "phone": phone,
                "wechat_id": wechat_id,
                "email": email,
                    "student_id": student_id,
            },
        )
        return vo(3, "Successfully")


@router.post("/updateUserPassword")
def update_user_password(token: str = session_parameter, user_id: int = Query(...), password: str = Query("")):
    if error := password_error(password):
        return vo(-2, error)

    with tx() as conn:
        _, admin = token_verify_admin(conn, token)
        if not admin:
            return vo(-2, "Login Error")
        if admin["id"] == user_id:
            return vo(-1, "Banned Update Myself")
        if not fetch_one(conn, "select 1 from users where ID=:id", {"id": user_id}):
            return vo(0, "User Not Exist")
    encoded = hash_password(password)
    with tx(write=True) as conn:
        ok, admin = token_verify_admin(conn, token)
        if ok <= 0 or not admin:
            return vo(-2, "Login Error")

        if int(admin["id"]) == int(user_id):
            return vo(-1, "Banned Update Myself")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": user_id})
        if not user:
            return vo(0, "User Not Exist")
        if staff_admin(user) or user.get("platform_role") in ("admin", "superadmin"):
            return vo(-1, "无法重置管理员的密码")

        replace_password(conn, user_id, encoded)
        if settings.is_sqlite:
            audit(conn, admin["id"], "password_reset", user_id, {})
        return vo(1, "Successfully")


@router.post("/deleteUser")
def delete_user(token: str = session_parameter, user_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, admin = token_verify_admin(conn, token)
        if ok <= 0 or not admin:
            return vo(-2, "Login Error")

        if int(admin["id"]) == int(user_id):
            return vo(-1, "Banned Update Myself")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": user_id})
        if not user:
            return vo(0, "User Not Exist")
        if staff_admin(user) or user.get("platform_role") in ("admin", "superadmin"):
            return vo(-1, "无法删除管理员")
        if settings.is_sqlite and user["state"] in (-1, -3):
            if user["state"] == -1:
                apply_membership_change(conn, user_id, -3)
                audit(conn, admin["id"], "membership_changed", user_id, {"from": -1, "to": -3})
                notify(conn, user_id, "reject", "入会申请未通过，可使用新邀请码重新申请。")
            return vo(2, "审核拒绝已保存")

        if int(user.get("state") or 0) == 3:
            in_charge = fetch_one(conn, "select count(*) as c from actions where staff_user_id=:uid and state != 5", {"uid": user_id})
            if in_charge and int(in_charge["c"]) > 0:
                return vo(1, "User Actions Exists")

        params = {"id": user_id}
        if any(fetch_one(conn, sql, params) for sql in (
            "select 1 from records where user_id=:id limit 1",
            "select 1 from waiting where user_id=:id limit 1",
            "select 1 from actions where staff_user_id=:id limit 1",
        )):
            return vo(1, "该账号有关联球局记录，请停用账号")
        if fetch_one(conn, """select 1 from club_history where kind='records'
                   and cast(json_extract(payload,'$.user_id') as integer)=:id limit 1""", params):
            return vo(1, "该账号有关联球局记录，请停用账号")
        for table in ("club_sessions", "tokens", "equipment", "verifycode", "oauth_identities"):
            exec_one(conn, f"delete from {table} where user_id=:id", params)
        exec_one(conn, "delete from transfer where send_user_id=:id or receive_user_id=:id", params)
        exec_one(conn, "delete from users where ID=:id", params)
        if settings.is_sqlite:
            audit(conn, admin["id"], "member_deleted", user_id, {})
        return vo(2, "Successfully")


@router.post("/passUser")
def pass_user(token: str = session_parameter, user_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": user_id})
        if not user or user["state"] != -1:
            return vo(0, "User Not Exist")

        apply_membership_change(conn, user_id, 2)
        if settings.is_sqlite:
            audit(conn, admin["id"], "membership_changed", user_id, {"from": -1, "to": 2})
            notify(conn, user_id, "approve", "入会申请已通过。")
        return vo(1, "Successfully")


@router.post("/clearUserUnsigned")
def clear_user_unsigned(token: str = session_parameter, user_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": user_id})
        if not user:
            return vo(0, "User Not Exist")

        if int(user.get("state") or 0) not in (0, 1, 2):
            return vo(1, "User Kind Not Match")

        u = exec_one(conn, "update users set unsigned_num=:num where id=:uid", {"num": 0, "uid": user_id})
        if user["state"] == 1:
            apply_membership_change(conn, user_id, 2)
        return vo(2, f"Successfully:{bool(u)}")


@router.post("/resetUserUnsigned")
def reset_user_unsigned(token: str = session_parameter, user_id: int = Query(...)):
    with tx(write=True) as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-2, "Login Error")

        user = fetch_one(conn, "select * from users where ID=:id", {"id": user_id})
        if not user:
            return vo(0, "User Not Exist")

        if int(user.get("state") or 0) not in (0, 1, 2):
            return vo(1, "User Kind Not Match")

        num = fetch_one(
            conn,
            COUNT_ABSENCES + " and r.user_id=:uid",
            {"uid": user_id},
        )
        u = exec_one(conn, "update users set unsigned_num=:num where id=:uid", {"num": int(num["c"]) if num else 0, "uid": user_id})
        if user["state"] == 2 and num and int(num["c"]) >= 3:
            apply_membership_change(conn, user_id, 1)
        return vo(2, f"Successfully1:{bool(u)}")


@router.post("/queryStaffMembers")
def query_staff_members(token: str = session_parameter, name: str = Query(""), select_id: int = Query(-1)):
    with tx() as conn:
        ok, _admin = token_verify_admin(conn, token)
        if ok <= 0:
            return vo(-1)

        rows = fetch_all(
            conn,
            "select * from users where name like :name_pattern and state = 3 and id != :select_id order by unsigned_num ASC limit 5",
            {"name_pattern": f"%{name}%", "select_id": select_id},
        )
        out = [_user_to_view(r) for r in rows]
        if select_id != -1:
            sel = fetch_one(conn, "select * from user_view where ID=:id", {"id": select_id})
            if sel:
                out.insert(0, sel)
        return vo(1, out)


@router.post("/queryInboxData")
def query_inbox_data(token: str = session_parameter):
    with tx() as conn:
        ok, admin = token_verify_admin(conn, token)
        if ok <= 0 or not admin:
            return vo(-1)

        total_actions = fetch_one(conn, "select count(*) as c from actions where title like :t_pattern", {"t_pattern": "%%"})
        total_members = fetch_one(conn, "select count(*) as c from users where state < 3 and state >= 0")
        total_stuffs = fetch_one(conn, "select count(*) as c from users where name like :n_pattern and student_id like :s_pattern and state = 3", {"n_pattern": "%%", "s_pattern": "%%"})
        total_records = fetch_one(conn, "select count(*) as c from records")
        total_unsigned = fetch_one(conn, COUNT_ABSENCES)
        finished_actions = fetch_one(conn, "select count(*) as c from actions where title like :t_pattern and state=5", {"t_pattern": "%%"})

        unsign_list = fetch_all(conn, "select * from users where state >= 0 and state < 3 order by unsigned_num DESC, id ASC limit 5")
        stuff_list = fetch_all(conn, "select * from users where state = 3 order by unsigned_num DESC, id ASC limit 5")

        inbox = {
            "user_inf": admin,
            "totalActions": int(total_actions["c"]) if total_actions else 0,
            "totalMembers": int(total_members["c"]) if total_members else 0,
            "totalStuffs": int(total_stuffs["c"]) if total_stuffs else 0,
            "totalRecords": int(total_records["c"]) if total_records else 0,
            "totalUnsignedRecords": int(total_unsigned["c"]) if total_unsigned else 0,
            "avarageWorkTimes": (
                (float(finished_actions["c"]) / float(total_stuffs["c"])) if total_stuffs and int(total_stuffs["c"]) > 0 else 0.0
            ),
            "UnsignMemberList": [_user_to_view(r) for r in unsign_list],
            "StuffMemberList": [_user_to_view(r) for r in stuff_list],
        }

        return vo(1, inbox)
