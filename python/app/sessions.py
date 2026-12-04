"""Opaque browser sessions scoped to the member or administrator API."""
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe
from time import time

from fastapi import Request, Response

from .db import exec_one, fetch_all, fetch_one, tx
from .settings import settings


@dataclass(frozen=True)
class Policy:
    purpose: str
    path: str
    idle: int
    absolute: int
    limit: int
    interval: int

    @property
    def cookie(self):
        return f"club_{self.purpose}_session"


def session_policy(admin=False):
    if admin:
        return Policy("admin", "/admin/api", settings.admin_session_idle_hours * 3600,
                      settings.admin_session_absolute_days * 86400, settings.admin_session_max_devices,
                      settings.admin_session_touch_interval_seconds)
    return Policy("member", "/api", settings.member_session_idle_days * 86400,
                  settings.member_session_absolute_days * 86400, settings.member_session_max_devices,
                  settings.member_session_touch_interval_seconds)


def request_policy(request):
    return session_policy(request.url.path.startswith("/admin/api/"))


def token_hash(token):
    return sha256(token.encode()).hexdigest()


def session_row(conn, token, policy):
    if not token or len(token) > 128:
        return None
    return fetch_one(conn, "SELECT * FROM club_sessions WHERE token_hash=:hash AND purpose=:purpose",
                     {"hash": token_hash(token), "purpose": policy.purpose})


def issue_session(conn, uid, *, admin=False):
    policy = session_policy(admin)
    token = token_urlsafe(32)
    now = int(time())
    absolute = now + policy.absolute
    params = {"uid": uid, "hash": token_hash(token), "purpose": policy.purpose, "now": now,
              "idle": min(now + policy.idle, absolute), "absolute": absolute}
    exec_one(conn, "DELETE FROM club_sessions WHERE idle_expires<=:now OR absolute_expires<=:now", params)
    exec_one(conn, """
        INSERT INTO club_sessions(user_id,token_hash,purpose,created,active_at,idle_expires,absolute_expires)
        VALUES (:uid,:hash,:purpose,:now,:now,:idle,:absolute)
    """, params)
    others = fetch_all(conn, """
        SELECT id FROM club_sessions WHERE user_id=:uid AND purpose=:purpose AND token_hash<>:hash
        ORDER BY active_at DESC, id DESC
    """, params)
    for old in others[policy.limit - 1:]:
        exec_one(conn, "DELETE FROM club_sessions WHERE id=:id", old)
    return token


def set_session_cookie(response: Response, policy, token, expires):
    response.set_cookie(policy.cookie, token, path=policy.path, max_age=max(0, expires - int(time())),
                        httponly=True, secure=True, samesite="lax")


def start_session_cookie(response, conn, token, *, admin=False):
    policy = session_policy(admin)
    set_session_cookie(response, policy, token, session_row(conn, token, policy)["idle_expires"])
    response.delete_cookie("admin_token" if admin else "token", path="/", secure=True, samesite="lax")


def clear_session_cookie(response, *, admin=False):
    policy = session_policy(admin)
    response.delete_cookie(policy.cookie, path=policy.path, httponly=True, secure=True, samesite="lax")


def legacy_session(request: Request) -> str:
    # The compatibility routes still accept form parameters. Production credentials come only from the cookie.
    if not settings.production and (token := request.query_params.get("token")):
        return token
    return request.cookies.get(request_policy(request).cookie, "")


def revoke_session(conn, token, *, admin=False):
    return exec_one(conn, "DELETE FROM club_sessions WHERE token_hash=:hash AND purpose=:purpose",
                    {"hash": token_hash(token), "purpose": session_policy(admin).purpose})


def renew_session(request, response):
    policy = request_policy(request)
    token = request.cookies.get(policy.cookie)
    if not token:
        return
    from .api.common import session_user

    now = int(time())

    def eligible(row):
        return (row and now < min(row["idle_expires"], row["absolute_expires"])
                and (now - row["active_at"] >= policy.interval
                     or (row["idle_expires"] < row["absolute_expires"]
                         and row["idle_expires"] - now <= min(policy.interval, max(1, policy.idle // 4)))))

    with tx() as conn:
        if not eligible(session_row(conn, token, policy)):
            return
    with tx(write=True) as conn:
        now = int(time())
        row = session_row(conn, token, policy)
        if not eligible(row) or not session_user(conn, token, admin=policy.purpose == "admin")[1]:
            return
        expires = min(now + policy.idle, row["absolute_expires"])
        exec_one(conn, "UPDATE club_sessions SET active_at=:now,idle_expires=:expires WHERE id=:id",
                 {"now": now, "expires": expires, "id": row["id"]})
    set_session_cookie(response, policy, token, expires)
