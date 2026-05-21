import json
import time
from datetime import datetime, timezone

from db.database import get_connection
from core import record_index
from core.file_manager import QR_TARGET_COLUMNS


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

        # Búsqueda exacta en memoria — cero round-trips SQL por valor
        record_ids = record_index.search_exact(query, set(QR_TARGET_COLUMNS), scope)

        if not record_ids:
            duration = int((time.monotonic() - t0) * 1000)
            _save_history(conn, query, "qr_scan", None, scope, 0, duration)
            return {"query": query, "search_type": "qr_scan",
                    "results": [], "count": 0, "duration_ms": duration}

        ph_ids = ",".join("?" * len(record_ids))
        rows = conn.execute(
            f"""
            SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                   c.col_name AS matched_col, f.id AS file_id,
                   f.display_name AS file_name, f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE r.id IN ({ph_ids}) AND c.is_qr_target = 1
            """,
            list(record_ids),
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


def search_qr_multi(values: list[str], file_ids: list[int] | None = None) -> dict:
    """Búsqueda exacta multi-valor en columnas QR target — devuelve registros que coinciden con TODOS los valores."""
    t0 = time.monotonic()
    values = [v.strip() for v in values if v.strip()]
    query_str = " * ".join(values)

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query_str, "qr_scan", None, file_ids)

        # Intersección en memoria — cero round-trips SQL por valor
        qr_cols = set(QR_TARGET_COLUMNS)
        matching_sets = [
            record_index.search_exact(val, qr_cols, scope)
            for val in values
        ]
        common_ids: set[int] = matching_sets[0] if matching_sets else set()
        for s in matching_sets[1:]:
            common_ids &= s

        if not common_ids:
            duration = int((time.monotonic() - t0) * 1000)
            _save_history(conn, query_str, "qr_scan", None, scope, 0, duration)
            return {"query": query_str, "search_type": "qr_scan",
                    "results": [], "count": 0, "duration_ms": duration}

        ph_ids = ",".join("?" * len(common_ids))
        rows = conn.execute(
            f"""
            SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                   c.col_name AS matched_col, f.id AS file_id,
                   f.display_name AS file_name, f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE r.id IN ({ph_ids}) AND c.is_qr_target = 1
            """,
            list(common_ids),
        ).fetchall()

        results = _rows_to_results(rows)
        duration = int((time.monotonic() - t0) * 1000)
        _save_history(conn, query_str, "qr_scan", None, scope, len(results), duration)

    return {
        "query": query_str,
        "search_type": "qr_scan",
        "results": results,
        "count": len(results),
        "duration_ms": duration,
    }


def search_by_column_name(query: str, col_name: str, file_ids: list[int] | None = None) -> dict:
    """Búsqueda parcial por nombre de columna en los archivos indicados. Comparación sin distinción de mayúsculas."""
    t0 = time.monotonic()
    query = query.strip()
    col_lower = col_name.strip().lower()

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query, "by_column", None, file_ids)

        if col_lower in record_index.indexed_cols():
            # Columna indexada: pre-filtrar por record_id en memoria
            record_ids = record_index.search_substring(query, {col_lower}, scope)
            if not record_ids:
                duration = int((time.monotonic() - t0) * 1000)
                _save_history(conn, query, "by_column", col_name, scope, 0, duration)
                return {"query": query, "search_type": "by_column",
                        "target_column": col_name,
                        "results": [], "count": 0, "duration_ms": duration}

            ph_ids = ",".join("?" * len(record_ids))
            rows = conn.execute(
                f"""
                SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                       c.col_name AS matched_col, f.id AS file_id,
                       f.display_name AS file_name, f.path
                FROM record_values rv
                JOIN records  r ON rv.record_id = r.id
                JOIN columns  c ON rv.column_id = c.id
                JOIN files    f ON r.file_id    = f.id
                WHERE r.id IN ({ph_ids}) AND LOWER(c.col_name) = ?
                """,
                list(record_ids) + [col_lower],
            ).fetchall()
        else:
            # Columna no indexada (categórica): fallback SQL estándar
            placeholders = ",".join("?" * len(scope))
            rows = conn.execute(
                f"""
                SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                       c.col_name AS matched_col, f.id AS file_id,
                       f.display_name AS file_name, f.path
                FROM record_values rv
                JOIN records  r ON rv.record_id = r.id
                JOIN columns  c ON rv.column_id = c.id
                JOIN files    f ON r.file_id    = f.id
                WHERE LOWER(c.col_name) = ?
                  AND rv.value LIKE ?
                  AND r.file_id IN ({placeholders})
                """,
                [col_lower, f"%{query}%"] + scope,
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
    Partial match across all columns and all (or selected) active files.
    Columnas indexadas: pre-filtro en memoria. Columnas categóricas: SQL con exclusión de indexadas.
    """
    t0 = time.monotonic()
    query = query.strip()

    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result(query, "global", None, file_ids)

        idx_cols = record_index.indexed_cols()
        idx_col_list = list(idx_cols)
        ph_excl = ",".join("?" * len(idx_col_list))
        ph_scope = ",".join("?" * len(scope))
        all_rows = []

        # Columnas indexadas: pre-filtro por record_id + LIKE confirma y devuelve matched_col
        indexed_ids = record_index.search_substring(query, idx_cols, scope)
        if indexed_ids:
            ph_ids = ",".join("?" * len(indexed_ids))
            rows_idx = conn.execute(
                f"""
                SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                       c.col_name AS matched_col, f.id AS file_id,
                       f.display_name AS file_name, f.path
                FROM record_values rv
                JOIN records  r ON rv.record_id = r.id
                JOIN columns  c ON rv.column_id = c.id
                JOIN files    f ON r.file_id    = f.id
                WHERE r.id IN ({ph_ids})
                  AND LOWER(c.col_name) IN ({ph_excl})
                  AND rv.value LIKE ?
                GROUP BY r.id, c.id
                """,
                list(indexed_ids) + [c.lower() for c in idx_col_list] + [f"%{query}%"],
            ).fetchall()
            all_rows.extend(rows_idx)

        # Columnas no indexadas (categóricas): LIKE directo, solo sobre esas columnas
        rows_sql = conn.execute(
            f"""
            SELECT rv.value, r.id AS record_id, r.row_index, r.data,
                   c.col_name AS matched_col, f.id AS file_id,
                   f.display_name AS file_name, f.path
            FROM record_values rv
            JOIN records  r ON rv.record_id = r.id
            JOIN columns  c ON rv.column_id = c.id
            JOIN files    f ON r.file_id    = f.id
            WHERE rv.value LIKE ?
              AND LOWER(c.col_name) NOT IN ({ph_excl})
              AND r.file_id IN ({ph_scope})
            GROUP BY r.id, c.id
            """,
            [f"%{query}%"] + [c.lower() for c in idx_col_list] + scope,
        ).fetchall()
        all_rows.extend(rows_sql)

        results = _rows_to_results(all_rows)
        duration = int((time.monotonic() - t0) * 1000)
        _save_history(conn, query, "global", None, scope, len(results), duration)

    return {
        "query": query,
        "search_type": "global",
        "results": results,
        "count": len(results),
        "duration_ms": duration,
    }


def get_distinct_col_values(col_name: str, file_ids: list[int] | None = None) -> list[str]:
    """Devuelve valores únicos no vacíos de una columna en todos los archivos activos indicados."""
    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return []
        ph = ",".join("?" * len(scope))
        rows = conn.execute(
            f"""
            SELECT DISTINCT rv.value
            FROM record_values rv
            JOIN columns c ON rv.column_id = c.id
            JOIN records r ON rv.record_id = r.id
            WHERE LOWER(c.col_name) = ?
              AND r.file_id IN ({ph})
              AND rv.value IS NOT NULL
              AND rv.value != ''
            ORDER BY rv.value
            """,
            [col_name.strip().lower()] + scope,
        ).fetchall()
    return [r["value"] for r in rows]


def get_all_records(file_ids: list[int] | None = None) -> dict:
    """Devuelve todos los registros de los archivos indicados sin ningún filtro de texto."""
    t0 = time.monotonic()
    with get_connection() as conn:
        scope = _active_file_ids(conn, file_ids)
        if not scope:
            return _empty_result("", "global", None, file_ids)
        ph = ",".join("?" * len(scope))
        rows = conn.execute(
            f"""
            SELECT r.id AS record_id, r.row_index, r.data,
                   f.id AS file_id, f.display_name AS file_name, f.path
            FROM records r
            JOIN files f ON r.file_id = f.id
            WHERE r.file_id IN ({ph})
            ORDER BY r.file_id, r.row_index
            """,
            scope,
        ).fetchall()
        results = [
            {
                "record_id":   row["record_id"],
                "row_index":   row["row_index"],
                "file_id":     row["file_id"],
                "file_name":   row["file_name"],
                "file_path":   row["path"],
                "data":        json.loads(row["data"]),
                "matched_cols": [],
            }
            for row in rows
        ]
        duration = int((time.monotonic() - t0) * 1000)
    return {
        "query": "",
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
