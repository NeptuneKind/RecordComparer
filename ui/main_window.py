from PyQt6.QtCore import QEvent, QObject, Qt, QPoint
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

# ── Paleta ────────────────────────────────────────────────────────────────────
C_BLACK       = "#000000"
C_SLATE       = "#586F7C"
C_SLATE_DARK  = "#3D5360"   # hover botones neutros
C_LIGHT_BLUE  = "#B8DBD9"
C_GHOST_WHITE = "#F4F4F9"
C_GREEN       = "#04724D"
C_GREEN_HOVER = "#05935F"
C_GREEN_PRESS = "#035C3D"
C_CLOSE_HOVER = "#C0392B"   # rojo cierre — reconocible, dentro del tono oscuro

# ── Resize por bordes (cross-platform: Qt startSystemResize) ─────────────────
_BORDER = 8

_RESIZE_CURSORS = {
    (-1, -1): Qt.CursorShape.SizeFDiagCursor,
    ( 1,  1): Qt.CursorShape.SizeFDiagCursor,
    (-1,  1): Qt.CursorShape.SizeBDiagCursor,
    ( 1, -1): Qt.CursorShape.SizeBDiagCursor,
    (-1,  0): Qt.CursorShape.SizeHorCursor,
    ( 1,  0): Qt.CursorShape.SizeHorCursor,
    ( 0, -1): Qt.CursorShape.SizeVerCursor,
    ( 0,  1): Qt.CursorShape.SizeVerCursor,
}

_EDGE_FLAGS = {
    (-1, -1): Qt.Edge.LeftEdge  | Qt.Edge.TopEdge,
    (-1,  0): Qt.Edge.LeftEdge,
    (-1,  1): Qt.Edge.LeftEdge  | Qt.Edge.BottomEdge,
    ( 0, -1): Qt.Edge.TopEdge,
    ( 0,  1): Qt.Edge.BottomEdge,
    ( 1, -1): Qt.Edge.RightEdge | Qt.Edge.TopEdge,
    ( 1,  0): Qt.Edge.RightEdge,
    ( 1,  1): Qt.Edge.RightEdge | Qt.Edge.BottomEdge,
}


class _ResizeFilter(QObject):
    """Filtro de QApplication: habilita resize por bordes en ventana frameless."""

    def __init__(self, window: QMainWindow):
        super().__init__(window)
        self._win = window
        self._cursor_active = False

    def eventFilter(self, obj, event) -> bool:
        if hasattr(self._win, "title_bar") and self._win.title_bar._is_maximized:
            if self._cursor_active:
                QApplication.restoreOverrideCursor()
                self._cursor_active = False
            return False
        t = event.type()
        if t == QEvent.Type.MouseMove:
            lpos = self._win.mapFromGlobal(event.globalPosition().toPoint())
            hd, vd = self._zone(lpos)
            cursor_shape = _RESIZE_CURSORS.get((hd, vd))
            if cursor_shape is not None:
                if not self._cursor_active:
                    QApplication.setOverrideCursor(QCursor(cursor_shape))
                    self._cursor_active = True
                else:
                    QApplication.changeOverrideCursor(QCursor(cursor_shape))
            elif self._cursor_active:
                QApplication.restoreOverrideCursor()
                self._cursor_active = False
        elif t == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                lpos = self._win.mapFromGlobal(event.globalPosition().toPoint())
                hd, vd = self._zone(lpos)
                edges = _EDGE_FLAGS.get((hd, vd))
                if edges is not None:
                    self._win.windowHandle().startSystemResize(edges)
                    return True
        return False

    def _zone(self, lpos) -> tuple[int, int]:
        w, h = self._win.width(), self._win.height()
        tb_h = self._win.title_bar.height() if hasattr(self._win, 'title_bar') else 0
        hd = -1 if lpos.x() < _BORDER else (1 if lpos.x() > w - _BORDER else 0)
        # Borde superior no existe: TitleBar lo ocupa; solo detectar borde inferior
        vd = 1 if lpos.y() > h - _BORDER else 0
        # Excluir zona lateral del TitleBar para proteger sus botones
        if lpos.y() < tb_h:
            hd = 0
        return hd, vd


class TitleBar(QWidget):
    """Barra de título custom: arrastra la ventana, toggle max con doble click."""

    def __init__(self, parent: QMainWindow):
        super().__init__(parent)
        self.setFixedHeight(42)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_BLACK};")
        self._drag_pos: QPoint | None = None
        self._is_maximized = False
        self._restore_geom = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 2, 0)
        layout.setSpacing(0)

        lbl = QLabel("RecordComparer")
        lbl.setStyleSheet(
            f"color: {C_GHOST_WHITE}; font-size: 13px;"
            " font-weight: 600; letter-spacing: 1px; background: transparent;"
        )
        layout.addWidget(lbl)
        layout.addStretch()

        # Glyphs de Segoe MDL2 Assets: min=E921, max=E922, restore=E923, close=E8BB
        self._max_btn = QPushButton("")
        for text, hover_bg, slot in (
            ("", C_SLATE_DARK,  lambda: parent.setWindowState(Qt.WindowState.WindowMinimized)),
            ("", C_SLATE_DARK,  self._toggle_max),
            ("", C_CLOSE_HOVER, parent.close),
        ):
            btn = QPushButton(text)
            btn.setFixedSize(46, 42)
            btn.setCursor(Qt.CursorShape.ArrowCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C_LIGHT_BLUE};
                    border: none;
                    font-family: 'Segoe MDL2 Assets';
                    font-size: 10px;
                    outline: none;
                }}
                QPushButton:hover  {{ background: {hover_bg}; color: {C_GHOST_WHITE}; }}
                QPushButton:pressed {{ background: {C_BLACK};  color: {C_LIGHT_BLUE}; }}
            """)
            btn.clicked.connect(slot)
            if text == "":
                self._max_btn = btn
            layout.addWidget(btn)

    def _toggle_max(self) -> None:
        from PyQt6.QtWidgets import QApplication
        w = self.window()
        if self._is_maximized:
            if self._restore_geom:
                w.setGeometry(self._restore_geom)
            self._is_maximized = False
            self._max_btn.setText("")   # maximizar
        else:
            self._restore_geom = w.geometry()
            w.setGeometry(w.screen().availableGeometry())
            self._is_maximized = True
            self._max_btn.setText("")   # restaurar

    # ── drag ──────────────────────────────────────────────────────────────────
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self._is_maximized:
            self._drag_pos = (
                event.globalPosition().toPoint()
                - self.window().frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            self.window().move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_max()


class EmptyState(QWidget):
    """Pantalla de bienvenida cuando no hay archivos cargados."""

    def __init__(self, on_upload):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_GHOST_WHITE};")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(20)

        logo = QLabel("RC")
        logo.setFixedSize(88, 88)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(f"""
            background-color: {C_SLATE};
            color: {C_GHOST_WHITE};
            border-radius: 44px;
            font-size: 26px;
            font-weight: bold;
        """)

        msg = QLabel("¿Aún no subes archivos?\nPrueba cargando uno")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        msg.setStyleSheet(f"color: {C_SLATE}; font-size: 15px; background: transparent;")

        btn = QPushButton("Subir archivos")
        btn.setFixedSize(188, 42)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_GREEN};
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                font-weight: 600;
            }}
            QPushButton:hover   {{ background-color: {C_GREEN_HOVER}; }}
            QPushButton:pressed {{ background-color: {C_GREEN_PRESS}; }}
        """)
        btn.clicked.connect(on_upload)

        layout.addWidget(logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(msg)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)


class WorkspaceWidget(QWidget):
    """Layout principal con archivos cargados."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_GHOST_WHITE};")

        from ui.file_panel import FilePanel
        from ui.search_panel import SearchPanel
        from ui.results_table import ResultsTable

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        h_splitter = QSplitter(Qt.Orientation.Horizontal)
        h_splitter.setHandleWidth(1)
        h_splitter.setStyleSheet(
            f"QSplitter::handle {{ background-color: {C_LIGHT_BLUE}; }}"
        )

        self.file_panel = FilePanel()

        # SearchPanel altura fija arriba, ResultsTable expande abajo
        right_widget = QWidget()
        right_widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        right_widget.setStyleSheet(f"background-color: {C_GHOST_WHITE};")
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        self.search_panel = SearchPanel()
        self.results_table = ResultsTable()
        right_layout.addWidget(self.search_panel)
        right_layout.addWidget(self.results_table, stretch=1)

        self.file_panel.files_changed.connect(
            lambda _: self.search_panel.refresh_columns()
        )
        self.file_panel.search_refresh_needed.connect(
            self.search_panel.retrigger_search_silent
        )
        self.search_panel.search_results_ready.connect(
            self.results_table.show_results
        )
        self.search_panel.clear_filters_requested.connect(
            self.results_table.clear_results
        )
        self.search_panel.set_checked_files_getter(self.file_panel.get_checked_file_ids)
        self.file_panel.checked_files_changed.connect(
            self.search_panel.on_file_selection_changed
        )
        self.file_panel.checked_files_changed.connect(
            lambda _: self.search_panel.retrigger_search()
        )

        from ui.loading_overlay import LoadingOverlay
        self.overlay = LoadingOverlay(self)
        self.file_panel.loading_started.connect(self.overlay.show_with_message)
        self.file_panel.loading_finished.connect(self.overlay.hide_overlay)
        self.search_panel.loading_started.connect(self.overlay.show_with_message)
        self.search_panel.loading_finished.connect(self.overlay.hide_overlay)

        h_splitter.addWidget(self.file_panel)
        h_splitter.addWidget(right_widget)
        h_splitter.setSizes([280, 740])

        layout.addWidget(h_splitter)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, 'overlay'):
            self.overlay.resize(self.size())


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(1024, 680)
        self.resize(1100, 680)

        # Wrapper con borde de 1 px (color C_SLATE sirve de marco sutil)
        root = QWidget()
        root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        root.setStyleSheet(f"background-color: {C_SLATE};")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(1, 1, 1, 1)
        root_layout.setSpacing(0)

        self.title_bar = TitleBar(self)
        root_layout.addWidget(self.title_bar)

        self.stack = QStackedWidget()
        self.empty_state = EmptyState(on_upload=self._handle_upload)
        self.workspace = WorkspaceWidget()
        self.stack.addWidget(self.empty_state)  # index 0
        self.stack.addWidget(self.workspace)    # index 1
        self.workspace.file_panel.files_changed.connect(self._on_files_changed)
        root_layout.addWidget(self.stack)

        self.setCentralWidget(root)

        QApplication.instance().installEventFilter(_ResizeFilter(self))

        from core.data_engine import has_files
        if has_files():
            self.show_workspace()
        else:
            self._show_empty()

    def _show_empty(self) -> None:
        self.stack.setCurrentIndex(0)

    def show_workspace(self) -> None:
        self.stack.setCurrentIndex(1)

    def _handle_upload(self) -> None:
        self.workspace.file_panel.upload_files()

    def _on_files_changed(self, has_files: bool) -> None:
        if has_files:
            self.show_workspace()
        else:
            self._show_empty()
