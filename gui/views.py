# -*- coding: utf-8 -*-
"""圖像分頁：樹狀圖（QGraphicsView 節點連線圖）與方塊圖（squarified treemap）。"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QWidget as _QW,
                               QGraphicsView, QStyleOptionGraphicsItem, QWidget)

import tree_core
from gui import palettes, theme
from gui.i18n import tr
from gui.theme import C


def export_background(choice: str):
    """依「匯出圖片背景」設定回傳 (背景色或 None=透明, 繪圖用的主題名稱)。

    背景選深色／淺色時，圖本身也改用該主題的顏色，避免深色節點畫在深色底上。
    """
    cur = theme.current_theme()
    if choice == "transparent":
        return None, cur
    if choice in ("dark", "light"):
        return theme.palette(choice)["surface"], choice
    return C["surface"], cur


class _ExportTheme:
    """匯出期間暫時切換繪圖主題，結束後還原。"""

    def __init__(self, name):
        self.name = name
        self.prev = theme.current_theme()

    def __enter__(self):
        theme.set_theme(self.name)

    def __exit__(self, *a):
        theme.set_theme(self.prev)

FOLDER_H = 26
FILE_H = 22
ROW_GAP = 6
COL_GAP = 56
PAD_X = 10
MAX_LABEL_W = 260


class _ZoomPanView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._zoom = 1.0
        self.min_fit_zoom = 0.0

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        if delta == 0:
            return
        factor = 1.15 if delta > 0 else 1 / 1.15
        new = self._zoom * factor
        if 0.05 <= new <= 8:
            self._zoom = new
            self.scale(factor, factor)
        e.accept()

    def fit(self):
        r = self.scene().itemsBoundingRect()
        if r.isEmpty():
            return
        r = r.adjusted(-24, -24, 24, 24)
        self.fitInView(r, Qt.AspectRatioMode.KeepAspectRatio)
        self._zoom = self.transform().m11()
        if self._zoom > 1.0:  # 小圖不放大超過 100%
            self.resetTransform()
            self._zoom = 1.0
            self.centerOn(r.center())
        elif self._zoom < self.min_fit_zoom:  # 大圖不縮到看不清文字，改為從根節點開始顯示，可拖曳平移
            self.resetTransform()
            self.scale(self.min_fit_zoom, self.min_fit_zoom)
            self._zoom = self.min_fit_zoom
            vw = self.viewport().width() / self._zoom
            vh = self.viewport().height() / self._zoom
            cx = r.left() + vw / 2 if r.width() > vw else r.center().x()
            cy = r.top() + vh / 2 if r.height() > vh else r.center().y()
            self.centerOn(cx, cy)

    def reset_zoom(self):
        self.resetTransform()
        self._zoom = 1.0


def _elide(fm: QFontMetricsF, text: str, width: float) -> str:
    return fm.elidedText(text, Qt.TextElideMode.ElideMiddle, width)


# ------------------------------------------------------------------ 樹狀圖
class TreeNodeItem(QGraphicsItem):
    def __init__(self, view_node, owner: "TreeDiagramView", w: float, h: float):
        super().__init__()
        self.vn = view_node
        self.owner = owner
        self.w = w
        self.h = h
        self.depth = 0            # 0 = 根節點
        self.top = 0              # 所屬第一層資料夾的序號
        self.setAcceptHoverEvents(True)
        self._hover = False
        if view_node.is_dir and view_node.children:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        tip = view_node.path
        if view_node.is_dir and view_node.src is not None:
            dirs = getattr(view_node, "stat_dirs", view_node.src.dir_count)
            files = getattr(view_node, "stat_files", view_node.src.file_count)
            size = getattr(view_node, "stat_size", view_node.size)
            tip += "\n" + tr("tip_counts", size=tree_core.human_size(size),
                             dirs=dirs, files=files)
        elif not view_node.is_dir:
            tip += f"\n{tree_core.human_size(view_node.size)}"
        self.setToolTip(tip)

    def boundingRect(self):
        return QRectF(-1, -1, self.w + 2, self.h + 2)

    def paint(self, p: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget = None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0, 0, self.w, self.h)
        collapsed = self.owner.is_collapsed(self.vn)
        fill = self.owner.node_fill(self.vn, self.depth, self.top)
        text = palettes.label_color(fill)
        if self.vn.is_dir:
            edge = C["border_accent"] if (self._hover or collapsed) else palettes.border_color(fill)
            p.setPen(QPen(QColor(edge), 2 if collapsed else 1))
            p.setBrush(QColor(fill))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor(text))
            p.setFont(theme.ui_font(13, 600 if self.owner.is_root(self.vn) else 500))
        else:
            p.setPen(QPen(QColor(C["border_accent"] if self._hover else palettes.border_color(fill)), 1))
            p.setBrush(QColor(fill))
            p.drawRoundedRect(r, self.h / 2, self.h / 2)
            p.setPen(QColor(text))
            p.setFont(theme.ui_font(12))
        fm = QFontMetricsF(p.font())
        text_w = self.w - 2 * PAD_X
        label = self.vn.name + ("/" if self.vn.is_dir and not self.owner.is_root(self.vn) else "")
        if collapsed and self.vn.children:
            badge = f"  +{len(self.vn.children)}"
            bw = fm.horizontalAdvance(badge)
            p.drawText(QRectF(PAD_X, 0, text_w - bw, self.h), Qt.AlignmentFlag.AlignVCenter,
                       _elide(fm, label, text_w - bw))
            p.setPen(QColor(palettes.mix(text, fill, 0.25)))
            p.drawText(QRectF(PAD_X, 0, text_w, self.h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, badge)
        else:
            p.drawText(QRectF(PAD_X, 0, text_w, self.h), Qt.AlignmentFlag.AlignVCenter, _elide(fm, label, text_w))

    def hoverEnterEvent(self, e):
        self._hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.vn.is_dir and self.vn.children:
            self._press = e.scenePos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if (e.button() == Qt.MouseButton.LeftButton and self.vn.is_dir and self.vn.children
                and hasattr(self, "_press") and (e.scenePos() - self._press).manhattanLength() < 4):
            self.owner.toggle(self.vn)
        super().mouseReleaseEvent(e)


class TreeDiagramView(_ZoomPanView):
    collapsed_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.view_root = None
        self.show_size = False
        self.collapsed: set = set()
        self.node_count = 0

    def is_collapsed(self, vn) -> bool:
        return vn.path in self.collapsed and bool(vn.children)

    def is_root(self, vn) -> bool:
        return vn is self.view_root

    def toggle(self, vn):
        if vn.path in self.collapsed:
            self.collapsed.discard(vn.path)
        else:
            self.collapsed.add(vn.path)
        self.rebuild(fit=False)
        self.collapsed_changed.emit()

    def set_tree(self, view_root, show_size=False, keep_collapsed=False):
        self.view_root = view_root
        self.show_size = show_size
        if not keep_collapsed:
            self.collapsed = set()
        self.rebuild(fit=True)

    def expand_all(self):
        self.collapsed = set()
        self.rebuild(fit=True)

    def collapse_all(self):
        s = set()

        def rec(v):
            for c in v.children:
                if c.is_dir and c.children:
                    s.add(c.path)
                rec(c)
        if self.view_root:
            rec(self.view_root)
        self.collapsed = s
        self.rebuild(fit=True)

    def node_fill(self, vn, depth: int, top: int) -> str:
        """節點底色：資料夾依配色與層級（根節點＝第 1 層），檔案用配色衍生的中性色。"""
        if not vn.is_dir:
            return palettes.file_fill()
        if depth == 0 and palettes.current_palette() == "distinct":
            return palettes.root_fill()   # 根節點不屬於任何第一層資料夾，用中性色
        return palettes.folder_fill(depth + 1, top)

    def _label_width(self, vn) -> float:
        if vn.is_dir:
            f = theme.ui_font(13, 600 if vn is self.view_root else 500)
        else:
            f = theme.ui_font(12)
        fm = QFontMetricsF(f)
        text = vn.name + ("/" if vn.is_dir and vn is not self.view_root else "")
        w = min(fm.horizontalAdvance(text), MAX_LABEL_W) + 2 * PAD_X + 4  # 預留誤差，避免文字被省略號截斷
        if self.is_collapsed(vn):
            w += fm.horizontalAdvance(f"  +{len(vn.children)}")
        return max(w, 40)

    def rebuild(self, fit=True):
        self._scene.clear()
        self.node_count = 0
        if self.view_root is None:
            return
        # 1) 計算每層欄寬與每個節點的 y（葉節點依序排列，父節點置中於子節點）
        col_w: dict = {}
        positions: dict = {}
        cursor = [0.0]

        def measure(v, depth):
            col_w[depth] = max(col_w.get(depth, 0), self._label_width(v))
            if not self.is_collapsed(v):
                for c in v.children:
                    measure(c, depth + 1)

        def place(v, depth) -> float:
            h = FOLDER_H if v.is_dir else FILE_H
            kids = [] if self.is_collapsed(v) else v.children
            if not kids:
                y = cursor[0]
                cursor[0] += h + ROW_GAP
            else:
                ys = [place(c, depth + 1) for c in kids]
                first_h = FOLDER_H if kids[0].is_dir else FILE_H
                last_h = FOLDER_H if kids[-1].is_dir else FILE_H
                center = (ys[0] + first_h / 2 + ys[-1] + last_h / 2) / 2
                y = center - h / 2
            positions[id(v)] = (depth, y)
            return y

        measure(self.view_root, 0)
        place(self.view_root, 0)
        col_x: dict = {}
        x = 0.0
        for d in sorted(col_w):
            col_x[d] = x
            x += col_w[d] + COL_GAP

        # 2) 畫連線與節點
        pen = QPen(QColor(C["link"]), 1.4)
        # 第一層子項目的序號往下傳，供「多彩高辨識」「莫蘭迪」決定色相
        tops: dict = {}

        def mark(v, top):
            tops[id(v)] = top
            for c in v.children:
                mark(c, top)
        for i, c in enumerate(self.view_root.children):
            mark(c, i)

        def draw(v):
            depth, y = positions[id(v)]
            w = self._label_width(v)
            h = FOLDER_H if v.is_dir else FILE_H
            item = TreeNodeItem(v, self, w, h)
            item.depth = depth
            item.top = tops.get(id(v), 0)
            item.setPos(col_x[depth], y)
            self._scene.addItem(item)
            self.node_count += 1
            if self.is_collapsed(v):
                return
            x1 = col_x[depth] + w
            for c in v.children:
                cd, cy = positions[id(c)]
                ch = FOLDER_H if c.is_dir else FILE_H
                x2 = col_x[cd]
                y1 = y + h / 2
                y2 = cy + ch / 2
                mx = (x1 + x2) / 2
                path = QPainterPath(QPointF(x1, y1))
                path.cubicTo(QPointF(mx, y1), QPointF(mx, y2), QPointF(x2, y2))
                line = QGraphicsPathItem(path)
                line.setPen(pen)
                line.setZValue(-1)
                self._scene.addItem(line)
                draw(c)

        draw(self.view_root)
        self._scene.setSceneRect(self._scene.itemsBoundingRect().adjusted(-40, -40, 40, 40))
        if fit:
            self.fit()

    # ---- 匯出
    def _target_rect(self) -> QRectF:
        return self._scene.itemsBoundingRect().adjusted(-24, -24, 24, 24)

    def export_png(self, path: str, scale: float = 2.0, bg: str = "current") -> bool:
        r = self._target_rect()
        if r.isEmpty():
            return False
        color, tname = export_background(bg)
        w, h = int(r.width() * scale) + 1, int(r.height() * scale) + 1
        if w * h > 80_000_000:  # 圖太大時降低倍率，避免記憶體不足
            scale = max(0.5, (80_000_000 / (r.width() * r.height())) ** 0.5)
            w, h = int(r.width() * scale) + 1, int(r.height() * scale) + 1
        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(QColor(color) if color else QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        with _ExportTheme(tname):
            self._scene.render(p, QRectF(0, 0, w, h), r)
        p.end()
        return img.save(path, "PNG")

    def export_svg(self, path: str, bg: str = "current") -> bool:
        r = self._target_rect()
        if r.isEmpty():
            return False
        color, tname = export_background(bg)
        gen = QSvgGenerator()
        gen.setFileName(path)
        gen.setSize(r.size().toSize())
        gen.setViewBox(QRectF(0, 0, r.width(), r.height()))
        gen.setTitle("folder-to-markdown")
        p = QPainter(gen)
        if color:
            p.fillRect(QRectF(0, 0, r.width(), r.height()), QColor(color))
        with _ExportTheme(tname):
            self._scene.render(p, QRectF(0, 0, r.width(), r.height()), r)
        p.end()
        return True


# ------------------------------------------------------------------ 方塊圖
class TreemapView(QWidget):
    zoom_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(200, 150)
        self.root = None
        self.opt = tree_core.Options(mode=tree_core.MODE_ALL)
        self.stack: list = []       # 目前放大路徑（ViewNode）
        self.tiles: list = []
        self.hover = None
        self._levels = 2
        self.export_bg_color = ""   # 匯出時暫時指定的背景色；"" = 跟隨外觀，None = 透明
        self.color_by_type = False

    def set_tree(self, view_root, opt, keep_zoom=False):
        old = [n.path for n in self.stack] if keep_zoom else []
        self.root = view_root
        self.opt = opt
        self.stack = [view_root] if view_root else []
        if old and view_root:
            cur = view_root
            for p in old[1:]:
                nxt = next((c for c in cur.children if c.path == p and c.is_dir), None)
                if nxt is None:
                    break
                self.stack.append(nxt)
                cur = nxt
        self.hover = None
        self.update()
        self.zoom_changed.emit()

    @property
    def current(self):
        return self.stack[-1] if self.stack else None

    def go_to(self, index: int):
        if 0 <= index < len(self.stack):
            self.stack = self.stack[: index + 1]
            self.hover = None
            self.update()
            self.zoom_changed.emit()

    def _legend_height(self) -> float:
        return 30.0 if self.color_by_type else 0.0

    def _area(self) -> QRectF:
        return QRectF(self.rect()).adjusted(8, 8, -8, -8 - self._legend_height())

    def _files_label(self):
        if self.color_by_type:
            import extra
            d = {c: tr("cat_" + c) for c in extra.FILE_CATEGORIES}
            d["files_group"] = tr("files_group")
            return d
        return tr("files_group")

    def _paint_legend(self, p: QPainter):
        import extra
        cats = list(extra.FILE_CATEGORIES)
        y = self.height() - 8 - self._legend_height() + 6
        f = theme.ui_font(11)
        p.setFont(f)
        fm = QFontMetricsF(f)
        widths = [18 + fm.horizontalAdvance(tr("cat_" + c)) + 14 for c in cats]
        total = sum(widths)
        avail = self.width() - 16
        scale = min(1.0, avail / total) if total else 1.0
        x = 8 + max(0.0, (avail - total * scale)) / 2
        for c, w in zip(cats, widths):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(palettes.category_fill(c)))
            p.drawRoundedRect(QRectF(x, y + 3, 12, 12), 2, 2)
            p.setPen(QColor(C["text"]))
            p.drawText(QRectF(x + 16, y, w * scale, 18), Qt.AlignmentFlag.AlignVCenter, tr("cat_" + c))
            x += w * scale

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        exporting = self.export_bg_color != ""
        if not exporting:
            p.fillRect(self.rect(), QColor(C["surface"]))
        elif self.export_bg_color:
            p.fillRect(self.rect(), QColor(self.export_bg_color))
        if not exporting or self.export_bg_color:
            p.setPen(QPen(QColor(C["border"]), 1))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        self.tiles = []
        cur = self.current
        if cur is None:
            return
        a = self._area()
        self.tiles = tree_core.treemap_layout(cur, tree_core.Rect(a.x(), a.y(), a.width(), a.height()),
                                              self.opt, levels=self._levels, files_label=self._files_label())
        if not self.tiles:
            p.setPen(QColor(C["text_muted"]))
            p.setFont(theme.ui_font(14))
            p.drawText(a, Qt.AlignmentFlag.AlignCenter, tr("treemap_empty"))
            return
        for t in self.tiles:
            self._paint_tile(p, t)
        if self.color_by_type:
            self._paint_legend(p)
        p.end()

    def _paint_tile(self, p: QPainter, t):
        r = QRectF(t.rect.x, t.rect.y, t.rect.w, t.rect.h).adjusted(1, 1, -1, -1)
        if r.width() <= 0 or r.height() <= 0:
            return
        if t.node.is_dir:
            col = QColor(palettes.folder_fill(self._abs_level(t), self._top_index(t)))
        elif self.color_by_type:
            import extra
            cat = getattr(t.node, "category", "") or extra.file_category(t.node.name)
            col = QColor(palettes.category_fill(cat))
        else:
            col = QColor(palettes.file_fill())
        if t is self.hover:
            col = col.lighter(118)
        p.setPen(QPen(QColor(C["canvas"]), 1))
        p.setBrush(col)
        p.drawRoundedRect(r, 3, 3)
        has_children = t.node.is_dir and t.depth < self._levels and any(
            o.depth == t.depth + 1 and t.rect.contains(o.rect) for o in self.tiles)
        if r.width() < 36 or r.height() < 16:
            return
        p.setFont(theme.ui_font(12, 600 if t.node.is_dir else 400))
        fm = QFontMetricsF(p.font())
        name = t.node.name + ("/" if t.node.is_dir else "")
        text = palettes.label_color(col.name())
        p.setPen(QColor(text))
        if has_children:
            p.drawText(QRectF(r.x() + 6, r.y() + 1, r.width() - 12, 17), Qt.AlignmentFlag.AlignVCenter,
                       _elide(fm, name, r.width() - 12))
        else:
            label = name
            if r.height() >= 34:
                p.drawText(QRectF(r.x() + 6, r.y() + 4, r.width() - 12, 16), Qt.AlignmentFlag.AlignLeft, _elide(fm, label, r.width() - 12))
                p.setPen(QColor(palettes.mix(text, col.name(), 0.18)))
                p.setFont(theme.ui_font(11))
                p.drawText(QRectF(r.x() + 6, r.y() + 20, r.width() - 12, 14), Qt.AlignmentFlag.AlignLeft,
                           tree_core.human_size(t.node.size))
            else:
                p.drawText(r.adjusted(6, 0, -6, 0), Qt.AlignmentFlag.AlignVCenter, _elide(fm, label, r.width() - 12))

    def _abs_level(self, t) -> int:
        """從掃描根目錄算起的層級（1 = 第一層），放大檢視時層級顏色不變。"""
        if self.root is None:
            return t.depth
        return t.depth + len(self.stack) - 1

    def _top_index(self, t) -> int:
        """方塊所屬第一層資料夾的序號（第一層本身就是自己）。"""
        if self.root is None:
            return 0
        anchor = self.stack[1] if len(self.stack) > 1 else t.node
        kids = self.root.children
        for i, c in enumerate(kids):
            if c is anchor:
                return i
        # 合併的「檔案」方塊與父資料夾同路徑；節點重建時改用路徑比對
        seps = ("/", chr(92))
        for i, c in enumerate(kids):
            base = c.path.rstrip("/" + chr(92))
            if anchor.path == c.path or any(anchor.path.startswith(base + sp) for sp in seps):
                return i
        return 0

    def _tile_at(self, pos):
        hit = None
        for t in self.tiles:  # 後面的是較深層，優先
            if QRectF(t.rect.x, t.rect.y, t.rect.w, t.rect.h).contains(pos):
                hit = t
        return hit

    def mouseMoveEvent(self, e):
        t = self._tile_at(e.position())
        if t is not self.hover:
            self.hover = t
            self.update()
        if t is not None:
            n = t.node
            extra = ""
            if n.is_dir and n.src is not None:
                extra = tr("tip_files", n=getattr(n, "stat_files", n.src.file_count))
            size = getattr(n, "stat_size", n.size) if n.is_dir else n.size
            self.setToolTip(f"{n.path}\n{tree_core.human_size(size)}{extra}")
            if n.is_dir and n.children:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.setToolTip("")
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self.hover = None
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            t = self._tile_at(e.position())
            if t is not None and t.node.is_dir and t.node.children:
                self.stack.append(t.node)
                self.hover = None
                self.update()
                self.zoom_changed.emit()
        super().mousePressEvent(e)

    def export_png(self, path: str, scale: float = 2.0, bg: str = "current") -> bool:
        if self.current is None:
            return False
        color, tname = export_background(bg)
        img = QImage(int(self.width() * scale), int(self.height() * scale), QImage.Format.Format_ARGB32)
        img.fill(QColor(color) if color else QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.scale(scale, scale)
        old = self.hover
        self.hover = None
        prev_bg = self.export_bg_color
        self.export_bg_color = color
        flags = _QW.RenderFlag.DrawChildren  # 不畫元件本身的預設底色，背景由上面決定
        with _ExportTheme(tname):
            self.render(p, QPoint(0, 0), renderFlags=flags)
        self.export_bg_color = prev_bg
        self.hover = old
        p.end()
        return img.save(path, "PNG")
