"""Local SQLite storage and business rules (no user interface)."""
from __future__ import annotations

import csv
import os
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .crypto import decrypt, encrypt
from .i18n import tr

PRIORITIES = (1, 2, 3)  # low, medium, high


@dataclass
class Task:
    title: str
    description: str = ""
    priority: int = 2
    due: date | None = None
    category_id: int | None = None
    done: bool = False
    id: int | None = None
    category: str = ""  # name, filled in when reading
    remind_at: datetime | None = None
    remind_message: str = ""


def data_dir() -> Path:
    """%APPDATA%\\TraniTasks, or TRANITASKS_DATA_DIR if set."""
    custom = os.environ.get("TRANITASKS_DATA_DIR")
    if custom:
        return Path(custom)
    return Path(os.environ.get("APPDATA") or Path.home()) / "TraniTasks"


def import_old_database(target: Path):
    """Copies the data of versions 1.x (old app name). The old files are not touched."""
    old = target.parent.parent / "GerenciadorTarefas" / "tarefas.db"
    if not target.exists() and old.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(old, target.with_suffix(".tmp"))
        os.replace(target.with_suffix(".tmp"), target)


class Database:
    def __init__(self, path: Path, create: bool = True):
        self.path = path
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, timeout=5)
        self.conn.execute("PRAGMA secure_delete = ON")
        if not create:
            return
        self.conn.execute("PRAGMA foreign_keys = ON")
        with self.conn:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS categories ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " name TEXT NOT NULL UNIQUE)")
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS tasks ("
                " id INTEGER PRIMARY KEY AUTOINCREMENT,"
                " title TEXT NOT NULL,"
                " description TEXT NOT NULL DEFAULT '',"
                " priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 3),"
                " due TEXT,"
                " category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,"
                " done INTEGER NOT NULL DEFAULT 0)")

        self._upgrade()

    def _upgrade(self):
        """Version 2 adds reminders and encrypts the text of older databases."""
        if self.conn.execute("PRAGMA user_version").fetchone()[0] >= 2:
            return
        with self.conn:
            self.conn.execute("BEGIN IMMEDIATE")
            columns = {r[1] for r in self.conn.execute("PRAGMA table_info(tasks)")}
            for name, kind in (("remind_at", "TEXT"), ("remind_message", "TEXT NOT NULL DEFAULT ''"),
                               ("reminded", "INTEGER NOT NULL DEFAULT 0")):
                if name not in columns:
                    self.conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} {kind}")
            for i, title, description in self.conn.execute(
                    "SELECT id, title, description FROM tasks").fetchall():
                self.conn.execute("UPDATE tasks SET title=?, description=? WHERE id=?",
                                  (encrypt(title), encrypt(description), i))
            for i, name in self.conn.execute("SELECT id, name FROM categories").fetchall():
                self.conn.execute("UPDATE categories SET name=? WHERE id=?", (encrypt(name), i))
            self.conn.execute("PRAGMA user_version = 2")
        self.conn.execute("VACUUM")  # removes the old plain text from free pages

    def close(self):
        self.conn.close()

    # ---- backup ----
    def backup(self, target: Path):
        if target.resolve() == self.path.resolve():
            raise ValueError(tr("same_file"))
        copy = sqlite3.connect(target)
        try:
            self.conn.backup(copy)
        finally:
            copy.close()

    def restore(self, source: Path) -> Path:
        """Replaces all data with the backup. Returns where the old data was saved."""
        if source.resolve() == self.path.resolve():
            raise ValueError(tr("same_file"))
        # Load into memory and validate before touching the current data.
        staging = Database(Path(":memory:"), create=False)
        try:
            original = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                original.backup(staging.conn)
            finally:
                original.close()
            if staging.conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("integrity")
            staging._upgrade()
            if any(t.priority not in PRIORITIES or not isinstance(t.title, str)
                   for t in staging.tasks()):
                raise ValueError("values")
            staging.categories()
            previous = self.path.with_name(
                f"before-restore-{datetime.now():%Y%m%d-%H%M%S-%f}.db")
            self.backup(previous)
            staging.conn.backup(self.conn)
        except (sqlite3.Error, ValueError, TypeError) as error:
            raise ValueError(tr("invalid_backup")) from error
        finally:
            staging.close()
        return previous

    def export_csv(self, target: Path, format_date):
        def safe(text):  # stops spreadsheets from running user text as a formula
            return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text

        separator = "," if tr("priority_1") == "Low" else ";"
        with open(target, "w", newline="", encoding="utf-8-sig") as f:
            out = csv.writer(f, delimiter=separator)
            out.writerow([tr(k) for k in ("title", "description", "category", "priority",
                                          "due", "completed_column")])
            for t in self.tasks():
                out.writerow([safe(t.title), safe(t.description), safe(t.category),
                              tr(f"priority_{t.priority}"),
                              format_date(t.due) if t.due else "", "x" if t.done else ""])

    # ---- tasks ----
    def save_task(self, t: Task) -> int:
        title = t.title.strip()
        if not title:
            raise ValueError(tr("title_required"))
        remind_at = t.remind_at.isoformat(timespec="minutes") if t.remind_at else None
        values = (encrypt(title), encrypt(t.description), t.priority,
                  t.due.isoformat() if t.due else None, t.category_id, int(t.done),
                  remind_at, encrypt(t.remind_message))
        with self.conn:
            if t.id is None:
                t.id = self.conn.execute(
                    "INSERT INTO tasks (title, description, priority, due, category_id, done,"
                    " remind_at, remind_message) VALUES (?,?,?,?,?,?,?,?)", values).lastrowid
            else:
                # A reminder that was moved must fire again.
                self.conn.execute(
                    "UPDATE tasks SET reminded = 0 WHERE id=? AND remind_at IS NOT ?",
                    (t.id, remind_at))
                self.conn.execute(
                    "UPDATE tasks SET title=?, description=?, priority=?, due=?, category_id=?,"
                    " done=?, remind_at=?, remind_message=? WHERE id=?", values + (t.id,))
        return t.id

    def pending_reminders(self, now: datetime) -> list[Task]:
        ids = {r[0] for r in self.conn.execute(
            "SELECT id FROM tasks WHERE done = 0 AND reminded = 0 AND remind_at <= ?",
            (now.isoformat(timespec="minutes"),))}
        return [t for t in self.tasks() if t.id in ids]

    def mark_reminded(self, task_ids):
        with self.conn:
            self.conn.executemany("UPDATE tasks SET reminded = 1 WHERE id=?",
                                  [(i,) for i in task_ids])

    def set_done(self, task_id: int, done: bool):
        with self.conn:
            self.conn.execute("UPDATE tasks SET done=? WHERE id=?", (int(done), task_id))

    def delete_task(self, task_id: int):
        with self.conn:
            self.conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))

    def tasks(self) -> list[Task]:
        """Pending first, then by due date (none goes last) and priority."""
        rows = self.conn.execute(
            "SELECT t.id, t.title, t.description, t.priority, t.due, t.category_id,"
            " COALESCE(c.name, ''), t.done, t.remind_at, t.remind_message FROM tasks t"
            " LEFT JOIN categories c ON c.id = t.category_id"
            " ORDER BY t.done, t.due IS NULL, t.due, t.priority DESC, t.id")
        return [Task(id=i, title=decrypt(ti), description=decrypt(de), priority=p,
                     due=date.fromisoformat(du) if du else None,
                     category_id=ci, category=decrypt(cn), done=bool(dn),
                     remind_at=datetime.fromisoformat(ra) if ra else None,
                     remind_message=decrypt(rm))
                for i, ti, de, p, du, ci, cn, dn, ra, rm in rows]

    # ---- categories ----
    def categories(self) -> list[tuple[int, str]]:
        rows = self.conn.execute("SELECT id, name FROM categories").fetchall()
        return sorted(((i, decrypt(n)) for i, n in rows), key=lambda r: r[1].casefold())

    def save_category(self, name: str, category_id: int | None = None):
        name = name.strip()
        if not name:
            raise ValueError(tr("category_empty"))
        if any(n.casefold() == name.casefold() and i != category_id
               for i, n in self.categories()):
            raise ValueError(tr("category_exists"))
        with self.conn:
            if category_id is None:
                self.conn.execute("INSERT INTO categories (name) VALUES (?)", (encrypt(name),))
            else:
                self.conn.execute("UPDATE categories SET name=? WHERE id=?", (encrypt(name), category_id))

    def delete_category(self, category_id: int):
        """Tasks in the category are kept, without a category."""
        with self.conn:
            self.conn.execute("DELETE FROM categories WHERE id=?", (category_id,))


ALL, PENDING, DONE = 0, 1, 2
NO_CATEGORY = -1


def filter_tasks(tasks, status=ALL, category=None, priority=None, search=""):
    """category: None = all, NO_CATEGORY = uncategorized, or an id."""
    q = search.strip().casefold()
    return [t for t in tasks
            if not (status == PENDING and t.done)
            and not (status == DONE and not t.done)
            and (category is None or (t.category_id or NO_CATEGORY) == category)
            and (priority is None or t.priority == priority)
            and (not q or q in f"{t.title}\n{t.description}".casefold())]


def summarize(tasks, today: date, days: int = 7) -> dict:
    pending = [t for t in tasks if not t.done]
    limit = today + timedelta(days=days)
    return {
        "pending": len(pending),
        "done": len(tasks) - len(pending),
        "overdue": sum(1 for t in pending if t.due and t.due < today),
        "today": sum(1 for t in pending if t.due == today),
        "upcoming": [t for t in pending if t.due and t.due <= limit],  # includes overdue
    }


def due_text(t: Task, today: date, format_date) -> str:
    if not t.due:
        return tr("no_due")
    text = format_date(t.due)
    if not t.done:
        remaining = (t.due - today).days
        tag = ("tag_overdue" if remaining < 0 else "tag_today" if remaining == 0
               else "tag_tomorrow" if remaining == 1 else None)
        if tag:
            text += f" ({tr(tag)})"
    return text
