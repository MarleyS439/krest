#!/usr/bin/env python3
"""
KRest - native HTTP/REST API client for KDE Plasma.
Inspired by the usability of Bruno (no affiliation); follows the Plasma theme,
icons and colour palette.
"""
import os
import sys

# Add project root to python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from core import __version__  # noqa: E402
from core import i18n  # noqa: E402

APP_ID = "io.github.marleys439.krest"


def _install_qt_translations(app, language: str):
    """Translate Qt's own strings (standard buttons, input dialogs) to match."""
    if language == "en":
        return []
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    QLocale.setDefault(QLocale(language))
    translators = []
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in ("qtbase", "qt"):
        translator = QTranslator(app)
        if translator.load(f"{name}_{language}", path) or translator.load(f"{name}_{language.split('_')[0]}", path):
            app.installTranslator(translator)
            translators.append(translator)
            break
    return translators


def main():
    if "--version" in sys.argv[1:]:
        print(f"KRest {__version__}")
        return 0

    language = i18n.setup()

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("KRest")
    app.setApplicationDisplayName("KRest")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(APP_ID)
    app.setOrganizationName("MarleyS439")
    app.setOrganizationDomain("marleys439.github.io")
    app._krest_translators = _install_qt_translations(app, language)

    icon_path = os.path.join(current_dir, "data", APP_ID + ".svg")
    icon = QIcon.fromTheme(APP_ID)
    if icon.isNull() and os.path.exists(icon_path):
        icon = QIcon(icon_path)
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
