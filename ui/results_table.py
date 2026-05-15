from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ResultsTable(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background-color: #F4F4F9;")
        layout = QVBoxLayout(self)
        lbl = QLabel("ResultsTable — próximamente")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #586F7C; font-size: 13px;")
        layout.addWidget(lbl)
