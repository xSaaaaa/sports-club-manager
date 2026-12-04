from __future__ import annotations

from time import time

from fastapi import Depends
from sqlalchemy.engine import Connection

from ..db import exec_one, fetch_one, sql_binary, tx
from ..sessions import issue_session, legacy_session, session_policy, session_row, start_session_cookie
from ..settings import settings
from ..utils import EMAIL_PATTERN, password_matches, hash_password


session_parameter = Depends(legacy_session)
DUMMY_PASSWORD = "scrypt$" + "0" * 32 + "$" + "0" * 48


def session_user(conn: Connection, token: str, *, admin=False) -> tuple[int, dict | None]:
    token_row = session_row(conn, token, session_policy(admin))
    if not token_row:
        return -1, None

    if min(token_row["idle_expires"], token_row["absolute_expires"]) <= int(time()):
        return 0, None

    user = fetch_one(conn, "select * from user_view where ID=:user_id", {"user_id": token_row["user_id"]})
    if user and (staff_admin(user) if admin else active_member(user) or user["state"] in (-3, -1, 1)):
        return 1, user
    return 0, None


def active_member(user: dict) -> bool:
    return user["state"] in (2, 3) or (user["state"] == 4 and bool(user.get("platform_role")))


def staff_admin(user: dict) -> bool:
    return user["state"] in (2, 3, 4) and (
        user.get("platform_role") in ("admin", "superadmin")
        or (user["state"] == 4 and user.get("platform_role") is None)
    )


def token_verify_member(conn: Connection, token: str) -> tuple[int, dict | None]:
    status, user = session_user(conn, token)
    if user and not (active_member(user) or user["state"] == 1):
        return 0, None
    return status, user


def token_verify_admin(conn: Connection, token: str) -> tuple[int, dict | None]:
    return session_user(conn, token, admin=True)


def login_common(username: str, password: str, *, admin: bool, application=False, response=None) -> tuple[int, str | None]:
    role_column = ", platform_role" if settings.is_sqlite else ""
    lookup = f"select id, username, password, state{role_column} from users where {sql_binary('username')}=:username"
    params = {"username": username}
    with tx() as conn:
        user = fetch_one(conn, lookup, params)
    encoded = (user and user["password"]) or DUMMY_PASSWORD
    valid = password_matches(password, encoded)
    if not user or not valid:
        if not encoded.startswith("scrypt$"):
            password_matches(password, DUMMY_PASSWORD)
        return -2, None

    state = int(user.get("state") or 0)
    if admin and not staff_admin(user):
        return -1, None
    if not admin and not (active_member(user) or state == 1 or (application and state in (-3, -1))):
        return state, None

    old = user["password"]
    if admin and password == "admin" and not old.startswith("scrypt$"):
        return -2, None
    upgraded = hash_password(password) if not old.startswith("scrypt$") else None
    with tx(write=True) as conn:
        if fetch_one(conn, lookup, params) != user:
            return -2, None
        if upgraded:
            exec_one(conn, "update users set password=:pwd where ID=:uid", {"pwd": upgraded, "uid": user["id"]})
        token = issue_session(conn, user["id"], admin=admin)
        if response is not None:
            start_session_cookie(response, conn, token, admin=admin)
        return (0 if admin else 2 if state == 4 else state), token


def revoke_credentials(conn: Connection, uid: int) -> None:
    # Password changes and recovery revoke all previously issued login methods.
    for table in ("club_sessions", "tokens", "equipment", "verifycode"):
        exec_one(conn, f"delete from {table} where user_id=:uid", {"uid": uid})


def replace_password(conn: Connection, uid: int, encoded: str) -> None:
    exec_one(conn, "update users set password=:pwd where ID=:uid", {"pwd": encoded, "uid": uid})
    revoke_credentials(conn, uid)


def account_password(conn: Connection, uid: int) -> str | None:
    row = fetch_one(conn, "select password from users where ID=:uid", {"uid": uid})
    return row["password"] if row else None


def update_password(token: str, old: str, new: str, *, admin: bool) -> int:
    verify = token_verify_admin if admin else token_verify_member
    with tx() as conn:
        status, user = verify(conn, token)
        if not user:
            return status
        uid = user["id"]
        stored = account_password(conn, uid)
    if not password_matches(old, stored or ""):
        return 1

    encoded = hash_password(new)
    with tx(write=True) as conn:
        status, user = verify(conn, token)
        if not user:
            return status
        if user["id"] != uid or account_password(conn, uid) != stored:
            return 1
        replace_password(conn, uid, encoded)
    return 3


def update_contact(token: str, password: str, email: str, phone: str, wechat_id: str, *, admin: bool) -> int:
    email = email.strip()
    if len(email) > 100 or (email and not EMAIL_PATTERN.fullmatch(email)) or len(phone) > 20 or len(wechat_id) > 50:
        return 2
    verify = token_verify_admin if admin else token_verify_member
    with tx() as conn:
        status, user = verify(conn, token)
        if not user:
            return status
        uid = user["id"]
        stored = account_password(conn, uid)
    if not password_matches(password, stored or ""):
        return 1

    with tx(write=True) as conn:
        status, current = verify(conn, token)
        if not current:
            return status
        if current["id"] != uid or account_password(conn, uid) != stored:
            return 1
        exec_one(conn, "update users set phone=:phone, email=:email, wechat_id=:wx where ID=:uid",
                 {"phone": phone, "email": email, "wx": wechat_id, "uid": uid})
        if (current.get("email") or "").casefold() != email.casefold():
            exec_one(conn, "delete from verifycode where user_id=:uid", {"uid": uid})
        return 3
