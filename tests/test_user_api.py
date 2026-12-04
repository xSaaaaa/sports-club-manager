from contextlib import contextmanager

from app.api import common, user as user_api


class DummyConn:
    pass


@contextmanager
def _fake_tx(**_options):
    yield DummyConn()


def test_user_login_not_found(client, monkeypatch):
    monkeypatch.setattr(common, "tx", _fake_tx)
    monkeypatch.setattr(common, "fetch_one", lambda *_args, **_kwargs: None)

    r = client.post("/api/user/login", params={"username": "u1", "password": "p1"})
    assert r.status_code == 200
    assert r.json() == {"status": -2, "data": None}


def test_user_login_success(client, monkeypatch):
    monkeypatch.setattr(common, "tx", _fake_tx)

    def fake_fetch_one(_conn, sql, _params=None):
        if "from users" in sql:
            return {"id": 1, "password": "scrypt$test", "state": 2}
        return None

    monkeypatch.setattr(common, "fetch_one", fake_fetch_one)
    monkeypatch.setattr(common, "password_matches", lambda *_args: True)
    monkeypatch.setattr(common, "issue_session", lambda *_args, **_options: "tok-user")
    monkeypatch.setattr(common, "start_session_cookie", lambda response, *_args, **_options:
                        response.set_cookie("club_member_session", "tok-user", httponly=True, secure=True))

    r = client.post("/api/user/login", params={"username": "u1", "password": "p1"})
    assert r.status_code == 200
    assert r.json() == {"status": 2, "data": None}
    assert r.cookies["club_member_session"] == "tok-user"


def test_user_verify_uses_token_verify(client, monkeypatch):
    monkeypatch.setattr(user_api, "tx", _fake_tx)
    monkeypatch.setattr(user_api, "token_verify_member", lambda *_args, **_kwargs: (1, {"id": 5}))

    r = client.post("/api/user/verify", params={"token": "abc"})
    assert r.status_code == 200
    assert r.json() == {"status": 1, "data": {"id": 5}}


def test_change_password_invalid_format(client):
    r = client.post(
        "/api/user/password",
        params={"token": "t", "origin_pass": "old", "new_pass": "short"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == -2


def test_logout_token_not_found(client, monkeypatch):
    monkeypatch.setattr(user_api, "tx", _fake_tx)
    monkeypatch.setattr(user_api, "revoke_session", lambda *_args, **_kwargs: 0)

    r = client.post("/api/user/logout", params={"token": "none"})
    assert r.status_code == 200
    assert r.json() == -1


def test_register_invalid_password(client):
    r = client.post(
        "/api/user/register",
        params={
            "username": "u1",
            "password": "weak",
            "name": "n",
            "card_id": "c",
            "phone": "p",
            "wechat_id": "w",
            "student_id": "s",
            "email": "a@b.com",
        },
    )
    assert r.status_code == 200
    assert r.json()["status"] == -1
