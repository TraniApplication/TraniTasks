"""Dark and light themes (Qt style sheet)."""
from string import Template

PALETTES = {
    "dark": dict(bg="#12141a", side="#181b23", surface="#1b1f29", alt="#171a22", border="#2c3242",
                 control="#252a38", hover="#2e3446", selected="#2b3350", text="#e6e9f0",
                 muted="#9aa3b5", disabled="#626979", accent="#6c8cff", primary="#4b6bea",
                 red="#ff6b6b", amber="#ffc14d", green="#4ade80"),
    "light": dict(bg="#f5f6fa", side="#e9ecf4", surface="#ffffff", alt="#ffffff", border="#cfd4e1",
                  control="#ffffff", hover="#e3e7f2", selected="#d5ddfb", text="#1c2030",
                  muted="#586074", disabled="#9ca3b4", accent="#3552c8", primary="#3f5fdd",
                  red="#c62828", amber="#8f5b00", green="#1b7a3d"),
}
_current = "dark"

_STYLE = Template("""
* { font-family: "Segoe UI"; font-size: 14px; color: $text; }
QMainWindow, QDialog, QMessageBox, QInputDialog, #page { background: $bg; }
#sidebar { background: $side; }
#brand { font-size: 18px; font-weight: bold; padding: 8px 8px 18px 8px; }
#nav { text-align: left; border: none; background: transparent; padding: 11px 14px; border-radius: 8px; }
#nav:hover { background: $hover; }
#nav:checked { background: $selected; font-weight: bold; }
#heading { font-size: 24px; font-weight: bold; }
#section { font-size: 16px; font-weight: bold; }
#muted { color: $muted; }
#error { color: $red; }
#warning, #card QLabel#warning { color: $red; font-weight: bold; }
#banner { background: $surface; border: 1px solid $amber; border-radius: 8px; }
#banner QLabel { color: $amber; background: transparent; }
#card { background: $surface; border: 1px solid $border; border-radius: 12px; }
#card QLabel, #card QCheckBox { background: transparent; }
#number { font-size: 32px; font-weight: bold; }
QPushButton { background: $control; border: 1px solid $border; border-radius: 8px; padding: 8px 16px; }
QPushButton:hover { background: $hover; }
QPushButton:focus { border-color: $accent; }
QPushButton:disabled { color: $disabled; }
QPushButton#primary { background: $primary; border-color: $primary; color: white; font-weight: bold; }
QLineEdit, QPlainTextEdit, QComboBox, QDateEdit, QDateTimeEdit, QTimeEdit, QSpinBox {
  background: $surface; border: 1px solid $border; border-radius: 8px; padding: 7px 10px;
  selection-background-color: $primary; selection-color: white; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus { border-color: $accent; }
QDateEdit:disabled, QDateTimeEdit:disabled, QLineEdit:disabled { color: $disabled; }
QComboBox QAbstractItemView, QMenu { background: $surface; border: 1px solid $border;
  selection-background-color: $selected; selection-color: $text; }
QCalendarWidget QWidget { background: $surface; alternate-background-color: $side; }
QCalendarWidget QAbstractItemView { selection-background-color: $primary; selection-color: white; }
QTableWidget, QListWidget { background: $alt; border: 1px solid $border; border-radius: 10px;
  alternate-background-color: $surface; gridline-color: transparent; outline: none; }
QTableWidget::item, QListWidget::item { padding: 6px; }
QTableWidget::item:selected, QListWidget::item:selected { background: $selected; color: $text; }
QHeaderView::section { background: $side; color: $muted; border: none; padding: 8px; font-weight: bold; }
QCheckBox::indicator, QTableWidget::indicator { width: 17px; height: 17px; border: 2px solid $muted;
  border-radius: 4px; background: $bg; }
QCheckBox::indicator:checked, QTableWidget::indicator:checked { background: $green; border-color: $green; }
QProgressBar { background: $hover; border: none; border-radius: 5px; max-height: 10px; }
QProgressBar::chunk { background: $green; border-radius: 5px; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: $border; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
""")


def style(name: str) -> str:
    """Selects the theme and returns its style sheet."""
    global _current
    _current = name
    return _STYLE.substitute(PALETTES[name])


def color(key: str) -> str:
    return PALETTES[_current][key]
