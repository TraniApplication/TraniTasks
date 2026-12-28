"""Dialog to create and edit a task."""
from dataclasses import replace
from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, QDateTime, QTime
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDateTimeEdit, QDialog, QFormLayout,
                               QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout)

from .db import PRIORITIES, Task
from .i18n import tr
from .widgets import button, label


class TaskDialog(QDialog):
    def __init__(self, parent, categories, task: Task, date_format: str):
        super().__init__(parent)
        self.task = task
        self.setWindowTitle(tr("edit_task_title" if task.id else "new_task_title"))
        self.setMinimumWidth(520)

        self.title = QLineEdit(task.title)
        self.title.setPlaceholderText(tr("what_to_do"))
        self.title.setMaxLength(200)
        self.description = QPlainTextEdit(task.description)
        self.description.setTabChangesFocus(True)
        self.priority = QComboBox()
        for value in PRIORITIES:
            self.priority.addItem(tr(f"priority_{value}"), value)
        self.priority.setCurrentIndex(self.priority.findData(task.priority))
        self.category = QComboBox()
        self.category.addItem(tr("no_category"), None)
        for cid, name in categories:
            self.category.addItem(name, cid)
        self.category.setCurrentIndex(max(0, self.category.findData(task.category_id)))
        self.has_due = QCheckBox(tr("set_due"))
        due = task.due or date.today()
        self.due = QDateEdit(QDate(due.year, due.month, due.day))
        self.due.setCalendarPopup(True)
        self.due.setDisplayFormat(date_format)
        self.has_due.toggled.connect(self.due.setEnabled)
        self.has_due.setChecked(task.due is not None)
        self.due.setEnabled(task.due is not None)
        self.completed = QCheckBox(tr("task_done"))
        self.completed.setChecked(task.done)

        self.has_reminder = QCheckBox(tr("set_reminder"))
        remind = task.remind_at or datetime.now() + timedelta(hours=1)
        self.remind_at = QDateTimeEdit(QDateTime(QDate(remind.year, remind.month, remind.day),
                                                 QTime(remind.hour, remind.minute)))
        self.remind_at.setCalendarPopup(True)
        self.remind_at.setDisplayFormat(date_format + " HH:mm")
        self.remind_message = QLineEdit(task.remind_message)
        self.remind_message.setMaxLength(150)
        self.remind_message.setPlaceholderText(tr("reminder_message"))
        self.has_reminder.setChecked(task.remind_at is not None)
        for widget in (self.remind_at, self.remind_message):
            widget.setEnabled(task.remind_at is not None)
            self.has_reminder.toggled.connect(widget.setEnabled)

        remind_row = QHBoxLayout()
        remind_row.addWidget(self.has_reminder)
        remind_row.addWidget(self.remind_at, 1)
        due_row = QHBoxLayout()
        due_row.addWidget(self.has_due)
        due_row.addWidget(self.due, 1)
        form = QFormLayout()
        form.setSpacing(12)
        form.addRow(tr("title") + " *", self.title)
        form.addRow(tr("description"), self.description)
        form.addRow(tr("priority"), self.priority)
        form.addRow(tr("category"), self.category)
        form.addRow(tr("due"), due_row)
        form.addRow(tr("reminder"), remind_row)
        form.addRow("", self.remind_message)
        form.addRow("", self.completed)
        warning = label(tr("no_passwords"), "warning")
        warning.setWordWrap(True)
        form.addRow("", warning)

        self.error = label(name="error")
        buttons = QHBoxLayout()
        buttons.addWidget(self.error, 1)
        buttons.addWidget(button(tr("cancel"), self.reject))
        save = button(tr("save"), self.accept, primary=True)
        save.setDefault(True)
        buttons.addWidget(save)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.addLayout(form)
        layout.addLayout(buttons)

    def accept(self):
        if not self.title.text().strip():
            self.error.setText(tr("title_required"))
            self.title.setFocus()
            return
        super().accept()

    def result_task(self) -> Task:
        return replace(
            self.task,
            title=self.title.text().strip(),
            description=self.description.toPlainText(),
            priority=self.priority.currentData(),
            category_id=self.category.currentData(),
            due=self.due.date().toPython() if self.has_due.isChecked() else None,
            done=self.completed.isChecked(),
            remind_at=(self.remind_at.dateTime().toPython().replace(second=0, microsecond=0)
                       if self.has_reminder.isChecked() else None),
            remind_message=self.remind_message.text().strip(),
        )
