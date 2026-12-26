# -*- coding: utf-8 -*-
"""鐵灰色系深色風格：平面、1px 細邊框、小圓角，不用漸層（與影片庫工具同一套配色）。"""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QFont, QFontDatabase

C = {
    "canvas": "#22252A",
    "sidebar": "#1A1D21",
    "surface": "#2A2E35",
    "hover": "#333842",
    "border": "#3D434F",
    "border_accent": "#5B9BF8",
    "text": "#F1F3F5",
    "text_body": "#B8C0CC",
    "text_muted": "#939CAD",
    "primary": "#3B82F6",
    "primary_hover": "#2563EB",
    "primary_pressed": "#1D4ED8",
    "sel_bg": "#2C3A52",
    "danger": "#FCA5A5",
    "warning": "#FBBF24",
    "success": "#4ADE80",
}

# 方塊圖用的資料夾色階（由深到淺，依層級）
TILE_COLORS = ["#2F4A73", "#365684", "#3D6296", "#456DA6"]
FILE_TILE = "#3A404B"

FONT_FILES = [
    "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
]


def font_families() -> list:
    if sys.platform.startswith("win"):
        return ["Inter", "Segoe UI", "Microsoft JhengHei UI", "Microsoft JhengHei"]
    if sys.platform == "darwin":
        return ["Inter", "PingFang TC", "Heiti TC"]
    return ["Inter", "Noto Sans CJK TC", "Noto Sans CJK JP"]


def mono_families() -> list:
    if sys.platform.startswith("win"):
        return ["Cascadia Mono", "Consolas", "Microsoft JhengHei UI"]
    if sys.platform == "darwin":
        return ["Menlo", "PingFang TC"]
    return ["Noto Sans Mono CJK TC", "Noto Sans Mono", "DejaVu Sans Mono", "Noto Sans CJK TC"]


def load_fonts() -> None:
    for p in FONT_FILES:
        if os.path.isfile(p):
            QFontDatabase.addApplicationFont(p)


def ui_font(size: int = 13, weight: int = 400) -> QFont:
    f = QFont()
    f.setFamilies(font_families())
    f.setPixelSize(size)
    f.setWeight(QFont.Weight(weight))
    return f


def mono_font(size: int = 13) -> QFont:
    f = QFont()
    f.setFamilies(mono_families())
    f.setPixelSize(size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    return f


def qss() -> str:
    fam = ", ".join(f'"{f}"' for f in font_families())
    mono = ", ".join(f'"{f}"' for f in mono_families())
    c = C
    return f"""
    QMainWindow, QWidget#Root {{ background-color: {c["canvas"]}; }}
    QWidget {{ color: {c["text"]}; font-family: {fam}; font-size: 13px; }}
    QLabel {{ background: transparent; }}
    QLabel#Muted {{ color: {c["text_body"]}; }}
    QLabel#Hint {{ color: {c["text_muted"]}; font-size: 12px; }}
    QLabel#Path {{ color: {c["text_body"]}; }}
    QLabel#Brand {{ color: {c["text"]}; font-size: 16px; font-weight: 700; }}
    QLabel#SectionTitle {{ color: {c["text_body"]}; font-size: 12px; font-weight: 600; }}
    QLabel#Status {{ color: {c["text_muted"]}; font-size: 12px; }}
    QLabel#Warn {{ color: {c["warning"]}; font-size: 12px; }}
    QLabel#Empty {{ color: {c["text_muted"]}; font-size: 15px; }}
    QFrame#Sidebar {{ background-color: {c["sidebar"]}; border-right: 1px solid {c["border"]}; }}
    QFrame#TopBar {{ background-color: {c["canvas"]}; border-bottom: 1px solid {c["border"]}; }}
    QFrame#BottomBar {{ background-color: {c["canvas"]}; border-top: 1px solid {c["border"]}; }}
    QFrame#ToolRow {{ background: transparent; }}
    QFrame#Segment {{ background-color: {c["sidebar"]}; border: 1px solid {c["border"]}; border-radius: 6px; }}
    QPushButton {{
        background-color: {c["hover"]}; color: {c["text"]};
        border: 1px solid {c["border"]}; border-radius: 6px;
        padding: 6px 14px; min-height: 20px; font-weight: 500;
    }}
    QPushButton:hover {{ background-color: #3B414C; border-color: #4A5160; }}
    QPushButton:disabled {{ color: #6B7382; border-color: {c["border"]}; background-color: {c["surface"]}; }}
    QPushButton[kind="primary"] {{ background-color: {c["primary"]}; border-color: {c["primary"]}; color: #ffffff; font-weight: 600; }}
    QPushButton[kind="primary"]:hover {{ background-color: {c["primary_hover"]}; }}
    QPushButton[kind="primary"]:pressed {{ background-color: {c["primary_pressed"]}; }}
    QPushButton[kind="primary"]:disabled {{ background-color: #2E4468; border-color: #2E4468; color: #9FB3D1; }}
    QPushButton[kind="small"] {{ padding: 3px 10px; border-radius: 5px; font-size: 12px; }}
    QPushButton[seg="true"] {{
        background: transparent; border: 1px solid transparent; border-radius: 4px;
        padding: 4px 10px; min-height: 18px; color: {c["text_body"]};
    }}
    QPushButton[seg="true"]:hover {{ background-color: {c["hover"]}; color: {c["text"]}; }}
    QPushButton[seg="true"]:checked {{ background-color: {c["primary"]}; border-color: {c["primary"]}; color: #ffffff; font-weight: 600; }}
    QPushButton[seg="true"]:disabled {{ color: #6B7382; background: transparent; }}
    QPushButton#Crumb {{ background: transparent; border: none; color: {c["text_body"]}; padding: 2px 6px; }}
    QPushButton#Crumb:hover {{ color: {c["text"]}; background-color: {c["hover"]}; }}
    QPushButton#Crumb:disabled {{ color: {c["text"]}; background: transparent; font-weight: 600; }}
    QLineEdit, QSpinBox, QListWidget {{
        background-color: {c["hover"]}; color: {c["text"]};
        border: 1px solid {c["border"]}; border-radius: 6px; padding: 4px 8px;
        selection-background-color: {c["sel_bg"]};
    }}
    QLineEdit {{ min-height: 22px; }}
    QSpinBox {{ min-height: 22px; min-width: 70px; }}
    QLineEdit:focus, QSpinBox:focus {{ border-color: {c["border_accent"]}; }}
    QListWidget {{ background-color: {c["surface"]}; padding: 2px; outline: none; }}
    QListWidget::item {{ padding: 3px 6px; border-radius: 4px; }}
    QListWidget::item:selected {{ background-color: {c["sel_bg"]}; }}
    QPlainTextEdit {{
        background-color: {c["surface"]}; color: {c["text"]};
        border: 1px solid {c["border"]}; border-radius: 8px; padding: 10px;
        font-family: {mono}; font-size: 13px;
        selection-background-color: {c["sel_bg"]};
    }}
    QCheckBox {{ spacing: 8px; color: {c["text_body"]}; }}
    QCheckBox:disabled {{ color: #6B7382; }}
    QCheckBox::indicator {{ width: 15px; height: 15px; border: 1px solid {c["border"]}; border-radius: 4px; background: {c["hover"]}; }}
    QCheckBox::indicator:checked {{ background: {c["primary"]}; border-color: {c["primary"]}; }}
    QTabWidget::pane {{ border: none; background: transparent; top: -1px; }}
    QTabBar::tab {{
        background: transparent; color: {c["text_body"]}; padding: 8px 18px;
        border-bottom: 2px solid transparent; margin-right: 4px;
    }}
    QTabBar::tab:hover {{ color: {c["text"]}; }}
    QTabBar::tab:selected {{ color: {c["text"]}; border-bottom: 2px solid {c["primary"]}; font-weight: 600; }}
    QGraphicsView {{ background-color: {c["surface"]}; border: 1px solid {c["border"]}; border-radius: 8px; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #4A5160; border-radius: 4px; min-height: 30px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: #4A5160; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QToolTip {{ background-color: {c["sidebar"]}; color: {c["text"]}; border: 1px solid {c["border"]}; padding: 4px 6px; }}
    QComboBox {{ background-color: {c["hover"]}; border: 1px solid {c["border"]}; border-radius: 6px; padding: 3px 8px; min-height: 22px; }}
    QComboBox QAbstractItemView {{ background-color: {c["surface"]}; selection-background-color: {c["sel_bg"]}; }}
    QMenu {{ background-color: {c["surface"]}; border: 1px solid {c["border"]}; }}
    QMenu::item:selected {{ background-color: {c["sel_bg"]}; }}
    """
