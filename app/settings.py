"""User preferences, stored as JSON next to the database."""
import json
import os
import re
from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path

from .i18n import LANGUAGES

THEMES = ("dark", "light")
DATE_FORMATS = {"dd/MM/yyyy": "%d/%m/%Y", "MM/dd/yyyy": "%m/%d/%Y", "yyyy-MM-dd": "%Y-%m-%d"}


@dataclass
class Settings:
    language: str = "en"
    theme: str = "dark"
    date_format: str = "dd/MM/yyyy"
    upcoming_days: int = 7
    start_page: int = 0
    confirm_delete: bool = True
    show_notices: bool = True
    notifications: bool = True
    daily_summary: bool = True
    summary_time: str = "09:00"
    close_to_tray: bool = True
    last_summary: str = ""
    last_seen: str = ""  # latest system date seen, used to detect a wrong clock

    def format_date(self, value: date) -> str:
        return value.strftime(DATE_FORMATS[self.date_format])

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(temporary, path)

    @classmethod
    def load(cls, path: Path) -> "Settings":
        """A missing or damaged file, or any invalid value, falls back to the defaults."""
        result = cls()
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return result
        if not isinstance(stored, dict):
            return result
        valid = {
            "language": lambda v: v in LANGUAGES,
            "theme": lambda v: v in THEMES,
            "date_format": lambda v: v in DATE_FORMATS,
            "upcoming_days": lambda v: 1 <= v <= 60,
            "start_page": lambda v: 0 <= v <= 2,
            "summary_time": lambda v: re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v) is not None,
        }
        for field in fields(cls):
            value = stored.get(field.name)
            if type(value) is type(getattr(result, field.name)):
                if field.name not in valid or valid[field.name](value):
                    setattr(result, field.name, value)
        return result
