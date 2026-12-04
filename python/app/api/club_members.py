from datetime import datetime
from hashlib import sha256
from secrets import token_hex, token_urlsafe
from time import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..bookings import apply_membership_change
from ..club import ClubToken, Level, Reason, administrator, audit, member, notify
from ..db import exec_one, fetch_all, fetch_one, tx
from ..schedule import club_now, local_datetime
from ..sessions import issue_session, start_session_cookie
from ..utils import EMAIL_PATTERN, hash_password, password_error, password_matches
from .common import login_common, staff_admin

router = APIRouter(prefix="/api/club", tags=["会员"])
admin_router = APIRouter(prefix="/admin/api/club", tags=["俱乐部维护"])

MEMBERSHIP = {-3: "rejected", -1: "pending", 0: "suspended", 1: "restricted", 2: "active", 3: "active", 4: "active"}


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=128)


class Profile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    tennis_level: Level
    district: str = Field(default="", max_length=40)


class Application(Profile, Login):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    invite_code: str = Field(min_length=1, max_length=100)
    email: str = Field(default="", max_length=100)


def public_profile(user):
    keys = ("id", "username", "name", "tennis_level", "district")
    return {**{k: user[k] for k in keys}, "membership": MEMBERSHIP.get(user["state"], "suspended"),
            "legacy_staff": user["state"] == 3,
            "role": user.get("platform_role") or ("admin" if staff_admin(user) else "member")}


@router.post("/login")
def login(data: Login, response: Response):
    status, token = login_common(data.username.strip(), data.password, admin=False, application=True, response=response)
    if not token:
        if status == 0:
            raise HTTPException(403, "账号已停用，请联系俱乐部")
        raise HTTPException(401, "账号或密码有误")
    return {"membership": MEMBERSHIP[status]}


def digest(value):
    return sha256(value.encode()).hexdigest()


def consume_invite(conn, invite_code, request, username):
    now = int(time())
    # The gateway sets the address. Forwarded headers from browsers are ignored.
    address = request.headers.get("x-club-client-ip") if request.client and request.client.host != "testclient" else None
    ip = address or (request.client.host if request.client else "")
    buckets = [digest(f"user:{username.casefold()}"), digest(f"address:{ip}")]
    params = {"username": buckets[0], "address": buckets[1], "cutoff": now - 900}
    exec_one(conn, "DELETE FROM club_invite_failures WHERE attempted_at<=:cutoff", params)
    for bucket, limit in zip(buckets, (5, 30)):
        if fetch_one(conn, "SELECT count(*) AS n FROM club_invite_failures WHERE bucket=:b", {"b": bucket})["n"] >= limit:
            return (429, "邀请码尝试次数过多，请15分钟后再试")
    consumed = exec_one(conn, """
        UPDATE club_invites SET uses=uses+1
        WHERE digest=:digest AND active=1 AND expires>:now AND uses<max_uses
    """, {"digest": digest(invite_code.strip()), "now": club_now().isoformat(timespec="seconds")})
    if not consumed:
        for bucket in buckets:
            exec_one(conn, "INSERT INTO club_invite_failures(bucket,attempted_at) VALUES (:b,:now)",
                     {"b": bucket, "now": now})
        return (422, "邀请码无效、已过期或用量已满")
    return None


@router.post("/apply")
def apply(data: Application, request: Request, response: Response):
    username = data.username.strip()
    name = data.name.strip()
    email = data.email.strip()
    errors = {
        "username": "" if username else "请输入账号",
        "name": "" if name else "请输入姓名或昵称",
        "email": "邮箱格式不正确" if email and not EMAIL_PATTERN.fullmatch(email) else "",
        "password": password_error(data.password),
    }
    errors = {field: message for field, message in errors.items() if message}
    if errors:
        raise HTTPException(422, {"message": "请检查注册信息", "errors": errors})
    with tx() as conn:
        prior = fetch_one(conn, "SELECT id,state,password FROM users WHERE username=:username", {"username": username})
    if prior and (prior["state"] != -3 or not password_matches(data.password, prior["password"])):
        raise HTTPException(409, {"message": "请更换账号或检查原账号密码", "errors": {"username": "该账号已被使用"}})
    encoded = prior["password"] if prior else hash_password(data.password)
    values = {"username": username, "password": encoded, "name": name, "email": email,
              "tennis_level": data.tennis_level, "district": data.district.strip(), "member": token_hex(5).upper()}
    with tx(write=True) as conn:
        current = fetch_one(conn, "SELECT id,state,password FROM users WHERE username=:username", values)
        if current != prior:
            raise HTTPException(409, {"message": "请检查账号后重试", "errors": {"username": "账号已被使用或状态已更新"}})
        error = consume_invite(conn, data.invite_code, request, username)
        if not error:
            if prior:
                uid = prior["id"]
                exec_one(conn, """
                    UPDATE users SET platform_role='member',name=:name,email=:email,
                                     tennis_level=:tennis_level,district=:district
                    WHERE id=:id
                """, {**values, "id": uid})
                apply_membership_change(conn, uid, 2)
            else:
                exec_one(conn, """
                    INSERT INTO users(username,password,name,email,tennis_level,district,student_id,state,platform_role)
                    VALUES (:username,:password,:name,:email,:tennis_level,:district,:member,2,'member')
                """, values)
                uid = fetch_one(conn, "SELECT last_insert_rowid() AS id")["id"]
            audit(conn, uid, "invite_enrolled", uid, {"reapplied": bool(prior)})
            token = issue_session(conn, uid)
            start_session_cookie(response, conn, token)
            return {"membership": "active", "username": username}
    raise HTTPException(error[0], {"message": "邀请码验证失败", "errors": {"invite_code": error[1]}})


@router.get("/me")
def me(token: ClubToken):
    with tx() as conn:
        return public_profile(member(conn, token, active=False))


@router.put("/me")
def update_me(data: Profile, token: ClubToken):
    with tx(write=True) as conn:
        user = member(conn, token)
        exec_one(conn, "UPDATE users SET name=:name,tennis_level=:tennis_level,district=:district WHERE id=:id",
                 {**data.model_dump(), "id": user["id"]})
        return public_profile({**user, **data.model_dump()})


@router.get("/notifications")
def notifications(token: ClubToken, before: int = Query(2**63 - 1, ge=1, le=2**63 - 1)):
    with tx() as conn:
        user = member(conn, token, active=False)
        params = {"uid": user["id"], "before": before, "active": int(user["state"] in (2, 3, 4))}
        scope = " WHERE user_id=:uid AND (:active=1 OR action_id IS NULL)"
        unread = fetch_one(conn, "SELECT count(*) AS n FROM club_notifications" + scope + " AND read_at IS NULL", params)
        rows = fetch_all(conn, "SELECT * FROM club_notifications" + scope + " AND id<:before ORDER BY id DESC LIMIT 50", params)
        return {"items": rows, "unread": unread["n"]}


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: int, token: ClubToken):
    with tx(write=True) as conn:
        user = member(conn, token, active=False)
        exec_one(conn, """
            UPDATE club_notifications SET read_at=CURRENT_TIMESTAMP
            WHERE id=:id AND user_id=:uid AND read_at IS NULL AND (:active=1 OR action_id IS NULL)
        """, {"id": notification_id, "uid": user["id"], "active": int(user["state"] in (2, 3, 4))})
        return {"ok": True}


class Invite(BaseModel):
    expires: datetime
    max_uses: int = Field(ge=1, le=300)


@admin_router.get("/invites")
def current_invite(token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        invite = fetch_one(conn, """
            SELECT id,expires,max_uses,uses FROM club_invites WHERE active=1 ORDER BY id DESC LIMIT 1
        """)
        if invite:
            expires = local_datetime(invite["expires"])
            invite["expires"] = expires.isoformat(timespec="seconds") + "+08:00"
            invite["remaining"] = invite["max_uses"] - invite["uses"]
            invite["status"] = "expired" if expires <= club_now() else "active" if invite["remaining"] else "exhausted"
        return {"invite": invite}


@admin_router.post("/invites")
def rotate_invite(data: Invite, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        expires = local_datetime(data.expires).replace(microsecond=0)
        if expires <= club_now():
            raise HTTPException(422, "邀请码有效期须晚于现在")
        code = token_urlsafe(18)
        exec_one(conn, "UPDATE club_invites SET active=0 WHERE active=1")
        exec_one(conn, "INSERT INTO club_invites(digest,expires,max_uses) VALUES (:digest,:expires,:uses)",
                 {"digest": digest(code), "expires": expires.isoformat(timespec="seconds"), "uses": data.max_uses})
        aid = fetch_one(conn, "SELECT last_insert_rowid() AS id")["id"]
        audit(conn, admin["id"], "invite_rotated", aid, {"max_uses": data.max_uses, "expires": expires.isoformat()})
        return {"code": code, "id": aid}


@admin_router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: int, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        if exec_one(conn, "UPDATE club_invites SET active=0 WHERE id=:id AND active=1", {"id": invite_id}):
            audit(conn, admin["id"], "invite_revoked", invite_id, {})
        return {"ok": True}


@admin_router.get("/members")
def list_members(token: ClubToken, offset: int = Query(0, ge=0), query: str = Query("", max_length=80),
                 membership: str | None = None):
    with tx() as conn:
        administrator(conn, token)
        rows = fetch_all(conn, """
            SELECT id,username,name,state,platform_role,tennis_level,district FROM users
            WHERE (name LIKE :name OR username LIKE :name) ORDER BY state<>-1,id DESC
        """, {"name": f"%{query}%"})
        results = [public_profile(row) for row in rows]
        if membership:
            results = [row for row in results if row["membership"] == membership]
        return {"items": results[offset:offset+50], "more": len(results) > offset + 50}


class MembershipChange(BaseModel):
    action: Literal["approve", "reject", "suspend", "restore"]
    reason: Reason | None = None


@admin_router.post("/members/{uid}/membership")
def change_membership(uid: int, data: MembershipChange, token: ClubToken):
    transitions = {"approve": ((-1,), 2), "reject": ((-1,), -3), "suspend": ((1, 2, 3, 4), 0),
                   "restore": ((0, 1), 2)}
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        user = fetch_one(conn, "SELECT * FROM users WHERE id=:id", {"id": uid})
        if not user:
            raise HTTPException(404, "会员不存在")
        if (admin["id"] == uid or user.get("platform_role") == "superadmin"
                or ((staff_admin(user) or user.get("platform_role") == "admin")
                    and admin.get("platform_role") != "superadmin")):
            raise HTTPException(403, "当前账号不可修改该会员")
        before, after = transitions[data.action]
        if user["state"] not in before:
            raise HTTPException(409, "当前会员状态不支持此操作")
        if data.action in ("reject", "suspend") and not data.reason:
            raise HTTPException(422, "请填写原因")
        if user["state"] == 4 and user.get("platform_role") is None:
            exec_one(conn, "UPDATE users SET platform_role='admin' WHERE id=:id", {"id": uid})
        apply_membership_change(conn, uid, after)
        audit(conn, admin["id"], "membership_changed", uid, {"from": user["state"], "to": after, "reason": data.reason})
        message = {"approve": "入会申请已通过", "reject": "入会申请未通过", "suspend": "会员资格已停用",
                   "restore": "会员资格已恢复"}[data.action]
        notify(conn, uid, data.action, f"{message}。{data.reason or ''}")
        return {"membership": MEMBERSHIP[after]}


class RoleChange(BaseModel):
    role: Literal["member", "admin"]


@admin_router.put("/members/{uid}/role")
def change_role(uid: int, data: RoleChange, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token, superadmin=True)
        user = fetch_one(conn, "SELECT id,state,platform_role FROM users WHERE id=:id", {"id": uid})
        if not user:
            raise HTTPException(404, "会员不存在")
        if user.get("platform_role") == "superadmin":
            raise HTTPException(403, "此入口只能管理普通管理员")
        if data.role == "admin" and user["state"] not in (2, 3, 4):
            raise HTTPException(409, "仅正常会员可担任管理员")
        before = user.get("platform_role") or ("admin" if user["state"] == 4 else "member")
        if before != data.role:
            state = 2 if user["state"] == 4 else user["state"]
            exec_one(conn, "UPDATE users SET platform_role=:role WHERE id=:id", {"role": data.role, "id": uid})
            apply_membership_change(conn, uid, state)
            audit(conn, admin["id"], "role_changed", uid, {"from": before, "to": data.role})
        return {"role": data.role}


class Rules(BaseModel):
    signup_minutes: int = Field(ge=0, le=1440)
    price_stale_days: int = Field(ge=1, le=365)


@admin_router.get("/rules")
def rules(token: ClubToken):
    with tx() as conn:
        administrator(conn, token)
        return fetch_one(conn, "SELECT signup_minutes,price_stale_days FROM club_rules WHERE id=1")


@admin_router.put("/rules")
def change_rules(data: Rules, token: ClubToken):
    with tx(write=True) as conn:
        admin = administrator(conn, token)
        prior = fetch_one(conn, "SELECT signup_minutes,price_stale_days FROM club_rules WHERE id=1")
        values = data.model_dump()
        if prior != values:
            exec_one(conn, "UPDATE club_rules SET signup_minutes=:signup_minutes,price_stale_days=:price_stale_days WHERE id=1", values)
            audit(conn, admin["id"], "rules_changed", 1, {"from": prior, "to": values})
        return values


@admin_router.get("/audit")
def audit_list(token: ClubToken, offset: int = Query(0, ge=0)):
    with tx() as conn:
        administrator(conn, token, superadmin=True)
        return {"items": fetch_all(conn, """
            SELECT * FROM club_audit ORDER BY id DESC LIMIT 50 OFFSET :offset
        """, {"offset": offset})}
