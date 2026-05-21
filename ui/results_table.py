from __future__ import annotations

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QStackedWidget, QStyledItemDelegate, QStyle, QTableView, QVBoxLayout, QWidget,
)

from core.data_engine import get_distinct_col_values

# ── Paleta ────────────────────────────────────────────────────────────────────
C_SLATE       = "#586F7C"
C_SLATE_DARK  = "#3D5360"
C_LIGHT_BLUE  = "#B8DBD9"
C_GHOST_WHITE = "#F4F4F9"
C_GREEN       = "#04724D"

_MATCH_BG = QBrush(QColor("#C8E8E6"))
_SEC_BG   = QBrush(QColor(C_SLATE_DARK))
_SEC_FG   = QBrush(QColor(C_GHOST_WHITE))
_EMPTY_FG = QBrush(QColor(C_LIGHT_BLUE))

# Custom roles
_ROLE_TYPE = Qt.ItemDataRole.UserRole + 1   # 'S' | 'D' | 'E'

_ALIGN_CTR  = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
_ALIGN_LEFT = int(Qt.AlignmentFlag.AlignLeft    | Qt.AlignmentFlag.AlignVCenter)

_TYPE_LABEL = {
    "qr_scan":   "QR / Escáner",
    "by_column": "Por columna",
    "global":    "Global",
}

_FLAGS_DATA = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
_FLAGS_SECT = Qt.ItemFlag.ItemIsEnabled

# Columnas filtradas en el header. None = valores dinámicos (se leen del dataset actual).
_CATEGORICAL_COLS: dict[str, list[str] | None] = {
    "tipo":   ["TESTEO", "RETEST", "ETIQUETA"],
    "ping":   ["PASS", "FAIL", "SIN PRUEBA"],
    "reset":  ["PASS", "FAIL", "SIN PRUEBA"],
    "usb":    ["PASS", "FAIL", "SIN PRUEBA"],
    "tx":     ["PASS", "FAIL", "SIN PRUEBA"],
    "rx":     ["PASS", "FAIL", "SIN PRUEBA"],
    "w24":    ["PASS", "FAIL", "SIN PRUEBA"],
    "w5":     ["PASS", "FAIL", "SIN PRUEBA"],
    "sftu":   ["PASS", "FAIL", "SIN PRUEBA"],
    "valido": ["0", "1"],
    "modelo": None,  # modelos presentes en el dataset actual
}


# ── Delegate ──────────────────────────────────────────────────────────────────

class _RowDelegate(QStyledItemDelegate):
    """Renderiza las filas de sección y 'sin coincidencias' con estilo propio."""

    _bold:  QFont | None = None
    _small: QFont | None = None

    @classmethod
    def _fonts(cls):
        if cls._bold is None:
            cls._bold = QFont()
            cls._bold.setBold(True)
            cls._bold.setPointSize(10)
            cls._small = QFont()
            cls._small.setPointSize(9)
        return cls._bold, cls._small

    def paint(self, painter, option, index):
        rtype = index.data(_ROLE_TYPE)

        if rtype == 'S':
            painter.save()
            hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
            painter.fillRect(option.rect, QColor(C_SLATE if hover else C_SLATE_DARK))

            text = index.data(Qt.ItemDataRole.DisplayRole) or ''
            rect = option.rect.adjusted(10, 0, -8, 0)
            bold, small = self._fonts()

            if '\x00' in text:
                main, sub = text.split('\x00', 1)
                painter.setFont(bold)
                painter.setPen(QColor(C_GHOST_WHITE))
                main_w = painter.fontMetrics().horizontalAdvance(main)
                painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, main)
                painter.setFont(small)
                painter.setPen(QColor(C_LIGHT_BLUE))
                painter.drawText(
                    rect.adjusted(main_w + 8, 0, 0, 0),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, sub,
                )
            else:
                painter.setFont(bold)
                painter.setPen(QColor(C_GHOST_WHITE))
                painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
            painter.restore()

        elif rtype == 'E':
            painter.save()
            painter.fillRect(option.rect, QColor(C_GHOST_WHITE))
            _, small = self._fonts()
            italic = QFont(small)
            italic.setItalic(True)
            painter.setFont(italic)
            painter.setPen(QColor(C_LIGHT_BLUE))
            painter.drawText(
                option.rect.adjusted(24, 0, 0, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                "Sin coincidencias con la búsqueda",
            )
            painter.restore()

        else:
            super().paint(painter, option, index)

    def sizeHint(self, option, index):
        if index.data(_ROLE_TYPE) in ('S', 'E'):
            return QSize(0, 32)
        return super().sizeHint(option, index)


# ── Popup de filtro categórico ─────────────────────────────────────────────────

class _FilterPopup(QFrame):
    """Menú flotante con checkboxes para filtrar columnas categóricas al instante."""

    filter_applied = pyqtSignal(str, object)  # col_lower, set[str] | None
    closed_for     = pyqtSignal(str)           # col_lower al cerrar

    def __init__(self, col_lower: str, values: list[str], active: set[str] | None, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet(f"""
            QFrame {{
                background: {C_GHOST_WHITE};
                border: 1px solid {C_SLATE};
                border-radius: 4px;
            }}
            QCheckBox {{
                color: {C_SLATE};
                font-size: 12px;
                spacing: 6px;
                background: transparent;
                padding: 2px 0;
            }}
            QCheckBox::indicator {{
                width: 14px; height: 14px;
                border: 1.5px solid {C_SLATE};
                border-radius: 3px;
            }}
            QCheckBox::indicator:checked {{
                background: {C_SLATE};
            }}
        """)
        self._col_lower = col_lower
        self._all_vals  = values
        # None activo = sin filtro = todos permitidos
        self._active = set(active) if active is not None else set(values)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        for v in values:
            cb = QCheckBox(v)
            cb.setChecked(v in self._active)
            cb.toggled.connect(lambda checked, val=v: self._on_toggled(val, checked))
            layout.addWidget(cb)

        self.adjustSize()

    def _on_toggled(self, val: str, checked: bool) -> None:
        if checked:
            self._active.add(val)
        else:
            self._active.discard(val)
        allowed = None if self._active >= set(self._all_vals) else self._active
        self.filter_applied.emit(self._col_lower, allowed)

    def closeEvent(self, event) -> None:
        self.closed_for.emit(self._col_lower)
        super().closeEvent(event)


# ── Header con íconos de filtro ────────────────────────────────────────────────

class _FilterHeader(QHeaderView):
    """Header horizontal con ícono ▾/⊛ en columnas categóricas."""

    filter_changed = pyqtSignal(str, object)  # col_lower, set[str] | None

    _ICON_W = 16
    _ICON_H = 14

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._active_filters:   dict[str, set[str]]  = {}
        self._values_cache:     dict[str, list[str]]  = {}
        self._open_col:         str | None = None
        self._just_closed_col:  str | None = None
        self.setSectionsClickable(True)

    def _col_lower_for(self, logical: int) -> str | None:
        if self.model() is None:
            return None
        name = self.model().headerData(logical, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        return name.strip().lower() if name else None

    def _is_categorical(self, logical: int) -> bool:
        col = self._col_lower_for(logical)
        return col in _CATEGORICAL_COLS if col else False

    def _icon_rect(self, logical: int) -> QRect:
        """Área del ícono dentro del viewport del header."""
        x = self.sectionViewportPosition(logical)
        w = self.sectionSize(logical)
        h = self.height()
        return QRect(x + w - self._ICON_W - 4, (h - self._ICON_H) // 2, self._ICON_W, self._ICON_H)

    def paintSection(self, painter: QPainter, rect: QRect, logical: int) -> None:
        painter.save()
        super().paintSection(painter, rect, logical)
        if self._is_categorical(logical):
            col = self._col_lower_for(logical)
            has_filter = col in self._active_filters
            icon_rect = self._icon_rect(logical)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(C_GREEN if has_filter else C_LIGHT_BLUE))
            painter.drawRoundedRect(icon_rect, 3, 3)
            painter.setPen(QColor("#FFFFFF" if has_filter else C_SLATE_DARK))
            f = QFont()
            f.setPointSize(8)
            f.setBold(True)
            painter.setFont(f)
            painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, "⊛" if has_filter else "▾")
        painter.restore()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            logical = self.logicalIndexAt(event.pos())
            if self._is_categorical(logical) and self._icon_rect(logical).contains(event.pos()):
                col = self._col_lower_for(logical)
                if col == self._just_closed_col:
                    # Popup cerrado por click en este mismo ícono — toggle off
                    self._just_closed_col = None
                    return
                self._just_closed_col = None
                self._open_col = col
                self._show_popup(logical, event.globalPosition().toPoint())
                return
        super().mousePressEvent(event)

    def _extract_col_values(self, col_lower: str) -> list[str]:
        if col_lower not in self._values_cache:
            self._values_cache[col_lower] = get_distinct_col_values(col_lower)
        return self._values_cache[col_lower]

    def preload_values(self, data_cols: list[str]) -> None:
        """Pre-carga en caché los valores de columnas dinámicas presentes en el resultado actual."""
        self._values_cache.clear()
        for col in data_cols:
            cl = col.strip().lower()
            if cl in _CATEGORICAL_COLS and _CATEGORICAL_COLS[cl] is None:
                self._values_cache[cl] = get_distinct_col_values(cl)

    def _show_popup(self, logical: int, click_global: QPoint) -> None:
        col      = self._col_lower_for(logical)
        raw_vals = _CATEGORICAL_COLS[col]
        values   = raw_vals if raw_vals is not None else self._extract_col_values(col)
        if not values:
            return
        active = self._active_filters.get(col)

        popup = _FilterPopup(col, values, active, self.window())
        popup.filter_applied.connect(self._on_filter_applied)
        popup.closed_for.connect(self._on_popup_closed)
        popup.adjustSize()

        vp_x = self.sectionViewportPosition(logical)
        global_x = self.viewport().mapToGlobal(QPoint(vp_x, 0)).x()
        global_y = self.viewport().mapToGlobal(QPoint(0, self.height())).y()
        popup.move(QPoint(global_x, global_y))
        popup.show()

    def _on_filter_applied(self, col_lower: str, allowed) -> None:
        if allowed is None:
            self._active_filters.pop(col_lower, None)
        else:
            self._active_filters[col_lower] = set(allowed)
        self.viewport().update()
        self.filter_changed.emit(col_lower, allowed)

    def _on_popup_closed(self, col: str) -> None:
        self._open_col = None
        self._just_closed_col = col
        # Limpiar después del evento actual para no bloquear reapertura desde fuera del header
        QTimer.singleShot(0, self._clear_just_closed)

    def _clear_just_closed(self) -> None:
        self._just_closed_col = None

    def clear_all_filters(self) -> None:
        self._active_filters.clear()
        self._values_cache.clear()
        self._open_col = None
        self.viewport().update()


# ── Modelo virtual ────────────────────────────────────────────────────────────

class _ResultsModel(QAbstractTableModel):
    """
    Filas planas: ('S', si) sección | ('D', si, ri) dato | ('E', si) vacío.
    Qt solo pide celdas visibles → O(1) por scroll.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sections:  list[dict] = []
        self._flat:      list[tuple] = []
        self._headers:   list[str]  = []
        self._data_cols: list[str] = []
        self._filters:   dict[str, set[str]] = {}  # col_lower → valores permitidos

    # ── Qt overrides ──────────────────────────────────────────────────────────

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._flat)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._headers)

    def flags(self, index) -> Qt.ItemFlag:
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        tag = self._flat[index.row()]
        return _FLAGS_DATA if tag[0] == 'D' else _FLAGS_SECT

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r, c = index.row(), index.column()
        tag = self._flat[r]

        # ── tipo de fila ──────────────────────────────────────────────────────
        if role == _ROLE_TYPE:
            return tag[0]

        # ── sección ───────────────────────────────────────────────────────────
        if tag[0] == 'S':
            sec = self._sections[tag[1]]
            if role == Qt.ItemDataRole.DisplayRole and c == 0:
                arrow = '▼' if sec['expanded'] else '▶'
                # Contar filas visibles respetando filtros activos
                visible = sum(1 for rec in sec['records'] if self._record_passes(rec))
                if sec['has_query']:
                    sub = f"{visible} coincidencia{'s' if visible != 1 else ''}"
                else:
                    sub = f"{visible} registro{'s' if visible != 1 else ''}"
                return f"{arrow}  {sec['file_name']}\x00{sub}"
            if role == Qt.ItemDataRole.DisplayRole:
                return ''
            if role == Qt.ItemDataRole.BackgroundRole:
                return _SEC_BG
            if role == Qt.ItemDataRole.ForegroundRole:
                return _SEC_FG
            return None

        # ── dato ──────────────────────────────────────────────────────────────
        if tag[0] == 'D':
            sec = self._sections[tag[1]]
            rec = sec['records'][tag[2]]
            matched = sec['matched_per_rec'][tag[2]]

            if role == Qt.ItemDataRole.DisplayRole:
                if c == 0:
                    return str(rec['row_index'] + 1)
                return str(rec['data'].get(self._data_cols[c - 1], ''))
            if role == Qt.ItemDataRole.BackgroundRole:
                return _MATCH_BG if c in matched else None
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return _ALIGN_CTR if c == 0 else _ALIGN_LEFT
            return None

        # ── vacío (sin coincidencias) ─────────────────────────────────────────
        if tag[0] == 'E':
            if role == Qt.ItemDataRole.ForegroundRole:
                return _EMPTY_FG
            return None

        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if (orientation == Qt.Orientation.Horizontal
                and role == Qt.ItemDataRole.DisplayRole
                and section < len(self._headers)):
            return self._headers[section]
        return None

    # ── API interna ───────────────────────────────────────────────────────────

    def load(self, sections: list[dict], data_cols: list[str]) -> None:
        self.beginResetModel()
        self._sections  = sections
        self._data_cols = data_cols
        self._headers   = ['Fila'] + data_cols
        self._filters   = {}  # limpia filtros al cargar nuevos resultados
        self._flat      = self._build_flat()
        self.endResetModel()

    def set_filter(self, col_lower: str, allowed: set[str] | None) -> None:
        if allowed is None:
            self._filters.pop(col_lower, None)
        else:
            self._filters[col_lower] = set(allowed)
        self._rebuild_flat()

    def clear_filters(self) -> None:
        self._filters.clear()
        self._rebuild_flat()

    def toggle(self, flat_row: int) -> None:
        if flat_row >= len(self._flat) or self._flat[flat_row][0] != 'S':
            return
        si  = self._flat[flat_row][1]
        sec = self._sections[si]
        sec['expanded'] = not sec['expanded']

        if sec['expanded']:
            child_rows = self._child_rows(si)
            start = flat_row + 1
            self.beginInsertRows(QModelIndex(), start, start + len(child_rows) - 1)
            self._flat[start:start] = child_rows
            self.endInsertRows()
        else:
            n = self._count_visible_children(flat_row)
            start, end = flat_row + 1, flat_row + n
            self.beginRemoveRows(QModelIndex(), start, end)
            del self._flat[start:end + 1]
            self.endRemoveRows()

    def header_name(self, col: int) -> str:
        return self._headers[col] if col < len(self._headers) else ''

    # ── helpers ───────────────────────────────────────────────────────────────

    def _record_passes(self, rec: dict) -> bool:
        """Verifica si un registro pasa todos los filtros de columna activos."""
        if not self._filters:
            return True
        data = rec['data']
        for col_lower, allowed in self._filters.items():
            val = data.get(col_lower)
            if val is None:
                # Búsqueda case-insensitive de la clave
                val = next((v for k, v in data.items() if k.lower() == col_lower), None)
            val = str(val).strip() if val is not None else ''
            if val not in allowed:
                return False
        return True

    def _rebuild_flat(self) -> None:
        """Reconstruye la lista plana aplicando los filtros actuales."""
        self.beginResetModel()
        self._flat = self._build_flat()
        self.endResetModel()

    def _build_flat(self) -> list[tuple]:
        rows: list[tuple] = []
        for si, sec in enumerate(self._sections):
            rows.append(('S', si))
            if sec['expanded']:
                rows.extend(self._child_rows(si))
        return rows

    def _child_rows(self, si: int) -> list[tuple]:
        sec = self._sections[si]
        rows = [
            ('D', si, ri)
            for ri, rec in enumerate(sec['records'])
            if self._record_passes(rec)
        ]
        return rows if rows else [('E', si)]

    def _count_visible_children(self, section_flat_row: int) -> int:
        count = 0
        for tag in self._flat[section_flat_row + 1:]:
            if tag[0] == 'S':
                break
            count += 1
        return count


# ── Widget principal ──────────────────────────────────────────────────────────

class ResultsTable(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_GHOST_WHITE};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Barra de estado ───────────────────────────────────────────────────
        status_bar = QWidget()
        status_bar.setFixedHeight(30)
        status_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        status_bar.setStyleSheet(
            f"background-color: {C_SLATE};"
            f"border-bottom: 1px solid {C_SLATE_DARK};"
        )
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(12, 0, 12, 0)
        self._status_lbl = QLabel("Sin búsqueda activa")
        self._status_lbl.setStyleSheet(
            f"color: {C_GHOST_WHITE}; font-size: 11px; background: transparent;"
        )
        status_layout.addWidget(self._status_lbl)
        status_layout.addStretch()

        # ── Vista virtual ─────────────────────────────────────────────────────
        self._model = _ResultsModel(self)
        self._view  = QTableView()
        self._view.setModel(self._model)
        self._view.setItemDelegate(_RowDelegate(self._view))
        self._view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._view.setAlternatingRowColors(True)
        self._view.verticalHeader().setVisible(False)
        self._view.setShowGrid(True)
        self._view.setMouseTracking(True)
        self._view.viewport().setMouseTracking(True)
        self._view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        # Header con soporte de filtros categóricos
        self._filter_header = _FilterHeader(self._view)
        self._view.setHorizontalHeader(self._filter_header)
        self._filter_header.setDefaultSectionSize(130)
        self._filter_header.setMinimumSectionSize(50)
        self._filter_header.setStretchLastSection(True)
        self._filter_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._filter_header.filter_changed.connect(self._on_col_filter_changed)

        self._view.setStyleSheet(f"""
            QTableView {{
                background-color: #FFFFFF;
                alternate-background-color: {C_GHOST_WHITE};
                color: {C_SLATE};
                border: none;
                font-size: 12px;
                gridline-color: {C_LIGHT_BLUE};
                selection-background-color: {C_LIGHT_BLUE};
                selection-color: {C_SLATE};
            }}
            QHeaderView::section {{
                background-color: {C_SLATE};
                color: {C_GHOST_WHITE};
                font-size: 11px;
                font-weight: 700;
                padding: 6px 8px;
                border: none;
                border-right: 1px solid {C_SLATE_DARK};
                border-bottom: 1px solid {C_SLATE_DARK};
            }}
            QScrollBar:vertical {{
                background: #DCE8EA; width: 14px; margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {C_SLATE}; border-radius: 6px;
                min-height: 32px; margin: 2px;
            }}
            QScrollBar::handle:vertical:hover  {{ background: {C_SLATE_DARK}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar:horizontal {{
                background: #DCE8EA; height: 14px; margin: 0;
            }}
            QScrollBar::handle:horizontal {{
                background: {C_SLATE}; border-radius: 6px;
                min-width: 32px; margin: 2px;
            }}
            QScrollBar::handle:horizontal:hover {{ background: {C_SLATE_DARK}; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        """)

        self._view.clicked.connect(self._on_cell_clicked)
        self._view.entered.connect(self._on_cell_entered)

        # ── Placeholder (sin resultados / sin búsqueda) ───────────────────────
        self._placeholder = QLabel("Sin búsqueda activa")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color: {C_SLATE}; font-size: 14px; background: {C_GHOST_WHITE};"
        )

        self._content = QStackedWidget()
        self._content.addWidget(self._view)         # 0: tabla
        self._content.addWidget(self._placeholder)  # 1: mensaje
        self._content.setCurrentIndex(1)

        layout.addWidget(status_bar)
        layout.addWidget(self._content)

    # ── API pública ───────────────────────────────────────────────────────────

    def show_results(self, data: dict) -> None:
        # Limpiar filtros de columna al llegar nuevos resultados
        self._filter_header.clear_all_filters()

        if data.get("no_files"):
            self._model.load([], [])
            self._status_lbl.setText("Sin archivos seleccionados")
            self._placeholder.setText("Sin archivos seleccionados")
            self._placeholder.setStyleSheet(
                f"color: {C_SLATE}; font-size: 14px; background: {C_GHOST_WHITE};"
            )
            self._content.setCurrentIndex(1)
            return

        if data.get("not_normalized"):
            missing = data.get("missing_files", [])
            names   = "\n".join(f"  •  {n}" for n in missing)
            self._model.load([], [])
            self._status_lbl.setText("Archivo no normalizado")
            self._placeholder.setText(
                f"Columna no encontrada en:\n\n{names}\n\nVerifica que el archivo tenga el esquema de ONT Tester."
            )
            self._placeholder.setStyleSheet(
                f"color: #C0392B; font-size: 13px; font-weight: 600; background: {C_GHOST_WHITE};"
            )
            self._content.setCurrentIndex(1)
            return

        self._placeholder.setStyleSheet(
            f"color: {C_SLATE}; font-size: 14px; background: {C_GHOST_WHITE};"
        )

        results     = data.get('results', [])
        count       = data.get('count', 0)
        duration    = data.get('duration_ms', 0)
        query       = data.get('query', '')
        has_query   = bool(query)
        stype       = _TYPE_LABEL.get(data.get('search_type', ''), data.get('search_type', ''))

        plural = 's' if count != 1 else ''
        if count:
            self._status_lbl.setText(
                f"{count} resultado{plural}  ·  {stype}  ·  «{query}»  ·  {duration} ms"
            )
        else:
            status = f"Sin resultados  ·  {stype}"
            if query:
                status += f"  ·  «{query}»  ·  {duration} ms"
            self._status_lbl.setText(status)

        if not results:
            self._model.load([], [])
            if has_query:
                self._placeholder.setText(
                    "Sin coincidencias.\nRevisa tu búsqueda."
                )
            else:
                self._placeholder.setText("Sin búsqueda activa")
            self._content.setCurrentIndex(1)
            return

        data_cols = list(results[0]['data'].keys())

        # Agrupar por archivo preservando orden
        groups: dict[str, list[dict]] = {}
        for rec in results:
            name = rec['file_name']
            if name not in groups:
                groups[name] = []
            groups[name].append(rec)

        # Construir secciones
        offset = 1  # columna "Fila" ocupa índice 0
        sections: list[dict] = []
        for file_name, recs in groups.items():
            matched_per_rec = [
                {offset + i
                 for i, col in enumerate(data_cols)
                 if col in set(rec.get('matched_cols', []))}
                if has_query else frozenset()
                for rec in recs
            ]
            sections.append({
                'file_name':      file_name,
                'records':        recs,
                'matched_per_rec': matched_per_rec,
                'has_query':      has_query,
                'expanded':       True,
            })

        self._model.load(sections, data_cols)
        self._filter_header.preload_values(data_cols)
        self._rebuild_spans()
        self._apply_column_widths()
        self._content.setCurrentIndex(0)

    def clear_results(self) -> None:
        self._filter_header.clear_all_filters()
        self._model.load([], [])
        self._status_lbl.setText("Sin búsqueda activa")
        self._placeholder.setText("Sin búsqueda activa")
        self._content.setCurrentIndex(1)

    def clear_col_filters(self) -> None:
        """Limpia solo los filtros de columna sin tocar los resultados actuales."""
        self._filter_header.clear_all_filters()
        self._model.clear_filters()
        self._rebuild_spans()

    # ── privado ───────────────────────────────────────────────────────────────

    def _on_cell_clicked(self, index: QModelIndex) -> None:
        if not self._model._flat:
            return
        tag = self._model._flat[index.row()]
        if tag[0] == 'S':
            self._model.toggle(index.row())
            self._rebuild_spans()

    def _on_cell_entered(self, index: QModelIndex) -> None:
        if not self._model._flat or index.row() >= len(self._model._flat):
            return
        tag = self._model._flat[index.row()]
        cursor = Qt.CursorShape.PointingHandCursor if tag[0] == 'S' else Qt.CursorShape.ArrowCursor
        self._view.viewport().setCursor(cursor)

    def _on_col_filter_changed(self, col_lower: str, allowed) -> None:
        self._model.set_filter(col_lower, allowed)
        self._rebuild_spans()

    def _rebuild_spans(self, *_) -> None:
        self._view.clearSpans()
        n = self._model.columnCount()
        if n == 0:
            return
        for i, tag in enumerate(self._model._flat):
            if tag[0] in ('S', 'E'):
                self._view.setSpan(i, 0, 1, n)

    def _apply_column_widths(self) -> None:
        n = self._model.columnCount()
        if n == 0:
            return
        self._view.setColumnWidth(0, 55)   # Fila
        for i in range(1, n - 1):
            self._view.setColumnWidth(i, 130)
