"""Add the V1.1 SQLite schema without rewriting existing business rows."""


def migrate_member_events(conn):
    for table, definitions in {
        "users": (
            "platform_role TEXT", "tennis_level REAL", "district TEXT NOT NULL DEFAULT ''",
        ),
        "actions": (
            "venue_id INTEGER", "court_type_id INTEGER", "court_number TEXT NOT NULL DEFAULT ''",
            "level_min REAL", "level_max REAL", "booking_status TEXT",
            "fee_min INTEGER", "fee_max INTEGER", "fee_note TEXT NOT NULL DEFAULT ''",
            "cancel_reason TEXT", "version INTEGER NOT NULL DEFAULT 1",
        ),
        "waiting": ("queued_at TEXT",),
    }.items():
        columns = {column[1] for column in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
        for definition in definitions:
            if definition.split()[0] not in columns:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {definition}")

    conn.exec_driver_sql("""
        UPDATE users SET platform_role=CASE WHEN username='admin' THEN 'superadmin' ELSE 'admin' END
        WHERE state=4 AND platform_role IS NULL
    """)
    for statement in (
        """CREATE TABLE IF NOT EXISTS club_rules (
            id INTEGER PRIMARY KEY CHECK(id=1), signup_minutes INTEGER NOT NULL DEFAULT 120,
            price_stale_days INTEGER NOT NULL DEFAULT 90
        )""",
        "INSERT OR IGNORE INTO club_rules(id) VALUES (1)",
        """CREATE TABLE IF NOT EXISTS club_invites (
            id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, expires TEXT NOT NULL,
            max_uses INTEGER NOT NULL, uses INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1
        )""",
        """CREATE TABLE IF NOT EXISTS club_invite_failures (
            bucket TEXT NOT NULL, attempted_at INTEGER NOT NULL
        )""",
        "CREATE INDEX IF NOT EXISTS club_invite_failures_lookup ON club_invite_failures(bucket, attempted_at)",
        """CREATE TABLE IF NOT EXISTS club_notifications (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            action_id INTEGER REFERENCES actions(id), kind TEXT NOT NULL, message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, read_at TEXT
        )""",
        "CREATE INDEX IF NOT EXISTS club_notification_user ON club_notifications(user_id, id DESC)",
        """CREATE TABLE IF NOT EXISTS club_requests (
            user_id INTEGER NOT NULL, operation TEXT NOT NULL, request_id TEXT NOT NULL,
            fingerprint TEXT NOT NULL, response TEXT NOT NULL,
            PRIMARY KEY(user_id, operation, request_id)
        )""",
        """CREATE TABLE IF NOT EXISTS club_audit (
            id INTEGER PRIMARY KEY, actor_id INTEGER, kind TEXT NOT NULL, target_id INTEGER NOT NULL,
            detail TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS venues (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, district TEXT NOT NULL, address TEXT NOT NULL,
            latitude REAL, longitude REAL, contact TEXT NOT NULL, hours TEXT NOT NULL,
            parking TEXT NOT NULL, photo TEXT NOT NULL, active INTEGER NOT NULL, source TEXT NOT NULL,
            verified_on TEXT, verification TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS court_types (
            id INTEGER PRIMARY KEY, venue_id INTEGER NOT NULL REFERENCES venues(id), name TEXT NOT NULL,
            indoor INTEGER NOT NULL, surface TEXT NOT NULL, court_count INTEGER NOT NULL,
            photo TEXT NOT NULL, active INTEGER NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS venue_prices (
            id INTEGER PRIMARY KEY, court_type_id INTEGER NOT NULL REFERENCES court_types(id),
            weekday INTEGER NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
            holiday INTEGER NOT NULL, amount INTEGER NOT NULL, lighting INTEGER NOT NULL,
            conditions TEXT NOT NULL, source TEXT NOT NULL, verified_on TEXT, verification TEXT NOT NULL,
            active INTEGER NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS event_reports (
            id INTEGER PRIMARY KEY, action_id INTEGER NOT NULL REFERENCES actions(id),
            user_id INTEGER NOT NULL, reason TEXT NOT NULL, resolution TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, resolved_at TEXT,
            UNIQUE(action_id, user_id)
        )""",
    ):
        conn.exec_driver_sql(statement)
