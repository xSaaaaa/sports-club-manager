from __future__ import annotations

from fastapi import APIRouter, Query

from ..db import exec_one, fetch_one, tx
from ..response import vo
from ..utils import hash_password, password_matches, PASSWORD_PATTERN
from .common import login_common, token_verify_admin

router = APIRouter(prefix="/admin/api/user", tags=["admin-user"])


@router.post("/login")
def admin_login(username: str = Query(""), password: str = Query("")):
    with tx(write=True) as conn:
        status, token_value = login_common(conn, username, password, admin=True)
        return vo(status, token_value if status == 0 else None)


@router.post("/verify")
def verify(token: str = Query("")):
    with tx() as conn:
        status, user_view = token_verify_admin(conn, token)
        return vo(status, user_view)


@router.post("/password")
def change_password(token: str = Query(""), origin_pass: str = Query(""), new_pass: str = Query("")):
    if len(new_pass) > 128 or not PASSWORD_PATTERN.fullmatch(new_pass):
        return vo(-2, "Password Invalid!")

    with tx(write=True) as conn:
        status, user_view = token_verify_admin(conn, token)
        if status <= 0 or not user_view:
            return vo(status, "Token or Account Error.")

        new_md5 = hash_password(new_pass)
        correct = fetch_one(conn, "select password from users where ID=:uid", {"uid": user_view["id"]})
        if not correct or not password_matches(origin_pass, correct.get("password") or ""):
            return vo(1, "Origen Password Error.")

        rc = exec_one(conn, "update users set password=:pwd where ID=:uid", {"pwd": new_md5, "uid": user_view["id"]})
        if rc > 0:
            return vo(3, "Successful!")
        return vo(2, "Database Error!")


@router.post("/contact")
def contact(
    token: str = Query(""),
    origin_pass: str = Query(""),
    email: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
):
    with tx() as conn:
        status, user_view = token_verify_admin(conn, token)
        if status <= 0 or not user_view:
            return vo(status, "Token or Account Error.")

        correct = fetch_one(conn, "select password from users where ID=:uid", {"uid": user_view["id"]})
        if not correct or not password_matches(origin_pass, correct.get("password") or ""):
            return vo(1, "Origen Password Error.")

        rc = exec_one(
            conn,
            "update users set phone=:phone, email=:email, wechat_id=:wechat_id where ID=:uid",
            {"phone": phone, "email": email, "wechat_id": wechat_id, "uid": user_view["id"]},
        )
        if rc > 0:
            return vo(3, "Successful!")
        return vo(2, "Database Error!")


@router.post("/logout")
def logout(token: str = Query("")):
    # Java returns int
    with tx(write=True) as conn:
        exists = fetch_one(conn, "select count(*) as c from tokens where tokens.token=:token", {"token": token})
        if not exists or int(exists["c"]) == 0:
            return -1
        exec_one(conn, "delete from tokens where token=:token", {"token": token})
        return 0
