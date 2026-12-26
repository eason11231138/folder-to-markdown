# -*- coding: utf-8 -*-
import colorsys
import importlib.util
import json
import os
import sys
import time
from html.parser import HTMLParser

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tree_core as tc  # noqa: E402
import extra  # noqa: E402
from gui import i18n, palettes, theme  # noqa: E402

V12_DIR = os.environ.get("F2MD_V12_BACKUP", "")


def write(root, rel, size=10, text=None):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if text is not None:
        p.write_text(text, encoding="utf-8")
    else:
        p.write_bytes(b"x" * size)
    return p


@pytest.fixture
def sample(tmp_path):
    r = tmp_path / "proj"
    data = {
        "README.md": 1000, "clip.mp4": 90000, "song.mp3": 5000, "bundle.zip": 7000,
        "src/main.py": 2000, "src/util.py": 800, "docs/guide.pdf": 30000, "docs/img/photo.jpg": 20000,
        "docs/img/logo.png": 4000, "build/out.bin": 60000, "logs/app.log": 3000, "logs/keep.log": 50,
        "sub/a.tmp": 10, "sub/keep.tmp": 20, "sub/notes.txt": 30, ".git/config": 5,
    }
    for rel, size in data.items():
        write(r, rel, size)
    write(r, ".gitignore", text="*.log\n!keep.log\nbuild/\n")
    write(r, "sub/.gitignore", text="*.tmp\n!keep.tmp\n")
    (r / "empty_dir").mkdir()
    (r / "only_tmp").mkdir()
    write(r, "only_tmp/x.tmp", 3)
    return r


def view(root, **kw):
    res = tc.scan(str(root))
    cfg = dict(tc.load_config("/nonexistent"), excludes=[".git"], max_depth=0)
    cfg.update(kw)
    opt = tc.Options.from_config(cfg)
    return res.root, opt, tc.build_view_auto(res.root, opt)


def walk_names(v, prefix=""):
    out = []
    for c in v.children:
        rel = prefix + c.name
        out.append(rel + ("/" if c.is_dir else ""))
        out.extend(walk_names(c, rel + "/"))
    return out


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _mean(mod, pal, ap, idx):
    vals = []
    for top in range(7):
        for lv in range(1, 6):
            r, g, b = mod._rgb(mod.folder_fill(lv, top, pal, ap))
            vals.append(colorsys.rgb_to_hls(r, g, b)[idx])
    return sum(vals) / len(vals)


HAVE_V12 = bool(V12_DIR) and os.path.exists(os.path.join(V12_DIR, "tree_core.py"))


@pytest.mark.skipif(not HAVE_V12, reason="v1.2 backup not available")
@pytest.mark.parametrize("ap", ["dark", "light"])
@pytest.mark.parametrize("pal", list(palettes.PALETTE_IDS))
def test_palettes_brighter_than_v12(pal, ap):
    old = _load(os.path.join(V12_DIR, "gui", "palettes.py"), "pal_v12")
    dl = _mean(palettes, pal, ap, 1) - _mean(old, pal, ap, 1)
    ds = _mean(palettes, pal, ap, 2) - _mean(old, pal, ap, 2)
    if pal == "morandi":
        assert dl > 0.05
        assert _mean(palettes, pal, ap, 2) < 0.35
    else:
        assert dl > 0.0, (pal, ap, dl)
        assert ds > -0.05, (pal, ap, ds)
        if pal != "distinct":
            assert ds > 0.1


def test_new_toggles_default_off():
    cfg = tc.load_config("/nonexistent")
    for k in tc.TOGGLE_KEYS:
        assert cfg[k] is False, k
    assert cfg["output_format"] == "markdown"
    assert cfg["extensions"] == ""


@pytest.mark.skipif(not HAVE_V12, reason="v1.2 backup not available")
def test_default_markdown_equals_v12(sample):
    old = _load(os.path.join(V12_DIR, "tree_core.py"), "tc_v12")
    for mode in ("folders", "all"):
        for depth in (0, 1, 3):
            for mer in (False, True):
                oo = old.Options(mode=mode, max_depth=depth, excludes=list(old.DEFAULT_CONFIG["excludes"]),
                                 mermaid=mer, show_size=True)
                a = old.render_markdown(old.build_view(old.scan(str(sample)).root, oo), oo)
                root, opt, v = view(sample, mode=mode, max_depth=depth, mermaid=mer, show_size=True,
                                    excludes=list(tc.DEFAULT_CONFIG["excludes"]))
                b = extra.render_output("markdown", v, opt)
                assert a == b, (mode, depth, mer)
                assert a == tc.render_markdown(v, opt) or opt.needs_v13_view()


def test_stats_counts_and_sizes(sample):
    root, opt, v = view(sample, show_stats=True, mode="all")
    exp_files = exp_size = 0
    for dp, dn, fn in os.walk(sample):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            exp_files += 1
            exp_size += os.path.getsize(os.path.join(dp, f))
    assert v.stat_files == exp_files
    assert v.stat_size == exp_size
    docs = next(c for c in v.children if c.name == "docs")
    assert docs.stat_files == 3
    assert docs.stat_size == 54000
    md = extra.render_markdown_v13(v, opt)
    assert f"docs/ (3 files, {tc.human_size(54000)})" in md


def test_stats_folders_only_counts_files_and_depth(sample):
    root, opt, v = view(sample, show_stats=True, mode="folders", max_depth=1)
    docs = next(c for c in v.children if c.name == "docs")
    assert docs.stat_files == 3 and docs.cut
    assert "docs/ (3 files" in extra.render_markdown_v13(v, opt)


def test_stats_honor_filters(sample):
    root, opt, v = view(sample, show_stats=True, use_gitignore=True)
    logs = next(c for c in v.children if c.name == "logs")
    assert logs.stat_files == 1
    root, opt, v = view(sample, show_stats=True, ext_filter=True, extensions="pdf, jpg")
    assert v.stat_files == 2
    assert v.stat_size == 50000


def test_top_files_list(sample):
    root, opt, v = view(sample, top_files=True, mode="folders")
    top = extra.top_files(root, opt)
    assert len(top) == 10
    sizes = [s for _, s in top]
    assert sizes == sorted(sizes, reverse=True)
    assert top[0] == ("clip.mp4", 90000)
    md = extra.render_markdown_v13(v, opt, None, top)
    assert "## Largest 10 files" in md and "| clip.mp4 | " in md
    root, opt, v = view(sample, top_files=True, use_gitignore=True)
    assert all(p != "build/out.bin" for p, _ in extra.top_files(root, opt))


def test_text_output(sample):
    root, opt, v = view(sample, mode="all")
    txt = extra.render_output("text", v, opt)
    assert txt.startswith("proj/") and "├── " in txt
    assert "```" not in txt and "# proj" not in txt


def _check_schema(n, files_hidden=False):
    keys = set(n)
    required = {"name", "type", "size", "file_count", "children"}
    extra_ok = {"files_hidden"} if files_hidden and n.get("type") == "directory" else set()
    assert required <= keys <= required | extra_ok
    assert n["type"] in ("directory", "file")
    assert isinstance(n["size"], int) and isinstance(n["file_count"], int)
    assert isinstance(n["children"], list)
    if files_hidden and n["type"] == "directory":
        assert n.get("files_hidden") is True
    for c in n["children"]:
        _check_schema(c, files_hidden=files_hidden)


def test_json_output_schema(sample):
    root, opt, v = view(sample, mode="all", show_stats=True, top_files=True)
    doc = json.loads(extra.render_output("json", v, opt, None, extra.top_files(root, opt)))
    assert doc["schema"] == "folder-to-markdown/1"
    _check_schema(doc["root"])
    assert doc["root"]["file_count"] == v.stat_files
    docs = next(c for c in doc["root"]["children"] if c["name"] == "docs")
    assert docs["type"] == "directory" and docs["file_count"] == 3 and docs["size"] == 54000
    assert doc["stats"]["files"] == v.stat_files
    assert len(doc["largest_files"]) == 10


class _Nest(HTMLParser):
    VOID = {"meta", "br", "img", "link"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []
        self.details = 0
        self.summary = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        if tag == "details":
            self.details += 1
        if tag == "summary":
            self.summary += 1
            if "details" not in self.stack:
                self.errors.append("summary outside details")
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatch {tag}")
            return
        self.stack.pop()


def test_html_output_well_formed_and_self_contained(sample):
    root, opt, v = view(sample, mode="all", show_stats=True)
    out = extra.render_output("html", v, opt)
    p = _Nest()
    p.feed(out)
    p.close()
    assert not p.errors, p.errors
    assert not p.stack
    assert p.details >= 3 and p.summary == p.details
    assert "<script" not in out and "src=" not in out and "<link" not in out and "@import" not in out
    assert "prefers-color-scheme: dark" in out
    assert 'class="summary"' in out
    root, opt, v = view(sample, mode="all")
    assert 'class="summary"' not in extra.render_output("html", v, opt)


def test_html_escapes_names(tmp_path):
    r = tmp_path / "esc"
    # Windows cannot create a folder named a<b>&c; keep the scan path and
    # still exercise HTML escaping on the rendered node name.
    folder = "a_b_c" if sys.platform.startswith("win") else "a<b>&c"
    write(r, f"{folder}/x.txt", 1)
    root, opt, v = view(r, mode="all")
    if folder != "a<b>&c":
        for child in v.children:
            if child.name == folder:
                child.name = "a<b>&c"
    out = extra.render_output("html", v, opt)
    assert "a&lt;b&gt;&amp;c/" in out and "a<b>" not in out


def test_gitignore_semantics(sample):
    root, opt, v = view(sample, mode="all", use_gitignore=True)
    names = walk_names(v)
    assert "build/" not in names
    assert "logs/app.log" not in names
    assert "logs/keep.log" in names
    assert "sub/a.tmp" not in names
    assert "sub/keep.tmp" in names
    assert "sub/notes.txt" in names
    root, opt, v = view(sample, mode="all")
    assert "build/" in walk_names(v)


def test_gitignore_anchored_and_doublestar(tmp_path):
    r = tmp_path / "g"
    write(r, ".gitignore", text="/root.txt\n**/cache\ndoc/*.bak\n# comment\n\\#hash\n")
    for rel in ("root.txt", "sub/root.txt", "a/cache/x", "doc/a.bak", "doc/deep/b.bak", "#hash"):
        write(r, rel, 1)
    root, opt, v = view(r, mode="all", use_gitignore=True)
    names = walk_names(v)
    assert "root.txt" not in names and "sub/root.txt" in names
    assert "a/cache/" not in names
    assert "doc/a.bak" not in names and "doc/deep/b.bak" in names
    assert "#hash" not in names


def test_gitignore_cannot_reinclude_inside_ignored_dir(tmp_path):
    r = tmp_path / "g"
    write(r, ".gitignore", text="skip/\n!skip/keep.txt\n")
    write(r, "skip/keep.txt", 1)
    write(r, "ok.txt", 1)
    root, opt, v = view(r, mode="all", use_gitignore=True)
    assert "skip/" not in walk_names(v)


def test_extension_filter(sample):
    root, opt, v = view(sample, mode="all", ext_filter=True, extensions="PDF, .jpg,*.png")
    files = [n for n in walk_names(v) if not n.endswith("/")]
    assert sorted(os.path.basename(f) for f in files) == ["guide.pdf", "logo.png", "photo.jpg"]
    root, opt, v = view(sample, mode="all", ext_filter=False, extensions="pdf")
    assert "clip.mp4" in walk_names(v)


def test_hide_empty(sample):
    root, opt, v = view(sample, mode="folders", hide_empty=True)
    names = walk_names(v)
    assert "empty_dir/" not in names
    assert "docs/" in names
    root, opt, v = view(sample, mode="folders", hide_empty=True, ext_filter=True, extensions="pdf")
    names = walk_names(v)
    assert "only_tmp/" not in names and "src/" not in names and "docs/" in names
    root, opt, v = view(sample, mode="folders")
    assert "empty_dir/" in walk_names(v)


def test_scan_reads_gitignore_and_is_read_only(sample):
    before = sorted((str(p.relative_to(sample)), p.stat().st_mtime_ns) for p in sample.rglob("*"))
    res = tc.scan(str(sample))
    assert res.root.gitignore is not None
    assert "" in res.root.gitignore.rules and "sub" in res.root.gitignore.rules
    root, opt, v = view(sample, use_gitignore=True, hide_empty=True, ext_filter=True, extensions="pdf")
    extra.render_output("html", v, opt)
    after = sorted((str(p.relative_to(sample)), p.stat().st_mtime_ns) for p in sample.rglob("*"))
    assert before == after


def test_file_categories():
    assert extra.file_category("a.MP4") == "video"
    assert extra.file_category("a.jpg") == "image"
    assert extra.file_category("a.pdf") == "document"
    assert extra.file_category("a.zip") == "archive"
    assert extra.file_category("a.py") == "code"
    assert extra.file_category("a.flac") == "audio"
    assert extra.file_category("a.unknown") == "other"
    assert extra.file_category("Makefile") == "other"


@pytest.mark.parametrize("ap", ["dark", "light"])
@pytest.mark.parametrize("pal", list(palettes.PALETTE_IDS))
def test_category_colors_readable(pal, ap):
    cols = [palettes.category_fill(c, pal, ap) for c in extra.FILE_CATEGORIES]
    assert len(set(cols)) == len(cols)
    for c in cols:
        assert palettes.contrast(c, palettes.label_color(c)) >= 4.5


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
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


def _loadwin(qapp, w, folder):
    w.open_folder(str(folder))
    end = time.time() + 10
    while time.time() < end and w.view_root is None:
        qapp.processEvents()
        time.sleep(0.01)
    assert w.view_root is not None


def test_gui_toggles_default_off_and_stats_panel(qapp, tmp_path, sample):
    w = _win(tmp_path)
    _loadwin(qapp, w, sample)
    for c in (w.stats_check, w.top_check, w.gitignore_check, w.ext_check, w.hide_empty_check, w.type_check):
        assert not c.isChecked()
    assert w.output_format() == "markdown"
    assert not w.stats_panel.isVisible()
    assert not w.ext_edit.isEnabled()
    w.stats_check.setChecked(True)
    qapp.processEvents()
    assert w.stats_panel.isVisible()
    assert "files" in w.md_view.toPlainText()
    w.stats_check.setChecked(False)
    w.top_check.setChecked(True)
    assert "Largest 10 files" in w.md_view.toPlainText()
    w.close()


def test_gui_format_selector_copy_and_save(qapp, tmp_path, sample):
    from PySide6.QtGui import QGuiApplication
    w = _win(tmp_path)
    _loadwin(qapp, w, sample)
    for fmt, prefix in (("text", "proj/"), ("json", "{"), ("html", "<!DOCTYPE html>")):
        w.fmt_combo.setCurrentIndex(w.fmt_combo.findData(fmt))
        qapp.processEvents()
        assert w.md_view.toPlainText().startswith(prefix), fmt
        w.copy_markdown()
        assert QGuiApplication.clipboard().text() == w.md_view.toPlainText()
        out = tmp_path / f"o.{extra.FORMAT_EXT[fmt]}"
        assert w.save_markdown_to(str(out))
        assert out.read_text(encoding="utf-8") == w.md_view.toPlainText()
    w.close()
    saved = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert saved["output_format"] == "html"


def test_gui_toggles_persist(qapp, tmp_path, sample):
    w = _win(tmp_path)
    _loadwin(qapp, w, sample)
    w.gitignore_check.setChecked(True)
    w.ext_check.setChecked(True)
    w.ext_edit.setText("pdf, jpg")
    w.hide_empty_check.setChecked(True)
    w.type_check.setChecked(True)
    w.save_settings()
    w.close()
    saved = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert saved["use_gitignore"] and saved["ext_filter"] and saved["extensions"] == "pdf, jpg"
    assert saved["hide_empty"] and saved["color_by_type"]
    from gui.main_window import MainWindow
    w2 = MainWindow(str(tmp_path / "config.json"))
    w2.show()
    assert w2.gitignore_check.isChecked() and w2.ext_edit.text() == "pdf, jpg"
    assert w2.type_check.isChecked() and w2.treemap.color_by_type
    w2.close()


def test_gui_treemap_legend_and_categories(qapp, tmp_path, sample):
    w = _win(tmp_path, color_by_type=True, mode="all", max_depth=0)
    _loadwin(qapp, w, sample)
    w.mode_btns[1].click()
    w.tabs.setCurrentIndex(1)
    w.img_btns[1].click()
    tm = w.treemap
    qapp.processEvents()
    tm.repaint()
    assert tm.color_by_type
    cats = {getattr(t.node, "category", "") for t in tm.tiles if not t.node.is_dir}
    assert {"video", "document"} <= cats, cats
    assert tm._legend_height() > 0
    img = tm.grab().toImage()
    legend_colors = set()
    for y in range(img.height() - 30, img.height() - 4):
        for x in range(img.width()):
            legend_colors.add(img.pixelColor(x, y).name().upper())
    assert palettes.category_fill("video").upper() in legend_colors
    w.close()


def test_new_strings_translated_in_all_languages():
    keys = ["show_stats", "top_files", "use_gitignore", "ext_filter", "hide_empty", "color_by_type",
            "output_format", "stats_panel", "top_files_title"]
    for lang in i18n.LANGUAGES:
        table = i18n.load_table(lang)
        for k in keys:
            assert table.get(k, "").strip(), (lang, k)
    assert i18n.load_table("zh-TW")["show_stats"] == "顯示統計"
