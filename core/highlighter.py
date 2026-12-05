"""
Theme-aware Syntax Highlighter for JSON and HTTP Bodies in Qt6.
"""
import re
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont
from PySide6.QtWidgets import QApplication

class JsonSyntaxHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules = []
        self.update_theme_colors()

    def update_theme_colors(self):
        palette = QApplication.palette()
        is_dark = palette.base().color().lightness() < 128

        self.rules = []

        # Key format: "key":
        key_format = QTextCharFormat()
        key_color = QColor("#59cbe8") if is_dark else QColor("#006699")
        key_format.setForeground(key_color)
        key_format.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r'"(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"\s*:'), key_format))

        # String format: "value"
        string_format = QTextCharFormat()
        string_color = QColor("#99c794") if is_dark else QColor("#1e7b34")
        string_format.setForeground(string_color)
        self.rules.append((re.compile(r':\s*("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*")'), string_format, 1))

        # Number format: 123, -45.6
        number_format = QTextCharFormat()
        number_color = QColor("#f99157") if is_dark else QColor("#d9531e")
        number_format.setForeground(number_color)
        self.rules.append((re.compile(r'\b-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?\b'), number_format))

        # Boolean and null: true, false, null
        keyword_format = QTextCharFormat()
        keyword_color = QColor("#c594c5") if is_dark else QColor("#89229b")
        keyword_format.setForeground(keyword_color)
        keyword_format.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r'\b(true|false|null)\b'), keyword_format))

    def highlightBlock(self, text: str):
        for rule in self.rules:
            pattern = rule[0]
            fmt = rule[1]
            group_idx = rule[2] if len(rule) > 2 else 0

            for match in pattern.finditer(text):
                start, end = match.span(group_idx)
                if start >= 0 and end > start:
                    self.setFormat(start, end - start, fmt)
