from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import db
from app.api import wechat
from app.main import app
from app.settings import settings
from app.utils import encrypt_md5, hash_password

PASSWORD = "FixtureOnly9$pw"


@pytest.fixture
def club(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'club.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(settings, "production", False)
    db._init_sqlite_schema()
    with engine.begin() as conn:
        pwd = hash_password(PASSWORD)
        for name, state in (("test-admin", 4), ("test-staff", 3), ("test-outsider", 3),
                            ("test-a", 2), ("test-b", 2), ("test-c", 2), ("test-d", 2)):
            conn.exec_driver_sql("insert into users(username,name,password,state) values (?,?,?,?)",
                                 (name, name, pwd, state))
    with TestClient(app, base_url="https://club.test") as client:
        yield client, engine
    engine.dispose()


def post(client, path, **data):
    response = client.post(path, data=data)
    assert response.status_code == 200, response.text
    return response.json()


def login(client, username, admin=False):
    url = "/admin/api/user/login" if admin else "/api/user/login"
    return post(client, url, username=username, password=PASSWORD)["data"]


def test_booking_waitlist_transfer_and_checkin(club):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    staff = login(client, "test-staff")
    outsider = login(client, "test-outsider")
    members = [login(client, "test-" + name) for name in "abcd"]
    start = datetime.now() - timedelta(minutes=10)
    end = start + timedelta(hours=1)
    form = dict(title="TEST 常州双打", place="TEST 一号球场", date=start.date(), time_range="15:00–16:00",
                max_num=1, open_time=start.isoformat(), close_time=end.isoformat(),
                staff_user_id=2, format="双打", level="2.5–3.0", fee="球场均摊", description="虚构测试球局")
    assert post(client, "/admin/api/action/create", token=members[0], **form)["status"] == -2
    assert post(client, "/admin/api/action/create", token=admin, **form)["status"] == 1
    assert post(client, "/admin/api/action/releaseAction", token=admin, action_id=1)["status"] == 2
    barrier = Barrier(2)

    def attend(token):
        with TestClient(app, base_url="https://club.test") as worker:
            barrier.wait(timeout=5)
            return post(worker, "/api/action/attendAction", token=token, action_id=1)["status"], token

    for token in members:
        assert post(client, "/api/user/verify", token=token)["status"] == 1
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(pool.map(attend, members[:2]))
    assert results.keys() == {2, 3}
    winner, runner_up = results[3], results[2]
    assert post(client, "/api/action/attendAction", token=winner, action_id=1)["status"] == 1
    for token in (runner_up, members[2]):
        assert post(client, "/api/waiting/waitCreate", token=token, action_id=1)["status"] == 3
    assert post(client, "/api/waiting/waitCreate", token=runner_up, action_id=1)["status"] == 2
    assert post(client, "/api/waiting/queryWaiting", token=members[2])["data"][0]["wait_rank"] == 2
    match = post(client, "/api/action/queryAction", token=winner)["data"][0]
    assert (match["format"], match["attending"], match["waiting"], match["organizer"]) == ("双打", 1, 2, "test-staff")
    booking = post(client, "/api/action/queryRecord", token=winner)["data"][0]
    record_id = booking["id"]
    assert post(client, "/api/action/cancelAction", token=members[2], record_id=record_id)["status"] == 1
    assert post(client, "/api/action/cancelAction", token=winner, record_id=record_id)["status"] == 2
    promoted = post(client, "/api/action/queryRecord", token=runner_up)["data"][0]
    assert promoted["sign_code"] != booking["sign_code"]
    assert post(client, "/api/waiting/queryWaiting", token=members[2])["data"][0]["wait_rank"] == 1
    assert post(client, "/admin/api/action/stopRegisterAction", token=admin, action_id=1)["status"] == 1
    assert post(client, "/api/transfer/transferRecord", token=runner_up, record_id=record_id, receive_user="test-d")["status"] == 4
    assert post(client, "/api/transfer/acceptTransfer", token=members[2], transfer_id=1)["status"] == 0
    assert post(client, "/api/transfer/acceptTransfer", token=members[3], transfer_id=1)["status"] == 2
    assert post(client, "/api/transfer/acceptTransfer", token=members[3], transfer_id=1)["status"] == -1
    code = post(client, "/api/action/queryRecord", token=members[3])["data"][0]["sign_code"]
    assert code != promoted["sign_code"]
    assert post(client, "/api/staff/startSign", token=staff, action_id=1)["status"] == 4
    assert post(client, "/api/staff/queryActionMember", token=outsider, action_id=1)["status"] == -1
    assert post(client, "/api/staff/querySign", token=outsider, sign_code=code) == {"status": 2, "data": None}
    assert post(client, "/api/staff/finishSign", token=staff, sign_code=code)["status"] == 5
    assert post(client, "/api/staff/finishSign", token=staff, sign_code=code)["status"] == 1
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select count(*) from records where state=1").scalar_one() == 1
        assert conn.exec_driver_sql("select count(*) from waiting").scalar_one() == 0


def test_legacy_password_upgrade_and_production_rejects_credentials_in_query(club, monkeypatch):
    client, engine = club
    with engine.begin() as conn:
        conn.exec_driver_sql("update users set password=? where username='test-a'", (encrypt_md5(PASSWORD),))
    monkeypatch.setattr(settings, "production", True)
    assert client.post("/api/user/login", params={"username": "test-a", "password": PASSWORD}).status_code == 400
    assert login(client, "test-a")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select password from users where username='test-a'").scalar_one().startswith("scrypt$")


@pytest.fixture
def mock_wechat(monkeypatch):
    monkeypatch.setattr(settings, "public_origin", "https://club.test")
    monkeypatch.setattr(settings, "wechat_web_app_id", "test-web")
    monkeypatch.setattr(settings, "wechat_web_secret", "test-secret")
    monkeypatch.setattr(settings, "wechat_oa_app_id", "test-oa")
    monkeypatch.setattr(settings, "wechat_oa_secret", "test-secret")
    monkeypatch.setattr(settings, "wechat_union_namespace", "fixture-open-platform")
    monkeypatch.setattr(wechat, "exchange_code", lambda app_id, _secret, _code: (app_id + "-openid", "test-union"))


def authorize(client, headers=None):
    response = client.get("/api/wechat/start", headers=headers, follow_redirects=False)
    assert response.status_code == 303
    location = urlparse(response.headers["location"])
    return parse_qs(location.query)["state"][0], location.path


def callback(client, state):
    return client.get("/api/wechat/callback", params={"state": state, "code": "fixture"}, follow_redirects=False)


def test_mock_wechat_binding_scope_replay_and_unlink(club, mock_wechat):
    client, _ = club
    state, path = authorize(client)
    assert path == "/connect/qrconnect"
    with TestClient(app, base_url="https://club.test") as other:
        assert callback(other, state).headers["location"] == "/wechat?error=1"
    assert callback(client, state).headers["location"] == "/wechat"
    assert callback(client, state).headers["location"] == "/wechat?error=1"
    assert client.post("/api/wechat/complete").json()["status"] == -3
    fields = {"username": "test-a", "password": PASSWORD}
    assert client.post("/api/wechat/bind", json={**fields, "password": "wrong"}).status_code == 403
    assert client.post("/api/wechat/bind", json=fields).json()["status"] == 2
    assert client.post("/api/wechat/complete").status_code == 400

    assert client.get("/api/wechat/options", headers={"User-Agent": "iPhone Safari"}).json()["enabled"] is False
    state, path = authorize(client, {"User-Agent": "iPhone MicroMessenger"})
    assert path == "/connect/oauth2/authorize"
    callback(client, state)
    result = client.post("/api/wechat/complete").json()
    assert result["status"] == 2
    token = result["data"]
    assert post(client, "/api/user/verify", token=token)["data"]["username"] == "test-a"
    assert client.post("/api/wechat/unlink", json={"token": token, "password": PASSWORD}).json()["status"] == 1


def test_mock_wechat_expiry_and_first_registration(club, mock_wechat):
    client, engine = club
    state, _ = authorize(client)
    with engine.begin() as conn:
        conn.exec_driver_sql("update oauth_flows set expires=0")
    assert callback(client, state).headers["location"] == "/wechat?error=1"
    state, _ = authorize(client)
    callback(client, state)
    payload = {"username": "test-new", "password": PASSWORD, "name": "虚构测试", "email": "new@example.test"}
    assert client.post("/api/wechat/register", json=payload).json()["status"] == -1
    assert login(client, "test-new") is None
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select state from users where username='test-new'").scalar_one() == -1
