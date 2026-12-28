"""Task management screen."""
from datetime import date

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from .db import (ALL, DONE, NO_CATEGORY, PENDING, PRIORITIES, Task, due_text, filter_tasks)
from .i18n import tr
from .task_dialog import TaskDialog
from .theme import color
from .widgets import button, cell, confirm, label, table


class TasksPage(QWidget):
    def __init__(self, db, changed, settings):
        super().__init__()
        self.setObjectName("page")
        self.db, self.changed, self.settings = db, changed, settings
        self.all, self.shown = [], []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(label(tr("tasks"), "heading"), 1)
        header.addWidget(button(tr("new_task"), self.new_task, primary=True))
        layout.addLayout(header)

        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("search"))
        self.search.setClearButtonEnabled(True)
        self.status = QComboBox()
        for text, value in ((tr("pending"), PENDING), (tr("done"), DONE), (tr("all"), ALL)):
            self.status.addItem(text, value)
        self.category = QComboBox()
        self.priority = QComboBox()
        self.priority.addItem(tr("all_priorities"), None)
        for value in PRIORITIES:
            self.priority.addItem(tr(f"priority_{value}"), value)
        filters = QHBoxLayout()
        filters.addWidget(self.search, 1)
        for combo in (self.status, self.category, self.priority):
            combo.setMinimumWidth(150)
            filters.addWidget(combo)
            combo.currentIndexChanged.connect(lambda _: self.apply_filters())
        self.search.textChanged.connect(lambda _: self.apply_filters())
        layout.addLayout(filters)

        self.table = table([tr(k) for k in ("completed_column", "title", "category", "priority", "due")], 1)
        self.table.itemChanged.connect(self.toggle_done)
        self.table.cellDoubleClicked.connect(lambda row, col: col and self.edit_task())
        self.table.itemSelectionChanged.connect(self.update_buttons)
        layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.count = label("", "muted")
        footer.addWidget(self.count, 1)
        self.edit_button = button(tr("edit"), self.edit_task)
        self.delete_button = button(tr("delete"), self.delete_task)
        footer.addWidget(self.edit_button)
        footer.addWidget(self.delete_button)
        layout.addLayout(footer)

        for key, slot in ((QKeySequence.New, self.new_task), (QKeySequence.Delete, self.delete_task),
                          (QKeySequence(Qt.Key_Return), self.edit_task)):
            shortcut = QShortcut(key, self.table if key != QKeySequence.New else self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)

    def refresh(self, tasks):
        self.all = tasks
        selected = self.category.currentData()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem(tr("all_categories"), None)
        self.category.addItem(tr("no_category"), NO_CATEGORY)
        for cid, name in self.db.categories():
            self.category.addItem(name, cid)
        self.category.setCurrentIndex(max(0, self.category.findData(selected)) if selected is not None else 0)
        self.category.blockSignals(False)
        self.apply_filters()

    def apply_filters(self):
        current = self.current_task()
        today = date.today()
        self.shown = filter_tasks(self.all, self.status.currentData(), self.category.currentData(),
                                  self.priority.currentData(), self.search.text())
        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(self.shown))
        for row, t in enumerate(self.shown):
            check = cell("")
            check.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            check.setCheckState(Qt.Checked if t.done else Qt.Unchecked)
            title = cell(t.title, color("muted") if t.done else None, t.description)
            if t.done:
                font = title.font()
                font.setStrikeOut(True)
                title.setFont(font)
            tone = (color("muted") if t.done or not t.due else color("red") if t.due < today
                    else color("amber") if t.due == today else None)
            priority_color = color({1: "green", 2: "amber", 3: "red"}[t.priority])
            for col, item in enumerate((check, title, cell(t.category or "—", color("muted")),
                                        cell(tr(f"priority_{t.priority}"), priority_color),
                                        cell(due_text(t, today, self.settings.format_date), tone))):
                self.table.setItem(row, col, item)
        if current:
            for row, t in enumerate(self.shown):
                if t.id == current.id:
                    self.table.selectRow(row)
        self.table.blockSignals(False)
        n = len(self.shown)
        self.count.setText(tr("count_zero") if not n
                           else tr("count_one") if n == 1 else tr("count_many", n=n))
        self.update_buttons()

    def current_task(self):
        rows = self.table.selectionModel().selectedRows()
        return self.shown[rows[0].row()] if rows and rows[0].row() < len(self.shown) else None

    def update_buttons(self):
        enabled = self.current_task() is not None
        self.edit_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)

    def toggle_done(self, item):
        if item.column() != 0 or item.row() >= len(self.shown):
            return
        task = self.shown[item.row()]
        done = item.checkState() == Qt.Checked
        if done != task.done:
            self.db.set_done(task.id, done)
            # Rebuild later: the item is still emitting its signal.
            QTimer.singleShot(0, self.changed)

    def open_dialog(self, task):
        dialog = TaskDialog(self, self.db.categories(), task, self.settings.date_format)
        if dialog.exec() == QDialog.Accepted:
            self.db.save_task(dialog.result_task())
            self.changed()

    def new_task(self):
        category = self.category.currentData()
        self.open_dialog(Task(title="", category_id=category if category != NO_CATEGORY else None))

    def edit_task(self, task_id=None):
        task = next((t for t in self.all if t.id == task_id), None) if task_id else self.current_task()
        if task:
            self.open_dialog(task)

    def delete_task(self):
        task = self.current_task()
        if task and (not self.settings.confirm_delete
                     or confirm(self, tr("delete_task"), tr("delete_task_q", name=task.title))):
            self.db.delete_task(task.id)
            self.changed()
