"""Retain displaced rows without letting them affect live seats or queues."""
import json


def archive_row(conn, kind: str, row: dict, reason: str) -> None:
    from .db import exec_one

    exec_one(conn, "insert into club_history(kind, source_id, reason, payload)"
             " values (:kind, :source, :reason, :payload)",
             {"kind": kind, "source": row["id"], "reason": reason,
              "payload": json.dumps(row, default=str, ensure_ascii=False)})
