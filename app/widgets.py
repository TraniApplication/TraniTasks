"""Widgets shared by the screens."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLabel, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem)

from .i18n import tr


def label(text="", name=""):
    w = QLabel(text)
    w.setObjectName(name)
    w.setTextFormat(Qt.PlainText)  # user text is never read as HTML
    return w


def button(text, slot, primary=False):
    b = QPushButton(text)
    if primary:
        b.setObjectName("primary")
    b.setAutoDefault(False)
    b.clicked.connect(lambda _=False: slot())
    return b


def table(headers, stretch_column):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(38)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    head = t.horizontalHeader()
    head.setSectionResizeMode(QHeaderView.ResizeToContents)
    head.setSectionResizeMode(stretch_column, QHeaderView.Stretch)
    return t


def cell(text, color=None, tooltip=""):
    item = QTableWidgetItem(text)
    if color:
        item.setForeground(QColor(color))
    if tooltip:
        item.setToolTip(tooltip)
    return item


def confirm(parent, title, text, action=None) -> bool:
    box = QMessageBox(QMessageBox.Question, title, text, parent=parent)
    box.setTextFormat(Qt.PlainText)
    yes = box.addButton(action or tr("delete"), QMessageBox.DestructiveRole)
    no = box.addButton(tr("cancel"), QMessageBox.RejectRole)
    box.setDefaultButton(no)
    box.exec()
    return box.clickedButton() is yes


def inform(parent, title, text):
    box = QMessageBox(QMessageBox.Information, title, text, parent=parent)
    box.setTextFormat(Qt.PlainText)
    box.exec()
