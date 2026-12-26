# -*- coding: utf-8 -*-
"""folder-to-markdown v1.3 新增的純邏輯：.gitignore 規則、統計、純文字／JSON／HTML 輸出、檔案類型分類。

不依賴 Qt，只讀取資料，不會修改被掃描的資料夾。
"""
from __future__ import annotations

import html
import json
import os
import re
from typing import Optional

import tree_core as tc

# ================================================================ .gitignore
# 內建 gitwildmatch 實作（不新增相依套件）：支援註解、跳脫、! 反向規則、
# 只限資料夾的結尾 /、開頭或中間的 /（錨定）、*、?、[...]、**。


def _strip_trailing_spaces(line: str) -> str:
    i = len(line)
    while i > 0 and line[i - 1] == " ":
        bs = 0
        j = i - 2
        while j >= 0 and line[j] == "\\":
            bs += 1
            j -= 1
        if bs % 2 == 1:
            break
        i -= 1
    return line[:i]


def _glob_to_re(pat: str) -> str:
    out = []
    i, n = 0, len(pat)
    while i < n:
        c = pat[i]
        if c == "*":
            j = i
            while j < n and pat[j] == "*":
                j += 1
            if j - i >= 2:
                at_start = i == 0 or pat[i - 1] == "/"
                if at_start and j < n and pat[j] == "/":
                    out.append("(?:.*/)?")
                    i = j + 1
                    continue
                if at_start and j == n:
                    out.append(".*")
                    i = j
                    continue
                out.append("[^/]*")
                i = j
                continue
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            j = i + 1
            neg = False
            if j < n and pat[j] in "!^":
                neg = True
                j += 1
            k = j
            if k < n and pat[k] == "]":
                k += 1
            while k < n and pat[k] != "]":
                k += 1
            if k >= n:
                out.append(re.escape("["))
                i += 1
                continue
            body = pat[j:k].replace("\\", "\\\\")
            out.append("[" + ("^" if neg else "") + body + "]")
            i = k + 1
        elif c == "\\":
            if i + 1 < n:
                out.append(re.escape(pat[i + 1]))
                i += 2
            else:
                out.append(re.escape("\\"))
                i += 1
        else:
            out.append(re.escape(c))
            i += 1
    return "".join(out)


class GitRule:
    __slots__ = ("negate", "dir_only", "regex")

    def __init__(self, negate: bool, dir_only: bool, regex: str):
        self.negate = negate
        self.dir_only = dir_only
        try:
            self.regex = re.compile(regex)
        except re.error:
            # Invalid patterns (for example a bad character range) match nothing.
            self.regex = None

    def matches(self, rel: str, is_dir: bool) -> bool:
        if self.regex is None:
            return False
        if self.dir_only and not is_dir:
            return False
        return self.regex.fullmatch(rel) is not None


def parse_gitignore(text: str) -> list:
    rules = []
    for raw in text.splitlines():
        line = _strip_trailing_spaces(raw.rstrip("\r"))
        if not line or line.startswith("#"):
            continue
        negate = False
        if line.startswith("!"):
            negate = True
            line = line[1:]
        elif line.startswith("\\!") or line.startswith("\\#"):
            line = line[1:]
        dir_only = False
        if line.endswith("/") and not line.endswith("\\/"):
            dir_only = True
            line = line[:-1]
        if not line:
            continue
        anchored = "/" in line
        if line.startswith("/"):
            line = line[1:]
        body = _glob_to_re(line)
        regex = body if anchored else "(?:.*/)?" + body
        rule = GitRule(negate, dir_only, regex)
        if rule.regex is None:
            continue
        rules.append(rule)
    return rules


def read_gitignore(dir_path: str) -> list:
    p = os.path.join(dir_path, ".gitignore")
    try:
        if not os.path.isfile(p) or os.path.getsize(p) > 1_000_000:
            return []
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            return parse_gitignore(f.read())
    except OSError:
        return []


class GitIgnore:
    """整個掃描樹的 .gitignore 規則。rules[資料夾相對路徑] = 規則清單。

    判斷方式與 git 相同：由根往下逐層檢查；某一層資料夾被排除後，底下的項目不能再用 ! 救回。
    同一路徑由較深層的 .gitignore 優先，同一檔案內後面的規則優先。
    """

    def __init__(self):
        self.rules: dict = {}

    def load(self, root) -> None:
        def walk(node, rel):
            if not node.is_dir or node.is_link:
                return
            r = read_gitignore(node.path)
            if r:
                self.rules[rel] = r
            for c in node.children:
                if c.is_dir:
                    walk(c, c.name if not rel else rel + "/" + c.name)
        walk(root, "")

    def _decide(self, rel: str, is_dir: bool, layers: list) -> Optional[bool]:
        """layers：由淺到深的 (該層資料夾相對路徑, 規則)。回傳最後一個符合的結果。"""
        result = None
        for base, rules in reversed(layers):
            if base:
                if not rel.startswith(base + "/"):
                    continue
                sub = rel[len(base) + 1:]
            else:
                sub = rel
            for rule in reversed(rules):
                if rule.matches(sub, is_dir):
                    result = not rule.negate
                    break
            if result is not None:
                return result
        return result

    def is_ignored(self, rel: str, is_dir: bool, parent_layers: list, parent_ignored: bool) -> bool:
        if parent_ignored:
            return True
        d = self._decide(rel, is_dir, parent_layers)
        return bool(d)


# ================================================================ extensions
def parse_extensions(text: str) -> set:
    out = set()
    for part in re.split(r"[,，;；\s]+", text or ""):
        p = part.strip().lower().lstrip("*").lstrip(".")
        if p:
            out.add(p)
    return out


def extension_of(name: str) -> str:
    base = name.rsplit("/", 1)[-1]
    i = base.rfind(".")
    if i <= 0 or i == len(base) - 1:
        return ""
    return base[i + 1:].lower()


# ================================================================ file types
FILE_CATEGORIES = ("video", "image", "document", "archive", "code", "audio", "other")
_CATEGORY_EXT = {
    "video": "mp4 mkv avi mov wmv webm m4v mpg mpeg flv 3gp mts m2ts vob ogv",
    "image": "jpg jpeg png gif bmp webp tif tiff svg heic heif ico raw cr2 nef arw psd ai eps",
    "document": "pdf doc docx xls xlsx ppt pptx txt md rtf odt ods odp csv pages numbers key tex",
    "archive": "zip rar 7z tar gz bz2 xz tgz tbz zipx cab iso",
    "code": "py js ts jsx tsx html htm css scss json xml yaml yml scad c cpp cc h hpp java go rs rb php sh bat ps1 sql ipynb vue",
    "audio": "mp3 wav flac aac ogg m4a wma opus aiff aif mid midi",
}
_EXT_TO_CAT = {e: cat for cat, exts in _CATEGORY_EXT.items() for e in exts.split()}


def file_category(name: str) -> str:
    return _EXT_TO_CAT.get(extension_of(name), "other")


# ================================================================ filtered view
def rel_of(root_path: str, path: str) -> str:
    try:
        r = os.path.relpath(path, root_path)
    except ValueError:
        return ""
    r = r.replace(os.sep, "/")
    return "" if r == "." else r


class _Ctx:
    def __init__(self, root, opt):
        self.root_path = root.path
        self.opt = opt
        self.exts = parse_extensions(getattr(opt, "extensions", "")) if getattr(opt, "ext_filter", False) else None
        self.gi = None
        if getattr(opt, "use_gitignore", False):
            gi = getattr(root, "gitignore", None)
            if gi is None:
                gi = GitIgnore()
                gi.load(root)
                root.gitignore = gi
            self.gi = gi

    def file_ok(self, node) -> bool:
        if self.exts is None:
            return True
        return extension_of(node.name) in self.exts


def _layers_for(ctx: _Ctx, rel_dir: str, layers: list) -> list:
    if ctx.gi is None:
        return layers
    rules = ctx.gi.rules.get(rel_dir)
    if rules:
        return layers + [(rel_dir, rules)]
    return layers


def _child_rel(rel_dir: str, name: str) -> str:
    return name if not rel_dir else rel_dir + "/" + name


def _ignored(ctx, node, rel, layers, parent_ignored) -> bool:
    if tc.is_excluded(node.name, ctx.opt.excludes):
        return True
    if ctx.gi is not None and ctx.gi.is_ignored(rel, node.is_dir, layers, parent_ignored):
        return True
    return False


def _measure(node, ctx, rel, layers) -> tuple:
    """回傳 (檔案數, 子資料夾數, 大小)，只計算通過篩選的項目（不受深度限制）。"""
    files = dirs = size = 0
    sub_layers = _layers_for(ctx, rel, layers)
    kept_dirs = []
    for c in node.children:
        crel = _child_rel(rel, c.name)
        if _ignored(ctx, c, crel, sub_layers, False):
            continue
        if c.is_dir:
            f, d, s = _measure(c, ctx, crel, sub_layers)
            kept_dirs.append((f, d, s, c))
        elif ctx.file_ok(c):
            files += 1
            size += c.size
    for f, d, s, c in kept_dirs:
        if ctx.opt.hide_empty and f == 0 and not c.is_link and not c.unreadable:
            # 只剩空資料夾的資料夾也算空
            if d == 0 or _all_empty(c, ctx, _child_rel(rel, c.name), sub_layers):
                continue
        dirs += 1 + d
        files += f
        size += s
    return files, dirs, size


def _all_empty(node, ctx, rel, layers) -> bool:
    f, d, s = _measure(node, ctx, rel, layers)
    return f == 0


def build_view_v13(root, opt):
    """套用 v1.3 篩選（.gitignore、副檔名、隱藏空資料夾）並計算統計的檢視樹。"""
    ctx = _Ctx(root, opt)
    v = _build(root, ctx, 0, "", [], True)
    return v


def _build(node, ctx, depth, rel, layers, is_root):
    v = tc.ViewNode(name=node.name, path=node.path, is_dir=node.is_dir, size=node.size,
                    unreadable=node.unreadable, is_link=node.is_link, src=node)
    if not node.is_dir:
        v.category = file_category(node.name)
        v.stat_files, v.stat_dirs, v.stat_size = 1, 0, node.size
        return v
    f, d, s = _measure(node, ctx, rel, layers)
    v.stat_files, v.stat_dirs, v.stat_size = f, d, s
    # Folder size always follows the active excludes and filters, matching
    # statistics, JSON, the treemap, and the status bar.
    v.size = s
    if ctx.opt.max_depth and depth >= ctx.opt.max_depth:
        v.cut = bool(node.children)
        _collect_hidden_categories(node, ctx, rel, layers, v, depth_limited=True)
        return v
    sub_layers = _layers_for(ctx, rel, layers)
    for c in node.children:
        crel = _child_rel(rel, c.name)
        if _ignored(ctx, c, crel, sub_layers, False):
            continue
        if c.is_dir:
            cv = _build(c, ctx, depth + 1, crel, sub_layers, False)
            if ctx.opt.hide_empty and cv.stat_files == 0 and not c.is_link and not c.unreadable:
                continue
            v.children.append(cv)
        else:
            if not ctx.file_ok(c):
                continue
            if ctx.opt.mode != tc.MODE_ALL:
                v.hidden_files += 1
                v.hidden_files_size += c.size
                cat = file_category(c.name)
                v.hidden_categories[cat] = v.hidden_categories.get(cat, 0) + c.size
                v.hidden_category_counts[cat] = v.hidden_category_counts.get(cat, 0) + 1
                continue
            v.children.append(_build(c, ctx, depth + 1, crel, sub_layers, False))
    return v


def _collect_hidden_categories(node, ctx, rel, layers, v, depth_limited=False):
    """深度截斷時，方塊圖不會顯示內部；不需分類。保留函式以利閱讀。"""
    return


def collect_files(root, opt) -> list:
    """回傳通過篩選的所有檔案 [(相對路徑, 大小, 名稱)]，不受深度限制。"""
    ctx = _Ctx(root, opt)
    out = []

    def walk(node, rel, layers):
        sub_layers = _layers_for(ctx, rel, layers)
        for c in node.children:
            crel = _child_rel(rel, c.name)
            if _ignored(ctx, c, crel, sub_layers, False):
                continue
            if c.is_dir:
                walk(c, crel, sub_layers)
            elif ctx.file_ok(c):
                out.append((crel, c.size, c.name))
    walk(root, "", [])
    return out


def top_files(root, opt, n: int = 10) -> list:
    files = collect_files(root, opt)
    files.sort(key=lambda t: (-t[1], t[0].casefold()))
    return [(p, s) for p, s, _ in files[:n]]


def totals(view) -> tuple:
    return view.stat_dirs, view.stat_files, view.stat_size


# ================================================================ labels
def _lab(labels, key, default):
    if labels and key in labels:
        return labels[key]
    return default


def stats_suffix(v, labels=None) -> str:
    n = v.stat_files
    key = "stats_suffix_singular" if n == 1 else "stats_suffix"
    tpl = _lab(labels, key, " ({n} file, {size})" if n == 1 else " ({n} files, {size})")
    return tpl.format(n=n, size=tc.human_size(v.stat_size))


def tree_text(view, opt, labels=None) -> str:
    show_stats = getattr(opt, "show_stats", False)

    def label(v, root=False):
        s = tc._label(v, opt, root=root, labels=labels)
        if show_stats and v.is_dir:
            s += stats_suffix(v, labels)
        return s

    lines = [label(view, root=True)]

    def rec(v, prefix):
        n = len(v.children)
        for i, c in enumerate(v.children):
            last = i == n - 1
            lines.append(prefix + ("└── " if last else "├── ") + label(c))
            if c.children:
                rec(c, prefix + ("    " if last else "│   "))

    rec(view, "")
    return "\n".join(lines)


def top_files_markdown(files, labels=None) -> str:
    title = _lab(labels, "top_files_title", "Largest {n} files").format(n=10)
    col_p = _lab(labels, "col_path", "Path")
    col_s = _lab(labels, "col_size", "Size")
    rows = [f"## {title}", "", f"| {col_p} | {col_s} |", "| --- | ---: |"]
    for p, s in files:
        rows.append(f"| {p.replace('|', chr(92) + '|')} | {tc.human_size(s)} |")
    return "\n".join(rows) + "\n"


def render_markdown_v13(view, opt, labels=None, files=None) -> str:
    if not getattr(opt, "show_stats", False) and not getattr(opt, "top_files", False) \
            and not getattr(opt, "use_gitignore", False) and not getattr(opt, "ext_filter", False) \
            and not getattr(opt, "hide_empty", False):
        return tc.render_markdown(view, opt, labels)
    body = tree_text(view, opt, labels).replace("'''", "'''").replace("```", "'''")
    out = f"# {view.name}\n\n```text\n{body}\n```\n"
    if opt.mermaid:
        out += "\n" + tc.render_mermaid(view, opt, labels) + "\n"
    if getattr(opt, "top_files", False):
        out += "\n" + top_files_markdown(files or [], labels)
    return out


def render_text(view, opt, labels=None, files=None) -> str:
    out = tree_text(view, opt, labels) + "\n"
    if getattr(opt, "top_files", False):
        title = _lab(labels, "top_files_title", "Largest {n} files").format(n=10)
        out += "\n" + title + "\n"
        for p, s in files or []:
            out += f"{p}  {tc.human_size(s)}\n"
    return out


JSON_SCHEMA_ID = "folder-to-markdown/1"


def _json_node(v, opt) -> dict:
    d = {"name": v.name, "type": "directory" if v.is_dir else "file",
         "size": int(v.stat_size if v.is_dir else v.size),
         "file_count": int(v.stat_files if v.is_dir else 0)}
    if v.is_dir:
        kids = [_json_node(c, opt) for c in v.children]
        d["children"] = kids
        # Folders-only mode omits file nodes from children; file_count still
        # counts every file underneath after filtering.
        if opt.mode != tc.MODE_ALL:
            d["files_hidden"] = True
    else:
        d["children"] = []
    return d


def render_json(view, opt, labels=None, files=None) -> str:
    root = _json_node(view, opt)
    doc = {"schema": JSON_SCHEMA_ID, "generator": f"folder-to-markdown {tc.VERSION}", "root": root}
    if getattr(opt, "show_stats", False):
        doc["stats"] = {"folders": view.stat_dirs, "files": view.stat_files, "size": view.stat_size}
    if getattr(opt, "top_files", False):
        doc["largest_files"] = [{"path": p, "size": s} for p, s in (files or [])]
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def _wrap_items(v, opt, labels) -> str:
    parts = []
    for c in v.children:
        parts.append("<li>" + _html_node(c, opt, labels) + "</li>")
    return "\n".join(parts)


def _html_node(v, opt, labels) -> str:
    name = html.escape(v.name + ("/" if v.is_dir else ""))
    extra = ""
    if v.is_dir and v.is_link:
        name += " →"
    if opt.mode == tc.MODE_ALL and opt.show_size:
        extra += f' <span class="size">({tc.human_size(v.size)})</span>'
    if getattr(opt, "show_stats", False) and v.is_dir:
        extra += f' <span class="stats">{html.escape(stats_suffix(v, labels).strip())}</span>'
    if v.unreadable:
        extra += " " + html.escape(_lab(labels, "unreadable", "[unreadable]"))
    if v.is_dir and v.children:
        return f"<details open><summary>{name}{extra}</summary>\n<ul>\n{_wrap_items(v, opt, labels)}\n</ul>\n</details>"
    cls = "dir" if v.is_dir else "file"
    return f'<span class="{cls}">{name}{extra}</span>'


_HTML_CSS = """
:root { color-scheme: light dark; --bg:#ffffff; --fg:#1f2937; --muted:#6b7280; --line:#e5e7eb; --accent:#1d4ed8; }
@media (prefers-color-scheme: dark) { :root { --bg:#1f232b; --fg:#e5e7eb; --muted:#9ca3af; --line:#374151; --accent:#93c5fd; } }
body { margin:0; padding:24px; background:var(--bg); color:var(--fg); font-family: system-ui, "Segoe UI", "Noto Sans TC", sans-serif; }
h1 { font-size:22px; margin:0 0 12px; }
h2 { font-size:17px; margin:24px 0 8px; }
.summary { color:var(--muted); margin-bottom:12px; }
ul { list-style:none; margin:0; padding-left:22px; border-left:1px solid var(--line); }
li { margin:2px 0; }
summary { cursor:pointer; }
.dir { font-weight:600; }
.file { }
.size, .stats { color:var(--muted); font-weight:400; }
table { border-collapse:collapse; }
td, th { border-bottom:1px solid var(--line); padding:4px 12px; text-align:left; }
td.num, th.num { text-align:right; font-variant-numeric: tabular-nums; }
"""


def render_html(view, opt, labels=None, files=None, lang="en") -> str:
    title = html.escape(view.name)
    parts = ["<!DOCTYPE html>", f'<html lang="{html.escape(lang)}">', "<head>", '<meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             f"<title>{title}</title>", "<style>" + _HTML_CSS + "</style>", "</head>", "<body>",
             f"<h1>{title}</h1>"]
    if getattr(opt, "show_stats", False):
        tpl = _lab(labels, "stats_summary", "{dirs} folders · {files} files · {size}")
        s = tpl.format(dirs=view.stat_dirs, files=view.stat_files, size=tc.human_size(view.stat_size))
        parts.append(f'<p class="summary">{html.escape(s)}</p>')
    root_extra = ""
    if getattr(opt, "show_stats", False):
        root_extra = f' <span class="stats">{html.escape(stats_suffix(view, labels).strip())}</span>'
    rname = html.escape(view.name + "/")
    if view.children:
        parts.append(f"<details open><summary>{rname}{root_extra}</summary>\n<ul>\n{_wrap_items(view, opt, labels)}\n</ul>\n</details>")
    else:
        parts.append(f'<div class="dir">{rname}{root_extra}</div>')
    if getattr(opt, "top_files", False):
        t = html.escape(_lab(labels, "top_files_title", "Largest {n} files").format(n=10))
        cp = html.escape(_lab(labels, "col_path", "Path"))
        cs = html.escape(_lab(labels, "col_size", "Size"))
        parts.append(f"<h2>{t}</h2>")
        parts.append(f'<table><thead><tr><th>{cp}</th><th class="num">{cs}</th></tr></thead><tbody>')
        for p, s in files or []:
            parts.append(f'<tr><td>{html.escape(p)}</td><td class="num">{tc.human_size(s)}</td></tr>')
        parts.append("</tbody></table>")
    parts += ["</body>", "</html>", ""]
    return "\n".join(parts)


OUTPUT_FORMATS = ("markdown", "text", "json", "html")
FORMAT_EXT = {"markdown": "md", "text": "txt", "json": "json", "html": "html"}


def render_output(fmt, view, opt, labels=None, files=None, lang="en") -> str:
    if fmt == "text":
        return render_text(view, opt, labels, files)
    if fmt == "json":
        return render_json(view, opt, labels, files)
    if fmt == "html":
        return render_html(view, opt, labels, files, lang)
    return render_markdown_v13(view, opt, labels, files)
