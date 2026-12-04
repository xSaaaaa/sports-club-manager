"""SQLite upgrades for existing club data."""
from .history import archive_row
from .utils import new_token


def migrate_sessions(conn) -> None:
    if conn.dialect.name == "mysql":
        conn.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS club_sessions (
                id BIGINT PRIMARY KEY AUTO_INCREMENT,
                user_id BIGINT NOT NULL,
                token_hash CHAR(64) NOT NULL UNIQUE,
                purpose ENUM('member','admin') NOT NULL,
                created BIGINT NOT NULL,
                active_at BIGINT NOT NULL,
                idle_expires BIGINT NOT NULL,
                absolute_expires BIGINT NOT NULL,
                INDEX ix_club_sessions_owner(user_id,purpose,active_at,id)
            ) ENGINE=InnoDB
        """)
        conn.exec_driver_sql("DELETE FROM tokens")
        return
    conn.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS club_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            purpose TEXT NOT NULL CHECK (purpose IN ('member','admin')),
            created INTEGER NOT NULL,
            active_at INTEGER NOT NULL,
            idle_expires INTEGER NOT NULL,
            absolute_expires INTEGER NOT NULL
        )
    """)
    conn.exec_driver_sql("""
        CREATE INDEX IF NOT EXISTS ix_club_sessions_owner ON club_sessions(user_id,purpose,active_at,id)
    """)
    # Shared legacy bearer tokens carry no trustworthy member/admin provenance.
    # Leave the empty schema in place so an image rollback can still start.
    conn.exec_driver_sql("DELETE FROM tokens")


def add_checkin_opened(conn) -> None:
    conn.exec_driver_sql("alter table actions add column checkin_opened integer not null default 0")
    # An already-ended event only has positive evidence if a scan recorded its time.
    conn.exec_driver_sql("""
        update actions set checkin_opened=1 where state=4 or (state=5 and exists(
            select 1 from records where action_id=actions.ID and state=1
            and sign_time is not null and sign_time<>''
        ))
    """)


def add_booking_constraints(conn) -> None:
    flag = conn.exec_driver_sql(
        "select 1 from sqlite_master where type='index' and name='uq_cztc_transfer_record'"
    ).first()
    if flag:
        return

    from .db import exec_one, fetch_all

    # Preserve signed rows first. Copies of all removed rows remain in club_history.
    for table, key, order in (
        ("records", "user_id, action_id", "case when state=1 then 0 else 1 end, ID"),
        ("waiting", "user_id, action_id", "rank, ID"),
    ):
        duplicates = fetch_all(conn, f"""
            select * from (
                select t.*, row_number() over (partition by {key} order by {order}) as position
                from {table} t
            ) where position>1
        """)
        for row in duplicates:
            row.pop("position")
            archive_row(conn, table, row, "legacy-duplicate")
            exec_one(conn, f"delete from {table} where ID=:id", {"id": row["id"]})

    for row in fetch_all(conn, """
        select t.* from transfer t left join records r on t.record_id=r.ID
        where r.ID is null or r.user_id<>t.send_user_id or r.state<>0
    """):
        archive_row(conn, "transfer", row, "legacy-invalid-transfer")
        exec_one(conn, "delete from transfer where ID=:id", {"id": row["id"]})

    for row in fetch_all(conn, """
        select * from transfer t
        where exists(select 1 from transfer previous where previous.record_id=t.record_id and previous.ID<t.ID)
    """):
        archive_row(conn, "transfer", row, "legacy-duplicate")
        exec_one(conn, "delete from transfer where ID=:id", {"id": row["id"]})

    # Resolve duplicate QR codes without losing a distinct booking.
    for row in fetch_all(conn, """
        select * from records r where sign_code is not null and sign_code<>''
        and exists(select 1 from records previous where previous.sign_code=r.sign_code and previous.ID<r.ID)
    """):
        archive_row(conn, "records", row, "legacy-duplicate-qr")
        exec_one(conn, "update records set sign_code=:code where ID=:id", {"code": new_token(), "id": row["id"]})

    for row in fetch_all(conn, """
        select w.* from waiting w join records r on r.user_id=w.user_id and r.action_id=w.action_id
    """):
        archive_row(conn, "waiting", row, "legacy-confirmed-and-waiting")
        exec_one(conn, "delete from waiting where ID=:id", {"id": row["id"]})

    # Revoke ambiguous credentials. The database keeps no archival copies of bearer tokens.
    conn.exec_driver_sql("""
        delete from tokens where user_id in (select user_id from tokens group by user_id having count(*)>1)
            or token in (select token from tokens group by token having count(*)>1)
            or token is null or token=''
    """)
    conn.exec_driver_sql("delete from verifycode where length(code)<>64 or code is null")
    conn.exec_driver_sql("""
        with ranked as (
            select id, row_number() over (partition by action_id order by rank, id) as new_rank from waiting
        )
        update waiting set rank=(select new_rank from ranked where ranked.id=waiting.id)
    """)
    conn.exec_driver_sql("""
        update actions set borrow_num=(select count(*) from records where records.action_id=actions.ID and borrow=1)
    """)
    for statement in (
        "create unique index uq_cztc_records_member on records(action_id, user_id)",
        "create unique index uq_cztc_records_qr on records(sign_code) where sign_code is not null and sign_code<>''",
        "create unique index uq_cztc_wait_member on waiting(action_id, user_id)",
        "create unique index uq_cztc_tokens_member on tokens(user_id)",
        "create unique index uq_cztc_tokens_value on tokens(token)",
        "create unique index uq_cztc_transfer_record on transfer(record_id)",
    ):
        conn.exec_driver_sql(statement)
