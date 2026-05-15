from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSizeGrip, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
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


class TitleBar(QWidget):
    """Barra de título custom: arrastra la ventana, toggle max con doble click."""

    def __init__(self, parent: QMainWindow):
        super().__init__(parent)
        self.setFixedHeight(42)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_BLACK};")
        self._drag_pos: QPoint | None = None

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

        self._max_btn = QPushButton("□")
        for text, hover_bg, slot, fsize in (
            ("─", C_SLATE_DARK,  parent.showMinimized, 15),
            ("□", C_SLATE_DARK,  self._toggle_max,     20),
            ("✕", C_CLOSE_HOVER, parent.close,         15),
        ):
            btn = QPushButton(text)
            btn.setFixedSize(46, 42)
            btn.setCursor(Qt.CursorShape.ArrowCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C_LIGHT_BLUE};
                    border: none;
                    font-size: {fsize}px;
                }}
                QPushButton:hover  {{ background: {hover_bg}; color: {C_GHOST_WHITE}; }}
                QPushButton:pressed {{ background: {C_BLACK};  color: {C_LIGHT_BLUE}; }}
            """)
            btn.clicked.connect(slot)
            if text == "□":
                self._max_btn = btn
            layout.addWidget(btn)

    def _toggle_max(self) -> None:
        w = self.window()
        if w.isMaximized():
            w.showNormal()
            self._max_btn.setText("□")
        else:
            w.showMaximized()
            self._max_btn.setText("❐")

    # ── drag ──────────────────────────────────────────────────────────────────
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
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

        v_splitter = QSplitter(Qt.Orientation.Vertical)
        v_splitter.setHandleWidth(1)
        v_splitter.setStyleSheet(
            f"QSplitter::handle {{ background-color: {C_LIGHT_BLUE}; }}"
        )
        self.search_panel = SearchPanel()
        self.results_table = ResultsTable()
        v_splitter.addWidget(self.search_panel)
        v_splitter.addWidget(self.results_table)
        v_splitter.setSizes([160, 500])

        self.file_panel.files_changed.connect(
            lambda _: self.search_panel.refresh_columns()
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

        from ui.loading_overlay import LoadingOverlay
        self.overlay = LoadingOverlay(self)
        self.file_panel.loading_started.connect(self.overlay.show_with_message)
        self.file_panel.loading_finished.connect(self.overlay.hide_overlay)
        self.search_panel.loading_started.connect(self.overlay.show_with_message)
        self.search_panel.loading_finished.connect(self.overlay.hide_overlay)

        h_splitter.addWidget(self.file_panel)
        h_splitter.addWidget(v_splitter)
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
        self.resize(1280, 800)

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

        # Grip de resize en esquina inferior derecha
        grip_row = QWidget()
        grip_row.setFixedHeight(10)
        grip_row.setStyleSheet(f"background-color: {C_BLACK};")
        grip_layout = QHBoxLayout(grip_row)
        grip_layout.setContentsMargins(0, 0, 0, 0)
        grip_layout.addStretch()
        grip = QSizeGrip(self)
        grip.setStyleSheet("background: transparent;")
        grip_layout.addWidget(grip)
        root_layout.addWidget(grip_row)

        self.setCentralWidget(root)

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
