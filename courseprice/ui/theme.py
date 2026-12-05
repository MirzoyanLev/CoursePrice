"""Единая палитра и оформление Qt. Размеры заданы для рабочего места аналитика."""
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..config import RESOURCE_DIR


@dataclass(frozen=True)
class Palette:
    canvas: str
    surface: str
    toolbar: str
    ink: str
    muted: str
    border: str
    alternate: str
    selected: str
    accent: str
    accent_hover: str
    accent_ink: str
    nav: str
    nav_ink: str
    nav_active: str
    danger: str
    positive: str
    chart_secondary: str


LIGHT = Palette("#F2F5F6", "#FFFFFF", "#E9EFF0", "#172D32", "#4E656C", "#CBD7DA",
                "#F4F7F7", "#CFE7E5", "#0A7068", "#085B55", "#FFFFFF",
                "#182E35", "#D7E5E7", "#31535A", "#AD3A30", "#0E7355", "#A87536")
DARK = Palette("#19262B", "#223337", "#2B3D42", "#EAF1F2", "#B6C8CE", "#496168",
               "#27393E", "#34565B", "#79D6C8", "#A5E8DE", "#152D30",
               "#122229", "#D5E4E7", "#31545C", "#FF9D8F", "#8FE4C3", "#DCAF6C")

CURRENT = LIGHT


def palette():
    return CURRENT


def initialize_font(app):
    for path in (RESOURCE_DIR / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    families = QFontDatabase.families()
    family = "PT Sans" if "PT Sans" in families else ("Segoe UI" if "Segoe UI" in families else "DejaVu Sans")
    app.setFont(QFont(family, 10))


def icon(name, color=None, size=20):
    # Используем оригинальные пути из Lucide; меняем только цвет штрихов.
    file = RESOURCE_DIR / "icons" / f"{name}.svg"
    if not file.exists():
        return QIcon()
    content = file.read_text(encoding="utf-8").replace("currentColor", color or CURRENT.ink)
    renderer = QSvgRenderer(QByteArray(content.encode("utf-8")))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def apply_theme(app, mode):
    global CURRENT
    mode = "dark" if mode == "dark" else "light"
    CURRENT = DARK if mode == "dark" else LIGHT
    p = CURRENT
    arrow_down=(RESOURCE_DIR/"icons"/f"chevron-down-{mode}.svg").as_posix()
    arrow_up=(RESOURCE_DIR/"icons"/f"chevron-up-{mode}.svg").as_posix()
    check_icon=(RESOURCE_DIR/"icons"/f"check-{mode}.svg").as_posix()
    # Все цвета связаны с семантическими токенами, включая поля в диалогах.
    app.setStyle("Fusion")
    app.setStyleSheet(f"""
      QWidget {{color:{p.ink}; background:{p.canvas}; font-size: 13px;}}
      QMainWindow, QDialog {{background:{p.canvas};}}
      QLabel {{background:transparent;}}
      QLabel#PageTitle {{font-size:27px;font-weight:700;color:{p.ink};}}
      QLabel#Subtitle {{color:{p.muted};font-size:13px;}}
      QLabel#Section {{font-weight:700; font-size:15px;}}
      QLabel#MetricValue {{font-weight:700; font-size:26px;}}
      QLabel#MetricLabel {{font-size:12px;color:{p.muted};}}
      QLabel#Muted {{color:{p.muted};}}
      QLabel#Error {{color:{p.danger};font-weight:600;}}
      QLabel#Positive {{color:{p.positive};font-weight:600;}}
      QFrame#Panel, QWidget#Panel {{background:{p.surface};border:1px solid {p.border};}}
      QFrame#Rail, QWidget#Rail {{background:{p.nav};color:{p.nav_ink};}}
      QFrame#Rail QLabel {{color:{p.nav_ink};}}
      QFrame#Rail QLabel#Brand {{font-size:21px;font-weight:700;color:white;}}
      QFrame#Rail QLabel#Group {{font-size:11px;color:#B5CDD0;font-weight:600;}}
      QFrame#Rail QPushButton {{background:transparent;color:{p.nav_ink};border:0;
          text-align:left;padding:7px 12px;border-radius:3px;min-height:23px;}}
      QFrame#Rail QPushButton:hover {{background:#27454D;}}
      QFrame#Rail QPushButton:checked {{background:{p.nav_active};color:white;font-weight:700;}}
      QFrame#Rail QPushButton:focus {{border:1px solid #8CD4CA;}}
      QFrame#Topbar {{background:{p.surface};border-bottom:1px solid {p.border};}}
      QPushButton {{background:{p.surface};color:{p.ink};border:1px solid {p.border};
          padding:6px 11px;min-height:23px;border-radius:3px;}}
      QPushButton:hover {{background:{p.toolbar};border-color:{p.muted};}}
      QPushButton:pressed {{background:{p.selected};}}
      QPushButton:focus {{border:2px solid {p.accent};padding:5px 10px;}}
      QPushButton:disabled {{color:{p.muted};background:{p.toolbar};border-color:{p.border};}}
      QPushButton#Primary {{background:{p.accent};border-color:{p.accent};color:{p.accent_ink};
          font-weight:700;}}
      QPushButton#Primary:hover {{background:{p.accent_hover};}}
      QPushButton#Primary:focus {{border:2px solid {p.ink};}}
      QPushButton#Primary:disabled {{background:{p.toolbar};color:{p.muted};border-color:{p.border};}}
      QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QDateEdit,QTextEdit,QPlainTextEdit {{
          background:{p.surface};border:1px solid {p.border};border-radius:3px;
          padding:5px 8px;min-height:23px;selection-background-color:{p.accent};
          selection-color:{p.accent_ink};}}
      QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QDateEdit:focus,
      QTextEdit:focus,QPlainTextEdit:focus {{border:2px solid {p.accent};padding:4px 7px;}}
      QComboBox QAbstractItemView {{background:{p.surface};selection-background-color:{p.selected};
          selection-color:{p.ink};border:1px solid {p.border};}}
      QComboBox::drop-down {{subcontrol-origin:padding;subcontrol-position:top right;
          width:21px;border:none;}}
      QComboBox::down-arrow,QDateEdit::down-arrow {{image:url("{arrow_down}");width:13px;height:13px;}}
      QDateEdit::drop-down {{width:21px;border:none;}}
      QSpinBox::up-button,QDoubleSpinBox::up-button {{subcontrol-origin:border;subcontrol-position:top right;
          width:19px;border:none;}}
      QSpinBox::down-button,QDoubleSpinBox::down-button {{subcontrol-origin:border;subcontrol-position:bottom right;
          width:19px;border:none;}}
      QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {{image:url("{arrow_up}");width:12px;height:12px;}}
      QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {{image:url("{arrow_down}");width:12px;height:12px;}}
      QCheckBox {{background:transparent;spacing:7px;}}
      QCheckBox::indicator {{width:15px;height:15px;border:1px solid {p.muted};
          border-radius:2px;background:{p.surface};}}
      QCheckBox::indicator:checked {{background:{p.accent};border:1px solid {p.accent};image:url("{check_icon}");}}
      QCheckBox::indicator:focus {{border:2px solid {p.accent};}}
      QTableView {{background:{p.surface};alternate-background-color:{p.alternate};
          border:1px solid {p.border};gridline-color:{p.border};selection-background-color:{p.selected};
          selection-color:{p.ink};outline:0;}}
      QTableView::item {{padding:5px 8px;border-bottom:1px solid {p.border};}}
      QTableView::item:selected {{background:{p.selected};color:{p.ink};}}
      QHeaderView::section {{background:{p.toolbar};color:{p.ink};font-weight:700;
          padding:7px;border:0;border-bottom:1px solid {p.border};border-right:1px solid {p.border};}}
      QScrollBar:vertical {{background:{p.canvas};width:11px;margin:0;}}
      QScrollBar::handle:vertical {{background:{p.border};min-height:25px;border-radius:3px;}}
      QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
      QScrollBar:horizontal {{background:{p.canvas};height:11px;}}
      QScrollBar::handle:horizontal {{background:{p.border};min-width:25px;border-radius:3px;}}
      QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{width:0;}}
      QStatusBar, QMenuBar {{background:{p.surface};color:{p.ink};border-top:1px solid {p.border};}}
      QMenuBar::item:selected,QMenu::item:selected {{background:{p.selected};}}
      QMenu {{background:{p.surface};border:1px solid {p.border};padding:5px;}}
      QMenu::item {{padding:6px 25px;}}
      QTabWidget::pane {{border:1px solid {p.border};background:{p.surface};}}
      QTabBar::tab {{background:{p.toolbar};padding:9px 16px;border-bottom:2px solid {p.border};}}
      QTabBar::tab:selected {{color:{p.accent};border-bottom:2px solid {p.accent};background:{p.surface};}}
      QSplitter::handle {{background:{p.border};width:3px;height:3px;}}
      QProgressBar {{border:1px solid {p.border};background:{p.surface};text-align:center;}}
      QProgressBar::chunk {{background:{p.accent};}}
    """)

