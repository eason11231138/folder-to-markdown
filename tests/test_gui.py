# -*- coding: utf-8 -*-
import json
import os
import sys
import threading
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import tree_core as tc  # noqa: E402
from gui import theme  # noqa: E402
from gui.i18n import tr
from gui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    app.setStyleSheet(theme.qss())
    return app


def pump(app, cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "landscape-studio"
    for rel, size in {"README.md": 900, "src/app.py": 3000, "src/ui/panel.py": 1500,
                      "docs/notes.md": 700, "assets/plan.png": 40000, ".git/HEAD": 20}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)
    return root


@pytest.fixture
def win(qapp, tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"language": "zh-TW", "theme": "dark"}), encoding="utf-8")
    w = MainWindow(str(cfg))
    w.resize(1280, 800)
    w.show()
    qapp.processEvents()
    yield w
    w.close()
    qapp.processEvents()


def loaded(w):
    return w.scan_result is not None and w.view_root is not None


def test_empty_state(win):
    assert win.stack.currentIndex() == 0
    assert win.empty_label.text() == tr("empty_hint")
    assert win.mode_btns[0].isChecked()  # 預設只列資料夾


def test_pick_then_preview_and_mode_toggle(qapp, win, project):
    win.open_folder(str(project))
    assert pump(qapp, lambda: loaded(win))
    assert win.stack.currentIndex() == 1
    md = win.markdown_text()
    assert md.startswith("# landscape-studio")
    assert "├── " in md and "app.py" not in md and ".git" not in md
    win.mode_btns[1].click()
    md2 = win.markdown_text()
    assert "app.py" in md2 and "README.md" in md2
    assert win.size_check.isEnabled()
    win.size_check.setChecked(True)
    assert "(2.9 KB)" in win.markdown_text()
    win.mode_btns[0].click()
    assert "app.py" not in win.markdown_text()
    assert not win.size_check.isEnabled()


def test_drop_folder(qapp, win, project):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(project))])
    ev = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, mime,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    win.dropEvent(ev)
    assert pump(qapp, lambda: loaded(win))
    assert win.folder == str(project)
    assert "landscape-studio" in win.markdown_text()


def test_drop_file_rejected(qapp, win, project):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(project / "README.md"))])
    ev = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction, mime,
                         Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    win.dragEnterEvent(ev)
    assert not ev.isAccepted()


def test_depth_and_mermaid_live(qapp, win, project):
    win.open_folder(str(project))
    assert pump(qapp, lambda: loaded(win))
    win.mode_btns[1].click()
    win.depth_spin.setValue(1)
    assert "panel.py" not in win.markdown_text()
    win.depth_spin.setValue(0)
    assert "panel.py" in win.markdown_text()
    win.mermaid_check.setChecked(True)
    assert "```mermaid" in win.markdown_text()


def test_exclude_edit(qapp, win, project):
    win.open_folder(str(project))
    assert pump(qapp, lambda: loaded(win))
    win.exclude_edit.setText("docs")
    win.add_exclude()
    assert "docs/" not in win.markdown_text()
    win.reset_excludes()
    assert "docs/" in win.markdown_text()


def test_exports(qapp, win, project, tmp_path):
    win.open_folder(str(project))
    assert pump(qapp, lambda: loaded(win))
    win.mode_btns[1].click()
    md = tmp_path / "out.md"
    assert win.save_markdown_to(str(md))
    assert md.read_text(encoding="utf-8") == win.markdown_text()
    win.copy_markdown()
    assert QApplication.clipboard().text() == win.markdown_text()
    png = tmp_path / "tree.png"
    svg = tmp_path / "tree.svg"
    assert win.export_png_to(str(png)) and png.stat().st_size > 1000
    assert win.export_svg_to(str(svg)) and "<svg" in svg.read_text(encoding="utf-8")
    img = QImage(str(png))
    assert img.width() > 100 and img.height() > 50
    win.img_btns[1].click()
    qapp.processEvents()
    tm = tmp_path / "treemap.png"
    assert win.export_png_to(str(tm)) and tm.stat().st_size > 500
    assert not win.svg_btn.isVisible()


def test_tree_collapse_and_treemap_zoom(qapp, win, project):
    win.open_folder(str(project))
    assert pump(qapp, lambda: loaded(win))
    win.mode_btns[1].click()
    tv = win.tree_view
    before = tv.node_count
    src = [c for c in win.view_root.children if c.name == "src"][0]
    tv.toggle(src)
    assert tv.node_count < before
    tv.expand_all()
    assert tv.node_count == before
    tm = win.treemap
    child = [c for c in win.view_root.children if c.name == "src"][0]
    tm.stack.append(child)
    tm.set_tree(win.view_root, win.options(), keep_zoom=True)
    assert [n.name for n in tm.stack] == ["landscape-studio", "src"]
    tm.go_to(0)
    assert len(tm.stack) == 1


def test_scan_not_on_main_thread(qapp, win, project, monkeypatch):
    real = os.scandir
    threads = set()

    def slow(path=".", *a, **k):
        threads.add(threading.get_ident())
        time.sleep(0.15)
        return real(path, *a, **k)

    monkeypatch.setattr(tc.os, "scandir", slow)
    t0 = time.perf_counter()
    win.open_folder(str(project))
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.15, f"open_folder 花了 {elapsed:.3f}s，可能在主執行緒掃描"
    # 掃描期間介面仍可操作
    t1 = time.perf_counter()
    win.mode_btns[1].click()
    qapp.processEvents()
    assert time.perf_counter() - t1 < 0.15
    assert pump(qapp, lambda: loaded(win))
    assert threading.get_ident() not in threads


def test_cancel_scan(qapp, win, project, monkeypatch):
    real = os.scandir

    def slow(path=".", *a, **k):
        time.sleep(0.1)
        return real(path, *a, **k)

    monkeypatch.setattr(tc.os, "scandir", slow)
    win.open_folder(str(project))
    win.cancel_scan()
    assert pump(qapp, lambda: win.status.text() == "掃描已取消")
    assert win.scan_result is None


def test_settings_saved(qapp, tmp_path, project):
    cfg = str(tmp_path / "config.json")
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({"language": "zh-TW", "theme": "dark"}, fh)
    w = MainWindow(cfg)
    w.mode_btns[1].click()
    w.depth_spin.setValue(5)
    w.close()
    assert os.path.exists(cfg)
    w2 = MainWindow(cfg)
    assert w2.mode_btns[1].isChecked() and w2.depth_spin.value() == 5
    w2.close()


def test_wording_no_casual_pronouns():
    import re
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for fn in ["gui/main_window.py", "gui/views.py"]:
        src = open(os.path.join(base, fn), encoding="utf-8").read()
        for s in re.findall(r'"([^"\n]*[\u4e00-\u9fff][^"\n]*)"', src):
            assert "你" not in s and "我" not in s, s
