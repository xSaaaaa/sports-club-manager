from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from ..db import tx
from ..response import vo
from ..sessions import clear_session_cookie, revoke_session
from ..utils import password_error
from .common import session_parameter, login_common, token_verify_admin, update_contact, update_password

router = APIRouter(prefix="/admin/api/user", tags=["admin-user"])


@router.post("/login")
def admin_login(response: Response, username: str = Query(""), password: str = Query("")):
    status, _ = login_common(username, password, admin=True, response=response)
    return vo(status)


@router.get("/session")
def session(token: str = session_parameter):
    with tx() as conn:
        _, admin = token_verify_admin(conn, token)
        if not admin:
            raise HTTPException(401, "请登录管理后台")
        return {key: admin.get(key) for key in ("id", "username", "platform_role")}


@router.post("/verify")
def verify(token: str = session_parameter):
    with tx() as conn:
        status, user_view = token_verify_admin(conn, token)
        return vo(status, user_view)


@router.post("/password")
def change_password(response: Response, token: str = session_parameter, origin_pass: str = Query(""),
                    new_pass: str = Query("")):
    if error := password_error(new_pass):
        return vo(-2, error)
    status = update_password(token, origin_pass, new_pass, admin=True)
    if status == 3:
        clear_session_cookie(response, admin=True)
    return vo(status)


@router.post("/contact")
def contact(
    token: str = session_parameter,
    origin_pass: str = Query(""),
    email: str = Query(""),
    phone: str = Query(""),
    wechat_id: str = Query(""),
):
    return vo(update_contact(token, origin_pass, email, phone, wechat_id, admin=True))


@router.post("/logout")
def logout(response: Response, token: str = session_parameter):
    with tx(write=True) as conn:
        revoked = revoke_session(conn, token, admin=True)
    clear_session_cookie(response, admin=True)
    return 0 if revoked else -1
