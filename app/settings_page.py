"""Settings screen: preferences, data tools and important notices."""
import sqlite3
from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import QTime
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame,
                               QHBoxLayout, QScrollArea, QSpinBox, QTimeEdit, QVBoxLayout, QWidget)

from .i18n import LANGUAGES, tr
from .settings import DATE_FORMATS, THEMES
from .widgets import button, confirm, inform, label

NOTICES = ("notice_clock", "notice_reminders", "notice_backup", "notice_privacy")


def notices_text() -> str:
    return "\n\n".join(f"• {tr(key)}" for key in NOTICES)


class NoticesDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("notices"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(16)
        layout.addWidget(label(tr("notices"), "section"))
        text = label(notices_text())
        text.setWordWrap(True)
        layout.addWidget(text)
        warning = label(tr("no_passwords"), "warning")
        warning.setWordWrap(True)
        layout.addWidget(warning)
        self.dont_show = QCheckBox(tr("dont_show"))
        layout.addWidget(self.dont_show)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button(tr("ok"), self.accept, primary=True))
        layout.addLayout(row)


def card(title):
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 16)
    layout.setSpacing(10)
    layout.addWidget(label(title, "section"))
    return frame, layout


class SettingsPage(QWidget):
    def __init__(self, db, settings, apply_settings, data_changed, test_notification):
        super().__init__()
        self.setObjectName("page")
        self.db, self.settings = db, settings
        self.apply_settings, self.data_changed = apply_settings, data_changed

        content = QWidget()
        content.setObjectName("page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        layout.addWidget(label(tr("settings"), "heading"))

        frame, box = card(tr("preferences"))
        form = QFormLayout()
        form.setSpacing(10)
        self.language = self.combo([(LANGUAGES[c], c) for c in ("en", "es", "pt_BR")], settings.language)
        self.theme = self.combo([(tr(f"theme_{t}"), t) for t in THEMES], settings.theme)
        self.date_format = self.combo([(f, f) for f in DATE_FORMATS], settings.date_format)
        self.start_page = self.combo(
            [(tr(k), i) for i, k in enumerate(("dashboard", "tasks", "categories"))], settings.start_page)
        self.upcoming_days = QSpinBox()
        self.upcoming_days.setRange(1, 60)
        self.upcoming_days.setValue(settings.upcoming_days)
        for key, widget in (("language", self.language), ("theme", self.theme),
                            ("date_format", self.date_format), ("upcoming_days", self.upcoming_days),
                            ("start_page", self.start_page)):
            form.addRow(tr(key), widget)
        box.addLayout(form)
        self.confirm_delete = QCheckBox(tr("confirm_delete"))
        self.confirm_delete.setChecked(settings.confirm_delete)
        self.show_notices = QCheckBox(tr("show_notices"))
        self.show_notices.setChecked(settings.show_notices)
        box.addWidget(self.confirm_delete)
        box.addWidget(self.show_notices)
        layout.addWidget(frame)

        frame, box = card(tr("notifications"))
        self.notifications = QCheckBox(tr("enable_notifications"))
        self.daily_summary = QCheckBox(tr("daily_summary"))
        self.close_to_tray = QCheckBox(tr("close_to_tray"))
        for widget, value in ((self.notifications, settings.notifications),
                              (self.daily_summary, settings.daily_summary),
                              (self.close_to_tray, settings.close_to_tray)):
            widget.setChecked(value)
            box.addWidget(widget)
        self.summary_time = QTimeEdit(QTime.fromString(settings.summary_time, "HH:mm"))
        self.summary_time.setDisplayFormat("HH:mm")
        row = QHBoxLayout()
        row.addWidget(label(tr("summary_time")))
        row.addWidget(self.summary_time)
        row.addStretch()
        row.addWidget(button(tr("test_notification"), test_notification))
        box.addLayout(row)
        layout.addWidget(frame)

        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button(tr("apply"), self.apply, primary=True))
        layout.addLayout(row)

        frame, box = card(tr("data"))
        row = QHBoxLayout()
        for key, slot in (("backup", self.backup), ("restore", self.restore), ("export_csv", self.export)):
            row.addWidget(button(tr(key), slot))
        row.addStretch()
        box.addLayout(row)
        layout.addWidget(frame)

        frame, box = card(tr("notices"))
        text = label(notices_text())
        text.setWordWrap(True)
        box.addWidget(text)
        warning = label(tr("no_passwords"), "warning")
        warning.setWordWrap(True)
        box.addWidget(warning)
        layout.addWidget(frame)
        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def combo(self, items, current):
        widget = QComboBox()
        for text, value in items:
            widget.addItem(text, value)
        widget.setCurrentIndex(widget.findData(current))
        return widget

    def apply(self):
        self.apply_settings(replace(
            self.settings,
            language=self.language.currentData(),
            theme=self.theme.currentData(),
            date_format=self.date_format.currentData(),
            start_page=self.start_page.currentData(),
            upcoming_days=self.upcoming_days.value(),
            confirm_delete=self.confirm_delete.isChecked(),
            show_notices=self.show_notices.isChecked(),
            notifications=self.notifications.isChecked(),
            daily_summary=self.daily_summary.isChecked(),
            close_to_tray=self.close_to_tray.isChecked(),
            summary_time=self.summary_time.time().toString("HH:mm"),
        ))

    # ---- data tools ----
    def ask_save_path(self, name, file_filter):
        path, _ = QFileDialog.getSaveFileName(self, "", str(Path.home() / name), tr(file_filter))
        return Path(path) if path else None

    def ask_open_path(self):
        path, _ = QFileDialog.getOpenFileName(self, "", str(Path.home()), tr("database_file"))
        return Path(path) if path else None

    def run_safely(self, title, action):
        """File problems (no permission, full disk, open in Excel) are shown, not raised."""
        try:
            inform(self, title, action())
        except (ValueError, OSError, sqlite3.Error) as error:
            inform(self, title, str(error))

    def backup(self):
        path = self.ask_save_path(f"tranitasks-backup-{date.today():%Y-%m-%d}.db", "database_file")
        if path:
            def action():
                self.db.backup(path)
                return tr("saved_to", path=path)
            self.run_safely(tr("backup"), action)

    def export(self):
        path = self.ask_save_path("tasks.csv", "csv_file")
        if path:
            def action():
                self.db.export_csv(path, self.settings.format_date)
                return tr("saved_to", path=path)
            self.run_safely(tr("export_csv"), action)

    def restore(self):
        path = self.ask_open_path()
        if path and confirm(self, tr("restore"), tr("restore_q"), tr("restore")):
            def action():
                previous = self.db.restore(path)
                return tr("restored", path=previous)
            self.run_safely(tr("restore"), action)
            self.data_changed()
