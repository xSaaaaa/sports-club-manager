from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha1
from threading import Barrier
from time import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import bookings, db, member_events as domain
from app.api import club_governance, club_members, club_venues, event_share, member_events, wechat
from app.db_schema import SCHEMA_DDL
from app.main import app
from app.settings import settings
from app.sessions import token_hash
from app.utils import encrypt_md5, hash_password

CLUB = "/api/club"
EVENTS = CLUB + "/events"
ADMIN = "/admin/api/club"
PASSWORD = "FixtureOnly9$pw"


@pytest.fixture
def environment(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'member-events.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(settings, "production", False)
    now = [datetime(2030, 1, 8, 12)]
    for module in (bookings, member_events, club_members, club_venues, club_governance):
        monkeypatch.setattr(module, "club_now", lambda: now[0])
    db._init_sqlite_schema()
    with engine.begin() as conn:
        pwd = hash_password(PASSWORD)
        for username, state, role in (
            ("super", 2, "superadmin"), ("operator", 2, "admin"), ("legacy-organizer", 3, None),
            ("pending", -1, None), *[(f"player-{i}", 2, None) for i in range(1, 26)]
        ):
            conn.exec_driver_sql("""
                INSERT INTO users(username,name,password,state,platform_role,tennis_level)
                VALUES (?,?,?,?,?,3.5)
            """, (username, f"虚构测试 {username}", pwd, state, role))
            issued = int(time())
            credentials = [(username, "member")]
            if role in ("admin", "superadmin"):
                credentials = [(username, "admin"), (username + "-member", "member")]
            for token, purpose in credentials:
                conn.exec_driver_sql("""
                    INSERT INTO club_sessions(user_id,token_hash,purpose,created,active_at,idle_expires,absolute_expires)
                    SELECT id,?,?,?,?,?,? FROM users WHERE username=?
                """, (token_hash(token), purpose, issued, issued, issued + 10800, issued + 10800, username))
    with TestClient(app, base_url="https://club.test") as client:
        venue = api(client, "POST", ADMIN + "/venues", "super", {
            "name": "虚构测试场馆", "district": "测试区", "address": "仅测试", "latitude": 31.8, "longitude": 119.9,
        })["id"]
        yield client, engine, now, venue
    engine.dispose()


def call(client, method, path, token=None, data=None, key=None):
    headers = {"Idempotency-Key": str(key or uuid4())}
    if token:
        headers["X-Club-Token"] = token
    return client.request(method, path, headers=headers, json=data)


def api(client, method, path, token=None, data=None, *, status=200, key=None):
    response = call(client, method, path, token, data, key)
    assert response.status_code == status, response.text
    return response.json()


def event_form(now, venue, *, offset=4, capacity=4, **extra):
    start = now + timedelta(hours=offset)
    return {"title": "虚构测试球局", "format": "双打", "venue_id": venue,
            "open_time": start.isoformat(), "close_time": (start + timedelta(hours=1)).isoformat(),
            "max_num": capacity, **extra}


def create(client, user, form, key=None):
    return api(client, "POST", EVENTS, user, form, status=201, key=key)


def join(client, aid, user, consent=False, **options):
    return api(client, "POST", f"{EVENTS}/{aid}/join", user, {"accept_auto_promotion": consent}, **options)


def manage(client, aid, user, operation, **data):
    return api(client, "POST", f"{EVENTS}/{aid}/registration", user,
               {"operation": operation, "version": 1, **data})


def test_wechat_share_signature_is_independent_of_oauth(environment, monkeypatch):
    client, _, _, _ = environment
    origin = "https://club.test"
    endpoint = "/api/wechat/js-sdk"
    for name, value in (
        ("public_origin", origin), ("wechat_oa_app_id", "fixture_app"),
        ("wechat_oa_secret", "fixture_secret"), ("wechat_oa_login_enabled", False),
        ("wechat_share_enabled", True),
    ):
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(wechat.share_tickets, "get", lambda: "fixture_ticket")
    monkeypatch.setattr(wechat, "time", lambda: 1414587457)
    monkeypatch.setattr(wechat, "token_urlsafe", lambda _: "FixtureNonce")
    url = origin + "/main/events/12?from=singlemessage&v=%E7%BD%91"
    headers = {"X-Club-Token": "player-1", "Origin": origin, "X-Club-Request": "1"}
    response = client.post(endpoint, headers=headers, json={"url": url + "#anchor"})
    raw = f"jsapi_ticket=fixture_ticket&noncestr=FixtureNonce&timestamp=1414587457&url={url}"
    assert response.json() == {
        "enabled": True, "appId": "fixture_app", "timestamp": 1414587457, "nonceStr": "FixtureNonce",
        "signature": sha1(raw.encode()).hexdigest(),
    }
    assert response.headers["Cache-Control"] == "no-store"
    assert client.get("/api/wechat/options", headers={"User-Agent": "MicroMessenger"}).json()["enabled"] is False
    for untrusted in (
        "https://else.test/main/events/12", "https://club.test.evil.test/main/events/12",
        "https://club.test@else.test/main/events/12", "http://club.test/main/events/12",
        "https://club.test:444/main/events/12", origin + "/admin/", origin + "/api/wechat/start",
    ):
        assert client.post(endpoint, headers=headers, json={"url": untrusted}).status_code == 400
    assert client.post(endpoint, headers={"X-Club-Token": "player-1"}, json={"url": url}).status_code == 400
    assert client.post(endpoint, headers={"Origin": "https://else.test", "X-Club-Token": "player-1"},
                       json={"url": url}).status_code == 403
    assert client.post(endpoint, headers={"Origin": origin, "X-Club-Request": "1"}, json={"url": url}).status_code == 401
    assert client.post(endpoint, headers={**headers, "X-Club-Token": "pending"}, json={"url": url}).status_code == 403
    monkeypatch.setattr(wechat.share_tickets, "get", lambda: None)
    assert client.post(endpoint, headers=headers, json={"url": url}).status_code == 503
    monkeypatch.setattr(settings, "wechat_oa_secret", "")
    assert client.post(endpoint, headers=headers, json={"url": url}).json() == {"enabled": False}


def test_anonymous_invitation_preview_does_not_grant_event_access(environment, monkeypatch):
    client, _, now, venue = environment
    monkeypatch.setattr(settings, "public_origin", "https://club.test")
    monkeypatch.setattr(settings, "event_share_secret", "fixture-event-invitation-secret-" * 2)
    monkeypatch.setattr(event_share, "club_now", lambda: now[0])
    form = event_form(now[0], venue, title='双打 <script> "&', level_min=3.0, level_max=4.0,
                      description="会员可见的备注", fee_note="会员可见的费用", court_number="私有场地编号")
    aid = create(client, "player-1", form)["id"]
    issue = f"{EVENTS}/{aid}/share"
    api(client, "POST", issue, status=401)
    api(client, "POST", issue, "pending", status=403)
    share = api(client, "POST", issue, "player-1")
    path = share["url"].removeprefix("https://club.test")
    assert path.startswith(f"/share/events/{aid}/")
    assert api(client, "POST", issue, "player-2") == share
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
    html = response.text
    assert 'property="og:title" content="双打 &lt;script&gt; &quot;&amp;"' in html
    assert 'property="og:description"' in html and "水平 3.0–4.0" in html
    assert 'property="og:image" content="https://club.test/club-share.webp"' in html
    assert f'href="/main/events/{aid}"' in html
    for secret in ("<script>", "会员可见", "私有场地编号", "虚构测试 player-1", "签到码"):
        assert secret not in html
    api(client, "GET", f"{EVENTS}/{aid}", status=401)
    api(client, "POST", f"{EVENTS}/{aid}/join", data={}, status=401)
    api(client, "POST", f"{EVENTS}/{aid}/join", "pending", data={}, status=403)
    for invalid in (path + "a", path.replace(f"/{aid}/", f"/{aid + 1}/"), f"/share/events/{aid}/plain"):
        invalid_page = client.get(invalid)
        assert invalid_page.status_code == 404 and "双打" not in invalid_page.text
    manage(client, aid, "player-1", "cancel", reason="会员可见的取消原因")
    canceled = client.get(path).text
    assert "已取消" in canceled and "查看详情并报名" not in canceled and "取消原因" not in canceled
    now[0] += timedelta(days=8)
    assert client.get(path).status_code == 404
    assert api(client, "POST", issue, "player-1") == {"url": None}
    monkeypatch.setattr(settings, "event_share_secret", "")
    assert api(client, "POST", issue, "player-1") == {"url": None}


def test_wechat_share_ticket_cache_single_refresh_and_backoff(monkeypatch, caplog):
    cache = wechat.ShareTicketCache()
    clock = [1000]
    monkeypatch.setattr(wechat, "monotonic", lambda: clock[0])
    calls = []
    broken = [False]

    def credential(_path, key, _payload=None):
        calls.append(key)
        if key == "ticket" and broken[0]:
            raise wechat.WeChatAPIError(42001)
        return (key, 7200 if key == "access_token" else 600)

    monkeypatch.setattr(wechat, "share_credential", credential)
    barrier = Barrier(12)

    def concurrent_ticket(_):
        barrier.wait()
        return cache.get()

    with ThreadPoolExecutor(max_workers=12) as pool:
        assert list(pool.map(concurrent_ticket, range(12))) == ["ticket"] * 12
    assert calls == ["access_token", "ticket"]
    clock[0] += 541
    assert cache.get() == "ticket"
    assert calls == ["access_token", "ticket", "ticket"]
    clock[0] += 541
    broken[0] = True
    assert cache.get() is None and cache.get() is None
    assert calls[-2:] == ["ticket", "ticket"]
    assert calls.count("ticket") == 3
    assert "42001" in caplog.text
    clock[0] += 16
    broken[0] = False
    assert cache.get() == "ticket"
    assert calls[-2:] == ["access_token", "ticket"]


def test_invite_enrollment_reapply_and_role_isolation(environment):
    client, engine, now, venue = environment
    invite = {"expires": (now[0] + timedelta(days=1)).isoformat(), "max_uses": 2}
    path = ADMIN + "/invites"
    for method, body in (("GET", None), ("POST", invite), ("DELETE", None)):
        api(client, method, path + ("/1" if method == "DELETE" else ""), "player-1", body, status=403)
    assert api(client, "GET", path, "operator") == {"invite": None}
    first = api(client, "POST", path, "super", invite)
    second = api(client, "POST", path, "operator", invite)
    api(client, "DELETE", f"{path}/{first['id']}", "operator")
    fields = {"username": "test-apply", "name": "测试昵称", "password": PASSWORD,
              "tennis_level": 3.5, "district": "测试区", "invite_code": first["code"]}
    api(client, "POST", CLUB + "/apply", data=fields, status=422)
    api(client, "POST", CLUB + "/apply", data={**fields, "tennis_level": 3.2}, status=422)
    fields["invite_code"] = second["code"]
    assert api(client, "POST", CLUB + "/apply", data=fields)["membership"] == "active"
    application_token = client.cookies["club_member_session"]
    profile = api(client, "GET", CLUB + "/me")
    assert (profile["membership"], profile["role"]) == ("active", "member")
    api(client, "GET", CLUB + "/venues", application_token)
    api(client, "GET", ADMIN + "/overview", application_token, status=403)
    assert api(client, "GET", path, "operator")["invite"]["remaining"] == 1
    api(client, "POST", CLUB + "/apply", data=fields, status=409)
    client.cookies.clear()
    protected = create(client, "legacy-organizer", event_form(now[0], venue))["id"]
    for token, status in ((None, 401), ("pending", 403)):
        api(client, "GET", f"{EVENTS}/{protected}", token, status=status)
        api(client, "GET", CLUB + "/venues", token, status=status)
    uid = api(client, "GET", CLUB + "/me", "pending")["id"]
    membership = ADMIN + f"/members/{uid}/membership"
    api(client, "POST", membership, "operator", {"action": "reject", "reason": "虚构测试审核"})
    reapply = {**fields, "username": "pending"}
    rejected = api(client, "POST", CLUB + "/login", data=reapply)
    assert rejected["membership"] == "rejected"
    rejected_token = client.cookies["club_member_session"]
    assert api(client, "GET", CLUB + "/notifications", rejected_token)["items"][0]["kind"] == "reject"
    api(client, "POST", CLUB + "/apply", data={**reapply, "password": PASSWORD + "wrong"}, status=409)
    assert api(client, "POST", CLUB + "/apply", data=reapply)["membership"] == "active"
    api(client, "GET", CLUB + "/me", rejected_token, status=401)
    assert api(client, "GET", path, "operator")["invite"]["status"] == "exhausted"
    api(client, "POST", CLUB + "/apply", data={**fields, "username": "another-test"}, status=422)
    approved = api(client, "POST", CLUB + "/login", data=reapply)
    assert approved["membership"] == "active"
    approved_token = client.cookies["club_member_session"]
    assert api(client, "GET", CLUB + "/me", approved_token)["id"] == uid
    info = create(client, approved_token, event_form(now[0], venue))
    assert (info["confirmed"], info["max_num"]) == (1, 4)
    assert api(client, "GET", f"{EVENTS}/{info['id']}", approved_token)["confirmed"] == 1
    operator = api(client, "GET", CLUB + "/me", "operator-member")["id"]
    api(client, "PUT", ADMIN + f"/members/{operator}/role", "operator", {"role": "admin"}, status=403)
    api(client, "GET", ADMIN + "/overview", "legacy-organizer", status=403)
    result = client.post("/admin/api/member/updateUserInf", data={
        "token": "operator", "id": uid, "username": reapply["username"], "name": reapply["name"], "state": 4,
    }).json()
    assert result["status"] < 0
    assert create(client, "operator-member", event_form(now[0], venue))["confirmed"] == 1
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT uses FROM club_invites WHERE active=1").scalar_one() == 2
        assert second["code"] not in conn.exec_driver_sql("SELECT digest FROM club_invites").scalars().all()


def test_invite_expiry_revocation_and_last_use_are_enforced(environment):
    client, _, now, _ = environment
    path = ADMIN + "/invites"
    expiry = now[0] + timedelta(minutes=1)
    fields = {"name": "测试会员", "password": PASSWORD, "tennis_level": 3.5}
    expired = api(client, "POST", path, "operator", {"expires": expiry.isoformat(), "max_uses": 1})
    now[0] = expiry
    assert api(client, "GET", path, "operator")["invite"]["status"] == "expired"
    api(client, "POST", CLUB + "/apply", data={**fields, "username": "expired", "invite_code": expired["code"]}, status=422)
    settings = {"expires": (expiry + timedelta(days=1)).isoformat(), "max_uses": 1}
    revoked = api(client, "POST", path, "operator", settings)
    for _ in range(2):
        api(client, "DELETE", f"{path}/{revoked['id']}", "operator")
    assert api(client, "GET", path, "operator") == {"invite": None}
    api(client, "POST", CLUB + "/apply", data={**fields, "username": "revoked", "invite_code": revoked["code"]}, status=422)

    current = api(client, "POST", path, "operator", settings)
    barrier = Barrier(2)

    def enroll(username):
        barrier.wait()
        return call(client, "POST", CLUB + "/apply", data={
            **fields, "username": username, "invite_code": current["code"],
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(enroll, ("concurrent-one", "concurrent-two"))) == [200, 422]


def test_invite_failures_are_recorded_before_returning_error(environment):
    client, _, _, _ = environment
    fields = {"username": "test-fail", "name": "虚构测试", "password": PASSWORD,
              "tennis_level": 3.5, "invite_code": "invalid"}
    for _ in range(5):
        api(client, "POST", CLUB + "/apply", data=fields, status=422)
    api(client, "POST", CLUB + "/apply", data=fields, status=429)


def test_legacy_roster_cannot_reveal_member_event_contact_details(environment):
    client, engine, now, venue = environment
    aid = create(client, "legacy-organizer", event_form(now[0], venue))["id"]
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE users SET phone='fixture-phone',wechat_id='fixture-wechat' WHERE username='player-1'")
    join(client, aid, "player-1")
    modern = api(client, "GET", f"{EVENTS}/{aid}", "legacy-organizer")
    assert {key for row in modern["participants"] for key in row} == {"name", "tennis_level"}
    legacy = client.post("/api/staff/queryActionMember", data={"token": "legacy-organizer", "action_id": aid})
    assert legacy.json() == {"status": -1, "data": None}


def test_legacy_reschedule_cannot_overlap_a_confirmed_member_event(environment):
    client, engine, now, venue = environment
    new_event = event_form(now[0], venue)
    join(client, create(client, "legacy-organizer", new_event)["id"], "player-1")
    legacy_start = now[0] + timedelta(hours=7)
    with engine.begin() as conn:
        legacy_id = conn.exec_driver_sql("""
            INSERT INTO actions(title,place,max_num,state,open_time,close_time,staff_user_id,date,time_range)
            VALUES ('legacy','legacy',4,2,?,?,3,'','')
        """, (legacy_start.isoformat(), (legacy_start + timedelta(hours=1)).isoformat())).lastrowid
        conn.exec_driver_sql("""
            INSERT INTO records(user_id,action_id,sign_code,state)
            SELECT id,?,'legacy-fixture',0 FROM users WHERE username='player-1'
        """, (legacy_id,))
    for query in ("", "?category=confirmed"):
        events = api(client, "GET", EVENTS + query, "player-1")["items"]
        assert all(event["id"] != legacy_id for event in events)
    history = api(client, "GET", EVENTS + "?category=history", "player-1")["items"]
    assert any(event["id"] == legacy_id and event["legacy"] for event in history)
    response = client.post("/admin/api/action/update", data={
        "token": "operator", "id": legacy_id, "title": "legacy", "place": "legacy", "max_num": 4,
        "staff_user_id": 3, "open_time": new_event["open_time"], "close_time": new_event["close_time"],
    })
    assert response.status_code == 409, response.text
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT open_time FROM actions WHERE id=?", (legacy_id,)).scalar_one() == legacy_start.isoformat()


def test_twenty_members_compete_for_last_seat_and_replays_are_idempotent(environment):
    client, engine, now, venue = environment
    key = uuid4()
    form = event_form(now[0], venue)
    info = create(client, "legacy-organizer", form, key)
    aid = info["id"]
    assert create(client, "legacy-organizer", form, key) == info
    api(client, "POST", EVENTS, "legacy-organizer", {**form, "title": "变更请求"}, status=409, key=key)
    for player in ("player-1", "player-2"):
        assert join(client, aid, player)["participation"] == "confirmed"
    barrier = Barrier(20)

    def compete(i):
        with TestClient(app, base_url="https://club.test") as worker:
            barrier.wait(timeout=10)
            token = f"player-{i}"
            request_id = uuid4()
            response = call(worker, "POST", f"{EVENTS}/{aid}/join", token, {}, request_id)
            return token, request_id, response.status_code

    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(compete, range(3, 23)))
    assert [status for _, _, status in results].count(200) == 1
    assert [status for _, _, status in results].count(409) == 19
    winner, request_id, _ = next(result for result in results if result[2] == 200)
    assert join(client, aid, winner, key=request_id)["participation"] == "confirmed"
    assert join(client, aid, winner)["participation"] == "confirmed"
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT count(*) FROM actions").scalar_one() == 1
        assert conn.exec_driver_sql("SELECT count(*) FROM records").scalar_one() == 4
        assert conn.exec_driver_sql("SELECT count(*) FROM club_notifications WHERE kind='joined'").scalar_one() == 3


def test_conflict_level_consent_fifo_and_edit_locks(environment):
    client, engine, now, venue = environment
    form = event_form(now[0], venue, capacity=2, level_min=3, level_max=4)
    aid = create(client, "player-1", form)["id"]
    other = create(client, "player-2", event_form(now[0], venue, offset=7))["id"]
    assert join(client, other, "player-1")["participation"] == "confirmed"
    nearby = create(client, "player-5", event_form(now[0], venue, offset=4.5))["id"]
    api(client, "POST", EVENTS, "player-1", event_form(now[0], venue, offset=4.5), status=409)
    join(client, nearby, "player-1", status=409)
    api(client, "PUT", CLUB + "/me", "player-6", {"name": "测试会员", "tennis_level": 2.5})
    join(client, aid, "player-6", status=409)
    assert join(client, aid, "player-2")["participation"] == "confirmed"
    join(client, aid, "player-3", status=409)
    for player in ("player-3", "player-4", "player-7"):
        assert join(client, aid, player, True)["participation"] == "waitlisted"
    api(client, "PUT", f"{EVENTS}/{aid}", "player-2", {**form, "version": 1}, status=403)
    api(client, "PUT", f"{EVENTS}/{aid}", "player-1", {**form, "version": 1, "max_num": 3}, status=409)
    api(client, "PUT", f"{EVENTS}/{aid}", "player-1", {**form, "version": 1, "description": "测试说明更新"})
    assert api(client, "GET", CLUB + "/notifications", "player-4")["items"][0]["kind"] == "updated"
    api(client, "POST", f"{EVENTS}/{aid}/leave", "player-1", status=409)
    api(client, "PUT", CLUB + "/me", "player-3", {"name": "测试会员", "tennis_level": 2})
    assert api(client, "POST", f"{EVENTS}/{aid}/leave", "player-2")["late"] is False
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-4")["my_confirmed"]
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-7")["my_queue"] == 1
    with engine.connect() as conn:
        assert "level-ineligible" in conn.exec_driver_sql("SELECT detail FROM club_audit WHERE kind='wait_skipped'").scalar_one()
        rid = conn.exec_driver_sql("SELECT id FROM records WHERE action_id=1 ORDER BY id LIMIT 1").scalar_one()
    legacy = client.post("/api/action/cancelAction", data={"token": "player-1", "record_id": rid}).json()
    assert legacy["status"] != 2
    admin_bypass = client.post("/admin/api/action/stopRegisterAction", data={"token": "super", "action_id": aid}).json()
    assert admin_bypass["status"] != 3
    manage(client, aid, "player-1", "cancel", version=2, reason="测试取消")
    note = api(client, "GET", CLUB + "/notifications", "player-7")["items"][0]
    assert note["kind"] == "canceled" and "测试取消" in note["message"]
    api(client, "POST", CLUB + f"/notifications/{note['id']}/read", "player-7")
    assert api(client, "GET", CLUB + "/notifications", "player-7")["items"][0]["read_at"]
    assert api(client, "GET", EVENTS + "?category=history", "player-7")["items"][0]["status"] == "canceled"


def test_natural_cutoff_reopen_preserves_queue_and_end_creates_no_absences(environment):
    client, engine, now, venue = environment
    form = event_form(now[0], venue, capacity=2)
    aid = create(client, "player-1", form)["id"]
    assert join(client, aid, "player-2")["participation"] == "confirmed"
    for player in ("player-3", "player-4"):
        join(client, aid, player, True)
    now[0] += timedelta(hours=2, minutes=10)
    assert api(client, "POST", f"{EVENTS}/{aid}/leave", "player-2")["late"]
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-3")["my_queue"] == 1
    join(client, aid, "player-5", status=409)
    new_deadline = now[0] + timedelta(hours=1)
    assert manage(client, aid, "player-1", "reopen", deadline=new_deadline.isoformat())["status"] == "open"
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-3")["my_confirmed"]
    join(client, aid, "player-5", status=409)
    assert api(client, "POST", f"{EVENTS}/{aid}/leave", "player-3")["late"]
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-4")["my_confirmed"]
    now[0] += timedelta(hours=4)
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-1")["status"] == "ended"
    join(client, aid, "player-5", status=409)
    api(client, "POST", f"{EVENTS}/{aid}/registration", "player-1",
        {"operation": "reopen", "version": 2}, status=409)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT sum(unsigned_num) FROM users").scalar_one() == 0


def test_venues_reference_prices_staleness_and_holiday_separation(environment):
    client, _, now, venue = environment
    court = api(client, "POST", ADMIN + "/courts", "operator", {
        "venue_id": venue, "name": "测试硬地", "indoor": False, "court_count": 4, "surface": "硬地",
    })["id"]
    price = {"court_type_id": court, "weekday": 1, "start_time": "08:00", "end_time": "14:00",
             "amount": 3200, "lighting": 500, "verification": "verified", "source": "测试价目",
             "verified_on": (now[0].date() - timedelta(days=91)).isoformat()}
    pid = api(client, "POST", ADMIN + "/prices", "operator", price)["id"]
    api(client, "POST", ADMIN + "/prices", "operator", {**price, "start_time": "13:59"}, status=409)
    api(client, "POST", ADMIN + "/prices", "operator", {**price, "holiday": True, "verification": "unverified", "amount": 4500})
    listings = api(client, "GET", CLUB + "/venues?surface=硬地&min_price=3000&max_price=3500", "player-2")
    assert listings["items"][0]["price_low"] == 3200
    assert not api(client, "GET", CLUB + "/venues?min_price=4000", "player-2")["items"]
    detail = api(client, "GET", f"{CLUB}/venues/{venue}", "player-2")
    regular, holiday = detail["courts"][0]["prices"]
    assert regular["freshness"] == "stale"
    assert holiday["holiday"] and holiday["amount"] is None and holiday["freshness"] == "unverified"
    api(client, "PUT", ADMIN + "/rules", "operator", {"price_stale_days": 100, "signup_minutes": 120})
    detail = api(client, "GET", f"{CLUB}/venues/{venue}", "player-2")
    assert detail["courts"][0]["prices"][0]["freshness"] == "verified"
    assert api(client, "GET", ADMIN + f"/venues/history/venue_prices/{pid}", "operator")["items"]


def test_optional_attendance_requires_the_event_owner_and_preserves_evidence(environment):
    client, engine, now, venue = environment
    aid = create(client, "player-1", event_form(now[0], venue))["id"]
    for user in ("player-2", "player-3"):
        join(client, aid, user)
    path = f"{EVENTS}/{aid}/checkin"
    api(client, "POST", path, "player-1", {}, status=409)
    now[0] += timedelta(hours=4)
    api(client, "POST", path, "player-2", {}, status=403)
    api(client, "POST", path, "player-1", {})
    code = api(client, "GET", f"{EVENTS}/{aid}", "player-2")["checkin_code"]
    api(client, "POST", path, "player-1", {"code": code})
    api(client, "POST", path, "player-1", {"code": code})
    now[0] += timedelta(hours=1)
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-2")["checked_in"]
    uid = api(client, "GET", CLUB + "/me", "player-3")["id"]
    correction = f"{ADMIN}/events/{aid}/participants/{uid}/checkin"
    api(client, "POST", correction, "operator", {"reason": "测试补签"})
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-3")["checked_in"]
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT sum(unsigned_num) FROM users").scalar_one() == 0
        assert conn.exec_driver_sql("SELECT count(*) FROM club_audit WHERE kind='checked_in'").scalar_one() == 1
        assert conn.exec_driver_sql("SELECT count(*) FROM club_audit WHERE kind='checkin_corrected'").scalar_one() == 1


def test_admin_exception_resolution_preserves_queue_priority_and_audit(environment):
    client, _, now, venue = environment
    aid = create(client, "player-1", event_form(now[0], venue, capacity=2))["id"]
    for user in ("player-2", "player-3"):
        join(client, aid, user, True)
    api(client, "POST", f"{EVENTS}/{aid}/report", "player-3", {"reason": "虚构测试举报"})
    report = api(client, "GET", ADMIN + "/reports", "operator")["items"][0]
    api(client, "POST", ADMIN + f"/reports/{report['id']}/resolve", "operator", {"reason": "虚构测试处理"})
    uid = api(client, "GET", CLUB + "/me", "player-2")["id"]
    api(client, "POST", f"{ADMIN}/events/{aid}/participants/{uid}/remove", "operator", {"reason": "测试异常移除"})
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-3")["my_confirmed"]
    api(client, "POST", f"{ADMIN}/events/{aid}/cancel", "operator", {"reason": "测试管理员取消"})
    assert api(client, "GET", f"{EVENTS}/{aid}", "player-3")["status"] == "canceled"
    api(client, "GET", ADMIN + "/audit", "operator", status=403)
    entries = api(client, "GET", ADMIN + "/audit", "super")["items"]
    assert {"report_resolved", "participant_removed", "event_canceled"} <= {row["kind"] for row in entries}
    assert "user_id" not in api(client, "GET", ADMIN + "/export", "super")["events"][0]


def test_v11_upgrade_preserves_password_roles_links_and_attendance(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'old-club.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    legacy_password = encrypt_md5(PASSWORD)
    with engine.begin() as conn:
        for statement in SCHEMA_DDL:
            if statement.lstrip().startswith("CREATE TABLE"):
                conn.exec_driver_sql(statement)
        conn.exec_driver_sql("INSERT INTO users(id,username,password,state,unsigned_num) VALUES (1,'legacy-host',?,3,7)",
                             (legacy_password,))
        conn.exec_driver_sql("INSERT INTO users(id,username,password,state) VALUES (2,'admin',?,4),(3,'legacy-admin',?,4)",
                             (legacy_password, legacy_password))
        conn.exec_driver_sql("INSERT INTO actions(id,title,place,state,staff_user_id) VALUES (1,'历史球局','原场馆资料',5,1)")
        conn.exec_driver_sql("INSERT INTO records(id,action_id,user_id,sign_code,state,sign_time) VALUES (1,1,1,'preserved',1,'2025-01-01 08:00:00')")
    db._init_sqlite_schema()
    db._init_sqlite_schema()
    with engine.connect() as conn:
        rows = conn.exec_driver_sql("SELECT state,platform_role,password,unsigned_num FROM users ORDER BY id").all()
        assert rows[0] == (3, None, legacy_password, 7)
        assert rows[1][:3] == (4, "superadmin", legacy_password)
        assert rows[2][:3] == (4, "admin", legacy_password)
        assert conn.exec_driver_sql("SELECT place,staff_user_id,checkin_opened,venue_id FROM actions").one() == ("原场馆资料", 1, 1, None)
        assert conn.exec_driver_sql("SELECT sign_code,state,sign_time FROM records").one() == (
            "preserved", 1, "2025-01-01 08:00:00"
        )
        assert conn.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
    assert not domain.level_eligible({"level_min": 3, "level_max": 5}, None)
    engine.dispose()
