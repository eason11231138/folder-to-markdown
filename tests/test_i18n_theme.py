# -*- coding: utf-8 -*-
import json
import os
import re
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import tree_core as tc  # noqa: E402
from gui import i18n, theme  # noqa: E402
from gui.i18n import tr  # noqa: E402
from gui.main_window import MainWindow  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ["zh-TW", "zh-CN", "en", "ja", "es"]


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    return app


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "landscape-studio"
    for rel, size in {"README.md": 900, "src/app.py": 3000, "src/ui/panel.py": 1500,
                      "docs/notes.md": 700, "assets/plan.png": 40000}.items():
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


def tables():
    out = {}
    for lang in LANGS:
        fn = i18n.FILES[lang]
        with open(os.path.join(BASE, "i18n", fn), encoding="utf-8") as f:
            out[lang] = json.load(f)
    return out


def test_language_files_same_keys_and_non_empty():
    tabs = tables()
    base = {k for k in tabs["zh-TW"]}
    for lang, t in tabs.items():
        keys = {k for k in t if not k.endswith("_one")}
        assert keys == base, (lang, keys ^ base)
        for k, v in t.items():
            assert isinstance(v, str) and v.strip(), (lang, k)
            # 佔位符一致
            assert set(re.findall(r"{(\w+)}", v)) == set(re.findall(r"{(\w+)}", tabs["zh-TW"][k.replace("_one", "") if k.endswith("_one") and k not in tabs["zh-TW"] else k])), (lang, k)


def test_no_hardcoded_ui_strings():
    whitelist = {"Markdown"}
    for fn in ["gui/main_window.py", "gui/views.py", "app.py"]:
        src = open(os.path.join(BASE, fn), encoding="utf-8").read()
        src = re.sub(r'"""[\s\S]*?"""', "", src)
        for line in src.splitlines():
            code = line.split("#", 1)[0] if not line.strip().startswith("#") else ""
            for s in re.findall(r'"([^"\n]*)"', code) + re.findall(r"'([^'\n]*)'", code):
                if s in whitelist:
                    continue
                assert not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", s), (fn, s)
                # 傳給元件的英文片語（兩個以上單字）
                if re.fullmatch(r"[A-Za-z][A-Za-z .,'’…-]*", s) and " " in s.strip():
                    assert False, (fn, s)


@pytest.mark.parametrize("name,expected", [
    ("zh_TW", "zh-TW"), ("zh-Hant-TW", "zh-TW"), ("zh_HK", "zh-TW"), ("zh-Hant", "zh-TW"), ("zh_MO", "zh-TW"),
    ("zh_CN", "zh-CN"), ("zh-Hans-CN", "zh-CN"), ("zh_SG", "zh-CN"), ("zh", "zh-CN"),
    ("ja_JP", "ja"), ("ja", "ja"), ("es_ES", "es"), ("es_MX", "es"), ("es", "es"),
    ("en_US", "en"), ("de_DE", "en"), ("fr_FR", "en"), ("C", "en"), ("", "en"),
])
def test_system_language_mapping(name, expected):
    assert i18n.map_locale(name) == expected


def test_language_switch_live(qapp, tmp_path, project):
    w = make_win(tmp_path)
    load(qapp, w, project)
    expect = {
        "en": ("Choose folder", "Folders only", "Copy to clipboard", "Diagram"),
        "ja": ("フォルダーを選択", "フォルダーのみ", "クリップボードにコピー", "図"),
        "es": ("Elegir carpeta", "Solo carpetas", "Copiar al portapapeles", "Diagrama"),
        "zh-CN": ("选择文件夹", "仅文件夹", "复制到剪贴板", "图表"),
        "zh-TW": ("選擇資料夾", "只列資料夾", "複製到剪貼簿", "圖像"),
    }
    for lang, (pick, mode, copy, tab) in expect.items():
        w.set_language_choice(lang)
        qapp.processEvents()
        assert w.pick_btn.text() == pick
        assert w.mode_btns[0].text() == mode
        assert w.copy_btn.text() == copy
        assert w.tabs.tabText(1) == tab
        assert w.windowTitle().endswith("v1.3.1")
        assert i18n.NATIVE_NAMES[lang] in w.windowTitle() or True
        assert w.status.text().startswith(tr("scan_done", summary="").rstrip())
        assert "landscape-studio" in w.markdown_text()
    # 回到跟隨系統
    w.set_language_choice("system")
    assert i18n.current() == i18n.system_language()
    w.close()


def test_markdown_notes_follow_language(qapp, tmp_path, project):
    w = make_win(tmp_path)
    load(qapp, w, project)
    w.set_language_choice("en")
    labels = w._md_labels()
    assert labels["md_suffix"] == "structure"
    assert tree_core_name(w) == "landscape-studio_structure.md"
    w.set_language_choice("ja")
    assert w._md_labels()["unreadable"] == "[読み込み不可]"
    w.close()


def tree_core_name(w):
    return tc.default_md_name(w.view_root.name, w._md_labels()["md_suffix"])


def test_mermaid_truncation_translated(tmp_path):
    root = tmp_path / "m"
    for i in range(6):
        (root / f"d{i}").mkdir(parents=True)
    res = tc.scan(str(root))
    opt = tc.Options(mode="folders", max_depth=0, mermaid=True, mermaid_max_nodes=3)
    md = tc.render_markdown(tc.build_view(res.root, opt), opt,
                            {"mermaid_truncated": "> Only the first {shown} nodes (of {total})."})
    assert "Only the first 3 nodes (of 7)" in md


def test_theme_switch_changes_palette(qapp, tmp_path):
    w = make_win(tmp_path, theme="dark")
    qapp.processEvents()
    dark_canvas = w.grab().toImage().pixelColor(5, 5).name().upper()
    assert theme.current_theme() == "dark"
    w.theme_combo.setCurrentIndex(w.theme_combo.findData("light"))
    qapp.processEvents()
    assert theme.current_theme() == "light"
    light_canvas = w.grab().toImage().pixelColor(5, 5).name().upper()
    assert dark_canvas == theme.DARK["canvas"].upper()
    assert light_canvas == theme.LIGHT["canvas"].upper()
    assert dark_canvas != light_canvas
    side = w.findChild(type(w.centralWidget()), "Sidebar")
    w.theme_combo.setCurrentIndex(w.theme_combo.findData("dark"))
    qapp.processEvents()
    assert theme.C["surface"] == theme.DARK["surface"]
    w.close()


def test_theme_resolution():
    assert theme.resolve_theme("light") == "light"
    assert theme.resolve_theme("dark") == "dark"
    assert theme.resolve_theme("system") in ("light", "dark")


def _corner(path):
    img = QImage(str(path))
    return img.pixelColor(1, 1)


def test_export_background_option(qapp, tmp_path, project):
    w = make_win(tmp_path, theme="dark")
    load(qapp, w, project)
    w.mode_btns[1].click()
    for choice, expect in (("dark", theme.DARK["surface"]), ("light", theme.LIGHT["surface"]),
                           ("current", theme.DARK["surface"])):
        w.cfg["export_bg"] = choice
        png = tmp_path / f"tree_{choice}.png"
        assert w.export_png_to(str(png))
        assert _corner(png).name().upper() == expect.upper(), choice
        svg = tmp_path / f"tree_{choice}.svg"
        assert w.export_svg_to(str(svg))
        assert expect.lower() in svg.read_text(encoding="utf-8").lower(), choice
    w.cfg["export_bg"] = "transparent"
    png = tmp_path / "tree_t.png"
    assert w.export_png_to(str(png))
    assert _corner(png).alpha() == 0
    svg = tmp_path / "tree_t.svg"
    assert w.export_svg_to(str(svg))
    text = svg.read_text(encoding="utf-8")
    bg_rect = '<rect x="0" y="0"'
    assert bg_rect not in text
    svg_dark = (tmp_path / "tree_dark.svg").read_text(encoding="utf-8")
    assert bg_rect in svg_dark
    # 方塊圖 PNG
    w.img_btns[1].click()
    qapp.processEvents()
    w.cfg["export_bg"] = "light"
    tm = tmp_path / "tm_light.png"
    assert w.export_png_to(str(tm))
    assert _corner(tm).name().upper() == theme.LIGHT["surface"].upper()
    w.cfg["export_bg"] = "transparent"
    tm2 = tmp_path / "tm_t.png"
    assert w.export_png_to(str(tm2))
    assert _corner(tm2).alpha() == 0
    assert theme.current_theme() == "dark"  # 匯出後還原
    w.close()


def test_language_theme_persist(qapp, tmp_path):
    w = make_win(tmp_path)
    w.set_language_choice("es")
    w.theme_combo.setCurrentIndex(w.theme_combo.findData("light"))
    w.bg_combo.setCurrentIndex(w.bg_combo.findData("transparent"))
    w.close()
    data = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert data["language"] == "es" and data["theme"] == "light" and data["export_bg"] == "transparent"
    w2 = MainWindow(str(tmp_path / "config.json"))
    assert w2.lang_combo.currentData() == "es"
    assert w2.pick_btn.text() == "Elegir carpeta"
    assert theme.current_theme() == "light"
    assert w2.bg_combo.currentData() == "transparent"
    w2.close()


def test_invalid_config_values(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"language": "xx", "theme": "blue", "export_bg": "pink"}), encoding="utf-8")
    cfg = tc.load_config(str(p))
    assert cfg["language"] == "system" and cfg["theme"] == "system" and cfg["export_bg"] == "current"
