"""Stream a consistent SQLite backup, or restore while the backend is stopped."""
import argparse
from contextlib import closing
from pathlib import Path
import os
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory

from .settings import settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "restore"))
    operation = parser.parse_args().operation
    target = settings.sqlite_path.resolve()
    with TemporaryDirectory(dir=target.parent) as directory:
        snapshot = Path(directory) / "snapshot.sqlite3"
        if operation == "backup":
            with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as source:
                with closing(sqlite3.connect(snapshot)) as copy:
                    source.backup(copy)
            with snapshot.open("rb") as saved:
                shutil.copyfileobj(saved, sys.stdout.buffer)
            return
        with snapshot.open("wb") as saved:
            shutil.copyfileobj(sys.stdin.buffer, saved)
        with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as restored:
            if restored.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise SystemExit("SQLite backup failed integrity_check")
            for table in ("users", "actions", "tokens", "oauth_identities"):
                if not restored.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,)).fetchone():
                    raise SystemExit(f"Backup is missing the {table} table")
        for suffix in ("-wal", "-shm", "-journal"):
            if target.with_name(target.name + suffix).exists():
                raise SystemExit("Stop the backend and verify its database was closed cleanly")
        # Restoring a snapshot must not resurrect sessions or OAuth handoffs.
        with closing(sqlite3.connect(snapshot)) as restored, restored:
            tables = {row[0] for row in restored.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            for table in ("tokens", "club_sessions", "oauth_flows", "verifycode"):
                if table not in tables:
                    continue
                restored.execute(f"DELETE FROM {table}")
        snapshot.chmod(0o600)
        os.replace(snapshot, target)


if __name__ == "__main__":
    main()
