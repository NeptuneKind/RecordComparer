from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QRadioButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from core.data_engine import get_all_records, search_by_column_name, search_global, search_qr, search_qr_multi
from core.export_manager import export_results
from core.file_manager import get_file_columns, list_files
from core.scanner_handler import extract_qr_values

# Columnas estándar exportadas por ONT Tester (tabla operations)
_ONT_COLUMNS: tuple[str, ...] = (
    "tipo", "fecha_test", "modelo",
    "sn", "mac", "sftver",
    "wifi24", "wifi5", "passwifi",
    "ping", "reset", "usb", "tx", "rx", "w24", "w5", "sftu",
    "valido",
)
_ONT_COL_SET: frozenset[str] = frozenset(_ONT_COLUMNS)

C_BLACK       = "#000000"
C_SLATE       = "#586F7C"
C_SLATE_DARK  = "#3D5360"
C_LIGHT_BLUE  = "#B8DBD9"
C_GHOST_WHITE = "#F4F4F9"
C_GREEN       = "#04724D"
C_GREEN_HOVER = "#05935F"
C_GREEN_PRESS = "#035C3D"
C_CLOSE_RED   = "#C0392B"
C_CLOSE_RED_D = "#962d22"

_SECTION_LABEL = (
    f"color: {C_SLATE_DARK}; font-size: 11px; font-weight: 700;"
    " background: transparent; letter-spacing: 1.5px;"
)
_DETAIL_HINT = (
    f"color: {C_SLATE}; font-size: 11px; font-style: italic;"
    " background: transparent;"
)
_RADIO_STYLE = f"""
    QRadioButton {{
        color: {C_SLATE};
        font-size: 12px;
        background: transparent;
        spacing: 5px;
        outline: 0;
    }}
    QRadioButton::indicator {{
        width: 14px;
        height: 14px;
        border: 1.5px solid {C_SLATE};
        border-radius: 3px;
    }}
    QRadioButton::indicator:checked {{
        background-color: {C_SLATE};
        border-color: {C_SLATE};
    }}
    QRadioButton:hover {{ color: {C_SLATE_DARK}; }}
"""


class InfoDialog(QDialog):
    def __init__(self, parent, title: str, message: str, is_error: bool = False):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setModal(True)
        self.setMinimumWidth(340)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_SLATE}; border-radius: 8px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(
            f"color: {C_CLOSE_RED if is_error else C_GREEN}; font-size: 14px;"
            " font-weight: 700; background: transparent;"
        )
        lbl_msg = QLabel(message)
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(
            f"color: {C_LIGHT_BLUE}; font-size: 13px; background: transparent;"
        )
        layout.addWidget(lbl_title)
        layout.addWidget(lbl_msg)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("Aceptar")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {C_SLATE_DARK}; color: {C_GHOST_WHITE};
                border: none; border-radius: 5px; padding: 8px 18px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {C_BLACK}; }}
        """)
        btn_ok.clicked.connect(self.accept)
        btn_row.addStretch()
        btn_row.addWidget(btn_ok)
        layout.addLayout(btn_row)


def _combo_style() -> str:
    return f"""
        QComboBox {{
            background: #FFFFFF; color: {C_SLATE};
            border: 1px solid {C_LIGHT_BLUE}; border-radius: 5px;
            padding: 4px 8px; font-size: 12px; outline: 0;
        }}
        QComboBox:focus {{ border-color: {C_SLATE}; outline: 0; }}
        QComboBox::drop-down {{ border: none; width: 20px; }}
        QComboBox QAbstractItemView {{
            background: #FFFFFF; color: {C_SLATE};
            border: 1px solid {C_LIGHT_BLUE};
            selection-background-color: {C_LIGHT_BLUE};
            selection-color: {C_SLATE};
        }}
    """


class SearchPanel(QWidget):
    search_results_ready   = pyqtSignal(dict)
    loading_started        = pyqtSignal(str)
    loading_finished       = pyqtSignal()
    clear_filters_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            f"background-color: {C_GHOST_WHITE};"
            f"border-bottom: 1px solid {C_LIGHT_BLUE};"
        )
        # Altura fija: no crece al redimensionar ventana
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._col_name_map: dict[str, str] = {}  # nombre visible del combo → nombre normalizado en minúsculas
        self._last_results: dict | None = None

        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(self._do_search)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 20, 16, 10)
        outer.setSpacing(8)

        # ── Input ─────────────────────────────────────────────────────────────
        self._input = QLineEdit()
        self._input.setPlaceholderText("Escanear QR o escribir para buscar...")
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: #FFFFFF; color: {C_SLATE};
                border: 1px solid {C_LIGHT_BLUE}; border-radius: 5px;
                padding: 6px 10px; font-size: 13px; outline: 0;
            }}
            QLineEdit:focus {{ border-color: {C_SLATE}; outline: 0; }}
        """)
        self._input.textChanged.connect(self._on_text_changed)
        self._input.returnPressed.connect(self._on_return)

        self._btn_search = QPushButton("Ver registros")
        self._btn_search.setFixedHeight(34)
        self._btn_search.setFixedWidth(90)
        self._btn_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_search.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn_search.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_GREEN};
                color: #FFFFFF;
                border: none;
                border-radius: 5px;
                font-size: 13px;
                font-weight: 600;
                outline: 0;
            }}
            QPushButton:hover   {{ background-color: {C_GREEN_HOVER}; }}
            QPushButton:pressed {{ background-color: {C_GREEN_PRESS}; }}
        """)
        self._btn_search.clicked.connect(self._on_return)

        # ── Fila inferior: FILTROS | separador | DETALLES ────────────────────
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(0)

        # — FILTROS —
        filtros_layout = QHBoxLayout()
        filtros_layout.setSpacing(8)
        filtros_layout.setContentsMargins(0, 0, 12, 0)

        lbl_filtros = QLabel("FILTROS")
        lbl_filtros.setStyleSheet(_SECTION_LABEL)

        self._btn_group = QButtonGroup(self)

        self._radio_col   = QRadioButton("Por columna")
        self._radio_glob  = QRadioButton("Global")
        self._radio_glob.setChecked(True)

        for rb in (self._radio_col, self._radio_glob):
            rb.setStyleSheet(_RADIO_STYLE)
            rb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._btn_group.addButton(rb)

        self._btn_clear_filters = QPushButton("Limpiar filtros")
        self._btn_clear_filters.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_clear_filters.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn_clear_filters.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C_SLATE};
                border: 1px solid {C_LIGHT_BLUE}; border-radius: 4px;
                font-size: 11px; padding: 2px 10px; outline: 0;
            }}
            QPushButton:hover   {{ background: {C_LIGHT_BLUE}; color: {C_BLACK}; }}
            QPushButton:pressed {{ background: {C_SLATE}; color: #FFFFFF; }}
        """)
        self._btn_clear_filters.clicked.connect(self._on_clear_filters)

        self._btn_export = QPushButton("Exportar")
        self._btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_export.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._btn_export.setEnabled(False)
        self._btn_export.setStyleSheet(f"""
            QPushButton {{
                background: {C_GREEN}; color: #FFFFFF;
                border: none; border-radius: 4px;
                font-size: 11px; padding: 2px 10px; outline: 0;
            }}
            QPushButton:hover   {{ background: {C_GREEN_HOVER}; }}
            QPushButton:pressed {{ background: {C_GREEN_PRESS}; }}
            QPushButton:disabled {{ background: {C_SLATE_DARK}; color: {C_LIGHT_BLUE}; }}
        """)
        self._btn_export.clicked.connect(self._on_export)

        filtros_layout.addWidget(lbl_filtros)
        filtros_layout.addWidget(self._radio_glob)
        filtros_layout.addWidget(self._radio_col)
        filtros_layout.addWidget(self._btn_clear_filters)
        filtros_layout.addWidget(self._btn_export)

        # — separador vertical —
        sep = QWidget()
        sep.setFixedSize(1, 20)
        sep.setStyleSheet(f"background: {C_LIGHT_BLUE}; border: none;")

        # — DETALLES —
        detalles_layout = QHBoxLayout()
        detalles_layout.setSpacing(8)
        detalles_layout.setContentsMargins(12, 0, 0, 0)

        lbl_detalles = QLabel("DETALLES")
        lbl_detalles.setStyleSheet(_SECTION_LABEL)

        self._detail_stack = QStackedWidget()
        self._detail_stack.setStyleSheet("background: transparent;")

        # índice 0 — sin detalles
        self._hint_lbl = QLabel("Busca en los archivos marcados con ✓")
        self._hint_lbl.setStyleSheet(_DETAIL_HINT)
        self._detail_stack.addWidget(self._hint_lbl)

        # índice 1 — selector de columna
        col_widget = QWidget()
        col_widget.setStyleSheet("background: transparent;")
        col_row = QHBoxLayout(col_widget)
        col_row.setContentsMargins(0, 0, 0, 0)
        col_row.setSpacing(6)
        col_lbl = QLabel("Columna:")
        col_lbl.setStyleSheet(f"color: {C_SLATE}; font-size: 12px; background: transparent;")
        self._col_selector = QComboBox()
        self._col_selector.setFixedHeight(28)
        self._col_selector.setMinimumWidth(200)
        self._col_selector.setStyleSheet(_combo_style())
        col_row.addWidget(col_lbl)
        col_row.addWidget(self._col_selector)
        col_row.addStretch()
        self._detail_stack.addWidget(col_widget)

        detalles_layout.addWidget(lbl_detalles)
        detalles_layout.addWidget(self._detail_stack, stretch=1)

        bottom_row.addLayout(filtros_layout)
        bottom_row.addWidget(sep)
        bottom_row.addLayout(detalles_layout, stretch=1)

        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        input_row.addWidget(self._input)
        input_row.addWidget(self._btn_search)
        outer.addLayout(input_row)
        outer.addLayout(bottom_row)

        self._radio_col.toggled.connect(self._on_col_toggled)
        self._radio_glob.toggled.connect(self._on_glob_toggled)

        self._get_checked_file_ids = lambda: []
        self.refresh_columns()
        self._update_detail_stack()

    # ── API pública ───────────────────────────────────────────────────────────

    def set_checked_files_getter(self, getter) -> None:
        self._get_checked_file_ids = getter

    def retrigger_search(self) -> None:
        self._debounce.stop()
        self._do_search()

    def retrigger_search_silent(self) -> None:
        """Reactualiza resultados sin mostrar el overlay — para triggers post-operación de archivos."""
        self._debounce.stop()
        self._do_search(silent=True)

    def on_file_selection_changed(self, checked_ids: list) -> None:
        self.refresh_columns(file_ids=checked_ids)

    def refresh_columns(self, file_ids: list[int] | None = None) -> None:
        self._col_selector.clear()
        self._col_name_map.clear()
        files = list_files()
        if file_ids is not None:
            id_set = set(file_ids)
            files = [f for f in files if f["id"] in id_set]
        seen: set[str] = set()
        for col_lower in _ONT_COLUMNS:
            for f in files:
                for col in get_file_columns(f["id"]):
                    if col["col_name"].strip().lower() == col_lower and col_lower not in seen:
                        seen.add(col_lower)
                        display = col["col_name"]
                        self._col_selector.addItem(display)
                        self._col_name_map[display] = col_lower
                        break

    # ── slots privados ────────────────────────────────────────────────────────

    def _on_col_toggled(self, _: bool) -> None:
        self._update_detail_stack()

    def _on_glob_toggled(self, _: bool) -> None:
        self._update_detail_stack()

    def _update_detail_stack(self) -> None:
        self._detail_stack.setCurrentIndex(1 if self._radio_col.isChecked() else 0)

    def _on_text_changed(self) -> None:
        self._debounce.start()

    def _on_return(self) -> None:
        self._debounce.stop()
        self._do_search(force=True)

    def _on_clear_filters(self) -> None:
        self._debounce.stop()
        self._input.clear()
        self._radio_glob.setChecked(True)
        self._last_results = None
        self._btn_export.setEnabled(False)
        self.clear_filters_requested.emit()

    def _missing_col_files(self, col_lower: str, file_ids: list[int]) -> list[str]:
        """Archivos seleccionados que no tienen la columna buscada — detecta archivos no normalizados."""
        id_set = set(file_ids)
        missing = []
        for f in list_files():
            if f["id"] not in id_set:
                continue
            cols = {c["col_name"].strip().lower() for c in get_file_columns(f["id"])}
            if col_lower not in cols:
                missing.append(f["display_name"])
        return missing

    def _do_search(self, *, force: bool = False, silent: bool = False) -> None:
        query    = self._input.text().strip()
        file_ids = self._get_checked_file_ids()

        if not file_ids:
            self._last_results = None
            self._btn_export.setEnabled(False)
            self.search_results_ready.emit(
                {"no_files": True, "results": [], "count": 0, "query": ""}
            )
            return

        if self._radio_col.isChecked():
            if not force:
                return
            filter_mode = "column"
            label    = self._col_selector.currentText()
            col_name = self._col_name_map.get(label)
            if col_name is None:
                return
            missing = self._missing_col_files(col_name, file_ids)
            if missing:
                self._last_results = None
                self._btn_export.setEnabled(False)
                self.search_results_ready.emit({
                    "not_normalized": True,
                    "missing_files": missing,
                    "results": [], "count": 0, "query": "",
                })
                return
            execute = lambda: search_by_column_name(query, col_name, file_ids=file_ids)

        else:  # Global: busca en todas las columnas de los archivos seleccionados
            filter_mode = "global"
            if not query:
                execute = lambda: get_all_records(file_ids=file_ids)
            else:
                qr_values = extract_qr_values(query)
                if qr_values:
                    execute = lambda: search_qr_multi(qr_values, file_ids=file_ids)
                else:
                    execute = lambda: search_global(query, file_ids=file_ids)

        if not silent:
            self.loading_started.emit("Buscando registros...")
        QTimer.singleShot(40, lambda: self._emit_results(filter_mode, execute))

    def _emit_results(self, filter_mode: str, execute) -> None:
        data = execute()
        data["filter_mode"] = filter_mode
        self._last_results = data if data.get("results") else None
        self._btn_export.setEnabled(bool(self._last_results))
        self.loading_finished.emit()
        self.search_results_ready.emit(data)

    def _on_export(self) -> None:
        if not self._last_results:
            return
        path, _ = QFileDialog.getSaveFileName(
            self.window(),
            "Exportar resultados",
            "",
            "Excel (*.xlsx);;CSV (*.csv)",
        )
        if not path:
            return
        self.loading_started.emit("Exportando resultados...")
        QTimer.singleShot(40, lambda: self._do_export(path))

    def _do_export(self, path: str) -> None:
        try:
            export_results(self._last_results, path)
            self.loading_finished.emit()
            InfoDialog(self.window(), "Exportación exitosa", f"Archivo guardado en:\n{path}").exec()
        except Exception as exc:
            self.loading_finished.emit()
            InfoDialog(self.window(), "Error al exportar", str(exc), is_error=True).exec()
