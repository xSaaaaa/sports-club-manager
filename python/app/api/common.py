from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.engine import Connection

from ..db import exec_one, fetch_one, sql_binary, tx
from ..utils import EMAIL_PATTERN, password_matches, hash_password, parse_maybe_datetime, new_token


def token_verify_member(conn: Connection, token: str) -> tuple[int, dict | None]:
    # Returns (status, user_view)
    if not token:
        return -1, None

    exists = fetch_one(conn, "select count(*) as c from tokens where tokens.token=:token", {"token": token})
    if not exists or int(exists["c"]) == 0:
        return -1, None

    token_row = fetch_one(conn, "select * from tokens where tokens.token=:token", {"token": token})
    if not token_row:
        return -1, None

    expires = parse_maybe_datetime(token_row.get("out_time"))
    if not expires or expires <= datetime.now(expires.tzinfo):
        exec_one(conn, "delete from tokens where token=:token", {"token": token})
        return 0, None

    user = fetch_one(conn, "select * from user_view where ID=:user_id", {"user_id": token_row["user_id"]})
    if not user or not 1 <= int(user.get("state") or 0) != 4:
        return 0, None

    return 1, user


def token_verify_admin(conn: Connection, token: str) -> tuple[int, dict | None]:
    if not token:
        return -1, None

    exists = fetch_one(conn, "select count(*) as c from tokens where tokens.token=:token", {"token": token})
    if not exists or int(exists["c"]) == 0:
        return -1, None

    token_row = fetch_one(conn, "select * from tokens where tokens.token=:token", {"token": token})
    if not token_row:
        return -1, None

    expires = parse_maybe_datetime(token_row.get("out_time"))
    if not expires or expires <= datetime.now(expires.tzinfo):
        exec_one(conn, "delete from tokens where token=:token", {"token": token})
        return 0, None

    user = fetch_one(conn, "select * from user_view where ID=:user_id", {"user_id": token_row["user_id"]})
    if not user or int(user.get("state") or 0) != 4:
        return 0, None

    return 1, user


def issue_session(conn: Connection, uid: int) -> str:
    token = new_token()
    exec_one(conn, "delete from tokens where user_id=:uid", {"uid": uid})
    exec_one(conn, "insert into tokens(user_id, token, out_time) values (:uid, :token, :expires)",
             {"uid": uid, "token": token, "expires": datetime.now() + timedelta(hours=3)})
    return token


def login_common(username: str, password: str, *, admin: bool) -> tuple[int, str | None]:
    lookup = f"select id, username, password, state from users where {sql_binary('username')}=:username"
    params = {"username": username}
    with tx() as conn:
        user = fetch_one(conn, lookup, params)
    if not user or not password_matches(password, user["password"] or ""):
        return -2, None

    state = int(user.get("state") or 0)
    if admin and state != 4:
        return -1, None
    if not admin and state not in (1, 2, 3):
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
        return (0 if admin else state), issue_session(conn, user["id"])


def revoke_credentials(conn: Connection, uid: int) -> None:
    # Password changes and recovery revoke all previously issued login methods.
    for table in ("tokens", "equipment", "verifycode"):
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
