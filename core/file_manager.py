import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from db.database import get_connection
from core import record_index

# Columnas conocidas que contienen datos de QR/etiqueta ONT.
# Al cargar un archivo, cualquier columna cuyo nombre (normalizado) esté aquí
# se marca automáticamente como is_qr_target=1.
QR_TARGET_COLUMNS: frozenset[str] = frozenset({
    # --- Schema normalizado ONT Tester (tabla operations) ---
    "sn",
    "mac",
    "wifi24",
    "wifi5",
    "passwifi",
})


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _infer_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "number"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date"
    return "text"


def _load_dataframe(path: Path, sheet_name: str | None, header_row: int) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, header=header_row, dtype=str, keep_default_na=False)
    return pd.read_excel(path, sheet_name=sheet_name or 0, header=header_row, dtype=str, keep_default_na=False)


def get_sheet_names(path: str | Path) -> list[str]:
    path = Path(path)
    if path.suffix.lower() != ".xlsx":
        return []
    xl = pd.ExcelFile(path)
    return xl.sheet_names


def load_file(
    path: str | Path,
    display_name: str | None = None,
    sheet_name: str | None = None,
    header_row: int = 0,
) -> dict:
    """
    Load a file into the DB. Returns a result dict with keys:
      status: 'loaded' | 'unchanged' | 'updated' | 'error'
      file_id: int | None
      message: str
    """
    path = Path(path).resolve()

    if not path.exists():
        return {"status": "error", "file_id": None, "message": f"File not found: {path}"}

    file_type = path.suffix.lower().lstrip(".")
    if file_type not in ("xlsx", "csv"):
        return {"status": "error", "file_id": None, "message": f"Unsupported type: {file_type}"}

    file_hash = _md5(path)

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, file_hash, is_active FROM files WHERE path = ?", (str(path),)
        ).fetchone()

        if existing:
            if existing["file_hash"] == file_hash and existing["is_active"]:
                fid = existing["id"]
                if not record_index.has_file(fid):
                    _build_index_from_db(conn, fid)
                return {"status": "unchanged", "file_id": fid, "message": "File unchanged."}
            _remove_file_data(conn, existing["id"])
            file_id = existing["id"]
            action = "updated"
        else:
            file_id = None
            action = "loaded"

        df = _load_dataframe(path, sheet_name, header_row)
        now = _now_iso()

        if file_id is None:
            cur = conn.execute(
                """INSERT INTO files
                   (display_name, path, file_type, file_hash, sheet_name,
                    header_row, row_count, col_count, loaded_at, last_sync)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    display_name or path.name,
                    str(path),
                    file_type,
                    file_hash,
                    sheet_name,
                    header_row,
                    len(df),
                    len(df.columns),
                    now,
                    now,
                ),
            )
            file_id = cur.lastrowid
        else:
            conn.execute(
                """UPDATE files SET is_active=1, file_hash=?, sheet_name=?, header_row=?,
                   row_count=?, col_count=?, last_sync=? WHERE id=?""",
                (file_hash, sheet_name, header_row, len(df), len(df.columns), now, file_id),
            )

        col_id_map = _insert_columns(conn, file_id, df)
        records_data = _insert_records(conn, file_id, df, col_id_map)
        conn.commit()

    record_index.build(file_id, records_data)
    return {"status": action, "file_id": file_id, "message": f"File {action}: {path.name}"}


def remove_file(file_id: int) -> None:
    """Soft-delete a file (is_active = 0) and purge its data."""
    with get_connection() as conn:
        _remove_file_data(conn, file_id)
        conn.execute("UPDATE files SET is_active = 0 WHERE id = ?", (file_id,))
        conn.commit()
    record_index.remove(file_id)


def list_files() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, display_name, path, file_type, row_count, col_count, last_sync "
            "FROM files WHERE is_active = 1 ORDER BY loaded_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_file_columns(file_id: int) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, col_index, col_name, data_type, is_qr_target "
            "FROM columns WHERE file_id = ? ORDER BY col_index",
            (file_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def set_qr_target(column_id: int, is_target: bool) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE columns SET is_qr_target = ? WHERE id = ?",
            (1 if is_target else 0, column_id),
        )
        conn.commit()


# --- internal helpers ---

def _insert_columns(conn, file_id: int, df: pd.DataFrame) -> dict[str, int]:
    col_id_map = {}
    for idx, col_name in enumerate(df.columns):
        inferred = _infer_type(df[col_name])
        is_qr = 1 if str(col_name).strip().lower() in QR_TARGET_COLUMNS else 0
        cur = conn.execute(
            """INSERT INTO columns (file_id, col_index, col_name, data_type, is_qr_target)
               VALUES (?, ?, ?, ?, ?)""",
            (file_id, idx, str(col_name), inferred, is_qr),
        )
        col_id_map[str(col_name)] = cur.lastrowid
    return col_id_map


def _insert_records(
    conn, file_id: int, df: pd.DataFrame, col_id_map: dict[str, int]
) -> list[tuple[int, dict]]:
    # Materializar filas una sola vez para evitar iterar el DataFrame múltiples veces
    row_data = [(int(ri), row.to_dict()) for ri, row in df.iterrows()]
    if not row_data:
        return []

    # Inserción masiva de records — un executemany en lugar de N inserts individuales
    conn.executemany(
        "INSERT INTO records (file_id, row_index, data) VALUES (?,?,?)",
        [(file_id, ri, json.dumps(d, ensure_ascii=False)) for ri, d in row_data],
    )
    # cursor.lastrowid no se actualiza tras executemany — usar last_insert_rowid()
    last_id  = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    first_id = last_id - len(row_data) + 1

    # Inserción masiva de record_values — todos los valores en un solo executemany
    conn.executemany(
        "INSERT INTO record_values (record_id, column_id, value) VALUES (?,?,?)",
        [
            (first_id + i, col_id_map[col], str(val) if val != "" else None)
            for i, (_, d) in enumerate(row_data)
            for col, val in d.items()
            if col in col_id_map
        ],
    )

    return [(first_id + i, d) for i, (_, d) in enumerate(row_data)]


def _remove_file_data(conn, file_id: int) -> None:
    conn.execute(
        "DELETE FROM record_values WHERE record_id IN (SELECT id FROM records WHERE file_id = ?)",
        (file_id,),
    )
    conn.execute("DELETE FROM records WHERE file_id = ?", (file_id,))
    conn.execute("DELETE FROM columns WHERE file_id = ?", (file_id,))


def warm_index() -> None:
    """Puebla el índice en memoria desde la DB al iniciar la app."""
    with get_connection() as conn:
        active = conn.execute("SELECT id FROM files WHERE is_active=1").fetchall()
        for row in active:
            _build_index_from_db(conn, row["id"])


def _build_index_from_db(conn, file_id: int) -> None:
    """Reconstruye el índice de un archivo leyendo solo las columnas indexadas desde la DB."""
    idx_cols = list(record_index.indexed_cols())
    ph = ",".join("?" * len(idx_cols))
    rows = conn.execute(
        f"""
        SELECT r.id AS record_id, c.col_name, rv.value
        FROM record_values rv
        JOIN records r ON rv.record_id = r.id
        JOIN columns c ON rv.column_id = c.id
        WHERE r.file_id = ?
          AND LOWER(c.col_name) IN ({ph})
          AND rv.value IS NOT NULL
        """,
        [file_id] + idx_cols,
    ).fetchall()

    records_map: dict[int, dict] = {}
    for row in rows:
        rid = row["record_id"]
        if rid not in records_map:
            records_map[rid] = {}
        records_map[rid][row["col_name"]] = row["value"]

    record_index.build(file_id, list(records_map.items()))
