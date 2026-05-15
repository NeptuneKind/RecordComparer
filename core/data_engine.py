import json
import time
from datetime import datetime, timezone

from db.database import get_connection


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _active_file_ids(conn, file_ids: list[int] | None) -> list[int]:
    """Resolve file_ids to search. None = all active files."""
    if file_ids:
        rows = conn.execute(
            f"SELECT id FROM files WHERE is_active=1 AND id IN ({','.join('?'*len(file_ids))})",
            file_ids,
        ).fetchall()
    else:
        rows = conn.execute("SELECT id FROM files WHERE is_active=1").fetchall()
    return [r["id"] for r in rows]


def has_files() -> bool:
    """Returns True if at least one active file is loaded."""
    with get_connection() as conn:
        row = conn.execute("SELECT 1 FROM files WHERE is_active=1 LIMIT 1").fetchone()
    return row is not None


def search_qr(query: str, file_ids: list[int] | None = None) -> dict:
    """
    Exact match on QR-target columns only.
    Intended for barcode/QR scanner input.
    """
    t0 = time.monotonic()
    query = query.strip()

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query, "qr_scan", None, file_ids)

        placeholders = ",".join("?" * len(scope))
        rows = conn.execute(
            f"""
            SELECT
                rv.value,
                r.id        AS record_id,
                r.row_index,
                r.data,
                c.col_name  AS matched_col,
                f.id        AS file_id,
                f.display_name AS file_name,
                f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE rv.value = ?
              AND c.is_qr_target = 1
              AND r.file_id IN ({placeholders})
            """,
            [query] + scope,
        ).fetchall()

        results = _rows_to_results(rows)
        duration = int((time.monotonic() - t0) * 1000)
        _save_history(conn, query, "qr_scan", None, scope, len(results), duration)

    return {
        "query": query,
        "search_type": "qr_scan",
        "results": results,
        "count": len(results),
        "duration_ms": duration,
    }


def search_by_column(query: str, column_id: int, file_ids: list[int] | None = None) -> dict:
    """
    Partial match (LIKE) on a specific column.
    """
    t0 = time.monotonic()
    query = query.strip()

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query, "by_column", column_id, file_ids)

        col = conn.execute(
            "SELECT col_name FROM columns WHERE id=?", (column_id,)
        ).fetchone()
        col_name = col["col_name"] if col else str(column_id)

        placeholders = ",".join("?" * len(scope))
        rows = conn.execute(
            f"""
            SELECT
                rv.value,
                r.id        AS record_id,
                r.row_index,
                r.data,
                c.col_name  AS matched_col,
                f.id        AS file_id,
                f.display_name AS file_name,
                f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE rv.column_id = ?
              AND rv.value LIKE ?
              AND r.file_id IN ({placeholders})
            """,
            [column_id, f"%{query}%"] + scope,
        ).fetchall()

        results = _rows_to_results(rows)
        duration = int((time.monotonic() - t0) * 1000)
        _save_history(conn, query, "by_column", col_name, scope, len(results), duration)

    return {
        "query": query,
        "search_type": "by_column",
        "target_column": col_name,
        "results": results,
        "count": len(results),
        "duration_ms": duration,
    }


def search_global(query: str, file_ids: list[int] | None = None) -> dict:
    """
    Partial match (LIKE) across all columns and all (or selected) active files.
    """
    t0 = time.monotonic()
    query = query.strip()

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query, "global", None, file_ids)

        placeholders = ",".join("?" * len(scope))
        rows = conn.execute(
            f"""
            SELECT
                rv.value,
                r.id        AS record_id,
                r.row_index,
                r.data,
                c.col_name  AS matched_col,
                f.id        AS file_id,
                f.display_name AS file_name,
                f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE rv.value LIKE ?
              AND r.file_id IN ({placeholders})
            GROUP BY r.id, c.id
            """,
            [f"%{query}%"] + scope,
        ).fetchall()

        results = _rows_to_results(rows)
        duration = int((time.monotonic() - t0) * 1000)
        _save_history(conn, query, "global", None, scope, len(results), duration)

    return {
        "query": query,
        "search_type": "global",
        "results": results,
        "count": len(results),
        "duration_ms": duration,
    }


def get_search_history(limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT query, search_type, target_column, result_count, duration_ms, searched_at
               FROM search_history ORDER BY searched_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def clear_search_history() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM search_history")
        conn.commit()


# --- internal helpers ---

def _rows_to_results(rows) -> list[dict]:
    seen_records: dict[int, dict] = {}
    for row in rows:
        rid = row["record_id"]
        if rid not in seen_records:
            seen_records[rid] = {
                "record_id":   rid,
                "row_index":   row["row_index"],
                "file_id":     row["file_id"],
                "file_name":   row["file_name"],
                "file_path":   row["path"],
                "data":        json.loads(row["data"]),
                "matched_cols": [],
            }
        seen_records[rid]["matched_cols"].append(row["matched_col"])
    return list(seen_records.values())


def _empty_result(query: str, search_type: str, column_id, file_ids) -> dict:
    return {
        "query": query,
        "search_type": search_type,
        "results": [],
        "count": 0,
        "duration_ms": 0,
        "error": "No active files loaded.",
    }


def _save_history(
    conn,
    query: str,
    search_type: str,
    target_column: str | None,
    file_ids: list[int],
    result_count: int,
    duration_ms: int,
) -> None:
    conn.execute(
        """INSERT INTO search_history
           (query, search_type, target_column, file_ids, result_count, duration_ms, searched_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            query,
            search_type,
            target_column,
            json.dumps(file_ids),
            result_count,
            duration_ms,
            _now_iso(),
        ),
    )
    conn.commit()
