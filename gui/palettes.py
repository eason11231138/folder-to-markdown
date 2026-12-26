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
    "iron": {"hue": 215, "sat": 0.42,
             "dark": [0.30, 0.345, 0.39, 0.43, 0.47],
             "light": [0.27, 0.32, 0.37, 0.415, 0.46]},
    "forest": {"hue": 145, "sat": 0.50,
               "dark": [0.20, 0.235, 0.27, 0.30, 0.33],
               "light": [0.19, 0.225, 0.26, 0.29, 0.32]},
    "sunset": {"hue": 24, "sat": 0.72,
               "dark": [0.28, 0.315, 0.35, 0.38, 0.405],
               "light": [0.27, 0.305, 0.34, 0.37, 0.395]},
}

# 莫蘭迪：低飽和的灰粉、灰綠、灰藍，依第一層資料夾輪流使用，再依層級稍微變淺
_MORANDI = {
    "hues": [(355, 0.20), (105, 0.16), (215, 0.18)],
    "dark": [0.31, 0.335, 0.36, 0.385, 0.41],
    "light": [0.30, 0.325, 0.35, 0.375, 0.40],
}

# 多彩高辨識：Okabe–Ito 色盲友善配色；每個第一層資料夾一種顏色，子項目沿用並依層級變淺。
# 以原色為基準往白（變淺）或往黑（變深）混合，保留各色原本的飽和度差異（天藍與藍同色相，靠深淺區分）。
OKABE_ITO = ["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7"]
_DISTINCT = {
    # 深色外觀：亮色配深字
    "dark": {"start": [0.0, 0.0, 0.0, 0.0, 0.16, 0.0, 0.0], "step": 0.09},
    # 淺色外觀：深色配淺字
    "light": {"start": [-0.55, -0.55, -0.42, -0.68, -0.30, -0.38, -0.46], "step": 0.045},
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
        return hsl_hex(d["hue"], d["sat"], d[ap][i])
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
