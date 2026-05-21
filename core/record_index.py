import bisect
from typing import Sequence

# Columnas de alta cardinalidad que se indexan en memoria (excluye categóricas: tipo, ping, reset, etc.)
_INDEXED_COLS: frozenset[str] = frozenset({
    "fecha_test", "modelo", "sn", "mac", "sftver",
    "wifi24", "wifi5", "passwifi",
})


class ColumnIndex:
    """Índice por columna: exact O(1), prefix O(log n + k), substring O(n)."""

    def __init__(self) -> None:
        self._keys: list[str] = []
        self._map: dict[str, list[int]] = {}

    def add(self, value: str, record_id: int) -> None:
        key = value.lower()
        if key not in self._map:
            bisect.insort(self._keys, key)
            self._map[key] = []
        self._map[key].append(record_id)

    def exact(self, value: str) -> list[int]:
        return self._map.get(value.lower(), [])

    def prefix(self, prefix: str) -> list[int]:
        lo = prefix.lower()
        i = bisect.bisect_left(self._keys, lo)
        result: list[int] = []
        while i < len(self._keys) and self._keys[i].startswith(lo):
            result.extend(self._map[self._keys[i]])
            i += 1
        return result

    def substring(self, query: str) -> list[int]:
        lo = query.lower()
        result: list[int] = []
        for key, ids in self._map.items():
            if lo in key:
                result.extend(ids)
        return result


class FileIndex:
    """Índice de un archivo: agrupa ColumnIndex por nombre de columna."""

    def __init__(self) -> None:
        self._cols: dict[str, ColumnIndex] = {}

    def add(self, col_name: str, value: str | None, record_id: int) -> None:
        if not value:
            return
        key = col_name.lower()
        if key not in self._cols:
            self._cols[key] = ColumnIndex()
        self._cols[key].add(value, record_id)

    def get_col(self, col_name: str) -> ColumnIndex | None:
        return self._cols.get(col_name.lower())


class RecordIndex:
    """Singleton: agrupa FileIndex por file_id."""

    def __init__(self) -> None:
        self._files: dict[int, FileIndex] = {}

    def build(self, file_id: int, records: list[tuple[int, dict]]) -> None:
        """Construye el índice para un archivo. records = [(record_id, {col: val}), ...]"""
        fi = FileIndex()
        for record_id, row in records:
            for col_name, value in row.items():
                if col_name.lower() in _INDEXED_COLS and value is not None:
                    fi.add(col_name, str(value), record_id)
        self._files[file_id] = fi

    def remove(self, file_id: int) -> None:
        self._files.pop(file_id, None)

    def has_file(self, file_id: int) -> bool:
        return file_id in self._files

    def search_exact(self, value: str, col_names: set[str], file_ids: Sequence[int]) -> set[int]:
        result: set[int] = set()
        for fid in file_ids:
            fi = self._files.get(fid)
            if fi is None:
                continue
            for col in col_names:
                ci = fi.get_col(col)
                if ci:
                    result.update(ci.exact(value))
        return result

    def search_substring(self, query: str, col_names: set[str], file_ids: Sequence[int]) -> set[int]:
        result: set[int] = set()
        for fid in file_ids:
            fi = self._files.get(fid)
            if fi is None:
                continue
            for col in col_names:
                ci = fi.get_col(col)
                if ci:
                    result.update(ci.substring(query))
        return result


# Singleton global del proceso
_INDEX = RecordIndex()


def build(file_id: int, records: list[tuple[int, dict]]) -> None:
    _INDEX.build(file_id, records)


def remove(file_id: int) -> None:
    _INDEX.remove(file_id)


def has_file(file_id: int) -> bool:
    return _INDEX.has_file(file_id)


def search_exact(value: str, col_names: set[str], file_ids: Sequence[int]) -> set[int]:
    return _INDEX.search_exact(value, col_names, file_ids)


def search_substring(query: str, col_names: set[str], file_ids: Sequence[int]) -> set[int]:
    return _INDEX.search_substring(query, col_names, file_ids)


def indexed_cols() -> frozenset[str]:
    return _INDEXED_COLS
