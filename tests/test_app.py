import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox, QPushButton

from app import i18n, settings_page
import sqlite3
from app.crypto import DecryptError, decrypt
from app.db import (import_old_database, DONE, NO_CATEGORY, PENDING, Database, Task, filter_tasks, summarize)
from app.main_window import MainWindow, apply_appearance, settings_path
from app.settings import Settings
from app.task_dialog import TaskDialog

qt = QApplication.instance() or QApplication([])


class Base(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.tmp = tempfile.TemporaryDirectory()
        env = mock.patch.dict(os.environ, {"TRANITASKS_DATA_DIR": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.path = Path(self.tmp.name) / "João #1" / "t.db"
        self.db = Database(self.path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()


class DatabaseTest(Base):
    def test_crud_and_persistence(self):
        self.db.save_category("Área")
        cid = self.db.categories()[0][0]
        for bad in ("área", "  "):
            with self.assertRaises(ValueError):
                self.db.save_category(bad)
        task = Task("  Relatório ", "linha 1\nlinha 2", 3, date(2026, 12, 31), cid)
        self.db.save_task(task)
        self.db.set_done(task.id, True)
        self.db.close()
        self.db = Database(self.path)  # simula fechar e abrir o programa
        got, = self.db.tasks()
        self.assertEqual((got.title, got.category, got.done, got.due, got.description),
                         ("Relatório", "Área", True, date(2026, 12, 31), "linha 1\nlinha 2"))
        self.db.delete_category(cid)
        self.assertIsNone(self.db.tasks()[0].category_id)
        self.db.delete_task(got.id)
        self.assertEqual(self.db.tasks(), [])

    def test_title_required(self):
        with self.assertRaises(ValueError):
            self.db.save_task(Task("   "))

    def test_filters_and_summary(self):
        today = date(2026, 12, 25)
        day = lambda n: today + timedelta(days=n)
        tasks = [Task("atrasada", priority=3, due=day(-1), category_id=1),
                 Task("hoje", priority=1, due=today),
                 Task("limite", priority=1, due=day(7)),
                 Task("longe", priority=1, due=day(8)),
                 Task("feita", priority=3, due=today, done=True)]
        s = summarize(tasks, today)
        self.assertEqual((s["pending"], s["done"], s["overdue"], s["today"], len(s["upcoming"])),
                         (4, 1, 1, 1, 3))
        for kwargs, expected in (({}, 5), ({"status": PENDING}, 4), ({"status": DONE}, 1),
                                 ({"category": 1}, 1), ({"category": NO_CATEGORY}, 4),
                                 ({"priority": 3, "status": PENDING}, 1), ({"search": "HOJ"}, 1)):
            self.assertEqual(len(filter_tasks(tasks, **kwargs)), expected, kwargs)


def click(widget, text):
    next(b for b in widget.findChildren(QPushButton) if b.text() == text).click()


def with_dialog(kind, action, trigger):
    """Abre uma janela modal de verdade e interage com ela enquanto está aberta."""
    seen, errors = [], []

    def interact():
        dialog = QApplication.activeModalWidget()
        try:
            assert isinstance(dialog, kind), dialog
            seen.append(dialog)
            action(dialog)
        except Exception as e:
            errors.append(e)
        finally:
            if dialog and dialog.isVisible():
                errors.append(AssertionError("a janela não fechou"))
                dialog.hide()

    QTimer.singleShot(0, interact)
    trigger()
    assert seen and not errors, errors


class InterfaceTest(Base):
    def setUp(self):
        super().setUp()
        self.errors = []
        hook = mock.patch.object(sys, "excepthook", lambda *e: self.errors.append(e[1]))
        hook.start()
        self.addCleanup(hook.stop)

    def test_full_flow(self):
        w = MainWindow(self.db, Settings())
        w.show()
        w.categories.name.setText("Trabalho")
        click(w.categories, "+ Add")
        self.assertEqual(w.categories.list.count(), 1)

        def fill(d):
            click(d, "Save")  # sem título: a janela continua aberta
            assert d.isVisible() and d.error.text()
            d.title.setText("Enviar proposta")
            d.has_due.setChecked(True)
            d.category.setCurrentIndex(1)
            click(d, "Save")

        with_dialog(TaskDialog, fill, lambda: click(w.tasks, "+ New task"))
        self.assertEqual(w.tasks.table.rowCount(), 1)
        self.assertEqual(w.dashboard.numbers["pending"].text(), "1")
        self.assertEqual(w.dashboard.numbers["today"].text(), "1")

        def rename(d):
            d.title.setText("Proposta revisada")
            d.completed.setChecked(False)
            click(d, "Save")

        w.tasks.table.selectRow(0)
        with_dialog(TaskDialog, rename, lambda: click(w.tasks, "Edit"))
        self.assertEqual(self.db.tasks()[0].title, "Proposta revisada")
        self.assertIsNotNone(self.db.tasks()[0].category_id)

        w.tasks.table.selectRow(0)
        with_dialog(TaskDialog, lambda d: click(d, "Cancel"), lambda: click(w.tasks, "Edit"))

        w.tasks.table.item(0, 0).setCheckState(Qt.Checked)
        qt.processEvents()
        self.assertEqual(w.dashboard.numbers["done"].text(), "1")
        self.assertEqual(w.tasks.table.rowCount(), 0)  # filtro "Pendentes"

        w.tasks.status.setCurrentIndex(1)  # Concluídas
        w.tasks.table.selectRow(0)
        with_dialog(QMessageBox, lambda d: click(d, "Cancel"), lambda: click(w.tasks, "Delete"))
        self.assertEqual(len(self.db.tasks()), 1)
        with_dialog(QMessageBox, lambda d: click(d, "Delete"), lambda: click(w.tasks, "Delete"))
        self.assertEqual(self.db.tasks(), [])

        def new_name(d):
            d.setTextValue("Escritório")
            d.accept()

        w.categories.list.setCurrentRow(0)
        with_dialog(QInputDialog, new_name, lambda: click(w.categories, "Rename"))
        self.assertEqual(self.db.categories()[0][1], "Escritório")
        w.categories.list.setCurrentRow(0)
        with_dialog(QMessageBox, lambda d: click(d, "Delete"), lambda: click(w.categories, "Delete"))
        self.assertEqual(self.db.categories(), [])
        self.assertEqual(self.errors, [])
        w.close()


class VersionTwoTest(Base):
    def test_translations_are_complete(self):
        import string
        fields = lambda t: {f for _, f, _, _ in string.Formatter().parse(t) if f}
        for key, texts in i18n._TEXTS.items():
            self.assertEqual(len(texts), len(i18n.LANGUAGES), key)
            self.assertTrue(all(texts), key)
            self.assertEqual(len({frozenset(fields(t)) for t in texts}), 1, key)

    def test_settings_survive_bad_files(self):
        path = settings_path()
        Settings(language="es", theme="light", upcoming_days=3).save(path)
        self.assertEqual(Settings.load(path).theme, "light")
        for bad in ("{", "[]", '{"language": "xx", "upcoming_days": "7", "theme": 1}'):
            path.write_text(bad, encoding="utf-8")
            self.assertEqual(Settings.load(path), Settings(), bad)

    def test_language_and_theme_change(self):
        w = MainWindow(self.db, Settings())
        w.show()
        for language, theme, heading in (("en", "light", "Settings"), ("es", "dark", "Opciones"),
                                         ("pt_BR", "light", "Opções")):
            page = w.settings_page
            page.language.setCurrentIndex(page.language.findData(language))
            page.theme.setCurrentIndex(page.theme.findData(theme))
            click(page, i18n.tr("apply"))
            qt.processEvents()
            self.assertEqual(w.nav.button(3).text(), heading)
            stored = Settings.load(settings_path())
            self.assertEqual((stored.language, stored.theme), (language, theme))
        w.close()

    def test_backup_restore_and_csv(self):
        self.db.save_category("Casa")
        self.db.save_task(Task("=HYPERLINK(1)", due=date(2026, 1, 2)))
        folder = Path(self.tmp.name)
        copy, sheet, junk = folder / "b.db", folder / "t.csv", folder / "junk.db"
        self.db.backup(copy)
        self.db.delete_task(self.db.tasks()[0].id)
        junk.write_text("not a database" * 100, encoding="utf-8")
        for bad in (junk, folder / "missing.db", self.db.path):
            with self.assertRaises(ValueError):
                self.db.restore(bad)
        self.assertEqual(self.db.tasks(), [])
        previous = self.db.restore(copy)
        self.assertTrue(previous.exists())
        self.assertEqual([t.title for t in self.db.tasks()], ["=HYPERLINK(1)"])
        self.db.export_csv(sheet, Settings().format_date)
        text = sheet.read_text(encoding="utf-8-sig")
        self.assertIn("'=HYPERLINK(1),", text)
        self.assertIn("02/01/2026", text)

    def test_data_buttons(self):
        w = MainWindow(self.db, Settings())
        w.show()
        self.db.save_task(Task("x"))
        target = Path(self.tmp.name) / "b.db"
        with mock.patch.object(settings_page.SettingsPage, "ask_save_path", return_value=target):
            with_dialog(QMessageBox, lambda d: d.accept(), lambda: click(w.settings_page, "Back up"))
        self.assertTrue(target.exists())
        w.close()

    def test_wrong_clock_and_notices(self):
        w = MainWindow(self.db, Settings(last_seen="2999-01-01"))
        w.show()
        self.assertTrue(w.banner.isVisible())
        click(w.banner, "The date is correct")
        self.assertFalse(w.banner.isVisible())
        self.assertEqual(w.settings.last_seen, date.today().isoformat())

        def dismiss(d):
            d.dont_show.setChecked(True)
            click(d, "Got it")

        with_dialog(settings_page.NoticesDialog, dismiss, w.show_notices)
        self.assertFalse(Settings.load(settings_path()).show_notices)
        w.close()


class VersionThreeTest(Base):
    def raw(self):
        return b"".join(p.read_bytes() for p in self.db.path.parent.glob("*.db"))

    def test_text_is_encrypted_on_disk(self):
        self.db.save_category("SecretCategory")
        self.db.save_task(Task("SecretTitle", "SecretDescription", remind_message="SecretMessage",
                               category_id=self.db.categories()[0][0]))
        self.assertNotIn(b"Secret", self.raw())
        got, = self.db.tasks()
        self.assertEqual((got.title, got.category, got.remind_message),
                         ("SecretTitle", "SecretCategory", "SecretMessage"))
        with self.assertRaises(DecryptError):
            decrypt("bm90IGVuY3J5cHRlZA==")

    def test_old_plain_database_is_imported_and_encrypted(self):
        root = Path(self.tmp.name)
        old = root / "GerenciadorTarefas" / "tarefas.db"
        old.parent.mkdir()
        conn = sqlite3.connect(old)
        conn.executescript(
            "CREATE TABLE categories (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);"
            "CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,"
            " priority INTEGER NOT NULL, due TEXT, category_id INTEGER, done INTEGER NOT NULL);"
            "INSERT INTO categories VALUES (1, 'OldCategory');"
            "INSERT INTO tasks VALUES (1, 'OldTitle', 'OldText', 2, NULL, 1, 0);")
        conn.commit()
        conn.close()
        target = root / "TraniTasks" / "tasks.db"
        import_old_database(target)
        db = Database(target)
        got, = db.tasks()
        db.close()
        self.assertEqual((got.title, got.category, got.description), ("OldTitle", "OldCategory", "OldText"))
        self.assertNotIn(b"Old", target.read_bytes())
        self.assertIn(b"OldTitle", old.read_bytes())  # the original is left alone

    def test_reminders_and_daily_summary(self):
        now = datetime(2030, 5, 10, 12, 0)
        task = Task("Call", due=now.date(), remind_at=now - timedelta(minutes=1), remind_message="Now!")
        self.db.save_task(task)
        w = MainWindow(self.db, Settings())
        sent = []
        w.tray = True
        w.notify = lambda title, text: sent.append((title, text)) or True
        for _ in range(3):
            w.check_notifications(now)
        self.assertEqual(sent, [("Reminder", "Call: Now!"), ("TraniTasks", "1 due today, 0 overdue")])
        task.remind_at = now  # rescheduled: fires again
        self.db.save_task(task)
        w.check_notifications(now)
        self.assertEqual(len(sent), 3)
        w.settings.notifications = False
        task.remind_at = now - timedelta(minutes=5)
        self.db.save_task(task)
        w.check_notifications(now)
        self.assertEqual(len(sent), 3)
        w.tray = None

    def test_english_is_default_and_password_warning_shows(self):
        self.assertEqual(Settings().language, "en")
        for code in i18n.LANGUAGES:
            i18n.set_language(code)
            self.assertEqual(i18n.tr("no_passwords"), i18n.tr("no_passwords").upper())


if __name__ == "__main__":
    unittest.main()
