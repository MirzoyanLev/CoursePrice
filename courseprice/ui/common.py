"""Повторно используемые элементы форм, таблиц и интерактивных графиков."""
from datetime import date
import math
import traceback

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QObject, Signal, QRunnable, QThreadPool
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
                               QTableView, QHeaderView, QAbstractItemView, QComboBox,
                               QMessageBox, QSizePolicy, QLineEdit, QDialog, QFileDialog)
from PySide6.QtGui import QColor

from . import theme


def money(value):
    return "—" if value is None else f"{value:,.0f}".replace(",", " ") + " ₽"


def number(value):
    return "—" if value is None else f"{value:,.0f}".replace(",", " ")


def decimal(value):
    return "—" if value is None else f"{value:.2f}".replace(".", ",")


def percent(value):
    return "—" if value is None else f"{value:+.1f}%".replace(".", ",")


def short_date(value):
    return str(value or "")[:10]


def label(text="", name=None):
    result = QLabel(text)
    if name:
        result.setObjectName(name)
    return result


def button(text, icon_name=None, primary=False, callback=None):
    result = QPushButton(text)
    if primary:
        result.setObjectName("Primary")
    if icon_name:
        color = theme.palette().accent_ink if primary else theme.palette().ink
        result.setIcon(theme.icon(icon_name, color, 18))
        result.setProperty("iconName", icon_name)
        result.setToolTip(text)
    if callback:
        result.clicked.connect(callback)
    return result


def combo(items, first=None):
    result = QComboBox()
    result.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    result.setMinimumContentsLength(12)
    if first is not None:
        result.addItem(first, "")
    for item in items:
        if isinstance(item, tuple):
            result.addItem(str(item[0]), item[1])
        else:
            result.addItem(str(item), str(item))
    return result


def selected(control):
    return control.currentData() if control.currentData() is not None else control.currentText()


def set_combo(control, items, first=None, previous=None):
    prior = selected(control) if previous is None else previous
    was_blocked = control.blockSignals(True)
    try:
        control.clear()
        if first is not None:
            control.addItem(first, "")
        for item in items:
            control.addItem(str(item[0]), item[1]) if isinstance(item, tuple) else control.addItem(str(item), str(item))
        index = control.findData(prior)
        if index >= 0:
            control.setCurrentIndex(index)
    finally:
        control.blockSignals(was_blocked)


def form_row(layout, name, widget):
    widget.setAccessibleName(name)
    title = QLabel(name)
    title.setBuddy(widget)
    layout.addRow(title, widget)


def show_error(parent, exc):
    QMessageBox.warning(parent, "Операция не выполнена", str(exc))


def confirm(parent, title, message):
    return QMessageBox.question(parent, title, message,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes


class TableModel(QAbstractTableModel):
    def __init__(self, columns, rows=None):
        super().__init__()
        self.columns = columns
        self.rows = rows or []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        key, title, formatter = self.columns[index.column()]
        value = self.rows[index.row()].get(key)
        if role == Qt.ItemDataRole.DisplayRole:
            return formatter(value) if formatter else ("—" if value is None else str(value))
        if role == Qt.ItemDataRole.ToolTipRole:
            return formatter(value) if formatter else ("" if value is None else str(value))
        if role == Qt.ItemDataRole.TextAlignmentRole and isinstance(value, (int, float)):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole and key == "change" and value is not None:
            return QColor(theme.palette().positive if value <= 0 else theme.palette().danger)
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            size = len(self.columns) if orientation == Qt.Orientation.Horizontal else len(self.rows)
            if 0 <= section < size:
                return self.columns[section][1] if orientation == Qt.Orientation.Horizontal else section+1
        return None

    def replace(self, rows):
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        if not 0 <= column < len(self.columns):
            return
        key = self.columns[column][0]
        self.layoutAboutToBeChanged.emit()
        present = [r for r in self.rows if r.get(key) is not None]
        missing = [r for r in self.rows if r.get(key) is None]
        present.sort(key=lambda r: r[key].casefold() if isinstance(r[key], str) else r[key],
                     reverse=order == Qt.SortOrder.DescendingOrder)
        self.rows = present + missing
        self.layoutChanged.emit()


class DataTable(QTableView):
    def __init__(self, columns, rows=None, stretch=0, sort=True):
        super().__init__()
        self.model_data = TableModel(columns, rows)
        self.setModel(self.model_data)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(34)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        if 0 <= stretch < len(columns):
            header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        for i in range(len(columns)):
            if i != stretch:
                self.setColumnWidth(i, 132)
        if sort:
            self.setSortingEnabled(True)
        self.setMinimumHeight(130)

    def fill(self, rows):
        self.model_data.replace(rows)

    def current(self):
        row = self.currentIndex().row()
        return self.model_data.rows[row] if 0 <= row < len(self.model_data.rows) else None


class Panel(QFrame):
    def __init__(self, title=None):
        super().__init__()
        self.setObjectName("Panel")
        self.content = QVBoxLayout(self)
        self.content.setContentsMargins(15, 13, 15, 13)
        self.content.setSpacing(10)
        if title:
            self.content.addWidget(label(title, "Section"))


class Page(QWidget):
    def __init__(self, window, title, subtitle=""):
        super().__init__()
        self.window = window
        self.api = window.api
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(22, 18, 22, 18)
        self.layout.setSpacing(12)
        title_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(3)
        title_box.addWidget(label(title, "PageTitle"))
        if subtitle:
            note = label(subtitle, "Subtitle")
            note.setWordWrap(True)
            title_box.addWidget(note)
        title_row.addLayout(title_box, 1)
        self.layout.addLayout(title_row)
        self.actions = title_row

    def refresh(self):
        pass

    def reload(self):
        try:
            self.refresh()
        except Exception as exc:
            self.window.message(str(exc), error=True)

    def notify(self, text):
        self.window.message(text)


class TaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()


class Worker(QRunnable):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.signals = TaskSignals()

    def run(self):
        try:
            self.signals.succeeded.emit(self.callback())
        except Exception as exc:
            self.signals.failed.emit(str(exc))
        finally:
            self.signals.finished.emit()


def run_task(owner, callback, done, control=None, error=None):
    # Длительная операция выполняется вне GUI-потока. Кнопка блокируется,
    # пока сигнал о завершении не вернет управление форме.
    job = Worker(callback)
    if not hasattr(owner, "_jobs"):
        owner._jobs = set()
    owner._jobs.add(job)
    if control:
        control.setEnabled(False)
    job.signals.succeeded.connect(done)
    job.signals.failed.connect(error or (lambda text: show_error(owner, text)))
    def cleanup():
        owner._jobs.discard(job)
        if control:
            control.setEnabled(True)
    job.signals.finished.connect(cleanup)
    QThreadPool.globalInstance().start(job)


class RussianDateAxis(pg.DateAxisItem):
    def tickStrings(self, values, scale, spacing):
        from datetime import datetime, timezone
        return [datetime.fromtimestamp(value,timezone.utc).strftime("%d.%m") for value in values]


class Chart(pg.PlotWidget):
    def __init__(self, dates=False, y_label="Цена, тыс. ₽"):
        axis = {"bottom": RussianDateAxis(orientation="bottom")} if dates else None
        super().__init__(axisItems=axis)
        self.dates = dates
        self.setMinimumHeight(170)
        self.setLabel("left", y_label)
        self.plotItem.hideButtons()
        self.plotItem.setMenuEnabled(False)
        self.showGrid(x=False, y=True, alpha=0.16)
        self.update_theme()
        self.setMouseEnabled(x=True, y=True)
        self.setAntialiasing(True)

    def update_theme(self):
        p = theme.palette()
        self.setBackground(p.surface)
        for axis in ("left", "bottom"):
            self.getAxis(axis).setPen(pg.mkPen(p.border))
            self.getAxis(axis).setTextPen(pg.mkPen(p.muted))
        self.setLabel("left", self.getAxis("left").labelText, color=p.muted)

    def line(self, x, y, name=None, secondary=False, dashed=False, symbols=True):
        p = theme.palette()
        color = p.chart_secondary if secondary else p.accent
        style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
        return self.plot(x, y, pen=pg.mkPen(color, width=2, style=style), name=name,
                         symbol="o" if symbols else None, symbolSize=5,
                         symbolPen=color, symbolBrush=p.surface, connect="finite")

    def bars(self, positions, heights, labels=None, highlight=None):
        self.clear()
        p = theme.palette()
        colors = [p.chart_secondary if i==highlight else p.accent for i in range(len(positions))]
        bars = pg.BarGraphItem(x=positions, height=heights, width=0.68,
                               brushes=[pg.mkBrush(color) for color in colors],
                               pens=[pg.mkPen(color) for color in colors])
        self.addItem(bars)
        if labels:
            self.getAxis("bottom").setTicks([list(zip(positions, labels))])
        self.enableAutoRange()

    def note(self, message):
        self.clear()
        item = pg.TextItem(message, color=theme.palette().muted, anchor=(0.5, 0.5))
        self.addItem(item)
        item.setPos(0.5, 0.5)
        self.setRange(xRange=(0, 1), yRange=(0, 1), padding=0)


def unix_dates(days):
    from datetime import datetime, timezone
    return [datetime.combine(date.fromisoformat(d), datetime.min.time(), timezone.utc).timestamp()
            for d in days]


def file_output(parent, suggested, default_dir=""):
    from pathlib import Path
    path = str(Path(default_dir) / suggested) if default_dir else suggested
    target, chosen = QFileDialog.getSaveFileName(parent, "Сохранить отчет", path,
                                                "Excel (*.xlsx);;Word (*.docx);;CSV (*.csv)")
    if not target:
        return ""
    suffix = ".docx" if "Word" in chosen else ".csv" if "CSV" in chosen else ".xlsx"
    return str(Path(target).with_suffix(suffix))

