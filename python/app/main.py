from __future__ import annotations

from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .api import (
    action,
    admin_action,
    admin_member,
    admin_user,
    club_governance,
    club_members,
    club_venues,
    event_share,
    find,
    member_events,
    staff,
    transfer,
    user,
    waiting,
    wechat,
)

from .settings import settings

app = FastAPI(title=settings.app_name, docs_url=None if settings.production else "/docs",
              redoc_url=None if settings.production else "/redoc",
              openapi_url=None if settings.production else "/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user.router)
app.include_router(action.router)
app.include_router(waiting.router)
app.include_router(transfer.router)
app.include_router(staff.router)
app.include_router(find.router)
app.include_router(admin_user.router)
app.include_router(admin_member.router)
app.include_router(admin_action.router)


app.include_router(wechat.router)

if settings.is_sqlite:
    app.include_router(club_members.router)
    app.include_router(club_members.admin_router)
    app.include_router(member_events.router)
    app.include_router(event_share.router)
    app.include_router(club_venues.router)
    app.include_router(club_venues.admin_router)
    app.include_router(club_governance.router)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request, exc):
    return JSONResponse({"detail": "请求参数无效", "fields": [list(error["loc"]) for error in exc.errors()]},
                        status_code=422)


@app.middleware("http")
async def post_form_parameters(request: Request, call_next):
    # The upstream API retains its Query declarations, while browser clients post
    # these parameters in the request body to keep credentials out of HTTP URLs.
    if request.method == "POST" and request.url.path.startswith(("/api/", "/admin/api/")):
        origin = request.headers.get("origin")
        if request.url.path.startswith("/api/wechat/") and origin and origin != settings.public_origin:
            return JSONResponse({"detail": "请求来源无效"}, status_code=403)
        if settings.production and any(key in request.query_params for key in
                                       ("token", "password", "origin_pass", "new_pass", "equip_id", "code", "sign_code")):
            return JSONResponse({"detail": "请将凭据放在请求体中"}, status_code=400)
        content_type = request.headers.get("content-type", "").partition(";")[0]
        if content_type == "application/x-www-form-urlencoded":
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 16_384:
                    return JSONResponse({"detail": "请求内容过长"}, status_code=413)
            try:
                parse_qsl(body.decode("ascii"), max_num_fields=64)
            except ValueError:
                return JSONResponse({"detail": "请求参数无效"}, status_code=400)
            request.scope["query_string"] = bytes(body)
            # Access to request.query_params above cached the previous value.
            if hasattr(request, "_query_params"):
                del request._query_params
    response = await call_next(request)
    if request.url.path.startswith(("/api/", "/admin/api/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz", include_in_schema=False)
def health():
    from .db import tx

    with tx() as conn:
        conn.exec_driver_sql("SELECT 1 FROM users LIMIT 1")
    return {"status": "ok"}
