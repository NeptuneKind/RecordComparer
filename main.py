import sys

from PyQt6.QtWidgets import QApplication

from db.database import init_db
from core.file_manager import warm_index
from ui.main_window import MainWindow


def main() -> None:
    init_db()
    warm_index()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
