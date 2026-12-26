# -*- coding: utf-8 -*-
"""v1.3.1 regression tests: gitignore, config, sizes, JSON, segmented control."""
import json
import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import extra  # noqa: E402
import tree_core as tc  # noqa: E402
from gui import i18n, theme  # noqa: E402

LANGS = ["zh-TW", "zh-CN", "en", "ja", "es"]


def write(root, rel, size=10, text=None):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if text is not None:
        p.write_text(text, encoding="utf-8")
    else:
        p.write_bytes(b"x" * size)
    return p


def view(root, **kw):
    res = tc.scan(str(root))
    cfg = dict(tc.load_config("/nonexistent"), excludes=[".git"], max_depth=0)
    cfg.update(kw)
    opt = tc.Options.from_config(cfg)
    return res.root, opt, tc.build_view_auto(res.root, opt)


def test_version_is_131():
    assert tc.VERSION == "1.3.1"


def test_invalid_gitignore_pattern_is_skipped(tmp_path):
    rules = extra.parse_gitignore("[z-a]\nkeep.txt\n")
    assert len(rules) == 1
    assert rules[0].matches("keep.txt", False)
    assert not rules[0].matches("z", False)

    r = tmp_path / "proj"
    write(r, ".gitignore", text="[z-a]\n*.log\n")
    write(r, "keep.txt", 4)
    write(r, "app.log", 4)
    write(r, "z", 4)
    root, opt, v = view(r, mode="all", use_gitignore=True)
    names = [c.name for c in v.children]
    assert "keep.txt" in names
    assert "z" in names
    assert "app.log" not in names


def test_invalid_gitignore_does_not_crash_scan(tmp_path):
    r = tmp_path / "proj"
    write(r, ".gitignore", text="[z-a]\n")
    write(r, "ok.txt", 2)
    res = tc.scan(str(r))
    assert res.root is not None
    assert res.root.gitignore is not None
    opt = tc.Options.from_config(dict(tc.load_config("/none"), use_gitignore=True, mode="all", max_depth=0))
    v = tc.build_view_auto(res.root, opt)
    assert any(c.name == "ok.txt" for c in v.children)


@pytest.mark.parametrize("payload,key,expected", [
    ({"window": "1280x800"}, "window", [1280, 800]),
    ({"window": ["bad", 800]}, "window", [1280, 800]),
    ({"window": [1280]}, "window", [1280, 800]),
    ({"window": [10, 10]}, "window", [1280, 800]),
    ({"mermaid_max_nodes": "abc"}, "mermaid_max_nodes", 150),
    ({"mermaid_max_nodes": None}, "mermaid_max_nodes", 150),
    ({"mermaid_max_nodes": True}, "mermaid_max_nodes", 150),
    ({"palette": "neon"}, "palette", "iron"),
    ({"language": "xx"}, "language", "system"),
    ({"theme": "blue"}, "theme", "system"),
    ({"max_depth": "deep"}, "max_depth", 3),
    ({"max_depth": -4}, "max_depth", 3),
    ({"show_size": "yes"}, "show_size", False),
    ({"mode": "everything"}, "mode", "folders"),
    ({"output_format": "pdf"}, "output_format", "markdown"),
    ({"excludes": "git"}, "excludes", list(tc.DEFAULT_CONFIG["excludes"])),
    ({"extensions": ["pdf"]}, "extensions", ""),
])
def test_invalid_config_falls_back_per_key(tmp_path, payload, key, expected):
    p = tmp_path / "config.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    cfg = tc.load_config(str(p))
    assert cfg[key] == expected
    opt = tc.Options.from_config(cfg)
    assert opt.mermaid_max_nodes == cfg["mermaid_max_nodes"]


def test_valid_config_values_are_kept(tmp_path):
    p = tmp_path / "config.json"
    data = {
        "window": [1024, 768],
        "mermaid_max_nodes": 80,
        "palette": "forest",
        "language": "ja",
        "max_depth": 0,
        "show_size": True,
        "mode": "all",
    }
    p.write_text(json.dumps(data), encoding="utf-8")
    cfg = tc.load_config(str(p))
    for k, v in data.items():
        assert cfg[k] == v


def test_corrupt_config_file_uses_defaults(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json", encoding="utf-8")
    cfg = tc.load_config(str(p))
    assert cfg["window"] == [1280, 800]
    p.write_text("[]", encoding="utf-8")
    assert tc.load_config(str(p))["palette"] == "iron"


def test_folder_sizes_respect_excludes_everywhere(tmp_path):
    r = tmp_path / "proj"
    write(r, ".git/config", 1000)
    write(r, "docs/a.txt", 100)
    write(r, "docs/b.txt", 50)
    root, opt, v = view(r, mode="all", show_stats=True)
    assert root.size == 1150
    assert v.size == 150
    assert v.stat_size == 150
    docs = next(c for c in v.children if c.name == "docs")
    assert docs.size == 150 and docs.stat_size == 150
    assert all(c.name != ".git" for c in v.children)
    tiles = tc.treemap_layout(v, tc.Rect(0, 0, 400, 300), opt, levels=1)
    assert tiles
    assert abs(sum(t.node.size for t in tiles if t.depth == 1) - 150) < 1e-6
    doc = json.loads(extra.render_json(v, opt))
    assert doc["root"]["size"] == 150
    assert extra.totals(v) == (1, 2, 150)


def test_json_folders_only_marks_hidden_files(tmp_path):
    r = tmp_path / "proj"
    write(r, "docs/a.txt", 10)
    write(r, "docs/b.txt", 20)
    write(r, "readme.md", 5)
    root, opt, v = view(r, mode="folders")
    doc = json.loads(extra.render_json(v, opt))
    assert doc["root"]["files_hidden"] is True
    assert doc["root"]["file_count"] == 3
    assert all(c["type"] == "directory" for c in doc["root"]["children"])
    docs = next(c for c in doc["root"]["children"] if c["name"] == "docs")
    assert docs["file_count"] == 2
    assert docs["files_hidden"] is True
    assert docs["children"] == []
    root, opt, v = view(r, mode="all")
    doc = json.loads(extra.render_json(v, opt))
    assert "files_hidden" not in doc["root"]
    assert any(c["type"] == "file" for c in doc["root"]["children"])


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    app.setFont(theme.ui_font(13))
    app.setStyleSheet(theme.qss())
    return app


def _win(tmp_path, **cfg):
    from gui.main_window import MainWindow
    path = tmp_path / "config.json"
    data = {"language": "en", "theme": "light"}
    data.update(cfg)
    path.write_text(json.dumps(data), encoding="utf-8")
    w = MainWindow(str(path))
    w.resize(1280, 800)
    w.show()
    return w


def test_bad_config_does_not_stop_startup(qapp, tmp_path):
    from gui.main_window import MainWindow
    path = tmp_path / "config.json"
    path.write_text(json.dumps({
        "window": ["bad", 800],
        "mermaid_max_nodes": "abc",
        "palette": "neon",
        "language": "nope",
        "theme": "blue",
    }), encoding="utf-8")
    w = MainWindow(str(path))
    w.show()
    qapp.processEvents()
    assert w.width() >= 400 and w.height() >= 300
    assert w.options().mermaid_max_nodes == 150
    w.close()


@pytest.mark.parametrize("lang", LANGS)
def test_segment_text_fits_all_languages(qapp, tmp_path, lang):
    w = _win(tmp_path, language=lang)
    w.set_language_choice(lang)
    w.resize(1280, 800)
    qapp.processEvents()
    qapp.processEvents()
    for group in (w.mode_btns, w.img_btns):
        for b in group:
            b.ensurePolished()
            fm = b.fontMetrics()
            text_w = fm.horizontalAdvance(b.text())
            assert b.contentsRect().width() >= text_w, (
                lang, b.text(), b.contentsRect().width(), text_w, b.width()
            )
            assert b.text() == b.text().strip()
    w.close()


def test_status_bar_size_matches_filtered_stats(qapp, tmp_path):
    r = tmp_path / "proj"
    write(r, ".git/config", 1000)
    write(r, "docs/a.txt", 100)
    w = _win(tmp_path, language="en")
    w.open_folder(str(r))
    end = time.time() + 10
    while time.time() < end and w.view_root is None:
        qapp.processEvents()
        time.sleep(0.01)
    assert w.view_root is not None
    assert w.view_root.size == 100
    assert w._counts[3] == 100
    assert tc.human_size(100) in w.status.text()
    w.close()
