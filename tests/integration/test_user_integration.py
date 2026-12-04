import pytest
from sqlalchemy import create_engine

from app import db as db_module
from app import main as app_main
from app.sessions import issue_session, token_hash
from app.utils import encrypt_md5


@pytest.fixture
def integration_client(tmp_path, monkeypatch):
    db_file = tmp_path / "integration.sqlite3"
    engine = create_engine(f"sqlite:///{db_file}")

    monkeypatch.setattr(db_module, "engine", engine)
    db_module._init_sqlite_schema()

    from fastapi.testclient import TestClient

    return TestClient(app_main.app)


def test_legacy_registration_cannot_bypass_invite(integration_client):
    params = {
        "username": "u100",
        "password": "Aa1$aaaa",
        "name": "N",
        "card_id": "C",
        "phone": "P",
        "wechat_id": "W",
        "student_id": "S",
        "email": "u100@example.com",
    }

    r1 = integration_client.post("/api/user/register", params=params)
    assert r1.status_code == 200
    assert r1.json()["status"] == -1


def test_verify_with_valid_token(integration_client):
    with db_module.tx(write=True) as conn:
        uid = conn.exec_driver_sql(
            "insert into users(username,password,state,name) values (?,?,?,?)",
            ("member01", encrypt_md5("Aa1$aaaa"), 2, "Member"),
        ).lastrowid
        token = issue_session(conn, uid)

    r = integration_client.post("/api/user/verify", data={"token": token})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == 1
    assert body["data"]["username"] == "member01"


def test_logout_removes_token(integration_client):
    with db_module.tx(write=True) as conn:
        uid = conn.exec_driver_sql(
            "insert into users(username,password,state) values (?,?,?)",
            ("logout-user", encrypt_md5("Aa1$aaaa"), 2),
        ).lastrowid
        token = issue_session(conn, uid)

    r = integration_client.post("/api/user/logout", data={"token": token})
    assert r.status_code == 200
    assert r.json() == 0

    with db_module.engine.begin() as conn:
        remaining = conn.exec_driver_sql("select count(*) from club_sessions where token_hash=?", (token_hash(token),)).scalar_one()
    assert remaining == 0
