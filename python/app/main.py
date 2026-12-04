from __future__ import annotations

from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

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
from .sessions import renew_session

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
    api = request.url.path.startswith(("/api/", "/admin/api/"))
    if api and settings.production and any(key in request.query_params for key in
                                          ("token", "password", "origin_pass", "new_pass", "equip_id", "sign_code")):
        return JSONResponse({"detail": "请将凭据放在请求体中"}, status_code=400)
    if api and request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        expected_origin = settings.public_origin.rstrip("/") or str(request.base_url).rstrip("/")
        browser_request = origin or request.headers.get("sec-fetch-site")
        if ((settings.production or browser_request) and request.headers.get("x-club-request") != "1"
                or origin and origin != expected_origin
                or request.headers.get("sec-fetch-site") in ("cross-site", "same-site")):
            return JSONResponse({"detail": "请求来源无效"}, status_code=403)
    if api and request.method == "POST":
        if settings.production and "code" in request.query_params:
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
    if api:
        response.headers["Cache-Control"] = "no-store"
        path = request.url.path
        activity_route = (path == "/admin/api/user/session" or path.startswith("/admin/api/club/")
                          or path.startswith("/api/club/") and path not in ("/api/club/login", "/api/club/apply"))
        if (activity_route and 200 <= response.status_code < 300
                and request.headers.get("x-club-activity") == "1"
                and request.headers.get("sec-fetch-site") not in ("cross-site", "same-site")):
            await run_in_threadpool(renew_session, request, response)
    return response


@app.get("/healthz", include_in_schema=False)
def health():
    from .db import tx

    with tx() as conn:
        conn.exec_driver_sql("SELECT 1 FROM users LIMIT 1")
    return {"status": "ok"}
