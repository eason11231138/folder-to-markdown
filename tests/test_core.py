# -*- coding: utf-8 -*-
import os
import stat
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tree_core as tc  # noqa: E402


def make_tree(base):
    root = base / "demo"
    files = {
        "README.md": 1200,
        "zeta.txt": 10,
        "src/main.py": 2048,
        "src/util.py": 512,
        "src/lib/core.py": 4096,
        "src/lib/deep/x.py": 1,
        "docs/guide.md": 3000,
        "Assets/logo.png": 50000,
        ".git/config": 5,
        "src/__pycache__/main.pyc": 5,
        "tmp/a.tmp": 7,
    }
    for rel, size in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)
    (root / "empty_dir").mkdir()
    return root


def scanned(root):
    res = tc.scan(str(root))
    assert res.root is not None and not res.cancelled
    return res


def names(v):
    return [c.name for c in v.children]


def test_folders_mode_lists_only_dirs(tmp_path):
    res = scanned(make_tree(tmp_path))
    v = tc.build_view(res.root, tc.Options(mode="folders", max_depth=0, excludes=tc.DEFAULT_CONFIG["excludes"]))
    assert names(v) == ["Assets", "docs", "empty_dir", "src", "tmp"]
    assert all(c.is_dir for c in v.children)


def test_all_mode_and_sorting(tmp_path):
    res = scanned(make_tree(tmp_path))
    v = tc.build_view(res.root, tc.Options(mode="all", max_depth=0, excludes=tc.DEFAULT_CONFIG["excludes"]))
    # 資料夾在前，名稱不分大小寫排序
    assert names(v) == ["Assets", "docs", "empty_dir", "src", "tmp", "README.md", "zeta.txt"]


def test_depth_limit(tmp_path):
    res = scanned(make_tree(tmp_path))
    v1 = tc.build_view(res.root, tc.Options(mode="folders", max_depth=1, excludes=tc.DEFAULT_CONFIG["excludes"]))
    src = [c for c in v1.children if c.name == "src"][0]
    assert src.children == [] and src.cut
    v2 = tc.build_view(res.root, tc.Options(mode="folders", max_depth=2, excludes=tc.DEFAULT_CONFIG["excludes"]))
    src = [c for c in v2.children if c.name == "src"][0]
    assert names(src) == ["lib"] and src.children[0].children == []
    v0 = tc.build_view(res.root, tc.Options(mode="folders", max_depth=0, excludes=tc.DEFAULT_CONFIG["excludes"]))
    src = [c for c in v0.children if c.name == "src"][0]
    assert [c.name for c in src.children[0].children] == ["deep"]


def test_excludes_default_and_wildcards(tmp_path):
    res = scanned(make_tree(tmp_path))
    v = tc.build_view(res.root, tc.Options(mode="all", max_depth=0, excludes=tc.DEFAULT_CONFIG["excludes"]))
    assert ".git" not in names(v)
    src = [c for c in v.children if c.name == "src"][0]
    assert "__pycache__" not in names(src)
    v2 = tc.build_view(res.root, tc.Options(mode="all", max_depth=0, excludes=["*.TMP", "doc?"]))
    assert "tmp" in names(v2) and "docs" not in names(v2)
    tmp = [c for c in v2.children if c.name == "tmp"][0]
    assert tmp.children == []


def test_sizes(tmp_path):
    root = make_tree(tmp_path)
    res = scanned(root)
    # 大小包含被排除的檔案
    assert res.root.size == sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    src = [c for c in res.root.children if c.name == "src"][0]
    assert src.size == 2048 + 512 + 4096 + 1 + 5
    assert tc.human_size(0) == "0 B"
    assert tc.human_size(1023) == "1023 B"
    assert tc.human_size(1536) == "1.5 KB"
    assert tc.human_size(5 * 1024 * 1024) == "5.0 MB"


def test_markdown_snapshot(tmp_path):
    res = scanned(make_tree(tmp_path))
    opt = tc.Options(mode="all", max_depth=3, excludes=tc.DEFAULT_CONFIG["excludes"])
    v = tc.build_view(res.root, opt)
    expected = (
        "# demo\n"
        "\n"
        "```text\n"
        "demo/\n"
        "├── Assets/\n"
        "│   └── logo.png\n"
        "├── docs/\n"
        "│   └── guide.md\n"
        "├── empty_dir/\n"
        "├── src/\n"
        "│   ├── lib/\n"
        "│   │   ├── deep/\n"
        "│   │   └── core.py\n"
        "│   ├── main.py\n"
        "│   └── util.py\n"
        "├── tmp/\n"
        "│   └── a.tmp\n"
        "├── README.md\n"
        "└── zeta.txt\n"
        "```\n"
    )
    assert tc.render_markdown(v, opt) == expected


def test_markdown_folders_mode_and_sizes(tmp_path):
    res = scanned(make_tree(tmp_path))
    opt = tc.Options(mode="folders", max_depth=1)
    v = tc.build_view(res.root, opt)
    md = tc.render_markdown(v, opt)
    assert "README.md" not in md
    assert "├── Assets/\n" in md
    opt2 = tc.Options(mode="all", max_depth=1, show_size=True)
    md2 = tc.render_markdown(tc.build_view(res.root, opt2), opt2)
    assert "└── zeta.txt  (10 B)" in md2
    assert "demo/  (" not in md2  # 根節點不顯示大小


def test_mermaid_escape_and_truncation(tmp_path):
    root = tmp_path / "m"
    (root / "a (1) [x]").mkdir(parents=True)
    # Windows cannot create a folder named q"uote; keep the node count and
    # still exercise quote escaping in the rendered diagram.
    quote_on_disk = "quote" if sys.platform.startswith("win") else 'q"uote'
    (root / quote_on_disk).mkdir()
    for i in range(10):
        (root / f"d{i}").mkdir()
    res = scanned(root)
    opt = tc.Options(mode="folders", max_depth=0, mermaid=True, mermaid_style="graph")
    v = tc.build_view(res.root, opt)
    if quote_on_disk != 'q"uote':
        for child in v.children:
            if child.name == quote_on_disk:
                child.name = 'q"uote'
    mm = tc.render_mermaid(v, opt)
    assert mm.startswith("```mermaid\ngraph LR")
    assert "a #40;1#41; #91;x#93;/" in mm
    assert "q#quot;uote/" in mm
    assert "(1)" not in mm
    opt.mermaid_max_nodes = 4
    mm2 = tc.render_mermaid(v, opt)
    assert "僅顯示前 4 個節點（共 13 個）" in mm2
    opt.mermaid_style = "mindmap"
    opt.mermaid_max_nodes = 150
    mm3 = tc.render_mermaid(v, opt)
    assert "mindmap" in mm3 and "a （1） ［x］/" in mm3
    md = tc.render_markdown(v, tc.Options(mode="folders", mermaid=True))
    assert "```mermaid" in md


def _rects_overlap(a, b, eps=1e-6):
    return (a.x + a.w - eps > b.x and b.x + b.w - eps > a.x and
            a.y + a.h - eps > b.y and b.y + b.h - eps > a.y)


def test_squarify_area_and_no_overlap():
    sizes = [6, 6, 4, 3, 2, 2, 1]
    rect = tc.Rect(0, 0, 600, 400)
    rs = tc.squarify(sizes, rect)
    assert abs(sum(r.area for r in rs) - 600 * 400) < 1e-6
    for s, r in zip(sizes, rs):
        assert abs(r.area - s / 24 * 600 * 400) < 1e-6
        assert rect.contains(r)
    for i in range(len(rs)):
        for j in range(i + 1, len(rs)):
            assert not _rects_overlap(rs[i], rs[j])
    # 長寬比不會太誇張
    assert max(max(r.w / r.h, r.h / r.w) for r in rs) < 4


def test_squarify_edge_cases():
    assert tc.squarify([], tc.Rect(0, 0, 10, 10)) == []
    rs = tc.squarify([0, 0], tc.Rect(0, 0, 10, 10))
    assert all(r.area == 0 for r in rs)
    rs = tc.squarify([5, 0, 5], tc.Rect(0, 0, 100, 50))
    assert rs[1].area == 0 and abs(rs[0].area + rs[2].area - 5000) < 1e-6


def test_treemap_layout_nested(tmp_path):
    res = scanned(make_tree(tmp_path))
    opt = tc.Options(mode="all", max_depth=0, excludes=tc.DEFAULT_CONFIG["excludes"])
    v = tc.build_view(res.root, opt)
    tiles = tc.treemap_layout(v, tc.Rect(0, 0, 800, 500), opt, levels=2)
    top = [t for t in tiles if t.depth == 1]
    assert abs(sum(t.rect.area for t in top) - 800 * 500) < 1e-3
    for i in range(len(top)):
        for j in range(i + 1, len(top)):
            assert not _rects_overlap(top[i].rect, top[j].rect)
    # 子方塊在父方塊內
    for t in tiles:
        if t.depth == 2:
            parents = [p for p in top if p.node.is_dir and p.rect.contains(t.rect)]
            assert parents
    # 只列資料夾模式：直接檔案合併成一個方塊
    opt2 = tc.Options(mode="folders", max_depth=0)
    v2 = tc.build_view(res.root, opt2)
    tiles2 = tc.treemap_layout(v2, tc.Rect(0, 0, 800, 500), opt2)
    assert any(t.node.name.startswith("檔案 ×") for t in tiles2)


@pytest.mark.skipif(sys.platform.startswith("win") or os.geteuid() == 0, reason="需要權限限制")
def test_permission_error_skipped(tmp_path):
    root = make_tree(tmp_path)
    locked = root / "locked"
    locked.mkdir()
    (locked / "secret.txt").write_text("x")
    os.chmod(locked, 0)
    try:
        res = tc.scan(str(root))
    finally:
        os.chmod(locked, stat.S_IRWXU)
    assert res.skipped == 1
    node = [c for c in res.root.children if c.name == "locked"][0]
    assert node.unreadable
    md = tc.render_markdown(tc.build_view(res.root, tc.Options()), tc.Options())
    assert "locked/  [無法讀取]" in md


def test_missing_root(tmp_path):
    res = tc.scan(str(tmp_path / "nope"))
    assert res.root is None and res.error


def test_symlink_dir_not_followed(tmp_path):
    root = make_tree(tmp_path)
    try:
        os.symlink(str(root), str(root / "src" / "loop"))
    except (OSError, NotImplementedError):
        pytest.skip("無法建立符號連結")
    res = scanned(root)
    src = [c for c in res.root.children if c.name == "src"][0]
    loop = [c for c in src.children if c.name == "loop"][0]
    assert loop.is_dir and loop.is_link and loop.children == []


def test_cancel(tmp_path):
    import threading
    root = make_tree(tmp_path)
    ev = threading.Event()
    ev.set()
    res = tc.scan(str(root), ev)
    assert res.cancelled


def test_scan_is_read_only(tmp_path):
    root = make_tree(tmp_path)
    before = sorted((str(p.relative_to(root)), p.stat().st_mtime_ns) for p in root.rglob("*"))
    scanned(root)
    after = sorted((str(p.relative_to(root)), p.stat().st_mtime_ns) for p in root.rglob("*"))
    assert before == after


def test_config_roundtrip(tmp_path):
    p = str(tmp_path / "config.json")
    cfg = tc.load_config(p)
    assert cfg["mode"] == "folders" and cfg["max_depth"] == 3
    cfg["mode"] = "all"
    cfg["max_depth"] = 5
    assert tc.save_config(p, cfg)
    cfg2 = tc.load_config(p)
    assert cfg2["mode"] == "all" and cfg2["max_depth"] == 5
    (tmp_path / "bad.json").write_text("{not json")
    assert tc.load_config(str(tmp_path / "bad.json"))["mode"] == "folders"


def test_default_md_name():
    assert tc.default_md_name("demo") == "demo_結構.md"
