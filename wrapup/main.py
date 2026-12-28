import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from wrapup.core.paths import resource_path
from wrapup.ui.main_window import WrapUpComandasApp


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("logo.png")))
    window = WrapUpComandasApp()
    window.show()
    sys.exit(app.exec())
