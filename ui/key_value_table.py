"""
Reusable Key-Value Table Widget for Params and Headers with Enabled Checkbox.
"""
from typing import List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QCheckBox, QAbstractItemView
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QIcon
from core.i18n import _
from core.models import KeyValueItem
from ui.theme import breeze_icon, create_tool_button

class KeyValueTable(QWidget):
    data_changed = pyqtSignal()

    def __init__(self, key_placeholder=None, value_placeholder=None, add_label=None, parent=None):
        super().__init__(parent)
        key_placeholder = key_placeholder or _("Key")
        value_placeholder = value_placeholder or _("Value")
        self.key_placeholder = key_placeholder
        self.value_placeholder = value_placeholder

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(6)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([_("On"), key_placeholder, value_placeholder, ""])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        key_width = self.table.horizontalHeader().fontMetrics().horizontalAdvance(key_placeholder) + 32
        self.table.horizontalHeader().resizeSection(1, max(120, key_width))
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)

        layout.addWidget(self.table)

        # Bottom Buttons
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton(add_label or _("Add"))
        self.add_btn.setIcon(breeze_icon("list-add"))
        self.add_btn.clicked.connect(lambda: self.add_row("", "", True))

        self.clear_btn = QPushButton(_("Clear All"))
        self.clear_btn.setIcon(breeze_icon("edit-clear"))
        self.clear_btn.clicked.connect(self.clear_all)

        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)

        self.table.cellChanged.connect(self._on_cell_changed)
        self._block_signals = False

    def _on_cell_changed(self, row, col):
        if not self._block_signals:
            self.data_changed.emit()

    def _on_checkbox_changed(self):
        if not self._block_signals:
            self.data_changed.emit()

    def add_row(self, key="", value="", enabled=True, _emit=True):
        prev_block = self._block_signals
        self._block_signals = True
        try:
            row_idx = self.table.rowCount()
            self.table.insertRow(row_idx)

            # Checkbox for enabled
            chk = QCheckBox()
            chk.setChecked(enabled)
            chk.stateChanged.connect(self._on_checkbox_changed)
            chk_widget = QWidget()
            chk_layout = QHBoxLayout(chk_widget)
            chk_layout.addWidget(chk)
            chk_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk_layout.setContentsMargins(0, 0, 0, 0)
            self.table.setCellWidget(row_idx, 0, chk_widget)

            # Key item
            key_item = QTableWidgetItem(key)
            self.table.setItem(row_idx, 1, key_item)

            # Value item
            val_item = QTableWidgetItem(value)
            self.table.setItem(row_idx, 2, val_item)

            # Remove button
            del_btn = create_tool_button(
                "edit-delete", _("Remove this row"), fallback_icon="list-remove", size=24
            )
            del_btn.clicked.connect(lambda _, b=del_btn: self.remove_row_by_button(b))
            self.table.setCellWidget(row_idx, 3, del_btn)
        finally:
            self._block_signals = prev_block

        if _emit and not self._block_signals:
            self.data_changed.emit()

    def remove_row_by_button(self, btn):
        for r in range(self.table.rowCount()):
            if self.table.cellWidget(r, 3) == btn:
                self.table.removeRow(r)
                if not self._block_signals:
                    self.data_changed.emit()
                break

    def clear_all(self):
        self._block_signals = True
        try:
            self.table.setRowCount(0)
        finally:
            self._block_signals = False
        self.data_changed.emit()

    def set_items(self, items: List[KeyValueItem]):
        self._block_signals = True
        try:
            self.table.setRowCount(0)
            for item in items:
                self.add_row(item.key, item.value, item.enabled, _emit=False)
        finally:
            self._block_signals = False

    def get_items(self) -> List[KeyValueItem]:
        items = []
        for r in range(self.table.rowCount()):
            chk_widget = self.table.cellWidget(r, 0)
            enabled = True
            if chk_widget:
                chk = chk_widget.findChild(QCheckBox)
                if chk:
                    enabled = chk.isChecked()

            key_item = self.table.item(r, 1)
            val_item = self.table.item(r, 2)

            key = key_item.text() if key_item else ""
            val = val_item.text() if val_item else ""

            if key or val:
                items.append(KeyValueItem(key=key, value=val, enabled=enabled))
        return items
