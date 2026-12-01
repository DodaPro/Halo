# -*- coding: utf-8 -*-
"""Halo — application entry point."""

import sys

from PySide6.QtWidgets import QApplication

from .core.settings import Settings
from .ui.main_window import MainWindow, app_icon


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Halo")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)  # live in the tray
    settings = Settings()
    window = MainWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
