from contextlib import contextmanager

from app.api import common


class DummyConn:
    pass


@contextmanager
def dummy_tx(**_options):
    yield DummyConn()


def test_token_verify_member_empty_token():
    assert common.token_verify_member(DummyConn(), "") == (-1, None)


def test_token_verify_member_expired_token(monkeypatch):
    monkeypatch.setattr(common, "time", lambda: 100)
    monkeypatch.setattr(common, "session_row", lambda *args: {"idle_expires": 99, "absolute_expires": 200})
    assert common.token_verify_member(DummyConn(), "t1") == (0, None)


def test_token_verify_member_success(monkeypatch):
    user_view = {"id": 7, "state": 2}
    monkeypatch.setattr(common, "time", lambda: 100)
    monkeypatch.setattr(common, "session_row", lambda *args: {
        "user_id": 7, "idle_expires": 150, "absolute_expires": 200,
    })
    monkeypatch.setattr(common, "fetch_one", lambda *args: user_view)
    assert common.token_verify_member(DummyConn(), "t2") == (1, user_view)


def test_login_common_admin_success(monkeypatch):
    monkeypatch.setattr(common, "fetch_one", lambda *args: {"id": 9, "password": "scrypt$test", "state": 4})
    monkeypatch.setattr(common, "password_matches", lambda *args: True)

    def issue(_conn, uid, *, admin):
        assert (uid, admin) == (9, True)
        return "tok-admin"

    monkeypatch.setattr(common, "issue_session", issue)
    monkeypatch.setattr(common, "tx", dummy_tx)
    assert common.login_common("admin", "pwd", admin=True) == (0, "tok-admin")


def test_login_common_member_wrong_password(monkeypatch):
    monkeypatch.setattr(common, "fetch_one", lambda *_args: {"id": 1, "password": "A", "state": 1})
    monkeypatch.setattr(common, "password_matches", lambda *_args: False)
    monkeypatch.setattr(common, "tx", dummy_tx)
    assert common.login_common("u", "bad", admin=False) == (-2, None)
