"""Custom categories screen."""
from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLineEdit, QListWidget,
                               QListWidgetItem, QVBoxLayout, QWidget)

from .i18n import tr
from .widgets import button, confirm, label


class CategoriesPage(QWidget):
    def __init__(self, db, changed):
        super().__init__()
        self.setObjectName("page")
        self.db, self.changed = db, changed
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(label(tr("categories"), "heading"))

        row = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setMaxLength(60)
        self.name.setPlaceholderText(tr("new_category"))
        self.name.returnPressed.connect(self.add)
        row.addWidget(self.name, 1)
        row.addWidget(button(tr("add"), self.add, primary=True))
        layout.addLayout(row)

        self.error = label(name="error")
        layout.addWidget(self.error)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _: self.rename())
        self.list.itemSelectionChanged.connect(self.update_buttons)
        layout.addWidget(self.list, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        self.rename_button = button(tr("rename"), self.rename)
        self.delete_button = button(tr("delete"), self.delete)
        footer.addWidget(self.rename_button)
        footer.addWidget(self.delete_button)
        layout.addLayout(footer)

    def refresh(self, tasks):
        counts = Counter(t.category_id for t in tasks)
        self.list.clear()
        for cid, name in self.db.categories():
            n = counts[cid]
            item = QListWidgetItem(f"{name}  —  {tr('count_one') if n == 1 else tr('count_many', n=n)}")
            item.setData(Qt.UserRole, (cid, name))
            self.list.addItem(item)
        self.update_buttons()

    def selected(self):
        items = self.list.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def update_buttons(self):
        enabled = self.selected() is not None
        self.rename_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def save(self, name, category_id=None) -> bool:
        try:
            self.db.save_category(name, category_id)
        except ValueError as e:
            self.error.setText(str(e))
            return False
        self.error.setText("")
        self.changed()
        return True

    def add(self):
        if self.save(self.name.text()):
            self.name.clear()

    def rename(self):
        current = self.selected()
        if not current:
            return
        dialog = QInputDialog(self)
        dialog.setWindowTitle(tr("rename_category"))
        dialog.setLabelText(tr("new_name"))
        dialog.setTextValue(current[1])
        dialog.setOkButtonText(tr("save"))
        dialog.setCancelButtonText(tr("cancel"))
        if dialog.exec():
            self.save(dialog.textValue(), current[0])

    def delete(self):
        current = self.selected()
        if current and confirm(self, tr("delete_category"),
                               tr("delete_category_q", name=current[1])):
            self.db.delete_category(current[0])
            self.changed()
