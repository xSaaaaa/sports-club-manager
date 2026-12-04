import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError

from app import db
from app.db_schema import SCHEMA_DDL


def test_legacy_duplicates_are_archived_and_constraints_survive_restart(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    with engine.begin() as conn:
        for statement in SCHEMA_DDL:
            if statement.lstrip().startswith("CREATE TABLE"):
                conn.exec_driver_sql(statement)
        conn.exec_driver_sql("drop table tokens")
        conn.exec_driver_sql("create table tokens (id integer primary key, user_id integer, token text, out_time text)")
        conn.exec_driver_sql("insert into actions(id,borrow_num) values(1,99)")
        conn.exec_driver_sql("""insert into records(id,action_id,user_id,sign_code,state,borrow) values
                            (1,1,1,'wrong-duplicate',0,1),(2,1,1,'same-qr',1,0),(3,1,2,'same-qr',0,1)""")
        conn.exec_driver_sql("""insert into waiting(id,action_id,user_id,rank) values
                            (1,1,1,1),(2,1,3,2),(3,1,3,4),(4,1,4,8)""")
        conn.exec_driver_sql("""insert into transfer(id,record_id,send_user_id,receive_user_id) values
                            (1,1,1,4),(2,3,2,4),(3,3,2,3)""")
        conn.exec_driver_sql("""insert into tokens(user_id,token) values
                            (1,'first'),(1,'second'),(2,'collision'),(3,'collision'),(4,'valid')""")

    db._init_sqlite_schema()
    db._init_sqlite_schema()
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select id from records order by id").scalars().all() == [2, 3]
        assert conn.exec_driver_sql("select count(distinct sign_code) from records").scalar_one() == 2
        assert conn.exec_driver_sql("select borrow_num from actions").scalar_one() == 1
        assert conn.exec_driver_sql("select user_id,rank from waiting order by rank").all() == [(3, 1), (4, 2)]
        assert conn.exec_driver_sql("select id from transfer").scalars().all() == [2]
        assert conn.exec_driver_sql("select count(*) from tokens").scalar_one() == 0
        history = conn.exec_driver_sql("select kind, reason, payload from club_history order by id").all()
        assert len(history) == 6
        assert any(reason == "legacy-duplicate" and json.loads(payload)["id"] == 1
                   for kind, reason, payload in history if kind == "records")
        conn.exec_driver_sql("insert into tokens(user_id,token) values(4,'valid')")
        conn.commit()
        statements = (
            "insert into records(action_id,user_id,sign_code) values(1,1,'new')",
            "insert into records(action_id,user_id,sign_code) values(1,20,'same-qr')",
            "insert into waiting(action_id,user_id,rank) values(1,3,3)",
            "insert into transfer(record_id,send_user_id,receive_user_id) values(3,2,9)",
            "insert into tokens(user_id,token) values(4,'different')",
            "insert into tokens(user_id,token) values(7,'valid')",
        )
        for statement in statements:
            with pytest.raises(IntegrityError):
                conn.exec_driver_sql(statement)
            conn.rollback()
    engine.dispose()


def test_checkin_migration_backfills_only_supported_legacy_events(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy-attendance.sqlite3'}")
    monkeypatch.setattr(db, "engine", engine)
    with engine.begin() as conn:
        for statement in SCHEMA_DDL:
            if statement.lstrip().startswith("CREATE TABLE"):
                conn.exec_driver_sql(statement)
        conn.exec_driver_sql("insert into actions(id,state) values (1,4),(2,5),(3,5),(4,5),(5,2)")
        conn.exec_driver_sql("""insert into records(action_id,user_id,state,sign_time) values
                            (2,1,1,'2030-01-08 12:00:00'),(3,1,1,null),(4,1,0,null)""")

    db._init_sqlite_schema()
    with engine.begin() as conn:
        assert conn.exec_driver_sql("select checkin_opened from actions order by id").scalars().all() == [1, 1, 0, 0, 0]
        conn.exec_driver_sql("update actions set state=5, checkin_opened=1 where id=5")
    db._init_sqlite_schema()
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select checkin_opened from actions order by id").scalars().all() == [1, 1, 0, 0, 1]
    engine.dispose()
