from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine, URL

from .settings import settings
from .utils import encrypt_md5, hash_password


def _build_engine() -> Engine:
    """Create engine with dialect-appropriate options."""
    if settings.is_sqlite:
        return create_engine(
            settings.sqlalchemy_url,
            connect_args={"check_same_thread": False, "timeout": 15},
            hide_parameters=True,
        )
    return create_engine(
        URL.create("mysql+pymysql", username=settings.db_user, password=settings.db_password,
                   host=settings.db_host, port=settings.db_port, database=settings.db_name,
                   query={"charset": "utf8mb4"}),
        pool_pre_ping=True,
        pool_recycle=3600,
        hide_parameters=True,
    )


engine: Engine = _build_engine()

def sql_binary(col: str) -> str:
    """Return SQL fragment for case-sensitive comparison.

    MySQL utf8mb4_0900_ai_ci is case-insensitive → wrap with BINARY.
    SQLite TEXT is natively case-sensitive → no wrapping needed.
    """
    if engine.dialect.name == "sqlite":
        return col
    return f"BINARY {col}"


def _init_sqlite_schema() -> None:
    """Create tables, views, and seed data on first SQLite startup."""
    from .db_schema import SCHEMA_DDL

    secret = settings.bootstrap_admin_password
    if secret and len(secret) < 16:
        raise RuntimeError("BOOTSTRAP_ADMIN_PASSWORD must be at least 16 characters")
    encoded = hash_password(secret) if secret else None

    with engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        for statement in SCHEMA_DDL:
            if statement.lstrip().startswith("CREATE TABLE"):
                conn.execute(text(statement))
        migrate_tennis(conn)
        for statement in SCHEMA_DDL:
            if not statement.lstrip().startswith("CREATE TABLE"):
                conn.execute(text(statement))
        legacy = ("e16a0b342f7858669d605b120684254c", encrypt_md5("admin"))
        conn.exec_driver_sql(
            "DELETE FROM club_sessions WHERE user_id IN (SELECT id FROM users WHERE username='admin' AND password IN (?, ?))",
            legacy,
        )
        conn.exec_driver_sql(
            "UPDATE users SET password='' WHERE username='admin' AND password IN (?, ?)", legacy,
        )
        if encoded:
            conn.execute(text(
                "INSERT INTO users(username,password,name,state,platform_role) VALUES ('admin',:pwd,'管理员',4,'superadmin') "
                "ON CONFLICT(username) DO UPDATE SET password=excluded.password "
                "WHERE users.password='' AND users.state=4"
            ), {"pwd": encoded})
        if settings.production and not conn.exec_driver_sql(
            "SELECT 1 FROM users WHERE state IN (2,3,4) AND platform_role IN ('admin','superadmin') "
            "AND password LIKE 'scrypt$%' LIMIT 1"
        ).first():
            raise RuntimeError("Initialize a strong administrator password before starting production")


def migrate_tennis(conn: Connection) -> None:
    from .db_schema import TENNIS_COLUMNS, TENNIS_DDL

    columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(actions)")}
    for column in TENNIS_COLUMNS:
        if column not in columns:
            conn.exec_driver_sql(f"ALTER TABLE actions ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
    for statement in TENNIS_DDL:
        conn.exec_driver_sql(statement)
    from .migrations import add_booking_constraints, add_checkin_opened, migrate_sessions

    if "checkin_opened" not in columns:
        add_checkin_opened(conn)
    add_booking_constraints(conn)
    migrate_sessions(conn)
    from .member_events_migration import migrate_member_events

    migrate_member_events(conn)


@contextmanager
def tx(*, write: bool = False) -> Iterator[Connection]:
    with engine.connect() as conn:
        if not write:
            with conn.begin():
                yield conn
            return
        if conn.dialect.name == "sqlite":
            with conn.begin():
                conn.exec_driver_sql("BEGIN IMMEDIATE")
                yield conn
            return

        lock_name = f"cztc:{settings.db_name}"[:64]
        acquired = conn.execute(text("SELECT GET_LOCK(:name, 10)"), {"name": lock_name}).scalar()
        conn.commit()
        if acquired != 1:
            from fastapi import HTTPException
            raise HTTPException(503, "球局正在更新，请稍后重试")
        try:
            with conn.begin():
                yield conn
        finally:
            conn.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})


def fetch_one(conn: Connection, sql: str, params: dict | None = None) -> dict | None:
    row = conn.execute(text(sql), params or {}).mappings().first()
    return normalize_row(row) if row else None


def fetch_all(conn: Connection, sql: str, params: dict | None = None) -> list[dict]:
    rows = conn.execute(text(sql), params or {}).mappings().all()
    return [normalize_row(r) for r in rows]


def exec_one(conn: Connection, sql: str, params: dict | None = None) -> int:
    result = conn.execute(text(sql), params or {})
    return int(result.rowcount or 0)


def normalize_row(row: dict) -> dict:
    # MySQL columns often come as `ID`; Java entities use `id`.
    out: dict = {}
    for k, v in row.items():
        key = "id" if k == "ID" else k
        out[key] = v
    return out


if settings.is_sqlite:
    _init_sqlite_schema()
else:
    from .migrations import migrate_sessions

    with tx(write=True) as conn:
        migrate_sessions(conn)
