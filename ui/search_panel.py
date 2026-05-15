from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QRadioButton, QStackedWidget, QVBoxLayout, QWidget,
)

from core.data_engine import search_by_column, search_global, search_qr
from core.file_manager import get_file_columns, list_files
from core.scanner_handler import parse_input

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


def _combo_style() -> str:
    return f"""
        QComboBox {{
            background: #FFFFFF; color: {C_SLATE};
            border: 1px solid {C_LIGHT_BLUE}; border-radius: 5px;
            padding: 4px 8px; font-size: 12px;
        }}
        QComboBox:focus {{ border-color: {C_SLATE}; }}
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

        self._col_id_map: dict[str, int] = {}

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
                padding: 6px 10px; font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {C_SLATE}; }}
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
        self._btn_group.setExclusive(True)

        self._radio_file  = QRadioButton("Archivos específicos")
        self._radio_col   = QRadioButton("Por columna")
        self._radio_glob  = QRadioButton("Global")
        self._radio_file.setChecked(True)

        for rb in (self._radio_glob, self._radio_col, self._radio_file):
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
                font-size: 11px; padding: 2px 10px;
            }}
            QPushButton:hover   {{ background: {C_LIGHT_BLUE}; color: {C_BLACK}; }}
            QPushButton:pressed {{ background: {C_SLATE}; color: #FFFFFF; }}
        """)
        self._btn_clear_filters.clicked.connect(self._on_clear_filters)

        filtros_layout.addWidget(lbl_filtros)
        filtros_layout.addWidget(self._radio_file)
        filtros_layout.addWidget(self._radio_col)
        filtros_layout.addWidget(self._radio_glob)
        filtros_layout.addWidget(self._btn_clear_filters)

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
        hint = QLabel("No aplican para búsqueda Global.")
        hint.setStyleSheet(_DETAIL_HINT)
        self._detail_stack.addWidget(hint)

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

        # índice 2 — archivos específicos (seleccionados con ✓ en FilePanel)
        file_hint = QLabel("Archivos seleccionados con ✓ en el panel izquierdo.")
        file_hint.setStyleSheet(_DETAIL_HINT)
        self._detail_stack.addWidget(file_hint)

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

        self._radio_glob.toggled.connect(self._on_mode_changed)
        self._radio_col.toggled.connect(self._on_mode_changed)
        self._radio_file.toggled.connect(self._on_mode_changed)

        self._get_checked_file_ids = lambda: []
        self.refresh_columns()
        self._on_mode_changed(True)

    # ── API pública ───────────────────────────────────────────────────────────

    def set_checked_files_getter(self, getter) -> None:
        self._get_checked_file_ids = getter

    def retrigger_search(self) -> None:
        self._debounce.stop()
        self._do_search()

    def on_file_selection_changed(self, checked_ids: list) -> None:
        if not self._radio_col.isChecked():
            total = len(list_files())
            if total > 0 and len(checked_ids) == total:
                self._radio_glob.setChecked(True)
            else:
                self._radio_file.setChecked(True)
        self._debounce.stop()
        self._do_search(force=True)

    def refresh_columns(self) -> None:
        self._col_selector.clear()
        self._col_id_map.clear()
        for f in list_files():
            for col in get_file_columns(f["id"]):
                label = f"{f['display_name']} › {col['col_name']}"
                self._col_selector.addItem(label)
                self._col_id_map[label] = col["id"]

    # ── slots privados ────────────────────────────────────────────────────────

    def _on_mode_changed(self, _: bool) -> None:
        if self._radio_col.isChecked():
            self._detail_stack.setCurrentIndex(1)
        elif self._radio_file.isChecked():
            self._detail_stack.setCurrentIndex(2)
        else:
            self._detail_stack.setCurrentIndex(0)

    def _on_text_changed(self) -> None:
        self._debounce.start()

    def _on_return(self) -> None:
        self._debounce.stop()
        self._do_search()

    def _on_clear_filters(self) -> None:
        self._debounce.stop()
        self._input.clear()
        self.clear_filters_requested.emit()

    def _do_search(self, *, force: bool = False) -> None:
        query = self._input.text().strip()
        if not query and self._radio_glob.isChecked() and not force:
            return

        if self._radio_col.isChecked():
            filter_mode = "column"
            label  = self._col_selector.currentText()
            col_id = self._col_id_map.get(label)
            if col_id is None:
                return
            execute = lambda: search_by_column(query, col_id)

        elif self._radio_file.isChecked():
            filter_mode = "file"
            file_ids = self._get_checked_file_ids()
            if not file_ids:
                return
            parsed = parse_input(query)
            if parsed.is_qr and not parsed.error:
                execute = lambda: search_qr(parsed.fields.get("sn", query), file_ids=file_ids)
            else:
                execute = lambda: search_global(query, file_ids=file_ids)

        else:  # Global
            filter_mode = "global"
            parsed = parse_input(query)
            if parsed.is_qr and not parsed.error:
                execute = lambda: search_qr(parsed.fields.get("sn", query))
            else:
                execute = lambda: search_global(query)

        self.loading_started.emit("Buscando registros...")
        QTimer.singleShot(40, lambda: self._emit_results(filter_mode, execute))

    def _emit_results(self, filter_mode: str, execute) -> None:
        data = execute()
        data["filter_mode"] = filter_mode
        self.loading_finished.emit()
        self.search_results_ready.emit(data)
