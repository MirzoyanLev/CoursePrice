"""Проверки общего поведения таблиц и выпадающих списков Qt."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from courseprice.ui.common import TableModel, combo, set_combo


def test_table_zero_tooltip_and_sort():
    model = TableModel([('price', 'Цена', None)], [{'price':None},{'price':0},{'price':12}])
    model.sort(0, Qt.SortOrder.DescendingOrder)
    assert [row['price'] for row in model.rows] == [12,0,None]
    assert model.data(model.index(1,0), Qt.ItemDataRole.ToolTipRole) == '0'
    assert model.headerData(9, Qt.Orientation.Horizontal) is None
    model.sort(-1)
    assert [row['price'] for row in model.rows] == [12,0,None]


def test_combo_preserves_signal_state_and_selection():
    app = QApplication.instance() or QApplication([])
    control = combo(['A','B'])
    control.setCurrentIndex(1)
    control.blockSignals(True)
    set_combo(control, ['B','C'])
    assert control.signalsBlocked()
    assert control.currentData() == 'B'
