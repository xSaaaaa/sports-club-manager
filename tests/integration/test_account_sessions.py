from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import db, sessions
from app.api import common
from app.main import app
from app.schedule import club_now
from app.settings import settings
from app.utils import hash_password, password_error

ORIGIN = "https://club.test"
MEMBER = "club_member_session"
ADMIN = "club_admin_session"
PASSWORD = "FixtureTennis"
CSRF = {"X-Club-Request": "1", "Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}
ACTIVITY = {"X-Club-Activity": "1"}


@pytest.fixture
def environment(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'accounts.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(settings, "production", False)
    monkeypatch.setattr(settings, "public_origin", ORIGIN)
    db._init_sqlite_schema()
    encoded = hash_password(PASSWORD)
    with db.tx(write=True) as conn:
        for username, state, role in (("operator", 2, "superadmin"), ("pending", -1, "member"),
                                      ("another", 2, "member"), ("suspended", 0, "member")):
            conn.exec_driver_sql("INSERT INTO users(username,name,password,state,platform_role) VALUES (?,?,?,?,?)",
                                 (username, username, encoded, state, role))
    monkeypatch.setattr(settings, "production", True)
    clock = [2_000_000_000]
    monkeypatch.setattr(common, "time", lambda: clock[0])
    monkeypatch.setattr(sessions, "time", lambda: clock[0])
    yield clock
    engine.dispose()


def login(client, username="operator", *, admin=False):
    fields = {"username": username, "password": PASSWORD}
    if admin:
        return client.post("/admin/api/user/login", data=fields, headers=CSRF)
    return client.post("/api/club/login", json=fields, headers=CSRF)


def cookie(name, token):
    return {"Cookie": f"{name}={token}"}


def test_persistent_cookies_scope_and_csrf(environment):
    with TestClient(app, base_url=ORIGIN) as client:
        result = login(client)
        flags = result.headers.get_list("set-cookie")[0].lower()
        assert result.json() == {"membership": "active"}
        assert all(value in flags for value in ("httponly", "secure", "samesite=lax", "path=/api", "max-age=7776000"))
        member_token = result.cookies[MEMBER]
        assert client.get("/admin/api/user/session", headers=cookie(ADMIN, member_token)).status_code == 401
        assert client.get("/api/club/me", headers=cookie(MEMBER, "invalid") | {"X-Club-Token": member_token}).status_code == 401

        admin = login(client, admin=True)
        assert admin.json() == {"status": 0, "data": None}
        flags = admin.headers.get_list("set-cookie")[0].lower()
        assert all(value in flags for value in ("httponly", "secure", "samesite=lax", "path=/admin/api", "max-age=43200"))
        assert client.get("/api/club/me", headers=cookie(MEMBER, admin.cookies[ADMIN])).status_code == 401
        assert client.post("/admin/api/user/logout").status_code == 403
        assert client.post("/admin/api/user/logout", headers=CSRF | {"Origin": "https://other.test"}).status_code == 403
        assert client.post("/admin/api/user/logout", headers=CSRF).json() == 0
        assert client.get("/admin/api/user/session").status_code == 401
        assert client.get("/api/club/me").status_code == 200

        db._init_sqlite_schema()
        with TestClient(app, base_url=ORIGIN) as restarted:
            assert restarted.get("/api/club/me", headers=cookie(MEMBER, member_token)).status_code == 200
        with db.tx() as conn:
            assert conn.exec_driver_sql("SELECT token_hash FROM club_sessions").scalar_one() == sessions.token_hash(member_token)
            assert conn.exec_driver_sql("SELECT count(*) FROM tokens").scalar_one() == 0


@pytest.mark.parametrize("admin,limit", [(False, 5), (True, 2)])
def test_device_limit_uses_recent_activity(environment, admin, limit):
    clock = environment
    policy = sessions.session_policy(admin)
    with db.tx(write=True) as conn:
        first = sessions.issue_session(conn, 1, admin=admin)
        clock[0] += 1
        evicted = sessions.issue_session(conn, 1, admin=admin)
        for _ in range(limit - 2):
            clock[0] += 1
            sessions.issue_session(conn, 1, admin=admin)
    clock[0] += policy.interval
    path = "/admin/api/user/session" if admin else "/api/club/me"
    with TestClient(app, base_url=ORIGIN) as client:
        renewed = client.get(path, headers=ACTIVITY | cookie(policy.cookie, first))
        assert renewed.status_code == 200
        assert policy.cookie in renewed.cookies
        with db.tx(write=True) as conn:
            newest = sessions.issue_session(conn, 1, admin=admin)
        assert client.get(path, headers=cookie(policy.cookie, evicted)).status_code == 401
        for token in (first, newest):
            assert client.get(path, headers=cookie(policy.cookie, token)).status_code == 200


def test_renewal_interval_absolute_and_concurrency(environment):
    clock = environment
    with TestClient(app, base_url=ORIGIN) as client:
        token = login(client).cookies[MEMBER]
        policy = sessions.session_policy()
        start = clock[0]
        clock[0] += policy.interval - 1
        assert MEMBER not in client.get("/api/club/me", headers=ACTIVITY).cookies
        clock[0] += 1
        assert MEMBER not in client.get("/api/club/me").cookies

    def access(_):
        with TestClient(app, base_url=ORIGIN) as browser:
            return browser.get("/api/club/me", headers=ACTIVITY | cookie(MEMBER, token))

    with ThreadPoolExecutor(max_workers=6) as executor:
        responses = list(executor.map(access, range(6)))
    assert all(response.status_code == 200 for response in responses)
    assert sum(MEMBER in response.cookies for response in responses) == 1
    with db.tx(write=True) as conn:
        row = sessions.session_row(conn, token, policy)
        assert row["idle_expires"] == clock[0] + policy.idle
        # Simulate regular use during the rest of the year.
        conn.exec_driver_sql("UPDATE club_sessions SET active_at=?, idle_expires=?",
                             (start + policy.absolute - policy.interval, start + policy.absolute - 1))
    clock[0] = start + policy.absolute - 2
    with TestClient(app, base_url=ORIGIN) as client:
        response = client.get("/api/club/me", headers=ACTIVITY | cookie(MEMBER, token))
        assert "Max-Age=2" in response.headers["set-cookie"]
        clock[0] = start + policy.absolute
        assert client.get("/api/club/me", headers=ACTIVITY | cookie(MEMBER, token)).status_code == 401


def test_review_status_suspend_role_change_and_password_revocation(environment):
    with TestClient(app, base_url=ORIGIN) as admin, TestClient(app, base_url=ORIGIN) as client:
        assert login(admin, admin=True).status_code == 200
        assert login(client, "suspended").status_code == 403
        assert login(client, "pending").json() == {"membership": "pending"}
        pending_token = client.cookies[MEMBER]
        assert client.get("/api/club/events").status_code == 403
        membership = "/admin/api/club/members/2/membership"
        assert admin.post(membership, headers=CSRF, json={"action": "approve"}).status_code == 200
        assert client.get("/api/club/me").json()["membership"] == "active"
        assert client.get("/api/club/events").status_code == 200
        assert admin.put("/admin/api/club/members/2/role", headers=CSRF, json={"role": "admin"}).status_code == 200
        assert client.get("/api/club/me", headers=cookie(MEMBER, pending_token)).status_code == 401
        member_token = login(client, "pending").cookies[MEMBER]
        admin_token = login(client, "pending", admin=True).cookies[ADMIN]
        assert admin.post(membership, headers=CSRF, json={"action": "suspend", "reason": "测试"}).status_code == 200
        assert client.get("/api/club/me", headers=cookie(MEMBER, member_token)).status_code == 401
        assert client.get("/admin/api/user/session", headers=cookie(ADMIN, admin_token)).status_code == 401
        assert admin.post(membership, headers=CSRF, json={"action": "restore"}).status_code == 200
        assert client.get("/api/club/me", headers=cookie(MEMBER, member_token)).status_code == 401

        own_member = login(admin).cookies[MEMBER]
        own_admin = admin.cookies[ADMIN]
        response = admin.post("/api/user/password", headers=CSRF, data={"origin_pass": PASSWORD, "new_pass": "FreshPassword"})
        assert response.json()["status"] == 3
        assert admin.get("/api/club/me", headers=cookie(MEMBER, own_member)).status_code == 401
        assert admin.get("/admin/api/user/session", headers=cookie(ADMIN, own_admin)).status_code == 401


def test_concurrent_registration_creates_one_account_and_consumes_one_invite(environment):
    with TestClient(app, base_url=ORIGIN) as admin:
        login(admin, admin=True)
        response = admin.post("/admin/api/club/invites", headers=CSRF,
                              json={"expires": (club_now() + timedelta(days=1)).isoformat(), "max_uses": 3})
        fields = {"username": "registered", "name": "虚构会员", "password": " PasswordA ",
                  "email": "new@example.com", "invite_code": response.json()["code"], "tennis_level": 3.5}
    barrier = Barrier(2)

    def register(_):
        with TestClient(app, base_url=ORIGIN) as client:
            barrier.wait(timeout=10)
            result = client.post("/api/club/apply", headers=CSRF, json=fields)
            if result.status_code == 200:
                assert result.json() == {"membership": "active", "username": "registered"}
                assert client.get("/api/club/me").json()["membership"] == "active"
            return result.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(register, range(2))) == [200, 409]
    with db.tx() as conn:
        assert conn.exec_driver_sql("SELECT uses FROM club_invites").scalar_one() == 1
        assert conn.exec_driver_sql("SELECT count(*) FROM users WHERE username='registered'").scalar_one() == 1
    with TestClient(app, base_url=ORIGIN) as client:
        response = client.post("/api/club/login", headers=CSRF, json={"username": "registered", "password": fields["password"]})
        assert response.json()["membership"] == "active"


@pytest.mark.parametrize("value,valid", [
    ("TennisClub", True), ("Tennis123", True), ("Tennis@2026", True), ("Aa" + "🎾" * 126, True),
    ("tennisclub", False), ("TENNISCLUB", False), ("Tennis", False), ("Aa" + "🎾" * 127, False),
])
def test_password_rules(value, valid):
    assert (not password_error(value)) is valid
