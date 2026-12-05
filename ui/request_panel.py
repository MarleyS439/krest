"""
Request Editor Panel with Method, URL, Params, Headers, Body, and Auth.
"""
import json
import urllib.parse
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit, QPushButton,
    QTabWidget, QRadioButton, QButtonGroup, QPlainTextEdit, QLabel,
    QSpinBox, QCheckBox, QMenu, QFormLayout, QFrame
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QIcon, QFont

from core.i18n import _
from core.models import RequestItem, KeyValueItem
from core.highlighter import JsonSyntaxHighlighter
from ui.key_value_table import KeyValueTable
from ui.theme import get_method_color, breeze_icon

class RequestPanel(QWidget):
    send_requested = pyqtSignal()
    cancel_requested = pyqtSignal()
    request_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_item: RequestItem = RequestItem()
        self._syncing_url_params = False
        self._loading_request = False

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        # 1. Top Bar: Method + URL + Send Button
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)

        self.method_combo = QComboBox()
        self.method_combo.addItems(["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
        self.method_combo.setFixedWidth(100)
        self.method_combo.currentTextChanged.connect(self._on_method_changed)
        top_bar.addWidget(self.method_combo)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText(_("https://api.example.com/v1/resource or {{baseUrl}}/resource"))
        self.url_edit.textChanged.connect(self._on_url_text_changed)
        self.url_edit.returnPressed.connect(self.send_requested.emit)
        top_bar.addWidget(self.url_edit, stretch=1)

        self.send_btn = QPushButton(_("Send"))
        self.send_btn.setIcon(breeze_icon("media-playback-start", "go-next"))
        self.send_btn.setFixedHeight(32)
        self.send_btn.clicked.connect(self.send_requested.emit)
        top_bar.addWidget(self.send_btn)

        self.cancel_btn = QPushButton(_("Cancel"))
        self.cancel_btn.setIcon(breeze_icon("process-stop", "dialog-cancel"))
        self.cancel_btn.setFixedHeight(32)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_requested.emit)
        top_bar.addWidget(self.cancel_btn)

        main_layout.addLayout(top_bar)

        # 2. Options line (Timeout, SSL)
        opts_bar = QHBoxLayout()
        opts_bar.setContentsMargins(2, 0, 2, 0)
        opts_bar.setSpacing(12)

        opts_bar.addWidget(QLabel(_("Timeout (s):")))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 300)
        self.timeout_spin.setValue(30)
        opts_bar.addWidget(self.timeout_spin)

        self.ssl_check = QCheckBox(_("Verify SSL"))
        self.ssl_check.setChecked(True)
        opts_bar.addWidget(self.ssl_check)

        opts_bar.addStretch()
        main_layout.addLayout(opts_bar)

        # 3. Main Request Tabs
        self.tabs = QTabWidget()

        # Tab: Query params
        self.params_table = KeyValueTable(key_placeholder=_("Parameter"), value_placeholder=_("Value"), add_label=_("Add Parameter"))
        self.params_table.data_changed.connect(self._on_params_table_changed)
        self.tabs.addTab(self.params_table, breeze_icon("document-properties"), _("Params"))

        # Tab: Headers
        headers_widget = QWidget()
        headers_layout = QVBoxLayout(headers_widget)
        headers_layout.setContentsMargins(0, 0, 0, 0)

        # Preset button for headers
        preset_bar = QHBoxLayout()
        preset_btn = QPushButton(_("Insert Preset…"))
        preset_btn.setIcon(breeze_icon("bookmarks", "favorite"))
        preset_menu = QMenu(self)
        preset_menu.addAction("JSON (Content-Type / Accept)", lambda: self._add_header_preset("json"))
        preset_menu.addAction("Bearer Token", lambda: self._add_header_preset("bearer"))
        preset_menu.addAction("Form URL-Encoded", lambda: self._add_header_preset("form"))
        preset_menu.addAction("CORS / *", lambda: self._add_header_preset("cors"))
        preset_btn.setMenu(preset_menu)
        preset_bar.addWidget(preset_btn)
        preset_bar.addStretch()
        headers_layout.addLayout(preset_bar)

        self.headers_table = KeyValueTable(key_placeholder=_("Header"), value_placeholder=_("Value"), add_label=_("Add Header"))
        self.headers_table.data_changed.connect(self._emit_request_changed)
        headers_layout.addWidget(self.headers_table)
        self.tabs.addTab(headers_widget, breeze_icon("view-list-details", "view-list-text"), _("Headers"))

        # Tab: Body
        body_widget = QWidget()
        body_layout = QVBoxLayout(body_widget)
        body_layout.setContentsMargins(0, 4, 0, 0)

        # Body type selectors
        body_type_bar = QHBoxLayout()
        self.body_type_group = QButtonGroup(self)
        self.rb_none = QRadioButton(_("None"))
        self.rb_json = QRadioButton("JSON")
        self.rb_form = QRadioButton(_("Form"))
        self.rb_raw = QRadioButton(_("Raw / Text"))
        self.rb_none.setChecked(True)

        for rb in (self.rb_none, self.rb_json, self.rb_form, self.rb_raw):
            self.body_type_group.addButton(rb)
            body_type_bar.addWidget(rb)

        self.body_type_group.buttonToggled.connect(self._on_body_type_toggled)

        body_type_bar.addStretch()

        # Format JSON button
        self.beautify_btn = QPushButton(_("Format JSON"))
        self.beautify_btn.setIcon(breeze_icon("format-text-code", "code-context"))
        self.beautify_btn.clicked.connect(self._beautify_json)
        body_type_bar.addWidget(self.beautify_btn)

        body_layout.addLayout(body_type_bar)

        # Body Text Editor
        self.body_edit = QPlainTextEdit()
        mono_font = QFont("Monospace")
        mono_font.setStyleHint(QFont.StyleHint.Monospace)
        self.body_edit.setFont(mono_font)
        self.body_highlighter = JsonSyntaxHighlighter(self.body_edit.document())
        self.body_edit.textChanged.connect(self._on_body_text_changed)
        body_layout.addWidget(self.body_edit)

        # Validation status label
        self.body_status_label = QLabel()
        self.body_status_label.setStyleSheet("font-size: 11px; color: gray;")
        body_layout.addWidget(self.body_status_label)

        self.tabs.addTab(body_widget, breeze_icon("format-text-code", "document-edit"), _("Body"))

        # Tab: Auth
        auth_widget = QWidget()
        auth_layout = QVBoxLayout(auth_widget)
        auth_layout.setContentsMargins(10, 10, 10, 10)

        auth_top = QHBoxLayout()
        auth_top.addWidget(QLabel(_("Auth type:")))
        self.auth_type_combo = QComboBox()
        self.auth_type_combo.addItem(_("No Auth"), "none")
        self.auth_type_combo.addItem("Bearer Token", "bearer")
        self.auth_type_combo.addItem("Basic Auth", "basic")
        self.auth_type_combo.addItem("API Key", "apikey")
        self.auth_type_combo.currentIndexChanged.connect(self._on_auth_type_changed)
        auth_top.addWidget(self.auth_type_combo)
        auth_top.addStretch()
        auth_layout.addLayout(auth_top)

        # Container for auth forms
        self.auth_form_frame = QFrame()
        self.auth_form_layout = QFormLayout(self.auth_form_frame)

        # Bearer widgets
        self.bearer_token_edit = QLineEdit()
        self.bearer_token_edit.setPlaceholderText(_("e.g. eyJhbGciOiJIUzI1Ni… or {{token}}"))
        self.bearer_token_edit.textChanged.connect(self._emit_request_changed)

        # Basic Auth widgets
        self.basic_user_edit = QLineEdit()
        self.basic_user_edit.setPlaceholderText(_("Username"))
        self.basic_user_edit.textChanged.connect(self._emit_request_changed)
        self.basic_pass_edit = QLineEdit()
        self.basic_pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.basic_pass_edit.setPlaceholderText(_("Password"))
        self.basic_pass_edit.textChanged.connect(self._emit_request_changed)

        # API Key widgets
        self.apikey_name_edit = QLineEdit()
        self.apikey_name_edit.setPlaceholderText(_("e.g. X-API-Key"))
        self.apikey_name_edit.textChanged.connect(self._emit_request_changed)
        self.apikey_val_edit = QLineEdit()
        self.apikey_val_edit.setPlaceholderText(_("Key value"))
        self.apikey_val_edit.textChanged.connect(self._emit_request_changed)
        self.apikey_dest_combo = QComboBox()
        self.apikey_dest_combo.addItem(_("Header"), "header")
        self.apikey_dest_combo.addItem(_("Query parameter"), "query")
        self.apikey_dest_combo.currentIndexChanged.connect(self._emit_request_changed)

        auth_layout.addWidget(self.auth_form_frame)
        auth_layout.addStretch()

        self._refresh_auth_view()
        self.tabs.addTab(auth_widget, breeze_icon("security-high", "dialog-password"), _("Auth"))

        main_layout.addWidget(self.tabs, stretch=1)
        self._update_method_style(self.method_combo.currentText())

    def _emit_request_changed(self):
        if not self._loading_request:
            self.request_changed.emit()

    def _update_method_style(self, method: str):
        color = get_method_color(method)
        self.method_combo.setStyleSheet(f"""
            QComboBox {{
                font-weight: bold;
                color: {color};
            }}
        """)

    def _on_method_changed(self, method: str):
        self._update_method_style(method)
        self._emit_request_changed()

    def _on_url_text_changed(self, text: str):
        if self._syncing_url_params:
            return
        self._syncing_url_params = True
        try:
            parsed = urllib.parse.urlparse(text)
            if parsed.query:
                q_params = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
                items = [KeyValueItem(key=k, value=v, enabled=True) for k, v in q_params]
                self.params_table.set_items(items)
            else:
                self.params_table.set_items([])
        except Exception:
            pass
        finally:
            self._syncing_url_params = False
            self._emit_request_changed()

    def _on_params_table_changed(self):
        if self._syncing_url_params:
            return
        self._syncing_url_params = True
        try:
            items = self.params_table.get_items()
            raw_url = self.url_edit.text()
            parsed = urllib.parse.urlsplit(raw_url)

            enabled_pairs = [(it.key, it.value) for it in items if it.enabled and it.key]
            new_query = urllib.parse.urlencode(enabled_pairs)

            new_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, parsed.fragment))
            self.url_edit.setText(new_url)
        except Exception:
            pass
        finally:
            self._syncing_url_params = False
            self._emit_request_changed()

    def _update_body_ui_state(self):
        is_json = self.rb_json.isChecked()
        is_none = self.rb_none.isChecked()
        self.beautify_btn.setVisible(is_json)
        self.body_edit.setEnabled(not is_none)

    def _validate_body_json(self):
        if self.rb_json.isChecked():
            txt = self.body_edit.toPlainText().strip()
            if not txt:
                self.body_status_label.setText("")
            else:
                try:
                    json.loads(txt)
                    self.body_status_label.setText(_("✓ Valid JSON"))
                    self.body_status_label.setStyleSheet("font-size: 11px; color: #27ae60; font-weight: bold;")
                except Exception as e:
                    self.body_status_label.setText(_("⚠ JSON syntax error: {details}").format(details=str(e)))
                    self.body_status_label.setStyleSheet("font-size: 11px; color: #c0392b;")
        else:
            self.body_status_label.setText("")

    def _on_body_type_toggled(self):
        self._update_body_ui_state()
        self._validate_body_json()
        self._emit_request_changed()

    def _on_body_text_changed(self):
        self._validate_body_json()
        self._emit_request_changed()

    def _beautify_json(self):
        txt = self.body_edit.toPlainText().strip()
        if not txt:
            return
        try:
            parsed = json.loads(txt)
            formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
            self.body_edit.setPlainText(formatted)
        except Exception as e:
            self.body_status_label.setText(_("Could not format: {details}").format(details=str(e)))
            self.body_status_label.setStyleSheet("font-size: 11px; color: #c0392b;")

    def _add_header_preset(self, preset_type: str):
        if preset_type == "json":
            self.headers_table.add_row("Content-Type", "application/json", True)
            self.headers_table.add_row("Accept", "application/json", True)
        elif preset_type == "bearer":
            self.headers_table.add_row("Authorization", "Bearer {{token}}", True)
        elif preset_type == "form":
            self.headers_table.add_row("Content-Type", "application/x-www-form-urlencoded", True)
        elif preset_type == "cors":
            self.headers_table.add_row("Access-Control-Allow-Origin", "*", True)

    def _on_auth_type_changed(self):
        self._refresh_auth_view()
        self._emit_request_changed()

    def _refresh_auth_view(self):
        # Clear layout
        while self.auth_form_layout.count():
            item = self.auth_form_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)

        auth_choice = self.auth_type_combo.currentData()
        if auth_choice == "bearer":
            self.auth_form_layout.addRow(_("Token:"), self.bearer_token_edit)
        elif auth_choice == "basic":
            self.auth_form_layout.addRow(_("Username:"), self.basic_user_edit)
            self.auth_form_layout.addRow(_("Password:"), self.basic_pass_edit)
        elif auth_choice == "apikey":
            self.auth_form_layout.addRow(_("Key name:"), self.apikey_name_edit)
            self.auth_form_layout.addRow(_("Value:"), self.apikey_val_edit)
            self.auth_form_layout.addRow(_("Add to:"), self.apikey_dest_combo)

    def set_loading(self, is_loading: bool):
        self.send_btn.setVisible(not is_loading)
        self.cancel_btn.setVisible(is_loading)
        self.method_combo.setEnabled(not is_loading)
        self.url_edit.setEnabled(not is_loading)

    def load_request(self, item: RequestItem):
        self._loading_request = True
        try:
            self._current_item = item

            method = (item.method or "GET").upper()
            if self.method_combo.findText(method) >= 0:
                self.method_combo.setCurrentText(method)
            else:
                self.method_combo.setCurrentIndex(0)

            self._syncing_url_params = True
            try:
                self.url_edit.setText(item.url or "")
                self.url_edit.setCursorPosition(0)
                self.params_table.set_items(item.params or [])
            finally:
                self._syncing_url_params = False

            self.headers_table.set_items(item.headers or [])

            # Body
            body_type = item.body_type or "none"
            if body_type == "json":
                self.rb_json.setChecked(True)
            elif body_type == "form":
                self.rb_form.setChecked(True)
            elif body_type == "raw":
                self.rb_raw.setChecked(True)
            else:
                self.rb_none.setChecked(True)

            self.body_edit.setPlainText(item.body_content or "")
            self._update_body_ui_state()
            self._validate_body_json()

            # Auth
            self.bearer_token_edit.clear()
            self.basic_user_edit.clear()
            self.basic_pass_edit.clear()
            self.apikey_name_edit.clear()
            self.apikey_val_edit.clear()
            self.apikey_dest_combo.setCurrentIndex(0)

            auth_type = item.auth_type or "none"
            auth_data = item.auth_data or {}
            auth_index = self.auth_type_combo.findData(auth_type)
            self.auth_type_combo.setCurrentIndex(auth_index if auth_index >= 0 else 0)
            if auth_type == "bearer":
                self.bearer_token_edit.setText(auth_data.get("token", ""))
            elif auth_type == "basic":
                self.basic_user_edit.setText(auth_data.get("username", ""))
                self.basic_pass_edit.setText(auth_data.get("password", ""))
            elif auth_type == "apikey":
                self.apikey_name_edit.setText(auth_data.get("key", ""))
                self.apikey_val_edit.setText(auth_data.get("value", ""))
                dest = auth_data.get("send_to", "header")
                self.apikey_dest_combo.setCurrentIndex(0 if dest == "header" else 1)

            self._refresh_auth_view()
            self._update_method_style(self.method_combo.currentText())
        finally:
            self._loading_request = False

    def update_request_item(self, item: RequestItem) -> RequestItem:
        item.method = self.method_combo.currentText()
        item.url = self.url_edit.text()
        item.params = self.params_table.get_items()
        item.headers = self.headers_table.get_items()

        if self.rb_json.isChecked():
            item.body_type = "json"
        elif self.rb_form.isChecked():
            item.body_type = "form"
        elif self.rb_raw.isChecked():
            item.body_type = "raw"
        else:
            item.body_type = "none"

        item.body_content = self.body_edit.toPlainText()

        auth_choice = self.auth_type_combo.currentData()
        if auth_choice == "bearer":
            item.auth_type = "bearer"
            item.auth_data = {"token": self.bearer_token_edit.text()}
        elif auth_choice == "basic":
            item.auth_type = "basic"
            item.auth_data = {"username": self.basic_user_edit.text(), "password": self.basic_pass_edit.text()}
        elif auth_choice == "apikey":
            item.auth_type = "apikey"
            item.auth_data = {
                "key": self.apikey_name_edit.text(),
                "value": self.apikey_val_edit.text(),
                "send_to": "header" if self.apikey_dest_combo.currentIndex() == 0 else "query"
            }
        else:
            item.auth_type = "none"
            item.auth_data = {}

        return item
