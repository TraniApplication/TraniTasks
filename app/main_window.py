"""Main window: navigation, settings and screen refresh."""
import os
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QFrame, QHBoxLayout,
                               QMainWindow, QMenu, QMessageBox, QStackedWidget, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

from .categories_page import CategoriesPage
from .dashboard import Dashboard
from .crypto import DecryptError
from .db import Database, data_dir, import_old_database, summarize
from .i18n import set_language, tr
from .settings import Settings
from .settings_page import NoticesDialog, SettingsPage
from .tasks_page import TasksPage
from .theme import style
from .widgets import button, label

SETTINGS_PAGE = 3
_translator = None


def settings_path() -> Path:
    return data_dir() / "settings.json"


def apply_appearance(settings: Settings):
    """Applies language (including Qt's own buttons and calendar) and theme."""
    global _translator
    app = QApplication.instance()
    set_language(settings.language)
    QLocale.setDefault(QLocale({"pt_BR": "pt_BR", "en": "en_US", "es": "es_ES"}[settings.language]))
    if _translator is not None:
        app.removeTranslator(_translator)
        _translator = None
    if settings.language != "en":
        translator = QTranslator(app)
        if translator.load(f"qtbase_{settings.language}",
                           QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(translator)
            _translator = translator
    app.setStyleSheet(style(settings.theme))


class MainWindow(QMainWindow):
    def __init__(self, db: Database, settings: Settings):
        super().__init__()
        self.db, self.settings = db, settings
        self.tray = None
        self.quitting = False
        self.setMinimumSize(900, 620)
        self.resize(1120, 720)

        # A system date earlier than the last one seen suggests a wrong clock.
        self.clock_behind = settings.last_seen > date.today().isoformat()
        self.remember_date()

        self.build()
        self.show_page(settings.start_page)

        # Keeps "today" and "overdue" right if the app stays open overnight.
        self.day = date.today()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_day)
        self.timer.start(60_000)

        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self.check_notifications)
        self.reminder_timer.start(20_000)

    # ---- notifications and tray ----
    def create_tray(self, icon: QIcon):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.activated.connect(
            lambda reason: reason != QSystemTrayIcon.Context and self.bring_back())
        self.tray.messageClicked.connect(self.bring_back)
        self.update_tray_menu()
        self.tray.show()

    def update_tray_menu(self):
        if not self.tray:
            return
        menu = QMenu(self)
        menu.addAction(tr("open_app"), self.bring_back)
        menu.addAction(tr("quit"), self.quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(tr("app_name"))

    def bring_back(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit(self):
        self.quitting = True
        QApplication.quit()

    def closeEvent(self, event):
        if self.tray and self.settings.close_to_tray and not self.quitting:
            event.ignore()
            self.hide()
            self.notify(tr("app_name"), tr("still_running"))
        else:
            event.accept()
            self.quitting = True
            QTimer.singleShot(0, QApplication.quit)

    def notify(self, title: str, text: str) -> bool:
        if self.tray:
            self.tray.showMessage(title, text, self.tray.icon(), 15_000)
            return True
        return False

    def test_notification(self):
        if not self.notify(tr("app_name"), tr("test_message")):
            QMessageBox.information(self, tr("app_name"), tr("test_message"))

    def check_notifications(self, now: datetime | None = None):
        """Sends due reminders and, once a day, the summary (one message per check)."""
        if not self.settings.notifications or not self.tray:
            return
        now = now or datetime.now()
        reminders = self.db.pending_reminders(now)
        if reminders:
            lines = [f"{t.title}: {t.remind_message}" if t.remind_message else t.title
                     for t in reminders]
            title = tr("reminder") if len(lines) == 1 else tr("reminders_many", n=len(lines))
            if self.notify(title, "\n".join(lines[:5])):
                self.db.mark_reminded([t.id for t in reminders])
            return
        today = now.date().isoformat()
        if (self.settings.daily_summary and self.settings.last_summary != today
                and now.strftime("%H:%M") >= self.settings.summary_time):
            s = summarize(self.db.tasks(), now.date(), self.settings.upcoming_days)
            if s["today"] or s["overdue"]:
                if self.notify(tr("app_name"), tr("summary_text", today=s["today"], overdue=s["overdue"])):
                    self.settings.last_summary = today
                    self.save_settings()

    def build(self):
        """(Re)creates every widget, so that language and theme changes take effect."""
        apply_appearance(self.settings)
        self.setWindowTitle(tr("app_name"))
        self.stack = QStackedWidget()
        self.dashboard = Dashboard(self.open_task, self.settings)
        self.tasks = TasksPage(self.db, self.refresh, self.settings)
        self.categories = CategoriesPage(self.db, self.refresh)
        self.settings_page = SettingsPage(self.db, self.settings, self.apply_settings, self.refresh,
                                          self.test_notification)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, 18, 12, 18)
        side.addWidget(label(tr("brand"), "brand"))
        self.nav = QButtonGroup(sidebar)
        pages = (("dashboard", self.dashboard), ("tasks", self.tasks),
                 ("categories", self.categories), ("settings", self.settings_page))
        for i, (key, page) in enumerate(pages):
            self.stack.addWidget(page)
            b = button(tr(key), lambda i=i: self.show_page(i))
            b.setObjectName("nav")
            b.setCheckable(True)
            self.nav.addButton(b, i)
            side.addWidget(b)
        side.addStretch()
        note = label(tr("local_data"), "muted")
        note.setToolTip(str(data_dir()))
        side.addWidget(note)

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        banner = QHBoxLayout(self.banner)
        if self.clock_behind:
            text = label(tr("clock_warning", today=self.settings.format_date(date.today()),
                            last=self.settings.format_date(date.fromisoformat(self.settings.last_seen))))
            text.setWordWrap(True)
            banner.addWidget(text, 1)
            banner.addWidget(button(tr("date_is_right"), self.accept_date))
        self.banner.setVisible(self.clock_behind)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(self.banner)
        right.addWidget(self.stack, 1)
        root = QWidget()
        root.setObjectName("page")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        layout.addLayout(right, 1)
        self.setCentralWidget(root)
        self.update_tray_menu()
        self.refresh()

    def remember_date(self):
        today = date.today().isoformat()
        if today > self.settings.last_seen:
            self.settings.last_seen = today
            self.save_settings()

    def accept_date(self):
        self.clock_behind = False
        self.settings.last_seen = date.today().isoformat()
        self.save_settings()
        self.banner.hide()

    def save_settings(self):
        try:
            self.settings.save(settings_path())
        except OSError:
            pass  # preferences are not worth stopping the app; tasks are saved separately

    def apply_settings(self, settings: Settings):
        self.settings = settings
        self.save_settings()

        def rebuild():
            self.build()
            self.show_page(SETTINGS_PAGE)

        QTimer.singleShot(0, rebuild)  # the Apply button is still emitting its signal

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.nav.button(index).setChecked(True)

    def refresh(self):
        tasks = self.db.tasks()
        for page in (self.dashboard, self.tasks, self.categories):
            page.refresh(tasks)

    def check_day(self):
        if date.today() != self.day:
            self.day = date.today()
            self.clock_behind = self.settings.last_seen > self.day.isoformat()
            self.remember_date()
            if self.clock_behind:
                page = self.stack.currentIndex()
                self.build()
                self.show_page(page)
            else:
                self.refresh()

    def open_task(self, task_id):
        self.show_page(1)
        self.tasks.edit_task(task_id)

    def show_notices(self):
        dialog = NoticesDialog(self)
        if dialog.exec() == QDialog.Accepted and dialog.dont_show.isChecked():
            self.settings.show_notices = False
            self.save_settings()
            self.settings_page.show_notices.setChecked(False)


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)
    return str(Path(base) / "assets" / name)


def show_error(exc_type, exc, tb):
    details = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        with open(data_dir() / "errors.log", "a", encoding="utf-8") as f:
            f.write(details + "\n")
    except OSError:
        pass
    QMessageBox.critical(None, tr("app_name"), tr("error", error=exc))


def run() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("TraniTasks")
    icon = QIcon(resource("icon.ico"))
    app.setWindowIcon(icon)
    app.setQuitOnLastWindowClosed(False)  # closeEvent decides; the tray may keep it running
    sys.excepthook = show_error
    try:
        settings = Settings.load(settings_path())
        set_language(settings.language)
        data_dir().mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(data_dir() / "app.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            QMessageBox.information(None, tr("app_name"), tr("already_running"))
            return 0
        database = data_dir() / "tasks.db"
        import_old_database(database)
        db = Database(database)
        window = MainWindow(db, settings)
    except DecryptError:
        QMessageBox.critical(None, tr("app_name"), tr("cannot_decrypt"))
        return 1
    except Exception:
        show_error(*sys.exc_info())
        return 1
    window.create_tray(icon)
    # Lets Windows shut down or log off instead of only hiding the window.
    app.commitDataRequest.connect(lambda _: setattr(window, "quitting", True))
    window.show()
    if os.environ.get("TRANITASKS_SMOKE_TEST"):  # used to check the built .exe automatically
        QTimer.singleShot(1500, window.quit)
    else:
        if settings.show_notices:
            QTimer.singleShot(0, window.show_notices)
        QTimer.singleShot(3000, window.check_notifications)
    code = app.exec()
    db.close()
    return code
