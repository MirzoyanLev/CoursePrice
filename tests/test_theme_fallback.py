"""Неизвестная настройка темы возвращает светлую палитру."""
from PySide6.QtWidgets import QApplication
from courseprice.ui import theme


def test_unknown_theme_uses_real_light_resources():
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app, 'unknown')
    assert theme.palette() == theme.LIGHT
    assert 'chevron-down-light.svg' in app.styleSheet()
