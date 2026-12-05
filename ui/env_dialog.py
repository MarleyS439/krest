"""
Environment and Variables Management Dialog for KRest.
"""
from typing import List
from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QInputDialog, QMessageBox, QSplitter
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from core.i18n import _
from core.models import Environment, KeyValueItem
from ui.key_value_table import KeyValueTable
from ui.theme import breeze_icon, create_tool_button

class EnvironmentDialog(QDialog):
    def __init__(self, environments: List[Environment], active_env_id: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Manage Environments and Variables"))
        self.resize(720, 480)
        self.environments = environments
        self.active_env_id = active_env_id
        self._current_env: Environment = None

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Environments list
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 4, 0)

        left_header = QHBoxLayout()
        left_header.addWidget(QLabel(_("Environments:")))
        left_header.addStretch()

        self.add_env_btn = create_tool_button("list-add", _("Add New Environment"))
        self.add_env_btn.clicked.connect(self._add_environment)
        left_header.addWidget(self.add_env_btn)

        self.del_env_btn = create_tool_button("list-remove", _("Delete Selected Environment"))
        self.del_env_btn.clicked.connect(self._del_environment)
        left_header.addWidget(self.del_env_btn)

        left_layout.addLayout(left_header)

        self.env_list = QListWidget()
        self.env_list.currentRowChanged.connect(self._on_env_selected)
        left_layout.addWidget(self.env_list)

        splitter.addWidget(left_widget)

        # Right: Variables table for selected environment
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 0, 0, 0)

        self.env_name_label = QLabel(_("Select an environment"))
        font = self.env_name_label.font()
        font.setBold(True)
        self.env_name_label.setFont(font)
        right_layout.addWidget(self.env_name_label)

        self.var_table = KeyValueTable(key_placeholder=_("Variable Name"), value_placeholder=_("Value"), add_label=_("Add Variable"))
        self.var_table.data_changed.connect(self._save_current_vars)
        right_layout.addWidget(self.var_table)

        splitter.addWidget(right_widget)
        splitter.setSizes([220, 500])

        main_layout.addWidget(splitter)

        # Bottom Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch()

        close_btn = QPushButton(_("Save and Close"))
        close_btn.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        close_btn.clicked.connect(self.accept)
        btn_box.addWidget(close_btn)

        main_layout.addLayout(btn_box)

        self._populate_list()

    def _populate_list(self):
        self.env_list.clear()
        env_icon = breeze_icon("globe", "applications-internet")
        for env in self.environments:
            item = QListWidgetItem(env_icon, env.name)
            item.setData(Qt.ItemDataRole.UserRole, env)
            self.env_list.addItem(item)

        if self.environments:
            self.env_list.setCurrentRow(0)

    def _on_env_selected(self, row: int):
        if row < 0 or row >= len(self.environments):
            self._current_env = None
            self.env_name_label.setText(_("No environment selected"))
            self.var_table.set_items([])
            return

        self._current_env = self.environments[row]
        self.env_name_label.setText(_("Variables of: {name}").format(name=self._current_env.name))
        self.var_table.set_items(self._current_env.variables)

    def _save_current_vars(self):
        if self._current_env:
            self._current_env.variables = self.var_table.get_items()

    def _add_environment(self):
        name, ok = QInputDialog.getText(self, _("New Environment"), _("Environment name:"))
        if ok and name.strip():
            new_env = Environment(name=name.strip())
            self.environments.append(new_env)
            self._populate_list()
            self.env_list.setCurrentRow(len(self.environments) - 1)

    def _del_environment(self):
        row = self.env_list.currentRow()
        if row < 0:
            return
        env_to_del = self.environments[row]
        confirm = QMessageBox.question(
            self, _("Confirm"),
            _("Remove the environment \"{name}\"?").format(name=env_to_del.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.environments.pop(row)
            self._populate_list()
