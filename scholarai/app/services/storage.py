"""SQLite-backed investigation persistence."""
import json
import sqlite3
from pathlib import Path


def _connection(path):
    resolved = Path(path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(resolved), timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS investigations (
            id TEXT PRIMARY KEY,
            hypothesis TEXT NOT NULL,
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    return connection


def save_investigation(database_path, investigation_id, hypothesis, report):
    try:
        with _connection(database_path) as connection:
            connection.execute(
                "INSERT OR REPLACE INTO investigations (id, hypothesis, report_json) VALUES (?, ?, ?)",
                (investigation_id, hypothesis, json.dumps(report, ensure_ascii=False)),
            )
        return True
    except (sqlite3.Error, OSError):
        return False


def load_investigation(database_path, investigation_id):
    try:
        with _connection(database_path) as connection:
            row = connection.execute(
                "SELECT report_json FROM investigations WHERE id = ?", (investigation_id,)
            ).fetchone()
        return json.loads(row["report_json"]) if row else None
    except (sqlite3.Error, OSError, json.JSONDecodeError):
        return None
