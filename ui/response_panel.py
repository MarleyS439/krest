"""
Response Viewer Panel with Status Badge, Timing, Size, Search, Pretty JSON, and Headers.
"""
import json
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget,
    QPlainTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QLineEdit, QFrame, QApplication
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QTextDocument, QTextCursor, QKeySequence, QShortcut

from core.i18n import _
from core.models import ResponseData
from core.highlighter import JsonSyntaxHighlighter
from ui.theme import (
    get_status_color,
    get_badge_stylesheet,
    get_metric_pill_stylesheet,
    breeze_icon,
    create_tool_button,
)


def _create_metric_pill(icon_name: str, fallback_icon: str = "") -> tuple[QFrame, QLabel]:
    """Create a Breeze-native palette-aware pill with a 14px icon and text label."""
    pill = QFrame()
    pill.setObjectName("metricPill")
    pill.setStyleSheet(get_metric_pill_stylesheet())
    layout = QHBoxLayout(pill)
    layout.setContentsMargins(6, 2, 7, 2)
    layout.setSpacing(4)

    icon_lbl = QLabel()
    icon_lbl.setPixmap(breeze_icon(icon_name, fallback_icon).pixmap(14, 14))
    layout.addWidget(icon_lbl)

    text_lbl = QLabel()
    layout.addWidget(text_lbl)

    pill.setVisible(False)
    return pill, text_lbl


class ResponsePanel(QWidget):
    expand_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_response: ResponseData = ResponseData()
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        # 1. Top Metrics & Actions Bar
        self.metrics_bar = QHBoxLayout()
        self.metrics_bar.setSpacing(6)

        self.status_label = QLabel(_("Waiting for a request…"))
        self.status_label.setStyleSheet(
            get_badge_stylesheet("#7f8c8d", font_size="12px", padding="3px 9px")
        )
        self.metrics_bar.addWidget(self.status_label)

        self.time_pill, self.time_label = _create_metric_pill("chronometer", "clock")
        self.metrics_bar.addWidget(self.time_pill)

        self.size_pill, self.size_label = _create_metric_pill("package", "drive-harddisk")
        self.metrics_bar.addWidget(self.size_pill)

        self.metrics_bar.addStretch()

        self.find_btn = create_tool_button(
            "edit-find", _("Find in response body (Ctrl+F)"), checkable=True
        )
        self.find_btn.toggled.connect(self._toggle_search_bar)
        self.metrics_bar.addWidget(self.find_btn)

        self.wrap_btn = create_tool_button(
            "text-wrap",
            _("Wrap lines in the response body"),
            fallback_icon="format-justify-left",
            checkable=True,
        )
        self.wrap_btn.toggled.connect(self._toggle_wrap)
        self.metrics_bar.addWidget(self.wrap_btn)

        self.copy_btn = create_tool_button(
            "edit-copy", _("Copy response body"), text=_("Copy")
        )
        self.copy_btn.clicked.connect(self._copy_body)
        self.metrics_bar.addWidget(self.copy_btn)

        self.clear_btn = create_tool_button("edit-clear", _("Clear response"))
        self.clear_btn.clicked.connect(self.clear_response)
        self.metrics_bar.addWidget(self.clear_btn)

        self.expand_btn = create_tool_button(
            "view-fullscreen",
            _("Expand / restore the response panel"),
            checkable=True,
        )
        self.expand_btn.toggled.connect(self._on_expand_toggled)
        self.metrics_bar.addWidget(self.expand_btn)

        main_layout.addLayout(self.metrics_bar)

        # 2. Error Banner
        self.error_frame = QFrame()
        self.error_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.error_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(192, 57, 43, 0.14);
                border: 1px solid #c0392b;
                border-radius: 3px;
                padding: 4px;
            }
        """)
        error_layout = QHBoxLayout(self.error_frame)
        error_layout.setContentsMargins(6, 4, 6, 4)
        error_icon = QLabel()
        error_icon.setPixmap(breeze_icon("dialog-error").pixmap(22, 22))
        error_layout.addWidget(error_icon)
        self.error_msg_label = QLabel()
        self.error_msg_label.setWordWrap(True)
        error_layout.addWidget(self.error_msg_label, stretch=1)
        self.error_frame.setVisible(False)
        main_layout.addWidget(self.error_frame)

        # 3. Collapsible Search Bar for Response Body
        self.search_bar_widget = QWidget()
        search_layout = QHBoxLayout(self.search_bar_widget)
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(4)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(_("Find in response body…"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.addAction(
            breeze_icon("edit-find"), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search_edit.textChanged.connect(self._on_search_text_changed)
        self.search_edit.returnPressed.connect(self._find_next)
        search_layout.addWidget(self.search_edit, stretch=1)

        self.find_prev_btn = create_tool_button("go-up", _("Previous match"))
        self.find_prev_btn.clicked.connect(self._find_prev)
        search_layout.addWidget(self.find_prev_btn)

        self.find_next_btn = create_tool_button("go-down", _("Next match"))
        self.find_next_btn.clicked.connect(self._find_next)
        search_layout.addWidget(self.find_next_btn)

        self.close_search_btn = create_tool_button("window-close", _("Close search"))
        self.close_search_btn.clicked.connect(lambda: self.find_btn.setChecked(False))
        search_layout.addWidget(self.close_search_btn)

        self.search_bar_widget.setVisible(False)
        main_layout.addWidget(self.search_bar_widget)

        # Ctrl+F shortcut scoped to ResponsePanel
        find_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        find_shortcut.activated.connect(self._activate_search)

        # 4. Tabs: Body, Headers, Cookies, Raw
        self.tabs = QTabWidget()

        # Body Tab
        self.body_view = QPlainTextEdit()
        self.body_view.setReadOnly(True)
        mono_font = QFont("Monospace")
        mono_font.setStyleHint(QFont.StyleHint.Monospace)
        self.body_view.setFont(mono_font)
        self.highlighter = JsonSyntaxHighlighter(self.body_view.document())
        self.tabs.addTab(
            self.body_view,
            breeze_icon("format-text-code", "document-edit"),
            _("Body"),
        )

        # Headers Tab
        self.headers_table = QTableWidget()
        self.headers_table.setColumnCount(2)
        self.headers_table.setHorizontalHeaderLabels([_("Header"), _("Value")])
        self.headers_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.headers_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.headers_table.setAlternatingRowColors(True)
        self.tabs.addTab(
            self.headers_table,
            breeze_icon("view-list-details", "view-list-text"),
            _("Headers"),
        )

        # Cookies Tab
        self.cookies_table = QTableWidget()
        self.cookies_table.setColumnCount(2)
        self.cookies_table.setHorizontalHeaderLabels([_("Cookie"), _("Value")])
        self.cookies_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.cookies_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.cookies_table.setAlternatingRowColors(True)
        self.tabs.addTab(
            self.cookies_table,
            breeze_icon("preferences-system-network", "globe"),
            _("Cookies"),
        )

        # Raw Tab
        self.raw_view = QPlainTextEdit()
        self.raw_view.setReadOnly(True)
        self.raw_view.setFont(mono_font)
        self.tabs.addTab(
            self.raw_view,
            breeze_icon("document-properties"),
            _("Raw / Diagnostics"),
        )

        main_layout.addWidget(self.tabs, stretch=1)

    def _activate_search(self):
        self.find_btn.setChecked(True)
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _toggle_search_bar(self, checked: bool):
        self.search_bar_widget.setVisible(checked)
        if checked:
            self.search_edit.setFocus()

    def _on_expand_toggled(self, checked: bool):
        self.expand_btn.setIcon(
            breeze_icon("view-restore" if checked else "view-fullscreen")
        )
        self.expand_toggled.emit(checked)

    def set_expanded_state(self, expanded: bool):
        self.expand_btn.blockSignals(True)
        self.expand_btn.setChecked(expanded)
        self.expand_btn.setIcon(
            breeze_icon("view-restore" if expanded else "view-fullscreen")
        )
        self.expand_btn.blockSignals(False)

    def set_loading(self):
        self.clear_response()
        self.status_label.setText(_("Sending request…"))
        self.status_label.setStyleSheet(
            get_badge_stylesheet("#2980b9", font_size="12px", padding="3px 9px")
        )

    def show_error(self, message: str):
        self.clear_response()
        self.status_label.setText(_("Error"))
        self.status_label.setStyleSheet(
            get_badge_stylesheet("#c0392b", font_size="12px", padding="3px 9px")
        )
        self.error_msg_label.setText(message)
        self.error_frame.setVisible(True)

    def display_response(self, resp: ResponseData):
        self._current_response = resp
        self.error_frame.setVisible(False)

        # Status badge
        status_color = get_status_color(resp.status_code)
        self.status_label.setText(f"{resp.status_code} {resp.reason}")
        self.status_label.setStyleSheet(
            get_badge_stylesheet(status_color, font_size="12px", padding="3px 9px")
        )

        # Time pill
        self.time_pill.setStyleSheet(get_metric_pill_stylesheet())
        self.time_label.setText(f"{resp.elapsed_ms:.0f} ms")
        self.time_pill.setVisible(True)

        # Size pill
        self.size_pill.setStyleSheet(get_metric_pill_stylesheet())
        size_kb = resp.size_bytes / 1024.0
        size_str = f"{resp.size_bytes} B" if resp.size_bytes < 1024 else f"{size_kb:.1f} KB"
        self.size_label.setText(size_str)
        self.size_pill.setVisible(True)

        # Body display
        body_to_display = resp.body_text
        if resp.is_json and resp.json_data is not None:
            try:
                body_to_display = json.dumps(resp.json_data, indent=2, ensure_ascii=False)
            except Exception:
                pass

        self.body_view.setPlainText(body_to_display)

        # Headers table
        self.headers_table.setRowCount(0)
        for row_idx, (k, v) in enumerate(resp.headers.items()):
            self.headers_table.insertRow(row_idx)
            self.headers_table.setItem(row_idx, 0, QTableWidgetItem(k))
            self.headers_table.setItem(row_idx, 1, QTableWidgetItem(v))
        self.tabs.setTabText(1, _("Headers ({count})").format(count=len(resp.headers)))

        # Cookies table
        self.cookies_table.setRowCount(0)
        for row_idx, (k, v) in enumerate(resp.cookies.items()):
            self.cookies_table.insertRow(row_idx)
            self.cookies_table.setItem(row_idx, 0, QTableWidgetItem(k))
            self.cookies_table.setItem(row_idx, 1, QTableWidgetItem(v))
        self.tabs.setTabText(2, _("Cookies ({count})").format(count=len(resp.cookies)))

        # Raw Diagnostic tab
        raw_lines = [
            "=== {} ===".format(_("REQUEST")),
            f"{resp.request_method} {resp.request_url}",
            _("Headers sent:"),
        ]
        for hk, hv in resp.request_headers.items():
            raw_lines.append(f"  {hk}: {hv}")
        raw_lines.append("\n=== {} ===".format(_("RESPONSE")))
        raw_lines.append(_("Status: {status}").format(status=f"{resp.status_code} {resp.reason}"))
        raw_lines.append(_("Time: {ms} ms").format(ms=resp.elapsed_ms))
        raw_lines.append(_("Size: {bytes} bytes").format(bytes=resp.size_bytes))
        raw_lines.append(_("Headers received:"))
        for rk, rv in resp.headers.items():
            raw_lines.append(f"  {rk}: {rv}")

        self.raw_view.setPlainText("\n".join(raw_lines))

    def clear_response(self):
        self.status_label.setText(_("No response yet"))
        self.status_label.setStyleSheet(
            get_badge_stylesheet("#7f8c8d", font_size="12px", padding="3px 9px")
        )
        self.time_pill.setVisible(False)
        self.size_pill.setVisible(False)
        self.error_frame.setVisible(False)
        self.body_view.clear()
        self.headers_table.setRowCount(0)
        self.cookies_table.setRowCount(0)
        self.raw_view.clear()
        self.tabs.setTabText(1, _("Headers"))
        self.tabs.setTabText(2, _("Cookies"))

    def _copy_body(self):
        text = self.body_view.toPlainText()
        if text:
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            self.copy_btn.setText(_("Copied!"))
            self.copy_btn.setIcon(breeze_icon("dialog-ok-apply"))
            QTimer.singleShot(1500, self._reset_copy_btn)

    def _reset_copy_btn(self):
        self.copy_btn.setText(_("Copy"))
        self.copy_btn.setIcon(breeze_icon("edit-copy"))

    def _toggle_wrap(self, checked: bool):
        mode = QPlainTextEdit.LineWrapMode.WidgetWidth if checked else QPlainTextEdit.LineWrapMode.NoWrap
        self.body_view.setLineWrapMode(mode)

    def _on_search_text_changed(self, text: str):
        if text:
            self._find_next()

    def _find_next(self):
        query = self.search_edit.text()
        if not query:
            return
        flags = QTextDocument.FindFlag(0)
        found = self.body_view.find(query, flags)
        if not found:
            cursor = self.body_view.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.body_view.setTextCursor(cursor)
            self.body_view.find(query, flags)

    def _find_prev(self):
        query = self.search_edit.text()
        if not query:
            return
        flags = QTextDocument.FindFlag.FindBackward
        found = self.body_view.find(query, flags)
        if not found:
            cursor = self.body_view.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.body_view.setTextCursor(cursor)
            self.body_view.find(query, flags)
