#!/usr/bin/env python3
"""
KRest - Cliente de API HTTP/REST Nativo para KDE Plasma.
Inspirado na usabilidade do Bruno, integrado com temas e paleta de cores do KDE Plasma.
"""
import sys
import os

# Add project root to python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt

from ui.main_window import MainWindow

def main():
    # Enable High DPI scaling
    app = QApplication(sys.argv)
    app.setApplicationName("KRest")
    app.setApplicationDisplayName("KRest")
    app.setDesktopFileName("krest")
    app.setOrganizationName("MarleyS439")
    app.setOrganizationDomain("marleys439.github.io")

    # Set icon
    icon_path = os.path.join(current_dir, "assets", "krest.svg")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
