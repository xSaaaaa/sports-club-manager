from __future__ import annotations

from fastapi import APIRouter, Query

from ..db import exec_one, fetch_one, tx
from ..response import vo
from ..utils import PASSWORD_PATTERN
from .common import login_common, token_verify_admin, update_contact, update_password

router = APIRouter(prefix="/admin/api/user", tags=["admin-user"])


@router.post("/login")
def admin_login(username: str = Query(""), password: str = Query("")):
    status, session = login_common(username, password, admin=True)
    return vo(status, session)


@router.post("/verify")
def verify(token: str = Query("")):
    with tx() as conn:
        status, user_view = token_verify_admin(conn, token)
        return vo(status, user_view)


@router.post("/password")
def change_password(token: str = Query(""), origin_pass: str = Query(""), new_pass: str = Query("")):
    if len(new_pass) > 128 or not PASSWORD_PATTERN.fullmatch(new_pass):
        return vo(-2, "Password Invalid!")

    return vo(update_password(token, origin_pass, new_pass, admin=True))


@router.post("/contact")
def contact(
    token: str = Query(""),
    origin_pass: str = Query(""),
    email: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
):
    return vo(update_contact(token, origin_pass, email, phone, wechat_id, admin=True))


@router.post("/logout")
def logout(token: str = Query("")):
    # Java returns int
    with tx(write=True) as conn:
        exists = fetch_one(conn, "select count(*) as c from tokens where tokens.token=:token", {"token": token})
        if not exists or int(exists["c"]) == 0:
            return -1
        exec_one(conn, "delete from tokens where token=:token", {"token": token})
        return 0
