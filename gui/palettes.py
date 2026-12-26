# -*- coding: utf-8 -*-
"""圖像配色：樹狀圖與方塊圖共用的 5 組配色，深色與淺色外觀各自調色。

每一組在同一種外觀下，所有色塊都落在「淺字可讀」或「深字可讀」的同一側，
因此層級越深、顏色越淺時，文字對比仍符合 WCAG AA（≥ 4.5:1）。
文字顏色依色塊亮度自動選擇（淺字或深字，取對比較高者）。
"""
from __future__ import annotations

import colorsys

from gui import theme

PALETTE_IDS = ("iron", "forest", "sunset", "morandi", "distinct")
DEFAULT_PALETTE = "iron"
MAX_SHADE_LEVEL = 5          # 第 5 層以後沿用第 5 層的顏色

LIGHT_TEXT = "#F8FAFC"
DARK_TEXT = "#111827"

# 單色系：base 色相，levels 為第 1～5 層的亮度（HLS 的 L）
_MONO = {
    # v1.3：提高飽和度與亮度；levels 為第 1～5 層的亮度（HLS 的 L），sat 為第 1～5 層的飽和度
    "iron": {"hue": 221,
             "sat": {"dark": [0.92, 0.90, 0.88, 0.86, 0.84], "light": [0.86, 0.84, 0.82, 0.80, 0.78]},
             "dark": [0.44, 0.465, 0.49, 0.51, 0.525],
             "light": [0.45, 0.47, 0.49, 0.51, 0.525]},
    "forest": {"hue": 145,
               "sat": {"dark": [0.78, 0.75, 0.72, 0.69, 0.66], "light": [0.72, 0.69, 0.66, 0.63, 0.60]},
               "dark": [0.40, 0.445, 0.49, 0.535, 0.58],
               "light": [0.37, 0.415, 0.46, 0.505, 0.55]},
    # 暖陽：第 1 層亮橘，越往下越偏金黃
    "sunset": {"hue": [20, 26, 32, 38, 44],
               "sat": {"dark": [0.96, 0.95, 0.94, 0.93, 0.92], "light": [0.94, 0.93, 0.92, 0.91, 0.90]},
               "dark": [0.50, 0.535, 0.57, 0.605, 0.64],
               "light": [0.48, 0.515, 0.55, 0.585, 0.62]},
}

# 莫蘭迪：低飽和的灰粉、灰綠、灰藍，依第一層資料夾輪流使用，再依層級稍微變淺。v1.3 稍微提亮，保留柔和感。
_MORANDI = {
    "hues": [(355, 0.26), (105, 0.21), (215, 0.24)],
    "dark": [0.64, 0.665, 0.69, 0.715, 0.74],
    "light": [0.62, 0.645, 0.67, 0.695, 0.72],
}

# 多彩高辨識：Okabe–Ito 色盲友善配色；每個第一層資料夾一種顏色，子項目沿用並依層級變淺。
# v1.3：第 1 層直接用原色（鮮豔版）。藍色 #0072B2 配淺字，變淺時會經過對比不足的區間，
# 因此改從往白混合 0.22 的亮藍開始（配深字）。
OKABE_ITO = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7"]
_DISTINCT = {
    "dark": {"start": [0.0, 0.0, 0.0, 0.0, 0.22, 0.0, 0.0], "step": 0.09},
    "light": {"start": [0.0, 0.0, 0.0, 0.0, 0.22, 0.0, 0.0], "step": 0.06},
}

_current = DEFAULT_PALETTE


def set_palette(name: str) -> None:
    global _current
    _current = name if name in PALETTE_IDS else DEFAULT_PALETTE


def current_palette() -> str:
    return _current


# ---------------------------------------------------------------- 顏色工具
def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02X}" for c in rgb)


def _rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hsl_hex(hue: float, sat: float, light: float) -> str:
    return _hex(colorsys.hls_to_rgb((hue % 360) / 360, light, sat))


def luminance(h: str) -> float:
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def label_color(fill: str) -> str:
    """依色塊亮度自動選淺字或深字（取對比較高者）。"""
    return LIGHT_TEXT if contrast(fill, LIGHT_TEXT) >= contrast(fill, DARK_TEXT) else DARK_TEXT


def shift(h: str, t: float) -> str:
    """t > 0 往白色混合，t < 0 往黑色混合。"""
    return mix(h, "#FFFFFF", t) if t >= 0 else mix(h, "#000000", -t)


def mix(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def _level_index(level: int) -> int:
    return max(0, min(int(level) - 1, MAX_SHADE_LEVEL - 1))


# ---------------------------------------------------------------- 取色
def folder_fill(level: int, top_index: int = 0, palette: str | None = None, appearance: str | None = None) -> str:
    """資料夾色塊顏色。level：1 = 第一層（最深）；top_index：所屬第一層資料夾的序號（從 0 起）。"""
    pal = palette or _current
    if pal not in PALETTE_IDS:
        pal = DEFAULT_PALETTE
    ap = appearance or theme.current_theme()
    ap = "light" if ap == "light" else "dark"
    i = _level_index(level)
    if pal in _MONO:
        d = _MONO[pal]
        hue = d["hue"][i] if isinstance(d["hue"], list) else d["hue"]
        return hsl_hex(hue, d["sat"][ap][i], d[ap][i])
    if pal == "morandi":
        hue, sat = _MORANDI["hues"][top_index % len(_MORANDI["hues"])]
        return hsl_hex(hue, sat, _MORANDI[ap][i])
    d = _DISTINCT[ap]
    k = top_index % len(OKABE_ITO)
    return shift(OKABE_ITO[k], d["start"][k] + d["step"] * i)


def file_fill(palette: str | None = None, appearance: str | None = None) -> str:
    """檔案：由配色衍生的中性色（低飽和），與資料夾色塊區分。"""
    pal = palette or _current
    ap = appearance or theme.current_theme()
    ap = "light" if ap == "light" else "dark"
    hue = {"iron": 216, "forest": 150, "sunset": 28, "morandi": 30, "distinct": 220}.get(pal, 216)
    if ap == "dark":
        return hsl_hex(hue, 0.10, 0.27)
    return hsl_hex(hue, 0.10, 0.36)


def root_fill(appearance: str | None = None) -> str:
    """「多彩高辨識」的根節點：中性深灰／灰，和各分支的彩色區分開。"""
    ap = appearance or theme.current_theme()
    return "#3A404B" if ap != "light" else "#4B5563"


def border_color(fill: str) -> str:
    return mix(fill, "#000000", 0.25) if theme.current_theme() == "light" else mix(fill, "#FFFFFF", 0.18)


# ---------------------------------------------------------------- 檔案類型配色
# 7 種類型：從目前配色衍生。多彩高辨識直接用 Okabe–Ito；其他配色以該配色的色相為中心，
# 平均分散色相，讓類型之間容易區分，同時保有配色的味道。
_TYPE_ORDER = ("video", "image", "document", "archive", "code", "audio", "other")
_TYPE_BASE_HUE = {"iron": 221, "forest": 145, "sunset": 24, "morandi": 215, "distinct": 221}


def category_fill(category: str, palette: str | None = None, appearance: str | None = None) -> str:
    pal = palette or _current
    if pal not in PALETTE_IDS:
        pal = DEFAULT_PALETTE
    ap = appearance or theme.current_theme()
    ap = "light" if ap == "light" else "dark"
    k = _TYPE_ORDER.index(category) if category in _TYPE_ORDER else len(_TYPE_ORDER) - 1
    if category == "other":
        return hsl_hex(220, 0.06, 0.62 if ap == "dark" else 0.58)
    if pal == "distinct":
        base = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#CC79A7", "#D55E00"][k]
        return shift(base, 0.0 if ap == "dark" else 0.0)
    hue = (_TYPE_BASE_HUE[pal] + k * 60) % 360
    sat = 0.55 if pal == "morandi" else 0.78
    # 黃色系在同樣亮度下較亮，稍微調整亮度讓文字對比一致
    light = 0.62 if ap == "dark" else 0.58
    col = hsl_hex(hue, sat, light)
    # 確保深字對比足夠
    guard = 0
    while contrast(col, DARK_TEXT) < 4.5 and guard < 20:
        light += 0.02
        col = hsl_hex(hue, sat, light)
        guard += 1
    return col

# ---------------------------------------------------------------- 介面強調色
# 按鈕、選取的分段、勾選框、焦點框、選取底色、分頁底線等介面強調色，跟著目前的圖像配色。
# 深色外觀用明亮的強調色（配深色字），淺色外觀用較深的強調色（配白色字），
# 文字對比都 ≥ 4.5:1。
_ACCENT = {
    "iron":     {"dark": "#4F8FF7", "light": "#2563EB"},   # 藍
    "forest":   {"dark": "#22C55E", "light": "#15803D"},   # 綠
    "sunset":   {"dark": "#FB7A2E", "light": "#C2410C"},   # 橘
    "morandi":  {"dark": "#8DA0B9", "light": "#5B6F8C"},   # 莫蘭迪灰藍
    "distinct": {"dark": "#E69F00", "light": "#9A5B00"},   # Okabe–Ito 橘
}


def accent_base(palette: str | None = None, appearance: str | None = None) -> str:
    pal = palette or _current
    if pal not in PALETTE_IDS:
        pal = DEFAULT_PALETTE
    ap = appearance or theme.current_theme()
    return _ACCENT[pal]["light" if ap == "light" else "dark"]


def accent_text(accent: str) -> str:
    """強調色上的文字：白字或深字，取對比較高者。"""
    return "#FFFFFF" if contrast(accent, "#FFFFFF") >= contrast(accent, DARK_TEXT) else DARK_TEXT


def ui_accent(palette: str | None = None, appearance: str | None = None) -> dict:
    """回傳要覆蓋到 theme.C 的介面強調色。"""
    ap = appearance or theme.current_theme()
    ap = "light" if ap == "light" else "dark"
    base = accent_base(palette, ap)
    text = accent_text(base)
    # hover / pressed：往文字反方向調整，讓狀態變化看得出來且文字仍清楚
    toward_dark = text == "#FFFFFF"
    hover = shift(base, -0.10 if toward_dark else -0.08)
    pressed = shift(base, -0.18 if toward_dark else -0.16)
    if contrast(hover, text) < 4.5:
        hover = base
    if contrast(pressed, text) < 4.5:
        pressed = hover
    bg = theme.palette(ap)
    surface = bg["surface"]
    disabled = mix(base, surface, 0.62)
    dis_text = mix(text, disabled, 0.35)
    sel = mix(surface, base, 0.30 if ap == "dark" else 0.20)
    # 選取底色上的一般文字要可讀
    guard = 0
    while contrast(sel, bg["text"]) < 4.5 and guard < 20:
        sel = mix(sel, surface, 0.15)
        guard += 1
    return {
        "primary": base,
        "primary_hover": hover,
        "primary_pressed": pressed,
        "primary_text": text,
        "border_accent": base,
        "sel_bg": sel,
        "primary_disabled": disabled,
        "primary_disabled_text": dis_text,
        "scroll_hover": base,
    }
