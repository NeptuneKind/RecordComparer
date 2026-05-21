import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).parent / "qrcomparer.db"

DDL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS files (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT,
    path         TEXT    NOT NULL UNIQUE,
    file_type    TEXT    NOT NULL,
    file_hash    TEXT    NOT NULL,
    sheet_name   TEXT,
    header_row   INTEGER NOT NULL DEFAULT 0,
    row_count    INTEGER NOT NULL DEFAULT 0,
    col_count    INTEGER NOT NULL DEFAULT 0,
    loaded_at    TEXT    NOT NULL,
    last_sync    TEXT    NOT NULL,
    is_active    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS columns (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id      INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    col_index    INTEGER NOT NULL,
    col_name     TEXT    NOT NULL,
    data_type    TEXT    NOT NULL,
    is_qr_target INTEGER NOT NULL DEFAULT 0,
    UNIQUE(file_id, col_index)
);

CREATE TABLE IF NOT EXISTS records (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id   INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    row_index INTEGER NOT NULL,
    data      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS record_values (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    column_id INTEGER NOT NULL REFERENCES columns(id) ON DELETE CASCADE,
    value     TEXT
);

CREATE INDEX IF NOT EXISTS idx_colval       ON record_values(column_id, value);
CREATE INDEX IF NOT EXISTS idx_val_global   ON record_values(value);
CREATE INDEX IF NOT EXISTS idx_rv_record    ON record_values(record_id);
CREATE INDEX IF NOT EXISTS idx_records_file ON records(file_id);

CREATE TABLE IF NOT EXISTS search_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    query         TEXT    NOT NULL,
    search_type   TEXT    NOT NULL,
    target_column TEXT,
    file_ids      TEXT,
    result_count  INTEGER NOT NULL DEFAULT 0,
    duration_ms   INTEGER,
    searched_at   TEXT    NOT NULL
);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(DDL)
        conn.commit()
    finally:
        conn.close()
