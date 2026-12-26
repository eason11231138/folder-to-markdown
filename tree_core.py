# -*- coding: utf-8 -*-
"""folder-to-markdown 純邏輯：掃描資料夾 → 節點樹、篩選、Markdown／Mermaid 輸出、方塊圖排版。

本模組不依賴 Qt，也不會修改被掃描的資料夾（只讀取）。
"""
from __future__ import annotations

import fnmatch
import json
import os
import threading
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

VERSION = "1.3.1"

DEFAULT_CONFIG = {
    "mode": "folders",            # "folders" = 只列資料夾；"all" = 資料夾＋檔案
    "show_size": False,           # 顯示檔案大小（只在「資料夾＋檔案」模式有效）
    "max_depth": 3,               # 最多往下幾層，0 = 不限
    "excludes": [".git", "__pycache__", "node_modules", ".DS_Store", "Thumbs.db", "desktop.ini"],
    "mermaid": False,             # Markdown 裡附加 Mermaid 圖
    "mermaid_style": "graph",     # "graph" = graph LR；"mindmap"
    "mermaid_max_nodes": 150,
    "image_view": "tree",         # 圖像分頁："tree" 樹狀圖；"treemap" 方塊圖
    "window": [1280, 800],
    "language": "system",        # system / zh-TW / zh-CN / en / ja / es
    "theme": "system",           # dark / light / system
    "export_bg": "current",      # current / dark / light / transparent
    "palette": "iron",           # 圖像配色：iron / forest / sunset / morandi / distinct
    # v1.3 新增功能，預設全部關閉，行為與 v1.2 相同
    "show_stats": False,         # 顯示統計：每個資料夾的檔案數與大小
    "top_files": False,          # 列出最大的 10 個檔案
    "use_gitignore": False,      # 套用 .gitignore
    "ext_filter": False,         # 只包含副檔名（開關）
    "extensions": "",            # 只包含副檔名（清單，例如 pdf, dwg, jpg）
    "hide_empty": False,         # 隱藏空資料夾
    "color_by_type": False,      # 方塊圖依檔案類型上色
    "output_format": "markdown", # markdown / text / json / html
}

LANGUAGES = ("system", "zh-TW", "zh-CN", "en", "ja", "es")
THEMES = ("dark", "light", "system")
EXPORT_BGS = ("current", "dark", "light", "transparent")
PALETTES = ("iron", "forest", "sunset", "morandi", "distinct")
OUTPUT_FORMATS = ("markdown", "text", "json", "html")
TOGGLE_KEYS = ("show_stats", "top_files", "use_gitignore", "ext_filter", "hide_empty", "color_by_type")

MODE_FOLDERS = "folders"
MODE_ALL = "all"


# ---------------------------------------------------------------- config
BOOL_KEYS = ("show_size", "mermaid") + TOGGLE_KEYS


def _as_bool(value, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in ("true", "false"):
        return value.lower() == "true"
    return default


def _as_int(value, default: int, min_v: Optional[int] = None, max_v: Optional[int] = None) -> int:
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, float):
        if not value.is_integer():
            return default
        n = int(value)
    elif isinstance(value, int):
        n = value
    elif isinstance(value, str):
        try:
            n = int(value.strip())
        except ValueError:
            return default
    else:
        return default
    if min_v is not None and n < min_v:
        return default
    if max_v is not None and n > max_v:
        return default
    return n


def _as_window(value, default=None) -> list:
    fallback = list(default if default is not None else DEFAULT_CONFIG["window"])
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return fallback
    w = _as_int(value[0], -1, 400, 10000)
    h = _as_int(value[1], -1, 300, 10000)
    if w < 0 or h < 0:
        return fallback
    return [w, h]


def _as_choice(value, allowed, default: str) -> str:
    return value if value in allowed else default


def sanitize_config(data) -> dict:
    """Return a complete config. Each invalid key falls back to its default."""
    cfg = dict(DEFAULT_CONFIG)
    cfg["excludes"] = list(DEFAULT_CONFIG["excludes"])
    cfg["window"] = list(DEFAULT_CONFIG["window"])
    if not isinstance(data, dict):
        return cfg
    for k, v in data.items():
        if k in DEFAULT_CONFIG:
            cfg[k] = v
    cfg["mode"] = _as_choice(cfg["mode"], (MODE_FOLDERS, MODE_ALL), MODE_FOLDERS)
    cfg["max_depth"] = _as_int(cfg["max_depth"], DEFAULT_CONFIG["max_depth"], 0, 99)
    if not isinstance(cfg["excludes"], list):
        cfg["excludes"] = list(DEFAULT_CONFIG["excludes"])
    else:
        cfg["excludes"] = [x.strip() for x in cfg["excludes"] if isinstance(x, str) and x.strip()]
    cfg["mermaid_style"] = _as_choice(cfg["mermaid_style"], ("graph", "mindmap"), "graph")
    cfg["mermaid_max_nodes"] = _as_int(cfg["mermaid_max_nodes"], DEFAULT_CONFIG["mermaid_max_nodes"], 1, 100000)
    cfg["image_view"] = _as_choice(cfg["image_view"], ("tree", "treemap"), "tree")
    cfg["window"] = _as_window(cfg["window"])
    cfg["language"] = _as_choice(cfg["language"], LANGUAGES, "system")
    cfg["theme"] = _as_choice(cfg["theme"], THEMES, "system")
    cfg["export_bg"] = _as_choice(cfg["export_bg"], EXPORT_BGS, "current")
    cfg["palette"] = _as_choice(cfg["palette"], PALETTES, "iron")
    for k in BOOL_KEYS:
        cfg[k] = _as_bool(cfg[k], DEFAULT_CONFIG[k])
    if not isinstance(cfg["extensions"], str):
        cfg["extensions"] = DEFAULT_CONFIG["extensions"]
    cfg["output_format"] = _as_choice(cfg["output_format"], OUTPUT_FORMATS, "markdown")
    return cfg


def load_config(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return sanitize_config({})
    return sanitize_config(data)


def save_config(path: str, cfg: dict) -> bool:
    data = {k: cfg.get(k, v) for k, v in DEFAULT_CONFIG.items()}
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


# ---------------------------------------------------------------- model
@dataclass
class Node:
    name: str
    path: str
    is_dir: bool
    size: int = 0                 # file: own size; folder: sum of files underneath (scan tree, unfiltered)
    children: list = field(default_factory=list)
    file_count: int = 0           # 資料夾底下所有檔案數
    dir_count: int = 0            # 資料夾底下所有子資料夾數
    unreadable: bool = False      # 無法讀取（例如權限不足）
    is_link: bool = False         # 符號連結／Windows 捷徑資料夾：列出但不往下掃描
    gitignore: object = None      # 掃描時讀到的 .gitignore 規則（extra.GitIgnore），放在根節點

    @property
    def dirs(self) -> list:
        return [c for c in self.children if c.is_dir]

    @property
    def files(self) -> list:
        return [c for c in self.children if not c.is_dir]


@dataclass
class ScanResult:
    root: Optional[Node]
    skipped: int = 0              # 略過的無法讀取資料夾數
    cancelled: bool = False
    error: str = ""               # 根資料夾本身無法讀取時的訊息
    entries: int = 0


class ScanCancelled(Exception):
    pass


def _sort_key(n: Node):
    return (0 if n.is_dir else 1, n.name.casefold(), n.name)


def is_excluded(name: str, patterns: Iterable[str]) -> bool:
    low = name.casefold()
    for p in patterns:
        p = str(p).strip()
        if p and fnmatch.fnmatchcase(low, p.casefold()):
            return True
    return False


def scan(root_path: str, cancel: Optional[threading.Event] = None,
         progress: Optional[Callable[[int], None]] = None) -> ScanResult:
    """掃描整個資料夾（不套用排除與深度，之後在篩選階段處理），回傳完整節點樹。

    不跟隨符號連結，避免循環。無法讀取的資料夾會標記 unreadable 並計數。
    """
    root_path = os.path.abspath(root_path)
    name = os.path.basename(root_path.rstrip("/\\")) or root_path
    root = Node(name=name, path=root_path, is_dir=True)
    result = ScanResult(root=root)
    if not os.path.isdir(root_path):
        result.root = None
        result.error = "找不到資料夾"
        return result

    def check():
        if cancel is not None and cancel.is_set():
            raise ScanCancelled()

    def walk(node: Node) -> None:
        check()
        try:
            it = os.scandir(node.path)
        except OSError:
            node.unreadable = True
            result.skipped += 1
            return
        kids = []
        with it:
            while True:
                try:
                    entry = next(it)
                except StopIteration:
                    break
                except OSError:
                    node.unreadable = True
                    result.skipped += 1
                    break
                check()
                result.entries += 1
                if progress and result.entries % 200 == 0:
                    progress(result.entries)
                try:
                    is_link = entry.is_symlink()
                    is_dir = entry.is_dir(follow_symlinks=False)
                    if not is_dir and is_link:
                        # 指向資料夾的連結：當成資料夾列出，但不往下掃描
                        try:
                            is_dir = entry.is_dir(follow_symlinks=True)
                        except OSError:
                            is_dir = False
                    size = 0 if is_dir else entry.stat(follow_symlinks=False).st_size
                except OSError:
                    is_link, is_dir, size = False, False, 0
                child = Node(name=entry.name, path=entry.path, is_dir=is_dir,
                             size=size, is_link=is_link)
                if is_dir and not is_link:
                    walk(child)
                kids.append(child)
        kids.sort(key=_sort_key)
        node.children = kids
        node.size = sum(c.size for c in kids)
        node.file_count = sum((1 if not c.is_dir else c.file_count) for c in kids)
        node.dir_count = sum((1 + c.dir_count) if c.is_dir else 0 for c in kids)

    try:
        walk(root)
        if not_cancelled_load_gitignore(root):
            pass
    except ScanCancelled:
        result.cancelled = True
    if root.unreadable and not root.children:
        result.error = "無法讀取資料夾"
    if progress:
        progress(result.entries)
    return result


# ---------------------------------------------------------------- filtering
@dataclass
class Options:
    mode: str = MODE_FOLDERS
    show_size: bool = False
    max_depth: int = 3
    excludes: list = field(default_factory=list)
    mermaid: bool = False
    mermaid_style: str = "graph"
    mermaid_max_nodes: int = 150
    show_stats: bool = False
    top_files: bool = False
    use_gitignore: bool = False
    ext_filter: bool = False
    extensions: str = ""
    hide_empty: bool = False
    color_by_type: bool = False

    @classmethod
    def from_config(cls, cfg: dict) -> "Options":
        clean = sanitize_config(cfg if isinstance(cfg, dict) else {})
        return cls(mode=clean["mode"], show_size=clean["show_size"],
                   max_depth=clean["max_depth"], excludes=list(clean["excludes"]),
                   mermaid=clean["mermaid"], mermaid_style=clean["mermaid_style"],
                   mermaid_max_nodes=clean["mermaid_max_nodes"],
                   show_stats=clean["show_stats"], top_files=clean["top_files"],
                   use_gitignore=clean["use_gitignore"], ext_filter=clean["ext_filter"],
                   extensions=clean["extensions"], hide_empty=clean["hide_empty"],
                   color_by_type=clean["color_by_type"])

    def needs_v13_view(self) -> bool:
        """有任何會改變結構或統計的新篩選／統計開啟時，使用 v1.3 的檢視樹。"""
        return bool(self.use_gitignore or self.hide_empty or self.show_stats or self.top_files
                    or (self.ext_filter and self.extensions.strip()) or self.color_by_type)


@dataclass
class ViewNode:
    """依選項篩選後、準備輸出的節點。"""
    name: str
    path: str
    is_dir: bool
    size: int
    children: list = field(default_factory=list)
    cut: bool = False             # 因深度限制而未展開
    unreadable: bool = False
    is_link: bool = False
    hidden_files: int = 0         # 「只列資料夾」模式下未列出的檔案數
    hidden_files_size: int = 0
    src: Optional[Node] = None
    stat_files: int = 0           # 通過篩選的檔案數（遞迴，不受深度限制）
    stat_dirs: int = 0
    stat_size: int = 0
    category: str = ""            # 檔案類型分類
    hidden_categories: dict = field(default_factory=dict)   # 「只列資料夾」模式：各類型檔案大小
    hidden_category_counts: dict = field(default_factory=dict)


def build_view(node: Node, opt: Options, depth: int = 0) -> ViewNode:
    v = ViewNode(name=node.name, path=node.path, is_dir=node.is_dir, size=node.size,
                 unreadable=node.unreadable, is_link=node.is_link, src=node)
    if not node.is_dir:
        return v
    if opt.max_depth and depth >= opt.max_depth:
        v.cut = bool(node.children)
        return v
    for c in node.children:
        if is_excluded(c.name, opt.excludes):
            continue
        if not c.is_dir and opt.mode != MODE_ALL:
            v.hidden_files += 1
            v.hidden_files_size += c.size
            continue
        v.children.append(build_view(c, opt, depth + 1))
    return v


def count_nodes(v: ViewNode) -> int:
    return 1 + sum(count_nodes(c) for c in v.children)


def count_view(v: ViewNode) -> tuple:
    """回傳（資料夾數, 檔案數），不含根節點。"""
    d = f = 0
    for c in v.children:
        if c.is_dir:
            d += 1
        else:
            f += 1
        cd, cf = count_view(c)
        d += cd
        f += cf
    return d, f


# ---------------------------------------------------------------- sizes
def human_size(n: int) -> str:
    n = float(max(0, int(n)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.1f} {unit}" if n < 100 else f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


# ---------------------------------------------------------------- markdown
DEFAULT_LABELS = {
    "unreadable": "[無法讀取]",
    "mermaid_truncated": "> Mermaid 圖僅顯示前 {shown} 個節點（共 {total} 個）。",
    "md_suffix": "結構",
    "files_group": "檔案 ×{n}",
}


def _labels(labels: Optional[dict]) -> dict:
    d = dict(DEFAULT_LABELS)
    if labels:
        d.update({k: v for k, v in labels.items() if k in DEFAULT_LABELS})
    return d


def _label(v: ViewNode, opt: Options, root: bool = False, labels: Optional[dict] = None) -> str:
    lab = _labels(labels)
    s = v.name + ("/" if v.is_dir else "")
    if v.is_dir and v.is_link:
        s += " →"
    if opt.mode == MODE_ALL and opt.show_size and not root:
        s += f"  ({human_size(v.size)})"
    if v.unreadable:
        s += "  " + lab["unreadable"]
    return s


def render_tree_text(view: ViewNode, opt: Options, labels: Optional[dict] = None) -> str:
    lines = [_label(view, opt, root=True, labels=labels)]

    def rec(v: ViewNode, prefix: str):
        n = len(v.children)
        for i, c in enumerate(v.children):
            last = i == n - 1
            lines.append(prefix + ("└── " if last else "├── ") + _label(c, opt, labels=labels))
            if c.children:
                rec(c, prefix + ("    " if last else "│   "))

    rec(view, "")
    return "\n".join(lines)


def render_markdown(view: ViewNode, opt: Options, labels: Optional[dict] = None) -> str:
    body = render_tree_text(view, opt, labels).replace("```", "'''")
    out = f"# {view.name}\n\n```text\n{body}\n```\n"
    if opt.mermaid:
        out += "\n" + render_mermaid(view, opt, labels) + "\n"
    return out


def default_md_name(folder_name: str, suffix: Optional[str] = None) -> str:
    return f"{folder_name}_{suffix or DEFAULT_LABELS['md_suffix']}.md"


# ---------------------------------------------------------------- mermaid
def _mm_escape(text: str) -> str:
    table = {'"': "#quot;", "(": "#40;", ")": "#41;", "[": "#91;", "]": "#93;",
             "{": "#123;", "}": "#125;", "<": "#lt;", ">": "#gt;", "|": "#124;",
             "`": "#96;", "#": "#35;", ";": "#59;"}
    return "".join(table.get(ch, ch) for ch in text)


def _mm_mindmap_escape(text: str) -> str:
    # mindmap 節點文字不能含括號類符號與引號，改用全形
    table = {"(": "（", ")": "）", "[": "［", "]": "］", "{": "｛", "}": "｝", '"': "＂"}
    return "".join(table.get(ch, ch) for ch in text).strip() or "_"


def render_mermaid(view: ViewNode, opt: Options, labels: Optional[dict] = None) -> str:
    limit = max(1, int(opt.mermaid_max_nodes or 150))
    total = count_nodes(view)
    shown = [0]
    truncated = [False]

    def allowed() -> bool:
        if shown[0] >= limit:
            truncated[0] = True
            return False
        shown[0] += 1
        return True

    lines = ["```mermaid"]
    if opt.mermaid_style == "mindmap":
        lines.append("mindmap")

        def rec(v: ViewNode, level: int):
            label = _mm_mindmap_escape(v.name + ("/" if v.is_dir else ""))
            pad = "  " * (level + 1)
            if v.is_dir:
                lines.append(f"{pad}{label}")
            else:
                lines.append(f"{pad}{label}")
            for c in v.children:
                if not allowed():
                    return
                rec(c, level + 1)

        shown[0] = 1
        rec(view, 0)
    else:
        lines.append("graph LR")
        counter = [0]

        def rec(v: ViewNode, parent_id: Optional[str]):
            counter[0] += 1
            nid = f"n{counter[0]}"
            label = _mm_escape(v.name + ("/" if v.is_dir else ""))
            if v.is_dir:
                lines.append(f'  {nid}["{label}"]')
            else:
                lines.append(f'  {nid}("{label}")')
            if parent_id:
                lines.append(f"  {parent_id} --> {nid}")
            for c in v.children:
                if not allowed():
                    return
                rec(c, nid)

        shown[0] = 1
        rec(view, None)
    lines.append("```")
    out = "\n".join(lines)
    if truncated[0]:
        out += "\n\n" + _labels(labels)["mermaid_truncated"].format(shown=shown[0], total=total)
    return out


# ---------------------------------------------------------------- treemap
@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def area(self) -> float:
        return max(0.0, self.w) * max(0.0, self.h)

    def contains(self, o: "Rect", eps: float = 1e-6) -> bool:
        return (o.x >= self.x - eps and o.y >= self.y - eps and
                o.x + o.w <= self.x + self.w + eps and o.y + o.h <= self.y + self.h + eps)


def _worst(row: list, side: float) -> float:
    s = sum(row)
    if s <= 0 or side <= 0:
        return float("inf")
    mx, mn = max(row), min(row)
    return max(side * side * mx / (s * s), s * s / (side * side * mn))


def squarify(sizes: list, rect: Rect) -> list:
    """Bruls 等人的 squarified treemap。sizes 需為非負數；回傳與 sizes 對應的 Rect 清單。"""
    n = len(sizes)
    out: list = [None] * n
    total = float(sum(s for s in sizes if s > 0))
    if n == 0 or total <= 0 or rect.w <= 0 or rect.h <= 0:
        return [Rect(rect.x, rect.y, 0, 0) for _ in sizes]
    scale = rect.area / total
    items = [(i, s * scale) for i, s in enumerate(sizes) if s > 0]
    items.sort(key=lambda t: -t[1])
    for i, s in enumerate(sizes):
        if s <= 0:
            out[i] = Rect(rect.x, rect.y, 0, 0)
    x, y, w, h = rect.x, rect.y, rect.w, rect.h
    row: list = []
    row_idx: list = []

    def layout_row(row, row_idx, x, y, w, h):
        s = sum(row)
        if w >= h:  # 直排一欄，放在左側
            col_w = s / h if h > 0 else 0
            yy = y
            for a, i in zip(row, row_idx):
                rh = a / col_w if col_w > 0 else 0
                out[i] = Rect(x, yy, col_w, rh)
                yy += rh
            return x + col_w, y, w - col_w, h
        row_h = s / w if w > 0 else 0
        xx = x
        for a, i in zip(row, row_idx):
            rw = a / row_h if row_h > 0 else 0
            out[i] = Rect(xx, y, rw, row_h)
            xx += rw
        return x, y + row_h, w, h - row_h

    for i, a in items:
        side = min(w, h)
        if not row or _worst(row + [a], side) <= _worst(row, side):
            row.append(a)
            row_idx.append(i)
        else:
            x, y, w, h = layout_row(row, row_idx, x, y, w, h)
            row, row_idx = [a], [i]
    if row:
        layout_row(row, row_idx, x, y, w, h)
    return out


@dataclass
class Tile:
    rect: Rect
    node: ViewNode
    depth: int                    # 1 = 目前資料夾的直接子項目


def treemap_children(folder: ViewNode, opt: Options, files_label: Optional[str] = None) -> list:
    """方塊圖用的子項目：資料夾＋檔案（「只列資料夾」模式時，直接檔案合併成一個「檔案」方塊）。"""
    kids = [c for c in folder.children if c.size > 0]
    if opt.mode != MODE_ALL and folder.hidden_files and folder.hidden_files_size > 0:
        cats = getattr(folder, "hidden_categories", None) or {}
        if getattr(opt, "color_by_type", False) and cats:
            import extra
            labels = (files_label if isinstance(files_label, dict) else None)
            for cat in extra.FILE_CATEGORIES:
                if cats.get(cat, 0) > 0:
                    n = (getattr(folder, "hidden_category_counts", None) or {}).get(cat, 0)
                    nm = labels.get(cat, cat) if labels else cat
                    g = ViewNode(name=nm, path=folder.path, is_dir=False, size=cats[cat])
                    g.category = cat
                    kids.append(g)
        else:
            label = files_label.get("files_group") if isinstance(files_label, dict) else files_label
            kids.append(ViewNode(name=(label or DEFAULT_LABELS["files_group"]).format(n=folder.hidden_files), path=folder.path, is_dir=False,
                                 size=folder.hidden_files_size))
    kids.sort(key=lambda c: (-c.size, c.name.casefold()))
    return kids


def treemap_layout(folder: ViewNode, rect: Rect, opt: Options, levels: int = 2,
                   header: float = 18.0, pad: float = 3.0, files_label: Optional[str] = None) -> list:
    """巢狀方塊圖：資料夾方塊上方留 header 高度寫名稱，內部再放子項目。"""
    tiles: list = []

    def place(f: ViewNode, r: Rect, level: int):
        kids = treemap_children(f, opt, files_label)
        if not kids:
            return
        rects = squarify([k.size for k in kids], r)
        for k, kr in zip(kids, rects):
            if kr.w <= 0 or kr.h <= 0:
                continue
            tiles.append(Tile(kr, k, level))
            if k.is_dir and level < levels and k.children:
                inner_top = header if kr.h > header * 2.2 else 0
                inner = Rect(kr.x + pad, kr.y + inner_top + (pad if not inner_top else 1),
                             kr.w - 2 * pad, kr.h - inner_top - pad - (pad if not inner_top else 1))
                if inner.w > 4 and inner.h > 4:
                    place(k, inner, level + 1)

    place(folder, rect, 1)
    return tiles


def not_cancelled_load_gitignore(root: Node) -> bool:
    """掃描完成後在同一背景執行緒讀取所有 .gitignore（只讀）。"""
    try:
        import extra
        gi = extra.GitIgnore()
        gi.load(root)
        root.gitignore = gi
    except Exception:
        root.gitignore = None
    return True


def build_view_auto(root: Node, opt: Options):
    """Always build the v1.3 view tree (with statistics). Folder sizes follow the active excludes and filters."""
    import extra
    return extra.build_view_v13(root, opt)
