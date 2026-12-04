from __future__ import annotations

from hashlib import sha1, sha256
from logging import getLogger
from secrets import token_hex, token_urlsafe
from threading import Lock
from time import monotonic, time
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request as UpstreamRequest, build_opener
import json

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from ..db import exec_one, fetch_all, fetch_one, tx
from ..response import vo
from ..sessions import issue_session, start_session_cookie
from ..settings import settings
from ..utils import hash_password, password_error, password_matches
from .common import account_password, active_member, token_verify_member
from .club_members import consume_invite
from ..club import ClubToken, Level, audit, member

router = APIRouter(prefix="/api/wechat", tags=["wechat"])
BROWSER_COOKIE = "cztc_oauth_browser"
PENDING_COOKIE = "cztc_oauth_pending"
COOKIE_PATH = "/api/wechat"
FLOW_TTL = 600
logger = getLogger(__name__)


class Enrollment(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=128)
    name: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=100)
    invite_code: str = Field(default="", max_length=100)
    tennis_level: Level | None = None
    district: str = Field(default="", max_length=40)


class Unlink(BaseModel):
    password: str = Field(max_length=128)


class ShareSignature(BaseModel):
    url: str = Field(min_length=1, max_length=4096)


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def https_origin() -> str | None:
    try:
        origin = urlsplit(settings.public_origin)
    except ValueError:
        return None
    if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment or origin.username or origin.password:
        return None
    return settings.public_origin


def provider(channel: str) -> tuple[str, str] | None:
    if not https_origin():
        return None
    if channel == "website" and settings.wechat_web_app_id and settings.wechat_web_secret:
        return settings.wechat_web_app_id, settings.wechat_web_secret
    if (channel == "official" and settings.wechat_oa_login_enabled
            and settings.wechat_oa_app_id and settings.wechat_oa_secret):
        return settings.wechat_oa_app_id, settings.wechat_oa_secret
    return None


def browser_channel(request: Request) -> str:
    ua = request.headers.get("user-agent", "").lower()
    if "micromessenger" in ua:
        return "official"
    if any(device in ua for device in ("android", "iphone", "ipad", "mobile")):
        return ""
    return "website"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class WeChatAPIError(ValueError):
    def __init__(self, code: int):
        self.code = code


def share_credential(path: str, key: str, payload: dict | None = None) -> tuple[str, int]:
    body = None if payload is None else json.dumps(payload).encode()
    request = UpstreamRequest("https://api.weixin.qq.com" + path, data=body,
                              headers={"Content-Type": "application/json"})
    with build_opener(NoRedirect).open(request, timeout=4) as response:
        result = json.loads(response.read(16384))
    if not isinstance(result, dict):
        raise ValueError("Invalid WeChat response")
    code = result.get("errcode")
    if code:
        raise WeChatAPIError(code if isinstance(code, int) else -1)
    value, expires = result.get(key), result.get("expires_in")
    if not isinstance(value, str) or not value or not isinstance(expires, int) or expires <= 0:
        raise ValueError("Invalid WeChat credential")
    return value, expires


class ShareTicketCache:
    def __init__(self):
        self.lock = Lock()
        self.token = ("", 0.0)
        self.ticket = ("", 0.0)
        self.retry_after = 0.0

    def get(self) -> str | None:
        with self.lock:
            now = monotonic()
            if self.ticket[1] > now:
                return self.ticket[0]
            if self.retry_after > now:
                return None
            stage = "token"
            try:
                if self.token[1] <= now:
                    value, expires = share_credential("/cgi-bin/stable_token", "access_token", {
                        "grant_type": "client_credential", "appid": settings.wechat_oa_app_id,
                        "secret": settings.wechat_oa_secret, "force_refresh": False,
                    })
                    self.token = (value, monotonic() + expires - min(120, expires // 10))
                stage = "ticket"
                query = urlencode({"access_token": self.token[0], "type": "jsapi"})
                value, expires = share_credential("/cgi-bin/ticket/getticket?" + query, "ticket")
                self.ticket = (value, monotonic() + expires - min(120, expires // 10))
                return value
            except (OSError, ValueError) as error:
                self.retry_after = monotonic() + 15
                code = error.code if isinstance(error, WeChatAPIError) else None
                if stage == "ticket" and code in (40001, 40014, 42001):
                    self.token = ("", 0.0)
                logger.warning("WeChat sharing %s unavailable (%s, errcode=%s)", stage, type(error).__name__, code)
                return None


share_tickets = ShareTicketCache()


@router.post("/js-sdk")
def js_sdk(data: ShareSignature, request: Request, token: ClubToken):
    with tx() as conn:
        member(conn, token)
    if not (settings.wechat_share_enabled and settings.wechat_oa_app_id and settings.wechat_oa_secret):
        return {"enabled": False}
    origin = https_origin()
    url = data.url.split("#", 1)[0]
    try:
        parsed = urlsplit(url)
    except ValueError:
        raise HTTPException(400, "签名页面地址无效") from None
    if (not origin or request.headers.get("origin") != origin or not url.startswith(origin + "/")
            or f"{parsed.scheme}://{parsed.netloc}" != origin
            or any(ord(char) <= 32 or ord(char) == 127 or char == "\\" for char in url)
            or parsed.path.startswith(("/api/", "/admin/", "/share-probe/")) or parsed.path == "/admin"):
        raise HTTPException(400, "签名页面地址无效")
    ticket = share_tickets.get()
    if not ticket:
        raise HTTPException(503, "微信分享暂时不可用")
    timestamp, nonce = int(time()), token_urlsafe(16)
    value = f"jsapi_ticket={ticket}&noncestr={nonce}&timestamp={timestamp}&url={url}"
    return {"enabled": True, "appId": settings.wechat_oa_app_id, "nonceStr": nonce,
            "timestamp": timestamp, "signature": sha1(value.encode()).hexdigest()}


def exchange_code(app_id: str, secret: str, code: str) -> tuple[str, str | None]:
    query = urlencode(dict(appid=app_id, secret=secret, code=code, grant_type="authorization_code"))
    with build_opener(NoRedirect).open(f"https://api.weixin.qq.com/sns/oauth2/access_token?{query}", timeout=8) as result:
        data = json.loads(result.read(16384))
    if data.get("errcode") or not isinstance(data.get("openid"), str) or not data["openid"]:
        raise ValueError("Invalid WeChat exchange response")
    union_id = data.get("unionid")
    return data["openid"], union_id if isinstance(union_id, str) and union_id else None


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


def set_flow_cookie(response: RedirectResponse, key: str, value: str) -> None:
    response.set_cookie(key, value, max_age=FLOW_TTL, path=COOKIE_PATH,
                        httponly=True, secure=True, samesite="lax")


@router.get("/options")
def options(request: Request):
    enabled = provider(browser_channel(request)) is not None
    return {"enabled": enabled, "linked_available": bool(provider("website") or provider("official"))}


@router.get("/start")
def start(request: Request):
    channel = browser_channel(request)
    config = provider(channel)
    if not config:
        raise HTTPException(404, "微信登录尚未启用")
    app_id, _ = config
    browser = request.cookies.get(BROWSER_COOKIE) or token_urlsafe(32)
    state = token_hex(32)
    now = int(time())
    with tx(write=True) as conn:
        exec_one(conn, "delete from oauth_flows where expires<=:now or browser_hash=:browser",
                 {"now": now, "browser": digest(browser)})
        exec_one(conn, "insert into oauth_flows(state_hash,browser_hash,channel,app_id,expires)"
                 " values (:state,:browser,:channel,:app_id,:expires)",
                 {"state": digest(state), "browser": digest(browser), "channel": channel,
                  "app_id": app_id, "expires": now + FLOW_TTL})
    path, scope = ("qrconnect", "snsapi_login") if channel == "website" else ("oauth2/authorize", "snsapi_base")
    query = urlencode(dict(appid=app_id, redirect_uri=settings.public_origin + "/api/wechat/callback",
                           response_type="code", scope=scope, state=state))
    response = redirect(f"https://open.weixin.qq.com/connect/{path}?{query}#wechat_redirect")
    set_flow_cookie(response, BROWSER_COOKIE, browser)
    response.delete_cookie(PENDING_COOKIE, path=COOKIE_PATH)
    return response


@router.get("/callback")
def callback(request: Request, state: str = "", code: str = ""):
    browser = request.cookies.get(BROWSER_COOKIE, "")
    failure = redirect("/wechat?error=1")
    if not state or not browser:
        return failure
    with tx(write=True) as conn:
        flow = take_flow(conn, state, browser, pending=False)
    if not flow or not code:
        return failure
    config = provider(flow["channel"])
    if not config or config[0] != flow["app_id"]:
        return failure
    try:
        open_id, union_id = exchange_code(*config, code)
    except (URLError, TimeoutError, ValueError):
        return failure
    pending = token_urlsafe(32)
    with tx(write=True) as conn:
        exec_one(conn, "insert into oauth_flows(state_hash,browser_hash,channel,app_id,expires,open_id,union_id)"
                 " values (:state,:browser,:channel,:app_id,:expires,:openid,:unionid)",
                 {"state": digest(pending), "browser": digest(browser), "channel": flow["channel"],
                  "app_id": flow["app_id"], "expires": int(time()) + FLOW_TTL, "openid": open_id,
                  "unionid": union_id if settings.wechat_union_namespace else None})
    response = redirect("/wechat")
    set_flow_cookie(response, PENDING_COOKIE, pending)
    return response


def take_flow(conn, key: str, browser: str, *, pending: bool, consume: bool = True):
    params = {"state": digest(key), "browser": digest(browser), "now": int(time())}
    condition = "open_id is not null" if pending else "open_id is null"
    flow = fetch_one(conn, "select * from oauth_flows where state_hash=:state"
                     f" and browser_hash=:browser and expires>:now and {condition}", params)
    if flow and consume:
        exec_one(conn, "delete from oauth_flows where state_hash=:state", params)
    return flow


def pending_flow(conn, request: Request):
    key = request.cookies.get(PENDING_COOKIE, "")
    browser = request.cookies.get(BROWSER_COOKIE, "")
    if not key or not browser:
        return None
    flow = take_flow(conn, key, browser, pending=True, consume=False)
    config = provider(flow["channel"]) if flow else None
    return flow if config and config[0] == flow["app_id"] else None


def find_identity(conn, flow):
    params = {"app": flow["app_id"], "openid": flow["open_id"],
              "namespace": settings.wechat_union_namespace, "union": flow["union_id"]}
    rows = fetch_all(conn, "select distinct user_id from oauth_identities where provider='wechat' and"
                     " ((app_id=:app and open_id=:openid) or (namespace=:namespace and union_id=:union))", params)
    if len(rows) > 1:
        raise HTTPException(409, "微信身份存在冲突，请联系俱乐部")
    return rows[0]["user_id"] if rows else None


def link(conn, flow, user_id):
    params = {"app": flow["app_id"], "openid": flow["open_id"], "uid": user_id,
              "namespace": settings.wechat_union_namespace, "union": flow["union_id"]}
    current = fetch_one(conn, "select open_id from oauth_identities where provider='wechat' and app_id=:app and user_id=:uid", params)
    if current:
        if current["open_id"] != flow["open_id"]:
            raise HTTPException(409, "该账号已绑定另一微信身份")
    else:
        exec_one(conn, "insert into oauth_identities(provider,app_id,open_id,user_id,namespace,union_id)"
                 " values ('wechat',:app,:openid,:uid,:namespace,:union)", params)


def consume_flow(conn, flow):
    exec_one(conn, "delete from oauth_flows where state_hash=:state", {"state": flow["state_hash"]})


def issue_member_session(conn, uid, response):
    user = fetch_one(conn, "select * from users where ID=:uid", {"uid": uid})
    state = user["state"] if user else 0
    if user and (active_member(user) or state in (-3, -1, 1)):
        token = issue_session(conn, uid)
        start_session_cookie(response, conn, token)
        return vo(2 if state == 4 else (-4 if state == -3 else state))
    return vo(state)


@router.post("/complete")
def complete(request: Request, response: Response):
    with tx(write=True) as conn:
        flow = pending_flow(conn, request)
        if not flow:
            raise HTTPException(400, "授权已失效，请重新登录")
        uid = find_identity(conn, flow)
        if uid is None:
            return vo(-3)
        link(conn, flow, uid)
        consume_flow(conn, flow)
        return issue_member_session(conn, uid, response)


@router.post("/bind")
def bind(request: Request, data: Enrollment, response: Response):
    lookup = "select * from users where username=:name"
    params = {"name": data.username.strip()}
    with tx() as conn:
        snapshot = pending_flow(conn, request)
        user = fetch_one(conn, lookup, params) if snapshot else None
    if not snapshot:
        raise HTTPException(400, "授权已失效，请重新登录")
    if not user or not (active_member(user) or user["state"] == 1) or not password_matches(data.password, user["password"] or ""):
        raise HTTPException(403, "会员账号或密码有误")

    with tx(write=True) as conn:
        flow = pending_flow(conn, request)
        if flow != snapshot:
            raise HTTPException(400, "授权已失效，请重新登录")
        if fetch_one(conn, lookup, params) != user:
            raise HTTPException(403, "会员账号或密码有误")
        uid = user["id"]
        if find_identity(conn, flow) not in (None, uid):
            raise HTTPException(409, "微信身份已经绑定")
        link(conn, flow, uid)
        consume_flow(conn, flow)
        return issue_member_session(conn, uid, response)


@router.post("/register")
def register(request: Request, data: Enrollment, response: Response):
    from ..utils import EMAIL_PATTERN

    if error := password_error(data.password):
        raise HTTPException(422, error)
    if not data.username.strip() or not data.name.strip() or (data.email and not EMAIL_PATTERN.fullmatch(data.email)):
        raise HTTPException(422, "请检查账号、昵称和邮箱格式")
    if not data.invite_code or data.tennis_level is None:
        raise HTTPException(422, "请填写邀请码和自评水平")
    with tx() as conn:
        snapshot = pending_flow(conn, request)
    if not snapshot:
        raise HTTPException(400, "授权已失效，请重新登录")
    params = {"username": data.username.strip(), "name": data.name.strip(), "email": data.email,
              "password": hash_password(data.password), "member": token_hex(5).upper(),
              "level": data.tennis_level, "district": data.district.strip()}
    with tx(write=True) as conn:
        flow = pending_flow(conn, request)
        if flow != snapshot:
            raise HTTPException(400, "授权已失效，请重新登录")
        if find_identity(conn, flow) or fetch_one(conn, "select ID from users where username=:username", params):
            raise HTTPException(409, "账号或微信身份已经注册")
        error = consume_invite(conn, data.invite_code, request, params["username"])
        if not error:
            exec_one(conn, """
                INSERT INTO users(username,name,email,password,state,student_id,tennis_level,district,platform_role)
                VALUES (:username,:name,:email,:password,2,:member,:level,:district,'member')
            """, params)
            user = fetch_one(conn, "select ID from users where username=:username", params)
            link(conn, flow, user["id"])
            consume_flow(conn, flow)
            audit(conn, user["id"], "invite_enrolled", user["id"], {"via": "wechat"})
            return issue_member_session(conn, user["id"], response)
    raise HTTPException(*error)


@router.post("/unlink")
def unlink(data: Unlink, token: ClubToken):
    with tx() as conn:
        _, user = token_verify_member(conn, token)
        if not user:
            raise HTTPException(401, "请重新登录")
        uid = user["id"]
        stored = account_password(conn, uid)
    if not password_matches(data.password, stored or ""):
        raise HTTPException(403, "密码有误")

    with tx(write=True) as conn:
        _, current = token_verify_member(conn, token)
        if not current or current["id"] != uid or account_password(conn, uid) != stored:
            raise HTTPException(401, "请重新登录")
        exec_one(conn, "delete from oauth_identities where provider='wechat' and user_id=:uid", {"uid": uid})
        return vo(1)
