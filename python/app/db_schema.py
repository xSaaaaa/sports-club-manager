"""
SQLite-compatible schema DDL (auto-run on first startup when DB_TYPE=sqlite).

Each statement is executed with INSERT OR IGNORE / IF NOT EXISTS
so the schema is safe to run repeatedly.
"""

SCHEMA_DDL = [
    # ── Tables ──────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        name TEXT,
        card_id TEXT,
        phone TEXT,
        state INTEGER DEFAULT 0,
        wechat_id TEXT,
        email TEXT,
        student_id TEXT,
        unsigned_num INTEGER DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tokens (
        user_id INTEGER PRIMARY KEY,
        token TEXT,
        out_time TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        place TEXT,
        time_range TEXT,
        date TEXT,
        max_num INTEGER,
        state INTEGER,
        open_time TEXT,
        close_time TEXT,
        staff_user_id INTEGER,
        wechat_url TEXT,
        borrow_num INTEGER DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action_id INTEGER,
        sign_code TEXT,
        state INTEGER,
        borrow INTEGER DEFAULT 0,
        sign_time TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS equipment (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        equip_id TEXT,
        user_id INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS transfer (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        send_user_id INTEGER,
        receive_user_id INTEGER,
        record_id INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS waiting (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action_id INTEGER,
        rank INTEGER,
        borrow INTEGER DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS verifycode (
        user_id INTEGER PRIMARY KEY,
        code TEXT,
        out_time TEXT
    )
    """,

    # ── Views (drop + recreate) ─────────────────────────────
    """
    DROP VIEW IF EXISTS user_view
    """,
    """
    CREATE VIEW user_view AS
    SELECT id, username, name, phone, state, wechat_id, email, student_id, card_id, unsigned_num,
           platform_role, tennis_level, district
    FROM users
    """,
    """
    DROP VIEW IF EXISTS record_view
    """,
    """
    CREATE VIEW record_view AS
    SELECT
        u.name AS account_name,
        r.user_id AS account_id,
        u.student_id AS account_student_id,
        a.title AS action_title,
        a.venue_id,
        a.place AS action_place,
        a.date AS action_date,
        a.time_range AS action_time_range,
        a.state AS action_state,
        a.open_time,
        a.close_time,
        a.registration_deadline,
        r.borrow,
        r.id,
        r.sign_code,
        r.state
    FROM users u
    JOIN records r ON u.id = r.user_id
    JOIN actions a ON a.id = r.action_id
    """,
    """
    DROP VIEW IF EXISTS staff_action_view
    """,
    """
    CREATE VIEW staff_action_view AS
    SELECT
        a.id,
        a.venue_id,
        a.title AS action_title,
        a.date AS action_date,
        a.time_range AS action_time_range,
        a.place AS action_place,
        a.state AS action_state,
        a.open_time,
        a.close_time,
        a.registration_deadline,
        a.borrow_num,
        a.staff_user_id AS staff_id,
        u.name AS staff_name,
        u.username AS staff_username
    FROM actions a
    JOIN users u ON a.staff_user_id = u.id
    """,
    """
    DROP VIEW IF EXISTS staff_member_view
    """,
    """
    CREATE VIEW staff_member_view AS
    SELECT
        a.id AS action_id,
        u.name,
        u.student_id,
        u.phone,
        u.wechat_id,
        r.borrow
    FROM actions a
    JOIN records r ON a.id = r.action_id
    JOIN users u ON r.user_id = u.id
    """,
    """
    DROP VIEW IF EXISTS transfer_view
    """,
    """
    CREATE VIEW transfer_view AS
    SELECT
        t.id,
        a.title AS action_title,
        us.name AS send_user,
        us.id AS send_user_id,
        ur.name AS receive_user,
        ur.id AS receive_user_id,
        a.state AS action_state,
        a.open_time,
        a.close_time,
        a.registration_deadline
    FROM transfer t
    JOIN records r ON t.record_id = r.id
    JOIN actions a ON r.action_id = a.id
    JOIN users us ON t.send_user_id = us.id
    JOIN users ur ON t.receive_user_id = ur.id
    """,
    """
    DROP VIEW IF EXISTS waiting_view
    """,
    """
    CREATE VIEW waiting_view AS
    SELECT
        w.id,
        a.title AS action_title,
        u.name AS action_user,
        w.rank AS wait_rank,
        w.user_id,
        a.state AS action_state,
        a.open_time,
        a.close_time,
        a.registration_deadline
    FROM waiting w
    JOIN actions a ON a.id = w.action_id
    JOIN users u ON u.id = w.user_id
    """,

]

TENNIS_COLUMNS = ("format", "level", "fee", "description", "rules", "registration_deadline")
TENNIS_DDL = (
    """CREATE TABLE IF NOT EXISTS club_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
        source_id INTEGER NOT NULL, reason TEXT NOT NULL, payload TEXT NOT NULL,
        archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS oauth_flows (
        state_hash TEXT PRIMARY KEY, browser_hash TEXT NOT NULL, channel TEXT NOT NULL,
        app_id TEXT NOT NULL, expires INTEGER NOT NULL,
        open_id TEXT, union_id TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS oauth_identities (
        provider TEXT NOT NULL, app_id TEXT NOT NULL, open_id TEXT NOT NULL,
        user_id INTEGER NOT NULL, namespace TEXT, union_id TEXT,
        PRIMARY KEY (provider, app_id, open_id), UNIQUE (provider, app_id, user_id)
    )""",
    """CREATE INDEX IF NOT EXISTS oauth_union ON oauth_identities(provider, namespace, union_id)""",
    """CREATE INDEX IF NOT EXISTS records_action ON records(action_id, user_id)""",
    """CREATE INDEX IF NOT EXISTS waiting_action ON waiting(action_id, rank)""",
)
