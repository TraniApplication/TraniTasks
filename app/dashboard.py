"""Start screen with the activity summary."""
from collections import Counter
from datetime import date

from PySide6.QtWidgets import QFrame, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .db import PRIORITIES, due_text, summarize
from .i18n import tr
from .theme import color
from .widgets import cell, label, table


def card():
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 14)
    return frame, layout


class Dashboard(QWidget):
    def __init__(self, open_task, settings):
        super().__init__()
        self.settings = settings
        self.setObjectName("page")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(label(tr("dashboard"), "heading"), 1)
        self.today_label = label("", "muted")
        header.addWidget(self.today_label)
        layout.addLayout(header)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.numbers = {}
        for key, text_key, tone in (("pending", "pending", "accent"), ("done", "done", "green"),
                                    ("today", "due_today", "amber"), ("overdue", "overdue", "red")):
            frame, box = card()
            box.addWidget(label(tr(text_key), "muted"))
            number = label("0", "number")
            number.setStyleSheet(f"color: {color(tone)}")
            box.addWidget(number)
            self.numbers[key] = number
            cards.addWidget(frame)
        layout.addLayout(cards)

        self.progress_text = label("", "muted")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress_text)
        layout.addWidget(self.progress)

        layout.addWidget(label(tr("upcoming", days=settings.upcoming_days), "section"))
        self.upcoming = table([tr(k) for k in ("task", "category", "priority", "due")], 0)
        self.upcoming.cellDoubleClicked.connect(lambda row, _: open_task(self.ids[row]))
        self.ids = []
        self.empty = label(tr("nothing_upcoming"), "muted")
        layout.addWidget(self.empty)
        layout.addWidget(self.upcoming, 1)

        summaries = QHBoxLayout()
        summaries.setSpacing(14)
        self.summary_labels = []
        for title in (tr("by_category"), tr("by_priority")):
            frame, box = card()
            box.addWidget(label(title, "section"))
            text = label("", "muted")
            text.setWordWrap(True)
            box.addWidget(text)
            box.addStretch()
            self.summary_labels.append(text)
            summaries.addWidget(frame, 1)
        layout.addLayout(summaries)
        layout.addStretch()

    def refresh(self, tasks):
        today = date.today()
        s = summarize(tasks, today, self.settings.upcoming_days)
        self.today_label.setText(tr("system_date", date=self.settings.format_date(today)))
        for key, number in self.numbers.items():
            number.setText(str(s[key]))
        total = s["pending"] + s["done"]
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(s["done"])
        self.progress_text.setText(
            tr("progress", done=s["done"], total=total, percent=s["done"] * 100 // total) if total
            else tr("no_tasks_yet"))

        upcoming = s["upcoming"]
        self.ids = [t.id for t in upcoming]
        self.upcoming.setRowCount(len(upcoming))
        for row, t in enumerate(upcoming):
            tone = color("red") if t.due < today else color("amber") if t.due == today else None
            self.upcoming.setItem(row, 0, cell(t.title))
            self.upcoming.setItem(row, 1, cell(t.category or "—", color("muted")))
            self.upcoming.setItem(row, 2, cell(tr(f"priority_{t.priority}")))
            self.upcoming.setItem(row, 3, cell(due_text(t, today, self.settings.format_date), tone))
        self.upcoming.setVisible(bool(upcoming))
        self.empty.setVisible(not upcoming)

        pending = [t for t in tasks if not t.done]
        by_category = Counter(t.category or tr("no_category") for t in pending).most_common()
        lines = [f"{name}: {n}" for name, n in by_category[:4]]
        if len(by_category) > 4:
            lines.append(f"{tr('others')}: {sum(n for _, n in by_category[4:])}")
        self.summary_labels[0].setText("\n".join(lines) or tr("nothing_pending"))
        by_priority = Counter(t.priority for t in pending)
        self.summary_labels[1].setText("\n".join(
            f"{tr(f'priority_{p}')}: {by_priority[p]}" for p in reversed(PRIORITIES)))
