from PyQt6.QtCore import QObject, Qt, QSize, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenu, QPushButton,
    QVBoxLayout, QWidget,
)

from core.file_manager import list_files, load_file, remove_file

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


class _FileWorker(QObject):
    """Worker de archivo: corre en hilo secundario, un solo hilo para todas las ops."""

    upload_done = pyqtSignal(bool)   # True = hubo cambios
    delete_done = pyqtSignal()
    clear_done  = pyqtSignal()

    @pyqtSlot(list)
    def handle_upload(self, paths: list) -> None:
        changed = any(
            load_file(p)["status"] in ("loaded", "updated") for p in paths
        )
        self.upload_done.emit(changed)

    @pyqtSlot(int)
    def handle_delete(self, file_id: int) -> None:
        remove_file(file_id)
        self.delete_done.emit()

    @pyqtSlot(list)
    def handle_clear(self, file_ids: list) -> None:
        for fid in file_ids:
            remove_file(fid)
        self.clear_done.emit()


class ConfirmDialog(QDialog):
    def __init__(self, parent, title: str, message: str):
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
            f"color: {C_GHOST_WHITE}; font-size: 14px; font-weight: 700; background: transparent;"
        )
        lbl_msg = QLabel(message)
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(
            f"color: {C_LIGHT_BLUE}; font-size: 13px; background: transparent;"
        )
        layout.addWidget(lbl_title)
        layout.addWidget(lbl_msg)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {C_SLATE_DARK}; color: {C_GHOST_WHITE};
                border: none; border-radius: 5px; padding: 8px 18px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {C_BLACK}; }}
        """)
        btn_cancel.clicked.connect(self.reject)

        btn_confirm = QPushButton("Confirmar")
        btn_confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_confirm.setStyleSheet(f"""
            QPushButton {{
                background: {C_CLOSE_RED}; color: #FFFFFF;
                border: none; border-radius: 5px; padding: 8px 18px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {C_CLOSE_RED_D}; }}
        """)
        btn_confirm.clicked.connect(self.accept)

        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_confirm)
        layout.addLayout(btn_row)


class InputDialog(QDialog):
    def __init__(self, parent, title: str, label: str, default: str = ""):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setModal(True)
        self.setMinimumWidth(340)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_SLATE}; border-radius: 8px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(
            f"color: {C_GHOST_WHITE}; font-size: 14px; font-weight: 700; background: transparent;"
        )
        lbl = QLabel(label)
        lbl.setStyleSheet(
            f"color: {C_LIGHT_BLUE}; font-size: 13px; background: transparent;"
        )
        self._input = QLineEdit(default)
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: {C_SLATE_DARK}; color: {C_GHOST_WHITE};
                border: 1px solid {C_LIGHT_BLUE}; border-radius: 4px;
                padding: 6px 10px; font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {C_GHOST_WHITE}; }}
        """)
        layout.addWidget(lbl_title)
        layout.addWidget(lbl)
        layout.addWidget(self._input)

        btn_row = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {C_SLATE_DARK}; color: {C_GHOST_WHITE};
                border: none; border-radius: 5px; padding: 8px 18px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {C_BLACK}; }}
        """)
        btn_cancel.clicked.connect(self.reject)

        btn_ok = QPushButton("Aceptar")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {C_GREEN}; color: #FFFFFF;
                border: none; border-radius: 5px; padding: 8px 18px; font-size: 13px;
            }}
            QPushButton:hover {{ background: {C_GREEN_HOVER}; }}
        """)
        btn_ok.clicked.connect(self.accept)

        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_ok)
        layout.addLayout(btn_row)

    def value(self) -> str:
        return self._input.text().strip()


class FileItem(QWidget):
    delete_requested = pyqtSignal(int)
    checked_changed  = pyqtSignal(int, bool)   # file_id, is_checked

    def __init__(self, file_id: int, display_name: str, file_path: str, checked: bool = True):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background: transparent;")
        self._file_id      = file_id
        self._display_name = display_name

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 6, 0)
        layout.setSpacing(6)

        self._cb = QCheckBox()
        self._cb.setChecked(checked)
        self._cb.setFixedSize(18, 18)
        self._cb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._cb.setStyleSheet(f"""
            QCheckBox::indicator {{
                width: 14px; height: 14px;
                border: 1.5px solid {C_LIGHT_BLUE};
                border-radius: 3px; background: transparent;
            }}
            QCheckBox::indicator:checked {{
                background-color: {C_GREEN}; border-color: {C_GREEN};
            }}
            QCheckBox::indicator:hover {{ border-color: {C_GHOST_WHITE}; }}
        """)
        self._cb.stateChanged.connect(
            lambda state: self.checked_changed.emit(self._file_id, bool(state))
        )

        lbl = QLabel(display_name)
        lbl.setStyleSheet(
            f"color: {C_GHOST_WHITE}; font-size: 12px; background: transparent;"
        )
        lbl.setToolTip(file_path)

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(22, 22)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C_LIGHT_BLUE};
                border: none; font-size: 11px; border-radius: 3px;
            }}
            QPushButton:hover {{ background: {C_CLOSE_RED}; color: #FFFFFF; }}
        """)
        btn_del.clicked.connect(lambda: self.delete_requested.emit(self._file_id))

        layout.addWidget(self._cb)
        layout.addWidget(lbl, stretch=1)
        layout.addWidget(btn_del)

    @property
    def display_name(self) -> str:
        return self._display_name

    def is_checked(self) -> bool:
        return self._cb.isChecked()


class FilePanel(QWidget):
    files_changed         = pyqtSignal(bool)
    checked_files_changed = pyqtSignal(list)
    loading_started       = pyqtSignal(str)
    loading_finished      = pyqtSignal()
    search_refresh_needed = pyqtSignal()       # emitida DESPUÉS de loading_finished

    # Señales internas para despachar trabajo al hilo secundario
    _req_upload = pyqtSignal(list)
    _req_delete = pyqtSignal(int)
    _req_clear  = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {C_SLATE};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Logo
        logo_row = QWidget()
        logo_row.setFixedHeight(90)
        logo_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        logo_row.setStyleSheet(f"background-color: {C_SLATE};")
        logo_layout = QVBoxLayout(logo_row)
        logo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo = QLabel("RC")
        logo.setFixedSize(60, 60)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(f"""
            background-color: {C_BLACK}; color: {C_GHOST_WHITE};
            border-radius: 30px; font-size: 20px; font-weight: bold;
        """)
        logo_layout.addWidget(logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(logo_row)

        sep = QWidget()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {C_SLATE_DARK};")
        layout.addWidget(sep)

        # Lista de archivos
        self._list = QListWidget()
        self._list.setStyleSheet(f"""
            QListWidget {{
                background-color: {C_SLATE}; border: none;
                padding: 4px; outline: none;
            }}
            QListWidget::item {{
                background-color: {C_SLATE_DARK};
                border-radius: 5px;
                margin: 3px 4px;
            }}
            QListWidget::item:selected {{ background-color: {C_SLATE_DARK}; }}
        """)
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self._list, stretch=1)

        # Botones
        btn_area = QWidget()
        btn_area.setFixedHeight(100)
        btn_area.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        btn_area.setStyleSheet(f"background-color: {C_SLATE};")
        btn_layout = QVBoxLayout(btn_area)
        btn_layout.setContentsMargins(10, 8, 10, 8)
        btn_layout.setSpacing(6)

        btn_upload = QPushButton("Subir archivos")
        btn_upload.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_upload.setFixedHeight(36)
        btn_upload.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_GREEN}; color: #FFFFFF;
                border: none; border-radius: 6px; font-size: 13px; font-weight: 600;
            }}
            QPushButton:hover   {{ background-color: {C_GREEN_HOVER}; }}
            QPushButton:pressed {{ background-color: {C_GREEN_PRESS}; }}
        """)
        btn_upload.clicked.connect(self.upload_files)

        btn_clear = QPushButton("Limpiar todo")
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.setFixedHeight(36)
        btn_clear.setStyleSheet(f"""
            QPushButton {{
                background-color: {C_CLOSE_RED}; color: #FFFFFF;
                border: none; border-radius: 6px; font-size: 13px;
            }}
            QPushButton:hover   {{ background-color: {C_CLOSE_RED_D}; }}
            QPushButton:pressed {{ background-color: #6e1a11; }}
        """)
        btn_clear.clicked.connect(self._clear_all)

        btn_layout.addWidget(btn_upload)
        btn_layout.addWidget(btn_clear)
        layout.addWidget(btn_area)

        self._file_map:     dict[int, str] = {}
        self._checked_ids:  set[int]      = set()

        # Worker persistente — un único hilo para todas las operaciones de archivo
        self._worker = _FileWorker()
        self._work_thread = QThread(self)
        self._worker.moveToThread(self._work_thread)
        self._req_upload.connect(self._worker.handle_upload)
        self._req_delete.connect(self._worker.handle_delete)
        self._req_clear.connect(self._worker.handle_clear)
        self._worker.upload_done.connect(self._on_upload_done)
        self._worker.delete_done.connect(self._on_delete_done)
        self._worker.clear_done.connect(self._on_clear_done)
        self._work_thread.start()

        self._refresh_list()

    def upload_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self.window(),
            "Seleccionar archivos",
            "",
            "Archivos compatibles (*.xlsx *.csv);;Excel (*.xlsx);;CSV (*.csv)",
        )
        if not paths:
            return
        msg = "Cargando archivos..." if len(paths) > 1 else "Cargando archivo..."
        self.loading_started.emit(msg)
        self._req_upload.emit(paths)

    def _on_upload_done(self, changed: bool) -> None:
        if changed:
            self._refresh_list()
            self.files_changed.emit(bool(self._file_map))
        self.loading_finished.emit()
        if changed:
            self.search_refresh_needed.emit()

    def get_checked_file_ids(self) -> list[int]:
        return [fid for fid in self._file_map if fid in self._checked_ids]

    def _refresh_list(self) -> None:
        self._list.clear()
        self._file_map.clear()
        for f in list_files():
            fid = f["id"]
            if fid not in self._checked_ids:
                self._checked_ids.add(fid)   # archivos nuevos → chequeados por defecto
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, fid)
            item.setSizeHint(QSize(0, 42))
            widget = FileItem(fid, f["display_name"], f["path"],
                              checked=(fid in self._checked_ids))
            widget.delete_requested.connect(self._delete_file_by_id)
            widget.checked_changed.connect(self._on_item_checked)
            self._list.addItem(item)
            self._list.setItemWidget(item, widget)
            self._file_map[fid] = f["path"]

    def _on_item_checked(self, file_id: int, checked: bool) -> None:
        if checked:
            self._checked_ids.add(file_id)
        else:
            self._checked_ids.discard(file_id)
        self.checked_files_changed.emit(self.get_checked_file_ids())

    def _clear_all(self) -> None:
        if not self._file_map:
            return
        dlg = ConfirmDialog(
            self, "Limpiar todo",
            "¿Eliminar todos los archivos cargados? Esta acción no se puede deshacer.",
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.loading_started.emit("Limpiando todos los archivos...")
        self._req_clear.emit(list(self._file_map.keys()))  # snapshot de IDs

    def _on_clear_done(self) -> None:
        self._checked_ids.clear()
        self._refresh_list()
        self.files_changed.emit(False)
        self.loading_finished.emit()
        self.search_refresh_needed.emit()

    def _show_context_menu(self, pos) -> None:
        item = self._list.itemAt(pos)
        if not item:
            return
        file_id = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {C_SLATE_DARK}; color: {C_GHOST_WHITE};
                border: 1px solid {C_BLACK}; border-radius: 4px; padding: 4px;
            }}
            QMenu::item {{ padding: 6px 20px; border-radius: 3px; }}
            QMenu::item:selected {{ background-color: {C_BLACK}; }}
        """)
        action_rename = menu.addAction("Renombrar")
        action_reload = menu.addAction("Recargar")
        menu.addSeparator()
        action_delete = menu.addAction("Eliminar")
        action = menu.exec(self._list.mapToGlobal(pos))
        if action == action_rename:
            self._rename_file(file_id)
        elif action == action_reload:
            load_file(self._file_map[file_id])
            self._refresh_list()
        elif action == action_delete:
            self._delete_file_by_id(file_id)

    def _rename_file(self, file_id: int) -> None:
        current_name = self._get_display_name(file_id)
        dlg = InputDialog(self, "Renombrar archivo", "Nuevo nombre:", default=current_name)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_name = dlg.value()
        if not new_name:
            return
        from db.database import get_connection
        with get_connection() as conn:
            conn.execute("UPDATE files SET display_name=? WHERE id=?", (new_name, file_id))
            conn.commit()
        self._refresh_list()

    def _get_display_name(self, file_id: int) -> str:
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == file_id:
                w = self._list.itemWidget(it)
                if isinstance(w, FileItem):
                    return w.display_name
        return ""

    def _delete_file_by_id(self, file_id: int) -> None:
        self._checked_ids.discard(file_id)
        self._delete_file(file_id, self._get_display_name(file_id))

    def _delete_file(self, file_id: int, display_name: str) -> None:
        dlg = ConfirmDialog(
            self, "Eliminar archivo",
            f"¿Eliminar «{display_name}»? El registro se borrará de la base de datos.",
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.loading_started.emit(f"Eliminando «{display_name}»...")
        self._req_delete.emit(file_id)

    def _on_delete_done(self) -> None:
        self._refresh_list()
        self.files_changed.emit(bool(self._file_map))
        self.loading_finished.emit()
        self.search_refresh_needed.emit()
