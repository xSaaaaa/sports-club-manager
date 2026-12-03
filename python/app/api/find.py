from __future__ import annotations

from hashlib import sha256
from secrets import token_urlsafe
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Query

from ..db import exec_one, fetch_one, tx
from ..email_service import send_reset_email
from ..response import vo
from .common import replace_password
from ..utils import hash_password, parse_maybe_datetime, EMAIL_PATTERN, PASSWORD_PATTERN

router = APIRouter(prefix="/api/find", tags=["find"])


@router.post("/queryUserName")
def query_username(name: str = Query(""), student_id: str = Query("")):
    with tx() as conn:
        if not name.strip() or not student_id.strip():
            return vo(-1, "Not Found")

        user = fetch_one(conn, "select * from user_view where name=:name and student_id=:sid", {"name": name, "sid": student_id})
        if not user:
            return vo(-1, "Not Found")

        return vo(0, user.get("username"))


@router.post("/sendResetEmail")
def send_reset_email_api(
    background: BackgroundTasks,
    username: str = Query("", max_length=30),
    email: str = Query("", max_length=100),
):
    # Keep the response identical for unknown accounts, mismatched addresses and SMTP failures.
    accepted = vo(1)
    if not EMAIL_PATTERN.fullmatch(email.strip()):
        return accepted
    with tx(write=True) as conn:
        user = fetch_one(conn, "select id, name, email, state from users where username=:name", {"name": username})
        if not user or user["state"] not in (1, 2, 3):
            return accepted
        address = (user.get("email") or "").strip()
        if address.casefold() != email.strip().casefold():
            return accepted
        uid = user["id"]
        now = datetime.now()
        last = fetch_one(conn, "select out_time from verifycode where user_id=:uid", {"uid": uid})
        expires = parse_maybe_datetime(last["out_time"]) if last else None
        if expires and now < expires - timedelta(minutes=28):
            return accepted
        code = token_urlsafe(24)
        stored_code = sha256(code.encode()).hexdigest()
        exec_one(conn, "delete from verifycode where user_id=:uid", {"uid": uid})
        exec_one(conn, "insert into verifycode(user_id, code, out_time) values (:uid, :code, :expires)",
                 {"uid": uid, "code": stored_code, "expires": now + timedelta(minutes=30)})

    background.add_task(deliver_reset_code, uid, address, user["name"] or "", code, stored_code)
    return accepted


def deliver_reset_code(uid: int, address: str, name: str, code: str, stored_code: str) -> None:
    try:
        sent = send_reset_email(address, name, code)
    except Exception:
        sent = False

    if not sent:
        # A delayed failure must never delete a newer reservation.
        with tx(write=True) as conn:
            exec_one(conn, "delete from verifycode where user_id=:uid and code=:code",
                     {"uid": uid, "code": stored_code})


@router.post("/resetPassword")
def reset_password(code: str = Query("", max_length=128), password: str = Query("")):
    if len(password) > 128 or not PASSWORD_PATTERN.fullmatch(password):
        return vo(-2, "Password Invalid!")
    if not code.strip():
        return vo(-2, "Not Found")

    params = {"code": sha256(code.strip().encode()).hexdigest()}
    lookup = """select v.user_id, v.out_time from verifycode v
                join users u on u.ID=v.user_id where v.code=:code and u.state in (1,2,3)"""
    with tx() as conn:
        reservation = fetch_one(conn, lookup, params)
    expires = parse_maybe_datetime(reservation["out_time"]) if reservation else None
    if not expires or datetime.now() >= expires:
        return vo(-2, "Not Found")

    encoded = hash_password(password)
    with tx(write=True) as conn:
        current = fetch_one(conn, lookup, params)
        if current != reservation or datetime.now() >= expires:
            return vo(-2, "Not Found")
        replace_password(conn, reservation["user_id"], encoded)
        return vo(0, "Successfully!")
