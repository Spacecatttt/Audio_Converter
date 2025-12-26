import logging
import os
import sys

from ComparatorTab import ComparatorTab
from ConverterTab import ConverterTab
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QTabWidget,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


def apply_stylesheet(app):
    css_path: str = resource_path(os.path.join("app", "stylesheet.css"))

    if not os.path.exists(css_path):
        logging.warning(f"Stylesheet not found at: {css_path}")
        return

    with open(css_path, "r") as f:
        _style = f.read()
        app.setStyleSheet(_style)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(" Audio converter")
        icon_path: str = resource_path(
            os.path.join("app", "image", "music-note-icon.png")
        )
        self.setWindowIcon(QIcon(icon_path))
        self.resize(700, 650)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.tab_converter = ConverterTab()
        self.tab_comparator = ComparatorTab()

        self.tabs.addTab(self.tab_converter, "Converter")
        self.tabs.addTab(self.tab_comparator, "Comparator")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    apply_stylesheet(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
