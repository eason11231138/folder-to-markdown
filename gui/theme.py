# -*- coding: utf-8 -*-
"""鐵灰色系深色風格：平面、1px 細邊框、小圓角，不用漸層（與影片庫工具同一套配色）。"""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QFont, QFontDatabase

DARK = {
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
    "btn_hover": "#3B414C",
    "btn_hover_border": "#4A5160",
    "disabled": "#6B7382",
    "primary_disabled": "#2E4468",
    "primary_disabled_text": "#9FB3D1",
    "scroll": "#4A5160",
    "link": "#4A5160",
    "input": "#333842",
}

# 淺色：白底面板＋淺灰畫布，文字對比符合 WCAG AA（一般文字 ≥ 4.5:1）
LIGHT = {
    "canvas": "#F5F6F8",
    "sidebar": "#FFFFFF",
    "surface": "#FFFFFF",
    "hover": "#EEF1F5",
    "border": "#D9DDE3",
    "border_accent": "#2563EB",
    "text": "#1F2328",
    "text_body": "#4B5563",
    "text_muted": "#5F6875",
    "primary": "#2563EB",
    "primary_hover": "#1D4ED8",
    "primary_pressed": "#1E40AF",
    "sel_bg": "#DCE7FB",
    "danger": "#B91C1C",
    "warning": "#92400E",
    "success": "#15803D",
    "btn_hover": "#E3E8EF",
    "btn_hover_border": "#C3C9D2",
    "disabled": "#9CA3AF",
    "primary_disabled": "#BFDBFE",
    "primary_disabled_text": "#FFFFFF",
    "scroll": "#C3C9D2",
    "link": "#9AA3B2",
    "input": "#FFFFFF",
}

PALETTES = {"dark": DARK, "light": LIGHT}

# 目前使用中的顏色（就地更新，其他模組以 from gui.theme import C 取得的仍是同一個 dict）
C = dict(DARK)
_current = "dark"

# 方塊圖色階：深藍色塊配淺色文字，深色與淺色外觀都清楚
TILE_COLORS = ["#2F4A73", "#365684", "#3D6296", "#3C6194"]
FILE_TILE = "#3A404B"
TILE_TEXT = "#F1F3F5"
TILE_TEXT_BODY = "#E5E7EB"
TILE_TEXT_MUTED = "#E5E7EB"


def current_theme() -> str:
    return _current


def palette(name: str) -> dict:
    return PALETTES.get(name, DARK)


def set_theme(name: str) -> None:
    global _current
    _current = "light" if name == "light" else "dark"
    C.clear()
    C.update(PALETTES[_current])


def system_prefers_light():
    """系統是否使用淺色。無法判斷時回傳 None。"""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            scheme = hints.colorScheme()
            if scheme == Qt.ColorScheme.Light:
                return True
            if scheme == Qt.ColorScheme.Dark:
                return False
    except Exception:
        pass
    if sys.platform.startswith("win"):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                return bool(val)
        except OSError:
            return None
    return None


def resolve_theme(choice: str) -> str:
    """choice: dark / light / system。跟隨系統但無法判斷時用深色。"""
    if choice in ("dark", "light"):
        return choice
    light = system_prefers_light()
    return "light" if light else "dark"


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


def _arrow_path() -> str:
    """依目前外觀產生下拉箭頭小圖，放在暫存資料夾（不動程式資料夾）。"""
    import tempfile
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF
    path = os.path.join(tempfile.gettempdir(), f"f2md_arrow_{_current}.png")
    if not os.path.isfile(path):
        img = QImage(20, 12, QImage.Format.Format_ARGB32)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(0, 0, 0, 0))
        p.setBrush(QColor(C["text_body"]))
        p.drawPolygon(QPolygonF([QPointF(1, 1), QPointF(19, 1), QPointF(10, 11)]))
        p.end()
        img.save(path, "PNG")
    return path.replace(chr(92), "/")


def qss() -> str:
    arrow = _arrow_path()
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
    QPushButton:hover {{ background-color: {c["btn_hover"]}; border-color: {c["btn_hover_border"]}; }}
    QPushButton:disabled {{ color: {c["disabled"]}; border-color: {c["border"]}; background-color: {c["surface"]}; }}
    QPushButton[kind="primary"] {{ background-color: {c["primary"]}; border-color: {c["primary"]}; color: #ffffff; font-weight: 600; }}
    QPushButton[kind="primary"]:hover {{ background-color: {c["primary_hover"]}; }}
    QPushButton[kind="primary"]:pressed {{ background-color: {c["primary_pressed"]}; }}
    QPushButton[kind="primary"]:disabled {{ background-color: {c["primary_disabled"]}; border-color: {c["primary_disabled"]}; color: {c["primary_disabled_text"]}; }}
    QPushButton[kind="small"] {{ padding: 3px 10px; border-radius: 5px; font-size: 12px; }}
    QPushButton[seg="true"] {{
        background: transparent; border: 1px solid transparent; border-radius: 4px;
        padding: 4px 10px; min-height: 18px; color: {c["text_body"]};
    }}
    QPushButton[seg="true"]:hover {{ background-color: {c["hover"]}; color: {c["text"]}; }}
    QPushButton[seg="true"]:checked {{ background-color: {c["primary"]}; border-color: {c["primary"]}; color: #ffffff; font-weight: 600; }}
    QPushButton[seg="true"]:disabled {{ color: {c["disabled"]}; background: transparent; }}
    QPushButton#Crumb {{ background: transparent; border: none; color: {c["text_body"]}; padding: 2px 6px; }}
    QPushButton#Crumb:hover {{ color: {c["text"]}; background-color: {c["hover"]}; }}
    QPushButton#Crumb:disabled {{ color: {c["text"]}; background: transparent; font-weight: 600; }}
    QLineEdit, QSpinBox, QComboBox, QListWidget {{
        background-color: {c["input"]}; color: {c["text"]};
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
    QCheckBox:disabled {{ color: {c["disabled"]}; }}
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
    QScrollBar::handle:vertical {{ background: {c["scroll"]}; border-radius: 4px; min-height: 30px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {c["scroll"]}; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QToolTip {{ background-color: {c["sidebar"]}; color: {c["text"]}; border: 1px solid {c["border"]}; padding: 4px 6px; }}
    QComboBox {{ background-color: {c["input"]}; border: 1px solid {c["border"]}; border-radius: 6px; padding: 3px 26px 3px 8px; min-height: 22px; }}
    QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 22px; border: none; }}
    QComboBox::down-arrow {{ image: url("{arrow}"); width: 10px; height: 6px; margin-right: 8px; }}
    QComboBox QAbstractItemView {{ background-color: {c["surface"]}; color: {c["text"]}; selection-background-color: {c["sel_bg"]}; selection-color: {c["text"]}; border: 1px solid {c["border"]}; }}
    QComboBox:disabled {{ color: {c["disabled"]}; }}
    QMenu {{ background-color: {c["surface"]}; border: 1px solid {c["border"]}; }}
    QMenu::item:selected {{ background-color: {c["sel_bg"]}; }}
    """
