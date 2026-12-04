from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import db
from app.api import action, admin_action, common, find, staff as staff_api, transfer, waiting, wechat
from app import bookings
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
            conn.exec_driver_sql("insert into users(username,name,password,state,email) values (?,?,?,?,?)",
                                 (name, name, pwd, state, name + "@example.test"))
    with TestClient(app, base_url="https://club.test") as client:
        yield client, engine
    engine.dispose()


def post(client, path, **data):
    response = client.post(path, data=data)
    assert response.status_code == 200, response.text
    return response.json()


def login(client, username, admin=False):
    url = "/admin/api/user/login" if admin else "/api/user/login"
    response = client.post(url, data={"username": username, "password": PASSWORD}, headers={"X-Club-Request": "1"})
    assert response.status_code == 200, response.text
    return response.cookies["club_admin_session" if admin else "club_member_session"]


@pytest.fixture
def clock(monkeypatch):
    current = [datetime(2030, 1, 8, 12)]
    for mod in (action, admin_action, bookings, staff_api, transfer, waiting):
        monkeypatch.setattr(mod, "club_now", lambda: current[0])
    return current


def test_booking_waitlist_transfer_and_checkin(club, clock):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    staff = login(client, "test-staff")
    outsider = login(client, "test-outsider")
    members = [login(client, "test-" + name) for name in "abcd"]
    start = clock[0] + timedelta(hours=2)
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
    clock[0] = start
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
    assert result["data"] is None
    token = client.cookies["club_member_session"]
    assert post(client, "/api/user/verify", token=token)["data"]["username"] == "test-a"
    assert client.post("/api/wechat/unlink", json={"password": PASSWORD}).json()["status"] == 1


def test_mock_wechat_expiry_and_first_registration(club, mock_wechat):
    client, engine = club
    state, _ = authorize(client)
    with engine.begin() as conn:
        conn.exec_driver_sql("update oauth_flows set expires=0")
    assert callback(client, state).headers["location"] == "/wechat?error=1"
    state, _ = authorize(client)
    callback(client, state)
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE users SET platform_role='superadmin' WHERE username='test-admin'")
    admin = login(client, "test-admin", admin=True)
    invite = client.post("/admin/api/club/invites", headers={"X-Club-Token": admin}, json={
        "expires": (datetime.now() + timedelta(days=2)).isoformat(), "max_uses": 1,
    }).json()
    payload = {"username": "test-new", "password": PASSWORD, "name": "虚构测试", "email": "new@example.test",
               "invite_code": invite["code"], "tennis_level": 3.5}
    result = client.post("/api/wechat/register", json=payload).json()
    assert result["status"] == 2
    profile = client.get("/api/club/me").json()
    assert (profile["membership"], profile["role"]) == ("active", "member")
    assert login(client, "test-new")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select state from users where username='test-new'").scalar_one() == 2
        assert conn.exec_driver_sql("select uses from club_invites where id=?", (invite["id"],)).scalar_one() == 1


def published_fixture(client, clock, admin):
    starts = clock[0] + timedelta(hours=2)
    deadline = starts - timedelta(hours=1)
    assert post(client, "/admin/api/action/create", token=admin, title="TEST deadline", place="TEST",
                max_num=1, staff_user_id=2, open_time=starts.isoformat(),
                close_time=(starts + timedelta(hours=1)).isoformat(),
                registration_deadline=deadline.isoformat())["status"] == 1
    assert post(client, "/admin/api/action/releaseAction", token=admin, action_id=1)["status"] == 2
    return deadline, starts


def test_server_enforces_deadline_transfer_window_and_end(club, clock):
    client, _ = club
    admin = login(client, "test-admin", admin=True)
    organizer = login(client, "test-staff")
    a, b = (login(client, "test-"+i) for i in "ab")
    deadline, starts = published_fixture(client, clock, admin)
    assert post(client, "/api/action/attendAction", token=a, action_id=1)["status"] == 3
    assert post(client, "/api/waiting/waitCreate", token=b, action_id=1)["status"] == 3
    record = post(client, "/api/action/queryRecord", token=a)["data"][0]
    assert post(client, "/api/transfer/transferRecord", token=a, record_id=record["id"], receive_user="test-b")["status"] == 0

    clock[0] = deadline
    assert post(client, "/api/action/queryAction", token=b)["data"] == []
    assert post(client, "/api/waiting/queryWaiting", token=b)["data"] == []
    assert post(client, "/api/action/queryRecord", token=a)["data"][0]["action_state"] == 3
    assert post(client, "/api/action/attendAction", token=b, action_id=1)["status"] == 0
    assert post(client, "/api/action/cancelAction", token=a, record_id=record["id"])["status"] == 0
    assert post(client, "/api/waiting/waitCreate", token=b, action_id=1)["status"] == 0
    assert post(client, "/api/staff/startSign", token=organizer, action_id=1)["status"] == 3
    assert post(client, "/api/transfer/transferRecord", token=a, record_id=record["id"], receive_user="test-b")["status"] == 4

    clock[0] = starts
    assert post(client, "/api/transfer/acceptTransfer", token=b, transfer_id=1)["status"] == 0
    assert post(client, "/api/staff/startSign", token=organizer, action_id=1)["status"] == 4
    clock[0] += timedelta(hours=1)
    assert post(client, "/api/staff/finishSign", token=organizer, sign_code=record["sign_code"])["status"] == 4


def member_state(client, admin, uid, username, state):
    return client.post("/admin/api/member/updateUserInf", data={
        "token": admin, "id": uid, "username": username, "name": username,
        "email": username + "@example.test", "state": state,
    })


def test_reopening_registration_promotes_eligible_waiters_before_new_signups(club, clock):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    a, b, c, newcomer = (login(client, "test-" + name) for name in "abcd")
    deadline, starts = published_fixture(client, clock, admin)
    assert post(client, "/api/action/attendAction", token=a, action_id=1)["status"] == 3
    for token in (b, c):
        assert post(client, "/api/waiting/waitCreate", token=token, action_id=1, borrow=token == c)["status"] == 3
    clock[0] = deadline
    assert member_state(client, admin, 4, "test-a", 0).json()["status"] == 3
    with engine.begin() as conn:
        # A legacy ineligible entry can still be ahead of the valid queue.
        conn.exec_driver_sql("insert into waiting(user_id,action_id,rank) values (3,1,0)")
        assert conn.exec_driver_sql("select count(*) from records").scalar_one() == 0

    assert post(client, "/admin/api/action/update", token=admin, id=1, title="TEST deadline", place="TEST",
                max_num=1, staff_user_id=2, open_time=starts.isoformat(),
                close_time=(starts + timedelta(hours=1)).isoformat(),
                registration_deadline=starts.isoformat())["status"] == 4
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select user_id from records").scalar_one() == 5
    assert post(client, "/api/action/attendAction", token=newcomer, action_id=1)["status"] == 2
    booking = post(client, "/api/action/queryRecord", token=b)["data"][0]
    assert post(client, "/api/action/cancelAction", token=b, record_id=booking["id"])["status"] == 2
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select user_id, borrow from records").one() == (6, 1)
        assert conn.exec_driver_sql("select borrow_num from actions").scalar_one() == 1


@pytest.mark.parametrize("completed_by", ["admin", "staff"])
def test_absence_recount_and_resign_match_checkin_status(club, clock, completed_by):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    staff = login(client, "test-staff")
    member = login(client, "test-a")
    for action_id in range(1, 5):
        start = clock[0] + timedelta(hours=2)
        assert post(client, "/admin/api/action/create", token=admin, title="TEST absence", place="TEST",
                    max_num=1, staff_user_id=2, open_time=start.isoformat(),
                    close_time=(start + timedelta(hours=1)).isoformat())["status"] == 1
        assert post(client, "/admin/api/action/releaseAction", token=admin, action_id=action_id)["status"] == 2
        assert post(client, "/api/action/attendAction", token=member, action_id=action_id)["status"] == 3
        if action_id <= 2:
            clock[0] = start
            assert post(client, "/api/staff/startSign", token=staff, action_id=action_id)["status"] == 4
        clock[0] = start + timedelta(hours=1)
        if action_id <= 2 and completed_by == "staff":
            assert post(client, "/api/staff/stopAction", token=staff, action_id=action_id)["status"] == 4
        else:
            assert post(client, "/admin/api/action/stopAction", token=admin, action_id=action_id)["status"] == 1

    def verify_count(count):
        with engine.connect() as conn:
            assert conn.exec_driver_sql("select state, unsigned_num from users where id=4").one() == (2, count)
        inbox = post(client, "/admin/api/member/queryInboxData", token=admin)["data"]
        assert inbox["totalUnsignedRecords"] == count

    verify_count(2)
    assert post(client, "/admin/api/member/resetUserUnsigned", token=admin, user_id=4)["status"] == 2
    verify_count(2)
    for action_id, count in ((4, 2), (2, 1)):
        with engine.connect() as conn:
            row = conn.exec_driver_sql("select id, sign_code from records where action_id=?", (action_id,)).one()
        assert post(client, "/admin/api/action/reSign", token=admin, record_id=row.id, sign_code=row.sign_code)["status"] == 2
        verify_count(count)
        assert post(client, "/admin/api/member/resetUserUnsigned", token=admin, user_id=4)["status"] == 2
        verify_count(count)


@pytest.mark.parametrize("state, expected", [(1, 1), (2, 1), (3, 1), (0, 0), (4, 0), (5, 0), (99, 0)])
def test_member_token_requires_an_allowed_role(club, state, expected):
    client, engine = club
    token = login(client, "test-a")
    with engine.begin() as conn:
        conn.exec_driver_sql("update users set state=? where id=4", (state,))
    assert post(client, "/api/user/verify", token=token)["status"] == expected


def test_suspension_promotes_eligible_member_and_archives_booking(club, clock):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    a, b, c = (login(client, "test-"+i) for i in "abc")
    published_fixture(client, clock, admin)
    assert member_state(client, admin, 4, "test-a", 99).status_code == 422
    assert post(client, "/api/action/attendAction", token=a, action_id=1)["status"] == 3
    for token in (b, c):
        assert post(client, "/api/waiting/waitCreate", token=token, action_id=1)["status"] == 3

    assert member_state(client, admin, 5, "test-b", 1).json()["status"] == 3
    assert post(client, "/api/waiting/queryWaiting", token=c)["data"][0]["wait_rank"] == 1
    assert member_state(client, admin, 4, "test-a", 0).json()["status"] == 3
    assert post(client, "/api/user/verify", token=a)["status"] <= 0
    assert post(client, "/admin/api/member/passUser", token=admin, user_id=4)["status"] == 0
    assert len(post(client, "/api/action/queryRecord", token=c)["data"]) == 1
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select count(*) from records").scalar_one() == 1
        assert conn.exec_driver_sql("select count(*) from waiting").scalar_one() == 0
        assert conn.exec_driver_sql("select count(*) from club_history where kind='records'").scalar_one() == 1


def test_reset_has_neutral_response_outside_write_lock_and_single_use(club, monkeypatch):
    client, engine = club
    password = "ChangedOnly8$xx"
    token = login(client, "test-a")
    messages = []

    def mocked_send(address, _name, code):
        # Acquire another writer while SMTP is in progress.
        with db.tx(write=True) as conn:
            conn.exec_driver_sql("update users set phone='fixture' where username='test-c'")
        messages.append((address, code))
        return True

    monkeypatch.setattr(find, "send_reset_email", mocked_send)
    route = "/api/find/sendResetEmail"
    unknown = post(client, route, username="missing", email="test-a@example.test")
    assert post(client, route, username="test-a", email="wrong@example.test") == unknown == {"status": 1, "data": None}
    assert post(client, route, username="test-a", email="TEST-A@example.test") == unknown
    assert post(client, route, username="test-a", email="test-a@example.test") == unknown
    assert len(messages) == 1 and messages[0][0] == "test-a@example.test"
    code = messages[0][1]
    with engine.begin() as conn:
        assert conn.exec_driver_sql("select code from verifycode").scalar_one() != code
        conn.exec_driver_sql("insert into equipment(user_id,equip_id) values (4,'dummy')")
    endpoint = "/api/find/resetPassword"
    assert post(client, endpoint, code=code, password=password)["status"] == 0
    assert post(client, endpoint, code=code, password=password)["status"] == -2
    assert post(client, "/api/user/verify", token=token)["status"] <= 0
    assert post(client, "/api/user/login", username="test-a", password=password)["status"] == 2
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select count(*) from equipment").scalar_one() == 0


@pytest.mark.parametrize("admin,username", [(False, "test-a"), (True, "test-admin")])
def test_password_change_revokes_session_without_holding_writer(club, monkeypatch, admin, username):
    client, _ = club
    token = login(client, username, admin=admin)
    real_hash = common.hash_password

    def checked_hash(value):
        with db.tx(write=True) as conn:
            conn.exec_driver_sql("update users set phone='fixture' where username='test-c'")
        return real_hash(value)

    monkeypatch.setattr(common, "hash_password", checked_hash)
    prefix = "/admin/api" if admin else "/api"
    password = "ChangedOnly8$xx"
    assert post(client, prefix + "/user/password", token=token, origin_pass=PASSWORD, new_pass=password)["status"] == 3
    assert post(client, prefix + "/user/verify", token=token)["status"] <= 0
    assert post(client, prefix + "/user/login", username=username, password=PASSWORD)["status"] == -2
    login_response = client.post(prefix + "/user/login", data={"username": username, "password": password})
    assert login_response.cookies["club_admin_session" if admin else "club_member_session"]


def test_reset_expiry_failed_delivery_and_concurrent_consumption(club, monkeypatch):
    client, engine = club
    messages = []

    def smtp(_address, _name, code):
        messages.append(code)
        return len(messages) > 1

    monkeypatch.setattr(find, "send_reset_email", smtp)
    request = {"username": "test-a", "email": "test-a@example.test"}
    assert post(client, "/api/find/sendResetEmail", **request)["status"] == 1
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select count(*) from verifycode").scalar_one() == 0
    post(client, "/api/find/sendResetEmail", **request)
    with engine.begin() as conn:
        conn.exec_driver_sql("update verifycode set out_time='2000-01-01 00:00:00'")
    assert post(client, "/api/find/resetPassword", code=messages[-1], password="ChangedOnly8$xx")["status"] == -2
    post(client, "/api/find/sendResetEmail", **request)
    code = messages[-1]
    barrier = Barrier(2)
    real_hash = find.hash_password

    def synchronized_hash(password):
        barrier.wait(timeout=5)
        return real_hash(password)

    monkeypatch.setattr(find, "hash_password", synchronized_hash)
    def reset(i):
        with TestClient(app, base_url="https://club.test") as worker:
            return post(worker, "/api/find/resetPassword", code=code, password=f"ChangedOnly8${i}x")["status"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(reset, range(2))) == [-2, 0]


def test_administrator_reset_revokes_member_session_and_reset_code(club, monkeypatch):
    client, _ = club
    admin = login(client, "test-admin", admin=True)
    token = login(client, "test-a")
    codes = []
    monkeypatch.setattr(find, "send_reset_email", lambda _a, _n, code: codes.append(code) or True)
    post(client, "/api/find/sendResetEmail", username="test-a", email="test-a@example.test")
    new = "AfterReset8$xx"
    assert post(client, "/admin/api/member/updateUserPassword", token=admin, user_id=4, password=new)["status"] == 1
    assert post(client, "/api/user/verify", token=token)["status"] <= 0
    assert post(client, "/api/find/resetPassword", code=codes[0], password=PASSWORD)["status"] == -2
    assert post(client, "/api/user/login", username="test-a", password=new)["status"] == 2


def test_appointment_to_staff_does_not_rewrite_finished_attendance(club, clock):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    member = login(client, "test-a")
    published_fixture(client, clock, admin)
    assert post(client, "/api/action/attendAction", token=member, action_id=1)["status"] == 3
    with engine.begin() as conn:
        conn.exec_driver_sql("update actions set state=5")
        conn.exec_driver_sql("update records set state=1")
    assert member_state(client, admin, 4, "test-a", 3).json()["status"] == 3
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select user_id,state from records").one() == (4, 1)


def test_transfer_from_elapsed_registration_removes_recipient_waiting(club, clock):
    client, engine = club
    admin = login(client, "test-admin", admin=True)
    a, b = (login(client, "test-"+i) for i in "ab")
    deadline, starts = published_fixture(client, clock, admin)
    assert post(client, "/api/action/attendAction", token=a, action_id=1)["status"] == 3
    assert post(client, "/api/waiting/waitCreate", token=b, action_id=1)["status"] == 3
    record = post(client, "/api/action/queryRecord", token=a)["data"][0]
    clock[0] = deadline
    assert post(client, "/api/transfer/transferRecord", token=a, record_id=record["id"], receive_user="test-b")["status"] == 4
    assert post(client, "/api/transfer/acceptTransfer", token=b, transfer_id=1)["status"] == 2
    assert post(client, "/admin/api/action/stopAction", token=admin, action_id=1)["status"] == 0
    clock[0] = starts + timedelta(hours=1)
    assert post(client, "/admin/api/action/stopAction", token=admin, action_id=1)["status"] == 1
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select count(*) from waiting").scalar_one() == 0
        assert conn.exec_driver_sql("select state from actions").scalar_one() == 5
        assert conn.exec_driver_sql("select unsigned_num from users where username='test-b'").scalar_one() == 0
