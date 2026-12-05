"""
Sidebar with Collections, Requests Tree, Filter and Bruno-like Badges.
"""
import uuid
from typing import List, Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QLineEdit, QPushButton, QMenu, QInputDialog, QMessageBox, QFileDialog,
    QLabel, QStyledItemDelegate, QStyle
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QIcon, QPainter, QColor, QFont, QPen

from core.i18n import _
from core.models import CollectionFolder, RequestItem
from ui.theme import get_method_color, breeze_icon, create_tool_button

class RequestItemDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index):
        item_type = index.data(Qt.ItemDataRole.UserRole + 1)
        if item_type == "request":
            painter.save()
            # Draw standard background if selected
            self.initStyleOption(option, index)
            style = option.widget.style() if option.widget else None
            if style:
                style.drawPrimitive(style.PrimitiveElement.PE_PanelItemViewItem, option, painter, option.widget)

            rect = option.rect
            method = index.data(Qt.ItemDataRole.UserRole + 2) or "GET"
            name = index.data(Qt.ItemDataRole.DisplayRole) or ""

            # Draw Method Badge
            badge_width = 46
            badge_rect = rect.adjusted(4, 3, -rect.width() + badge_width + 4, -3)

            bg_color = QColor(get_method_color(method))
            painter.setBrush(bg_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(badge_rect, 2, 2)

            # Draw Method Text
            painter.setPen(QColor("#ffffff"))
            badge_font = QFont(option.font)
            badge_font.setPointSize(max(7, option.font.pointSize() - 2))
            badge_font.setBold(True)
            painter.setFont(badge_font)
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, method)

            # Draw Request Name Text
            text_rect = rect.adjusted(badge_width + 10, 0, -4, 0)
            text_color = option.palette.text().color()
            if option.state & QStyle.StateFlag.State_Selected:
                text_color = option.palette.highlightedText().color()
            painter.setPen(text_color)
            painter.setFont(option.font)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)

            painter.restore()
        else:
            super().paint(painter, option, index)

class Sidebar(QWidget):
    request_selected = pyqtSignal(object)  # RequestItem
    collections_changed = pyqtSignal()
    import_requested = pyqtSignal()
    export_folder_requested = pyqtSignal(object)  # CollectionFolder

    def __init__(self, parent=None):
        super().__init__(parent)
        self.collections: List[CollectionFolder] = []
        self._rebuilding_tree = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Header bar
        header_layout = QHBoxLayout()
        title_label = QLabel(_("Collections"))
        title_font = title_label.font()
        title_font.setBold(True)
        title_label.setFont(title_font)
        header_layout.addWidget(title_label)

        header_layout.addStretch()

        self.new_folder_btn = create_tool_button(
            "folder-new", _("Create New Collection"), fallback_icon="list-add"
        )
        self.new_folder_btn.clicked.connect(self._create_folder)
        header_layout.addWidget(self.new_folder_btn)

        self.new_req_btn = create_tool_button(
            "document-new", _("Create New Request"), fallback_icon="list-add"
        )
        self.new_req_btn.clicked.connect(self._create_request)
        header_layout.addWidget(self.new_req_btn)

        layout.addLayout(header_layout)

        # Search / Filter
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(_("Filter requests…"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.addAction(
            breeze_icon("edit-find"), QLineEdit.ActionPosition.LeadingPosition
        )
        self.filter_edit.textChanged.connect(self._filter_tree)
        layout.addWidget(self.filter_edit)

        # Tree Widget
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setItemDelegate(RequestItemDelegate(self.tree))
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.currentItemChanged.connect(self._on_current_item_changed)
        self.tree.setIndentation(16)
        self.tree.setAnimated(True)

        layout.addWidget(self.tree)

    def set_collections(self, collections: List[CollectionFolder]):
        self.collections = collections
        self.refresh_tree()

    def refresh_tree(self):
        """Rebuild the tree, keeping which folders are collapsed and the current request."""
        collapsed = set()
        current = self.tree.currentItem()
        current_obj = current.data(0, Qt.ItemDataRole.UserRole) if current else None

        def remember(item: QTreeWidgetItem):
            if item.data(0, Qt.ItemDataRole.UserRole + 1) == "folder" and not item.isExpanded():
                collapsed.add(id(item.data(0, Qt.ItemDataRole.UserRole)))
            for i in range(item.childCount()):
                remember(item.child(i))

        def expand(item: QTreeWidgetItem):
            if item.data(0, Qt.ItemDataRole.UserRole + 1) == "folder":
                item.setExpanded(id(item.data(0, Qt.ItemDataRole.UserRole)) not in collapsed)
            for i in range(item.childCount()):
                expand(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            remember(self.tree.topLevelItem(i))

        self._rebuilding_tree = True
        try:
            self.tree.clear()
            for folder in self.collections:
                folder_item = self._build_folder_item(folder)
                self.tree.addTopLevelItem(folder_item)
                expand(folder_item)
        finally:
            self._rebuilding_tree = False
        if isinstance(current_obj, RequestItem):
            self.select_request(current_obj)

    def _find_request_tree_item(self, req: RequestItem) -> Optional[QTreeWidgetItem]:
        def _visit(item: QTreeWidgetItem) -> Optional[QTreeWidgetItem]:
            if item.data(0, Qt.ItemDataRole.UserRole) is req:
                return item
            for i in range(item.childCount()):
                found = _visit(item.child(i))
                if found is not None:
                    return found
            return None

        for i in range(self.tree.topLevelItemCount()):
            found = _visit(self.tree.topLevelItem(i))
            if found is not None:
                return found
        return None

    def update_request_item(self, req: RequestItem):
        tree_item = self._find_request_tree_item(req)
        if not tree_item:
            return
        method = req.method.upper()
        changed = False
        if tree_item.text(0) != req.name:
            tree_item.setText(0, req.name)
            changed = True
        if tree_item.data(0, Qt.ItemDataRole.UserRole + 2) != method:
            tree_item.setData(0, Qt.ItemDataRole.UserRole + 2, method)
            changed = True
        if changed:
            self.tree.viewport().update()

    def select_request(self, req: RequestItem):
        tree_item = self._find_request_tree_item(req)
        if tree_item:
            self._rebuilding_tree = True
            try:
                self.tree.setCurrentItem(tree_item)
                self.tree.scrollToItem(tree_item)
            finally:
                self._rebuilding_tree = False

    def _build_folder_item(self, folder: CollectionFolder) -> QTreeWidgetItem:
        item = QTreeWidgetItem()
        item.setText(0, folder.name)
        item.setIcon(0, QIcon.fromTheme("folder"))
        item.setData(0, Qt.ItemDataRole.UserRole, folder)
        item.setData(0, Qt.ItemDataRole.UserRole + 1, "folder")

        for child in folder.items:
            if isinstance(child, CollectionFolder):
                item.addChild(self._build_folder_item(child))
            elif isinstance(child, RequestItem):
                req_item = QTreeWidgetItem()
                req_item.setText(0, child.name)
                req_item.setData(0, Qt.ItemDataRole.UserRole, child)
                req_item.setData(0, Qt.ItemDataRole.UserRole + 1, "request")
                req_item.setData(0, Qt.ItemDataRole.UserRole + 2, child.method.upper())
                item.addChild(req_item)
        return item

    def _on_item_clicked(self, tree_item: QTreeWidgetItem, column: int):
        data = tree_item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(data, RequestItem):
            self.request_selected.emit(data)

    def _on_current_item_changed(self, current: Optional[QTreeWidgetItem], previous: Optional[QTreeWidgetItem]):
        if self._rebuilding_tree or current is None:
            return
        data = current.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(data, RequestItem):
            self.request_selected.emit(data)

    def _filter_tree(self, query: str):
        query = query.strip().lower()

        def match_item(item: QTreeWidgetItem) -> bool:
            child_matched = False
            for i in range(item.childCount()):
                if match_item(item.child(i)):
                    child_matched = True

            text = item.text(0).lower()
            method = (item.data(0, Qt.ItemDataRole.UserRole + 2) or "").lower()
            current_matched = (query in text) or (query in method)

            visible = current_matched or child_matched
            item.setHidden(not visible)
            if visible and query:
                item.setExpanded(True)
            return visible

        for i in range(self.tree.topLevelItemCount()):
            match_item(self.tree.topLevelItem(i))

    def _show_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        menu = QMenu(self)

        if not item:
            menu.addAction(breeze_icon("folder-new"), _("New Collection"), self._create_folder)
            menu.addAction(QIcon.fromTheme("document-import"), _("Import Collection…"), self.import_requested.emit)
            menu.exec(self.tree.viewport().mapToGlobal(pos))
            return

        data = item.data(0, Qt.ItemDataRole.UserRole)
        item_type = item.data(0, Qt.ItemDataRole.UserRole + 1)

        if item_type == "folder":
            menu.addAction(QIcon.fromTheme("document-new"), _("New Request in This Collection"), lambda: self._create_request_in_folder(data))
            menu.addAction(QIcon.fromTheme("document-export"), _("Export Collection…"), lambda: self.export_folder_requested.emit(data))
            menu.addAction(QIcon.fromTheme("edit-rename"), _("Rename Collection"), lambda: self._rename_item(data, item))
            menu.addSeparator()
            menu.addAction(QIcon.fromTheme("edit-delete"), _("Delete Collection"), lambda: self._delete_folder(data))
        elif item_type == "request":
            menu.addAction(QIcon.fromTheme("edit-copy"), _("Duplicate Request"), lambda: self._duplicate_request(data))
            menu.addAction(QIcon.fromTheme("edit-rename"), _("Rename Request"), lambda: self._rename_item(data, item))
            menu.addSeparator()
            menu.addAction(QIcon.fromTheme("edit-delete"), _("Delete Request"), lambda: self._delete_request(data))

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _create_folder(self):
        name, ok = QInputDialog.getText(self, _("New Collection"), _("Collection name:"))
        if ok and name.strip():
            new_folder = CollectionFolder(name=name.strip())
            self.collections.append(new_folder)
            self.refresh_tree()
            self.collections_changed.emit()

    def _create_request(self):
        if not self.collections:
            self._create_folder()
            if not self.collections:
                return

        target_folder = self.collections[0]
        self._create_request_in_folder(target_folder)

    def _create_request_in_folder(self, folder: CollectionFolder):
        name, ok = QInputDialog.getText(self, _("New Request"), _("Request name:"), text=_("New Request"))
        if ok and name.strip():
            new_req = RequestItem(name=name.strip(), method="GET", url="https://httpbin.org/get")
            folder.items.append(new_req)
            self.refresh_tree()
            self.collections_changed.emit()
            self.request_selected.emit(new_req)

    def _rename_item(self, data_obj, tree_item):
        name, ok = QInputDialog.getText(self, _("Rename"), _("New name:"), text=data_obj.name)
        if ok and name.strip():
            data_obj.name = name.strip()
            tree_item.setText(0, data_obj.name)
            self.collections_changed.emit()

    def _parent_list(self, obj) -> Optional[list]:
        """Return the list (top level or a folder's items) that holds obj, at any depth."""
        def visit(items: list) -> Optional[list]:
            for child in items:
                if child is obj:
                    return items
                if isinstance(child, CollectionFolder):
                    found = visit(child.items)
                    if found is not None:
                        return found
            return None
        return visit(self.collections)

    def _duplicate_request(self, req: RequestItem):
        parent = self._parent_list(req)
        if parent is None:
            return
        dup_req = RequestItem.from_dict(req.to_dict())
        dup_req.id = str(uuid.uuid4())
        dup_req.name = _("{name} (Copy)").format(name=req.name)
        parent.insert(parent.index(req) + 1, dup_req)
        self.refresh_tree()
        self.collections_changed.emit()
        self.request_selected.emit(dup_req)

    def _delete_request(self, req: RequestItem):
        confirm = QMessageBox.question(
            self, _("Confirm Deletion"),
            _("Delete the request \"{name}\"?").format(name=req.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            parent = self._parent_list(req)
            if parent is not None:
                parent.remove(req)
                self.refresh_tree()
                self.collections_changed.emit()

    def _delete_folder(self, folder: CollectionFolder):
        confirm = QMessageBox.question(
            self, _("Confirm Deletion"),
            _("Delete the collection \"{name}\" and all of its requests?").format(name=folder.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            parent = self._parent_list(folder)
            if parent is not None:
                parent.remove(folder)
                self.refresh_tree()
                self.collections_changed.emit()
