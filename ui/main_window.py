"""
Main Window for KRest.
"""
import html
import os
import json
from PySide6.QtWidgets import (
    QMainWindow, QSplitter, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QPushButton, QLabel, QFileDialog, QMessageBox,
    QToolBar, QStatusBar
)
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QIcon, QAction

from core import __version__
from core.i18n import _
from core.models import CollectionFolder, RequestItem, Environment, ResponseData
from core.storage import StorageManager
from core.env_engine import EnvironmentEngine
from core.http_engine import HttpWorker
from core.portability import (
    import_from_file,
    export_bruno_zip,
    export_bruno_yaml,
    export_postman_json,
    export_openapi,
)
from ui.sidebar import Sidebar
from ui.request_panel import RequestPanel
from ui.response_panel import ResponsePanel
from ui.env_dialog import EnvironmentDialog
from ui.theme import breeze_icon, create_tool_button

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(_("KRest — Native API Client for KDE Plasma"))
        self.resize(1320, 840)

        # State
        self.collections = StorageManager.load_collections()
        self.environments = StorageManager.load_environments()
        self.active_request: RequestItem = None
        self.active_worker: HttpWorker = None

        # Session data
        self.session = StorageManager.load_session()
        self.active_env_id = self.session.get("active_env_id", "")
        self.layout_mode = self.session.get("layout_mode", "horizontal")
        self._response_expanded = False
        self._saved_work_sizes = None
        self.env_engine = EnvironmentEngine(self.environments, self.active_env_id)

        self._init_ui()
        self._load_initial_request()

    def _init_ui(self):
        # 1. Central Splitters & Widgets First
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Sidebar
        self.sidebar = Sidebar()
        self.sidebar.set_collections(self.collections)
        self.sidebar.request_selected.connect(self._on_request_selected)
        self.sidebar.collections_changed.connect(self._save_all)
        self.sidebar.import_requested.connect(self._import_collection)
        self.sidebar.export_folder_requested.connect(self._export_single_collection)
        self.main_splitter.addWidget(self.sidebar)

        # Right: Request/Response Splitter (default: side-by-side for larger response viewer)
        orientation = (
            Qt.Orientation.Vertical
            if self.layout_mode == "vertical"
            else Qt.Orientation.Horizontal
        )
        self.work_splitter = QSplitter(orientation)

        self.request_panel = RequestPanel()
        self.request_panel.send_requested.connect(self._send_request)
        self.request_panel.cancel_requested.connect(self._cancel_request)
        self.request_panel.request_changed.connect(self._on_request_edited)
        self.work_splitter.addWidget(self.request_panel)

        self.response_panel = ResponsePanel()
        self.response_panel.expand_toggled.connect(self._on_response_expand_toggled)
        self.work_splitter.addWidget(self.response_panel)

        self._apply_default_work_sizes()
        self.main_splitter.addWidget(self.work_splitter)
        self.main_splitter.setSizes([230, 1090])

        self.setCentralWidget(self.main_splitter)

        # 2. Menu Bar & Actions
        menubar = self.menuBar()

        # File
        file_menu = menubar.addMenu(_("&File"))
        
        new_req_act = QAction(QIcon.fromTheme("document-new"), _("&New Request"), self)
        new_req_act.setShortcut("Ctrl+N")
        new_req_act.triggered.connect(self.sidebar._create_request)
        file_menu.addAction(new_req_act)

        new_coll_act = QAction(QIcon.fromTheme("folder-new"), _("New &Collection"), self)
        new_coll_act.setShortcut("Ctrl+Shift+N")
        new_coll_act.triggered.connect(self.sidebar._create_folder)
        file_menu.addAction(new_coll_act)

        file_menu.addSeparator()

        import_act = QAction(QIcon.fromTheme("document-import"), _("&Import Collection (Bruno, Postman, OpenAPI, JSON)…"), self)
        import_act.setShortcut("Ctrl+I")
        import_act.triggered.connect(self._import_collection)
        file_menu.addAction(import_act)

        export_act = QAction(QIcon.fromTheme("document-export"), _("&Export Collections…"), self)
        export_act.setShortcut("Ctrl+Shift+E")
        export_act.triggered.connect(self._export_collections)
        file_menu.addAction(export_act)

        file_menu.addSeparator()

        save_act = QAction(QIcon.fromTheme("document-save"), _("&Save All"), self)
        save_act.setShortcut("Ctrl+S")
        save_act.triggered.connect(self._save_all)
        file_menu.addAction(save_act)

        quit_act = QAction(QIcon.fromTheme("application-exit"), _("&Quit"), self)
        quit_act.setShortcut("Ctrl+Q")
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        # View menu
        view_menu = menubar.addMenu(_("&View"))

        self.toggle_sidebar_act = QAction(breeze_icon("view-left-close"), _("Show/Hide &Collections"), self)
        self.toggle_sidebar_act.setCheckable(True)
        self.toggle_sidebar_act.setChecked(True)
        self.toggle_sidebar_act.setShortcut("Ctrl+B")
        self.toggle_sidebar_act.triggered.connect(self._toggle_sidebar)
        view_menu.addAction(self.toggle_sidebar_act)

        self.toggle_layout_act = QAction(self._layout_icon(), self._layout_label(), self)
        self.toggle_layout_act.setShortcut("Ctrl+L")
        self.toggle_layout_act.triggered.connect(self._toggle_layout_mode)
        view_menu.addAction(self.toggle_layout_act)

        self.expand_resp_act = QAction(breeze_icon("view-fullscreen"), _("&Expand HTTP Response"), self)
        self.expand_resp_act.setCheckable(True)
        self.expand_resp_act.setShortcut("Ctrl+Shift+R")
        self.expand_resp_act.triggered.connect(self._on_response_expand_toggled)
        view_menu.addAction(self.expand_resp_act)

        # Environments menu
        env_menu = menubar.addMenu(_("E&nvironments"))
        manage_env_act = QAction(breeze_icon("configure", "preferences-other"), _("&Manage Environments…"), self)
        manage_env_act.setShortcut("Ctrl+E")
        manage_env_act.triggered.connect(self._open_env_dialog)
        env_menu.addAction(manage_env_act)

        # Help menu
        help_menu = menubar.addMenu(_("&Help"))
        about_act = QAction(breeze_icon("help-about"), _("&About KRest"), self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

        # 3. Main Toolbar
        toolbar = QToolBar(_("Main Toolbar"), self)
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(18, 18))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(toolbar)

        toolbar.addAction(new_req_act)
        toolbar.addAction(new_coll_act)
        toolbar.addSeparator()

        # Environment Selector in Toolbar
        toolbar.addWidget(QLabel(" " + _("Environment:") + " "))
        self.env_combo = QComboBox()
        self.env_combo.setMinimumWidth(180)
        self.env_combo.currentIndexChanged.connect(self._on_env_combo_changed)
        toolbar.addWidget(self.env_combo)

        env_manage_btn = create_tool_button(
            "configure",
            _("Configure Environments and Variables (Ctrl+E)"),
            fallback_icon="settings-configure",
            size=28,
            icon_size=18,
        )
        env_manage_btn.clicked.connect(self._open_env_dialog)
        toolbar.addWidget(env_manage_btn)

        toolbar.addSeparator()
        toolbar.addAction(self.toggle_sidebar_act)
        toolbar.addAction(self.toggle_layout_act)
        toolbar.addSeparator()
        toolbar.addAction(save_act)

        # 4. Status Bar
        self.statusBar().showMessage(_("Ready"))

        self._refresh_env_combo()

    def _refresh_env_combo(self):
        self.env_combo.blockSignals(True)
        self.env_combo.clear()
        self.env_combo.addItem(
            breeze_icon("network-disconnect"), _("No Environment"), ""
        )

        env_icon = breeze_icon("globe", "applications-internet")
        selected_idx = 0
        for i, env in enumerate(self.environments):
            self.env_combo.addItem(env_icon, env.name, env.id)
            if env.id == self.active_env_id:
                selected_idx = i + 1

        self.env_combo.setCurrentIndex(selected_idx)
        self.env_combo.blockSignals(False)

        self.env_engine = EnvironmentEngine(self.environments, self.active_env_id)

    def _layout_icon(self) -> QIcon:
        if self.layout_mode == "vertical":
            return breeze_icon("view-split-left-right")
        return breeze_icon("view-split-top-bottom")

    def _layout_label(self) -> str:
        if self.layout_mode == "vertical":
            return _("Layout: Side by Side")
        return _("Layout: Stacked")

    def _apply_default_work_sizes(self):
        if self.work_splitter.orientation() == Qt.Orientation.Horizontal:
            self.work_splitter.setSizes([470, 620])
        else:
            self.work_splitter.setSizes([280, 500])

    def _toggle_sidebar(self, visible: bool):
        self.sidebar.setVisible(visible)

    def _toggle_layout_mode(self):
        if self._response_expanded:
            self._on_response_expand_toggled(False)

        if self.layout_mode == "horizontal":
            self.layout_mode = "vertical"
            self.work_splitter.setOrientation(Qt.Orientation.Vertical)
        else:
            self.layout_mode = "horizontal"
            self.work_splitter.setOrientation(Qt.Orientation.Horizontal)

        self._apply_default_work_sizes()
        self.toggle_layout_act.setIcon(self._layout_icon())
        self.toggle_layout_act.setText(self._layout_label())
        self.statusBar().showMessage(
            _("Layout changed to side by side")
            if self.layout_mode == "horizontal"
            else _("Layout changed to stacked"),
            2500,
        )

    def _on_response_expand_toggled(self, expanded: bool):
        self._response_expanded = expanded
        self.response_panel.set_expanded_state(expanded)
        self.expand_resp_act.blockSignals(True)
        self.expand_resp_act.setChecked(expanded)
        self.expand_resp_act.blockSignals(False)

        if expanded:
            self._saved_work_sizes = self.work_splitter.sizes()
            self.request_panel.setVisible(False)
        else:
            self.request_panel.setVisible(True)
            if self._saved_work_sizes:
                self.work_splitter.setSizes(self._saved_work_sizes)
            else:
                self._apply_default_work_sizes()

    def _on_env_combo_changed(self, idx: int):
        self.active_env_id = self.env_combo.currentData() or ""
        self.env_engine = EnvironmentEngine(self.environments, self.active_env_id)
        self.statusBar().showMessage(_("Active environment: {name}").format(name=self.env_combo.currentText()), 3000)

    def _open_env_dialog(self):
        dialog = EnvironmentDialog(self.environments, self.active_env_id, self)
        if dialog.exec():
            StorageManager.save_environments(self.environments)
            self._refresh_env_combo()
            self.statusBar().showMessage(_("Environments updated"), 3000)

    def _load_initial_request(self):
        if self.collections and self.collections[0].items:
            first_item = self.collections[0].items[0]
            if isinstance(first_item, RequestItem):
                self._on_request_selected(first_item)

    def _on_request_selected(self, req: RequestItem):
        if self.active_request is req:
            return
        if self.active_request:
            self.request_panel.update_request_item(self.active_request)

        self.active_request = req
        self.request_panel.load_request(req)
        self.sidebar.select_request(req)
        self.statusBar().showMessage(_("Request: {name}").format(name=req.name), 2000)

    def _on_request_edited(self):
        if self.active_request:
            self.request_panel.update_request_item(self.active_request)
            self.sidebar.update_request_item(self.active_request)

    def _send_request(self):
        if not self.active_request:
            self.statusBar().showMessage(_("No active request to send"), 3000)
            return

        # Ensure request data is up to date
        self.request_panel.update_request_item(self.active_request)
        self.sidebar.refresh_tree()

        # Update UI to loading
        self.request_panel.set_loading(True)
        self.response_panel.set_loading()
        self.statusBar().showMessage(_("Sending HTTP request…"))

        timeout = self.request_panel.timeout_spin.value()
        verify_ssl = self.request_panel.ssl_check.isChecked()

        self.active_worker = HttpWorker(
            self.active_request,
            self.env_engine,
            timeout=timeout,
            verify_ssl=verify_ssl
        )
        self.active_worker.finished.connect(self._on_http_finished)
        self.active_worker.error.connect(self._on_http_error)
        self.active_worker.start()

    def _cancel_request(self):
        if self.active_worker and self.active_worker.isRunning():
            self.active_worker.abort()
            self.request_panel.set_loading(False)
            self.response_panel.show_error(_("Request cancelled by the user."))
            self.statusBar().showMessage(_("Request cancelled"), 3000)

    def _on_http_finished(self, resp: ResponseData):
        self.request_panel.set_loading(False)
        self.response_panel.display_response(resp)
        self.statusBar().showMessage(_("Response received: {status} ({ms} ms)").format(status=resp.status_code, ms=f"{resp.elapsed_ms:.0f}"), 4000)

    def _on_http_error(self, err_msg: str):
        self.request_panel.set_loading(False)
        self.response_panel.show_error(err_msg)
        self.statusBar().showMessage(_("The request failed"), 4000)

    def _save_all(self):
        if self.active_request:
            self.request_panel.update_request_item(self.active_request)
        StorageManager.save_collections(self.collections)
        StorageManager.save_environments(self.environments)
        StorageManager.save_session({
            "active_env_id": self.active_env_id,
            "layout_mode": self.layout_mode,
        })
        self.statusBar().showMessage(_("All changes saved"), 2500)

    def _export_collections(self):
        self._export_target_collections(self.collections, "krest-collections")

    def _export_single_collection(self, folder: CollectionFolder):
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in folder.name).strip("_") or "collection"
        self._export_target_collections([folder], safe_name)

    def _export_target_collections(self, collections, default_stem: str):
        if not collections:
            QMessageBox.warning(self, _("Nothing to Export"), _("There are no collections to export."))
            return

        self._save_all()
        formats = [
            ("bruno_zip", "Bruno ZIP (*.zip)"),
            ("bruno_yaml", "Bruno / OpenCollection YAML (*.yaml)"),
            ("postman", "Postman Collection v2.1 (*.json)"),
            ("openapi_yaml", "OpenAPI 3.0 YAML (*.yaml)"),
            ("openapi_json", "OpenAPI 3.0 JSON (*.json)"),
            ("krest", "KRest JSON (*.json)"),
        ]
        file_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            _("Export Collections"),
            os.path.expanduser(f"~/{default_stem}"),
            ";;".join(label for _key, label in formats),
        )
        if not file_path:
            return
        fmt = next((key for key, label in formats if label == selected_filter), "krest")

        try:
            if fmt == "bruno_zip":
                if not file_path.lower().endswith(".zip"):
                    file_path += ".zip"
                export_bruno_zip(collections, file_path, environments=self.environments)
            elif fmt == "bruno_yaml":
                if not file_path.lower().endswith((".yaml", ".yml")):
                    file_path += ".yaml"
                content = export_bruno_yaml(collections)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
            elif fmt == "postman":
                if not file_path.lower().endswith(".json"):
                    file_path += ".json"
                content = export_postman_json(collections)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
            elif fmt == "openapi_yaml":
                if not file_path.lower().endswith((".yaml", ".yml")):
                    file_path += ".yaml"
                content = export_openapi(collections, as_yaml=True)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
            elif fmt == "openapi_json":
                if not file_path.lower().endswith(".json"):
                    file_path += ".json"
                content = export_openapi(collections, as_yaml=False)
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)
            else:
                if not file_path.lower().endswith(".json"):
                    file_path += ".json"
                data = [c.to_dict() for c in collections]
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)

            QMessageBox.information(
                self,
                _("Export Complete"),
                _("Exported as {format} to:\n{path}").format(format=selected_filter.split(" (")[0], path=file_path),
            )
        except Exception as e:
            QMessageBox.critical(self, _("Export Failed"), _("Could not save the file:\n{details}").format(details=str(e)))

    def _import_collection(self):
        filters = ";;".join([
            _("All supported formats") + " (*.json *.yaml *.yml *.zip *.bru)",
            "Bruno ZIP (*.zip)",
            "Bruno / OpenCollection YAML (*.yaml *.yml)",
            "Postman Collection (*.json)",
            "OpenAPI Spec (*.json *.yaml *.yml)",
            "KRest JSON (*.json)",
            _("Bruno request") + " (*.bru)",
        ])
        file_path, _selected = QFileDialog.getOpenFileName(
            self,
            _("Import Collection / API"),
            os.path.expanduser("~"),
            filters,
        )
        if not file_path:
            return

        try:
            result = import_from_file(file_path)
            if not result.collections:
                raise ValueError(_("No collections or requests were found in the file."))

            self.collections.extend(result.collections)
            if result.environments:
                self.environments.extend(result.environments)
                self._refresh_env_combo()

            self.sidebar.refresh_tree()
            self._save_all()

            lines = [
                _("Detected format: {format}").format(format=result.format_label),
                _("Collections imported: {count}").format(count=len(result.collections)),
            ]
            if result.environments:
                lines.append(_("Environments imported: {count}").format(count=len(result.environments)))
            QMessageBox.information(self, _("Import Complete"), "\n".join(lines))
        except Exception as e:
            QMessageBox.critical(self, _("Import Failed"), _("The file is invalid or not supported:\n{details}").format(details=str(e)))

    def _show_about(self):
        features = [
            _("Follows your Plasma theme (Breeze Light / Dark), icons and fonts"),
            _("Collections, folders and requests"),
            _("Environment variables with {{variable}} syntax"),
            _("Import and export: Bruno, Postman, OpenAPI and KRest JSON"),
            _("JSON editor with formatting and validation"),
            _("Non-blocking requests with time and size metrics"),
        ]
        items = "".join(f"<li>{html.escape(f)}</li>" for f in features)
        QMessageBox.about(
            self, _("About KRest"),
            f"<h3>KRest {__version__}</h3>"
            f"<p>{html.escape(_('Native HTTP/REST API client for KDE Plasma.'))}</p>"
            f"<ul>{items}</ul>"
            f"<p>{html.escape(_('Inspired by Bruno. KRest is an independent project, not affiliated with or endorsed by Bruno.'))}</p>"
            f"<p>{html.escape(_('Copyright © 2026 MarleyS439. Free to use; see the LICENSE file.'))}<br>"
            '<a href="https://github.com/MarleyS439/krest">github.com/MarleyS439/krest</a></p>'
        )

    def closeEvent(self, event):
        self._save_all()
        super().closeEvent(event)
