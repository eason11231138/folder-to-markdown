# -*- coding: utf-8 -*-
"""v1.3 後續：介面強調色跟著配色、排除名稱清單高度、程式圖示。"""
import json
import os
import struct
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from gui import palettes, theme  # noqa: E402
from gui.main_window import MainWindow, app_icon  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    app.setFont(theme.ui_font(13))
    return app


def _win(tmp_path, **cfg):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    w = MainWindow(str(path))
    w.resize(1280, 800)
    w.show()
    QApplication.instance().processEvents()
    return w


def _rule(qss, selector):
    i = qss.index(selector)
    return qss[i:qss.index("}", i)]


ACCENTS = {
    ("iron", "dark"): "#4F8FF7", ("iron", "light"): "#2563EB",
    ("forest", "dark"): "#22C55E", ("forest", "light"): "#15803D",
    ("sunset", "dark"): "#FB7A2E", ("sunset", "light"): "#C2410C",
    ("morandi", "dark"): "#8DA0B9", ("morandi", "light"): "#5B6F8C",
    ("distinct", "dark"): "#E69F00", ("distinct", "light"): "#9A5B00",
}

EXPECTED_HUE = {"iron": "blue", "forest": "green", "sunset": "orange", "morandi": "blue", "distinct": "orange"}


def _hue_family(h):
    import colorsys
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue = colorsys.rgb_to_hls(r, g, b)[0] * 360
    if 190 <= hue <= 250:
        return "blue"
    if 90 <= hue <= 170:
        return "green"
    if 10 <= hue <= 50:
        return "orange"
    return "other(%.0f)" % hue


@pytest.mark.parametrize("pal", palettes.PALETTE_IDS)
@pytest.mark.parametrize("ap", ["dark", "light"])
def test_accent_values_and_contrast(pal, ap):
    acc = palettes.ui_accent(pal, ap)
    assert acc["primary"] == ACCENTS[(pal, ap)]
    assert _hue_family(acc["primary"]) == EXPECTED_HUE[pal]
    for key in ("primary", "primary_hover", "primary_pressed"):
        assert palettes.contrast(acc[key], acc["primary_text"]) >= 4.5, (pal, ap, key)
    bg = theme.palette(ap)
    assert palettes.contrast(acc["sel_bg"], bg["text"]) >= 4.5


def test_accents_differ_between_palettes():
    for ap in ("dark", "light"):
        cols = {palettes.ui_accent(p, ap)["primary"] for p in palettes.PALETTE_IDS}
        assert len(cols) == len(palettes.PALETTE_IDS)


@pytest.mark.parametrize("ap", ["dark", "light"])
def test_palette_change_updates_toggle_and_primary_live(qapp, tmp_path, ap):
    w = _win(tmp_path, theme=ap, palette="iron")
    try:
        seen = set()
        for pal in palettes.PALETTE_IDS:
            w.palette_combo.setCurrentIndex(w.palette_combo.findData(pal))
            qapp.processEvents()
            qss = qapp.styleSheet()
            acc = ACCENTS[(pal, ap)]
            seg = _rule(qss, 'QPushButton[seg="true"]:checked')
            prim = _rule(qss, 'QPushButton[kind="primary"] {')
            chk = _rule(qss, "QCheckBox::indicator:checked")
            tab = _rule(qss, "QTabBar::tab:selected")
            for rule in (seg, prim, chk, tab):
                assert acc in rule, (pal, ap, rule)
            assert theme.C["primary"] == acc
            assert palettes.ui_accent(pal, ap)["primary_text"] in seg
            seen.add(acc)
        assert len(seen) == 5
    finally:
        w.close()
        palettes.set_palette("iron")


def test_no_hardcoded_white_on_primary(qapp, tmp_path):
    w = _win(tmp_path, theme="dark", palette="forest")
    try:
        assert "#ffffff" not in qapp.styleSheet().lower()
    finally:
        w.close()
        palettes.set_palette("iron")


EXCL_ROWS = 5


def _visible_rows(lw):
    row = max(lw.sizeHintForRow(0), lw.fontMetrics().height())
    return lw.viewport().height() / row


def _settle(qapp, w):
    for _ in range(5):
        w.layout().activate()
        qapp.processEvents()


@pytest.mark.parametrize("px", [13, 16, 20])
def test_exclude_list_shows_at_least_five_rows(qapp, tmp_path, px):
    old = qapp.font()
    qapp.setFont(theme.ui_font(px))
    w = _win(tmp_path)
    try:
        _settle(qapp, w)
        lw = w.exclude_list
        assert lw.count() >= 6
        assert _visible_rows(lw) >= EXCL_ROWS - 0.05, (_visible_rows(lw), lw.viewport().height())
        for i in range(lw.count()):
            rect = lw.visualItemRect(lw.item(i))
            assert rect.height() >= lw.fontMetrics().height()
        last = lw.visualItemRect(lw.item(EXCL_ROWS - 1))
        assert last.bottom() < lw.viewport().height(), (last, lw.viewport().height())
    finally:
        w.close()
        qapp.setFont(old)


def test_app_icon_loaded(qapp):
    icon = app_icon()
    assert not icon.isNull()
    sizes = {(s.width(), s.height()) for s in icon.availableSizes()}
    assert (16, 16) in sizes and (256, 256) in sizes
    data = open(os.path.join(BASE, "assets", "icon.ico"), "rb").read()
    n = struct.unpack("<H", data[4:6])[0]
    assert sorted(data[6 + 16 * i] or 256 for i in range(n)) == [16, 24, 32, 48, 64, 128, 256]
    for f in ("icon.svg", "icon.png"):
        assert os.path.getsize(os.path.join(BASE, "assets", f)) > 0


def test_window_icon_set(qapp, tmp_path):
    w = _win(tmp_path)
    try:
        assert not w.windowIcon().isNull()
    finally:
        w.close()
