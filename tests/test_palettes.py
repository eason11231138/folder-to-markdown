# -*- coding: utf-8 -*-
import json
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QGraphicsItem  # noqa: E402

import tree_core as tc  # noqa: E402
from gui import i18n, palettes, theme  # noqa: E402
from gui.main_window import MainWindow  # noqa: E402
from gui.views import TreeNodeItem  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ["zh-TW", "zh-CN", "en", "ja", "es"]
APPEARANCES = ["dark", "light"]


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    return app


@pytest.fixture(autouse=True)
def reset_palette():
    yield
    palettes.set_palette(palettes.DEFAULT_PALETTE)
    theme.set_theme("dark")


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "coastal-park"
    files = {"README.md": 900, "site-plan.dwg": 5000}
    for d in ("01_site", "02_concept", "03_design", "04_model"):
        for sub in ("plans", "photos"):
            files[f"{d}/{sub}/a.pdf"] = 2000 + len(d) * 300
            files[f"{d}/{sub}/deep/b.png"] = 1500
        files[f"{d}/notes.txt"] = 400
    for rel, size in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)
    return root


def make_win(tmp_path, **cfg):
    path = tmp_path / "config.json"
    data = {"language": "zh-TW", "theme": "dark"}
    data.update(cfg)
    path.write_text(json.dumps(data), encoding="utf-8")
    w = MainWindow(str(path))
    w.resize(1280, 800)
    w.show()
    return w


def load(qapp, w, project):
    import time
    w.open_folder(str(project))
    end = time.time() + 10
    while time.time() < end and w.view_root is None:
        qapp.processEvents()
        time.sleep(0.01)
    assert w.view_root is not None


def colors_in(path):
    img = QImage(str(path))
    out = set()
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            out.add(img.pixelColor(x, y).name().upper())
    return out


def test_palette_list_and_default():
    assert palettes.PALETTE_IDS == ("iron", "forest", "sunset", "morandi", "distinct")
    assert palettes.DEFAULT_PALETTE == "iron"
    assert tc.DEFAULT_CONFIG["palette"] == "iron"
    assert tuple(tc.PALETTES) == palettes.PALETTE_IDS


def test_palette_selector_live_and_persisted(qapp, tmp_path, project):
    w = make_win(tmp_path)
    load(qapp, w, project)
    assert w.palette_combo.count() == 5
    assert [w.palette_combo.itemData(i) for i in range(5)] == list(palettes.PALETTE_IDS)
    assert [w.palette_combo.itemText(i) for i in range(5)] == ["鐵灰藍", "森林", "暖陽", "莫蘭迪", "多彩高辨識"]
    assert palettes.current_palette() == "iron"
    w.tabs.setCurrentIndex(1)
    w.img_btns[1].click()
    qapp.processEvents()
    before = w.treemap.grab().toImage()
    w.palette_combo.setCurrentIndex(w.palette_combo.findData("distinct"))
    qapp.processEvents()
    assert palettes.current_palette() == "distinct"
    after = w.treemap.grab().toImage()
    assert before != after  # 立即套用
    w.close()
    data = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert data["palette"] == "distinct"
    w2 = MainWindow(str(tmp_path / "config.json"))
    assert w2.palette_combo.currentData() == "distinct"
    assert palettes.current_palette() == "distinct"
    w2.close()


def test_invalid_palette_falls_back(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"palette": "rainbow"}), encoding="utf-8")
    assert tc.load_config(str(p))["palette"] == "iron"


@pytest.mark.parametrize("appearance", APPEARANCES)
@pytest.mark.parametrize("pal", ["iron", "forest", "sunset", "morandi"])
def test_depth_shading_monotonic(pal, appearance):
    theme.set_theme(appearance)
    tops = range(3) if pal == "morandi" else range(1)
    for top in tops:
        lums = [palettes.luminance(palettes.folder_fill(lv, top, pal, appearance)) for lv in range(1, 6)]
        assert all(b > a for a, b in zip(lums, lums[1:])), (pal, appearance, top, lums)
        # 第 5 層以後沿用第 5 層
        assert palettes.folder_fill(7, top, pal, appearance) == palettes.folder_fill(5, top, pal, appearance)


def _hue(h):
    import colorsys
    r, g, b = palettes._rgb(h)
    return colorsys.rgb_to_hls(r, g, b)[0] * 360


@pytest.mark.parametrize("appearance", APPEARANCES)
def test_distinct_hues_per_top_level_and_inheritance(appearance):
    fills = [palettes.folder_fill(1, i, "distinct", appearance) for i in range(7)]
    assert len(set(fills)) == 7
    # 子層沿用同一個色相
    for i in range(7):
        hues = [_hue(palettes.folder_fill(lv, i, "distinct", appearance)) for lv in range(1, 6)]
        assert max(hues) - min(hues) < 6, (i, hues)
        lums = [palettes.luminance(palettes.folder_fill(lv, i, "distinct", appearance)) for lv in range(1, 6)]
        assert all(b > a for a, b in zip(lums, lums[1:]))
    # 第 8 個第一層資料夾回到第一種顏色
    assert palettes.folder_fill(1, 7, "distinct", appearance) == fills[0]


def test_distinct_views_group_by_top_level(qapp, tmp_path, project):
    w = make_win(tmp_path, palette="distinct", max_depth=0)
    load(qapp, w, project)
    w.mode_btns[1].click()
    w.tabs.setCurrentIndex(1)
    w.img_btns[1].click()
    qapp.processEvents()
    tv = w.tree_view
    items = [it for it in tv.scene().items() if isinstance(it, TreeNodeItem)]
    by_top = {}
    for it in items:
        if it.vn.is_dir and not tv.is_root(it.vn):
            by_top.setdefault(it.top, set()).add(tv.node_fill(it.vn, it.depth, it.top))
    assert len(by_top) >= 4
    first_colors = {palettes.folder_fill(1, i) for i in by_top}
    assert len(first_colors) == len(by_top)
    # 方塊圖：每個第一層資料夾的色相不同
    tm = w.treemap
    tm.repaint()
    tops = [t for t in tm.tiles if t.depth == 1 and t.node.is_dir]
    idx = [tm._top_index(t) for t in tops]
    assert len(set(idx)) == len(tops) >= 4
    w.close()


@pytest.mark.parametrize("appearance", APPEARANCES)
@pytest.mark.parametrize("pal", list(palettes.PALETTE_IDS))
def test_label_contrast_aa(pal, appearance):
    fills = [palettes.folder_fill(lv, top, pal, appearance) for top in range(8) for lv in range(1, 7)]
    fills.append(palettes.file_fill(pal, appearance))
    for f in fills:
        text = palettes.label_color(f)
        assert text in (palettes.LIGHT_TEXT, palettes.DARK_TEXT)
        assert palettes.contrast(f, text) >= 4.5, (pal, appearance, f, text, palettes.contrast(f, text))


def test_label_color_follows_luminance():
    assert palettes.label_color("#1E3A5F") == palettes.LIGHT_TEXT
    assert palettes.label_color("#F0E442") == palettes.DARK_TEXT


def test_export_uses_chosen_palette(qapp, tmp_path, project):
    w = make_win(tmp_path, max_depth=0)
    load(qapp, w, project)
    w.mode_btns[1].click()
    w.tabs.setCurrentIndex(1)
    w.bg_combo.setCurrentIndex(w.bg_combo.findData("dark"))
    w.img_btns[1].click()
    qapp.processEvents()
    tm_forest = tmp_path / "tm_forest.png"
    w.palette_combo.setCurrentIndex(w.palette_combo.findData("forest"))
    assert w.export_png_to(str(tm_forest))
    cols = colors_in(tm_forest)
    assert palettes.folder_fill(1, 0, "forest", "dark").upper() in cols
    assert palettes.folder_fill(1, 0, "iron", "dark").upper() not in cols
    # 淺色背景匯出時使用淺色外觀的配色
    w.bg_combo.setCurrentIndex(w.bg_combo.findData("light"))
    tm_light = tmp_path / "tm_forest_light.png"
    assert w.export_png_to(str(tm_light))
    assert palettes.folder_fill(1, 0, "forest", "light").upper() in colors_in(tm_light)
    # 樹狀圖 SVG
    w.img_btns[0].click()
    w.palette_combo.setCurrentIndex(w.palette_combo.findData("sunset"))
    svg = tmp_path / "tree_sunset.svg"
    assert w.export_svg_to(str(svg))
    text = svg.read_text(encoding="utf-8").lower()
    assert palettes.folder_fill(1, 0, "sunset", "light").lower() in text
    w.close()


def test_palette_names_translated_in_all_languages():
    keys = {"palette"} | {"palette_" + p for p in palettes.PALETTE_IDS}
    tables = {}
    for lang in LANGS:
        with open(os.path.join(BASE, "i18n", i18n.FILES[lang]), encoding="utf-8") as f:
            tables[lang] = json.load(f)
        assert keys <= set(tables[lang]), lang
    base = set(tables["zh-TW"])
    for lang, t in tables.items():
        assert {k for k in t if not k.endswith("_one")} == {k for k in base if not k.endswith("_one")}, lang
    assert tables["en"]["palette_iron"] == "Iron blue"
    assert tables["zh-TW"]["palette_distinct"] == "多彩高辨識"


def test_no_non_ascii_file_names():
    bad = []
    for dirpath, dirnames, filenames in os.walk(BASE):
        dirnames[:] = [d for d in dirnames if d not in ("runtime", "__pycache__", ".pytest_cache", ".git")]
        for n in dirnames + filenames:
            if not n.isascii():
                bad.append(os.path.join(dirpath, n))
    assert not bad, bad
    for n in ("start.bat", "install.bat", "debug.bat", "_runtime_env.bat"):
        assert os.path.isfile(os.path.join(BASE, n)), n


def test_bat_files_reference_english_names():
    text = ""
    for n in ("start.bat", "install.bat", "debug.bat"):
        with open(os.path.join(BASE, n), encoding="utf-8") as f:
            text += f.read()
    for old in ("啟動資料夾結構工具.bat", "安裝套件.bat", "除錯啟動.bat"):
        assert old not in text
    assert "install.bat" in text and "debug.bat" in text and "start.bat" in text
    with open(os.path.join(BASE, "README.md"), encoding="utf-8") as f:
        readme = f.read()
    assert "start.bat" in readme and "安裝套件.bat" not in readme
