"""Shared authorization, notifications, audit and idempotent writes."""
import hashlib
import json
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request
from pydantic import Field, StringConstraints

from .api.common import active_member, session_user, token_verify_admin
from .db import exec_one, fetch_one
from .sessions import legacy_session
from .settings import settings

def club_token(request: Request) -> str:
    value = (request.headers.get("X-Club-Token") if not settings.production else "") or legacy_session(request)
    if not value:
        raise HTTPException(401, "请先登录")
    return value


ClubToken = Annotated[str, Depends(club_token)]
RequestKey = Annotated[UUID, Header(alias="Idempotency-Key")]
Level = Annotated[float, Field(ge=1, le=7, multiple_of=0.5)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def member(conn, token, *, active=True):
    _, user = session_user(conn, token)
    if not user:
        raise HTTPException(401, "请先登录")
    if active and not active_member(user):
        raise HTTPException(403, "仅正常会员可以访问")
    return user


def administrator(conn, token, *, superadmin=False):
    _, user = token_verify_admin(conn, token)
    if not user or (superadmin and user.get("platform_role") != "superadmin"):
        raise HTTPException(403, "当前账号没有管理权限")
    return user


def audit(conn, actor_id, kind, target_id, detail):
    exec_one(conn, """
        INSERT INTO club_audit(actor_id,kind,target_id,detail) VALUES (:actor,:kind,:id,:detail)
    """, {"actor": actor_id, "kind": kind, "id": target_id,
          "detail": json.dumps(detail, ensure_ascii=False)})


def notify(conn, user_id, kind, message, action_id=None):
    exec_one(conn, """
        INSERT INTO club_notifications(user_id,action_id,kind,message) VALUES (:uid,:aid,:kind,:message)
    """, {"uid": user_id, "aid": action_id, "kind": kind, "message": message})


def replay(conn, user_id, operation, key, data, run):
    body = json.dumps(data, ensure_ascii=False, sort_keys=True)
    params = {"uid": user_id, "op": operation, "key": str(key),
              "fingerprint": hashlib.sha256(body.encode()).hexdigest()}
    saved = fetch_one(conn, """
        SELECT fingerprint,response FROM club_requests WHERE user_id=:uid AND operation=:op AND request_id=:key
    """, params)
    if saved:
        if saved["fingerprint"] != params["fingerprint"]:
            raise HTTPException(409, "该请求编号已用于不同内容")
        return json.loads(saved["response"])
    result = run()
    exec_one(conn, """
        INSERT INTO club_requests(user_id,operation,request_id,fingerprint,response)
        VALUES (:uid,:op,:key,:fingerprint,:response)
    """, {**params, "response": json.dumps(result, ensure_ascii=False)})
    return result
