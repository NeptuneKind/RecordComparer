from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


class FilePanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background-color: #586F7C;")
        layout = QVBoxLayout(self)
        lbl = QLabel("FilePanel — próximamente")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #F4F4F9; font-size: 13px;")
        layout.addWidget(lbl)
