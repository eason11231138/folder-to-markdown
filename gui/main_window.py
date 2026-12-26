# -*- coding: utf-8 -*-
"""folder-to-markdown 主視窗。掃描在背景執行緒進行，介面不會凍結。"""
from __future__ import annotations

import os
import threading

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFileDialog,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget, QTabWidget,
                               QVBoxLayout, QWidget)

import tree_core
from gui.views import TreeDiagramView, TreemapView

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
EMPTY_HINT = "將資料夾拖曳至此，或按「選擇資料夾」"


class _ScanWorker(QObject):
    finished = Signal(object, int)
    progress = Signal(int)

    def __init__(self, path: str, cancel: threading.Event, token: int):
        super().__init__()
        self.path, self.cancel, self.token = path, cancel, token

    def run(self):
        res = tree_core.scan(self.path, self.cancel, lambda n: self.progress.emit(n))
        self.finished.emit(res, self.token)


def _segment(labels: list, parent=None):
    frame = QFrame(parent)
    frame.setObjectName("Segment")
    lay = QHBoxLayout(frame)
    lay.setContentsMargins(3, 3, 3, 3)
    lay.setSpacing(2)
    group = QButtonGroup(frame)
    group.setExclusive(True)
    buttons = []
    for i, text in enumerate(labels):
        b = QPushButton(text)
        b.setProperty("seg", "true")
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        group.addButton(b, i)
        lay.addWidget(b)
        buttons.append(b)
    buttons[0].setChecked(True)
    return frame, buttons, group


def _button(text, kind=None, small=False):
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    elif small:
        b.setProperty("kind", "small")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class MainWindow(QMainWindow):
    def __init__(self, config_path: str = CONFIG_PATH):
        super().__init__()
        self.config_path = config_path
        self.cfg = tree_core.load_config(config_path)
        self.folder: str | None = None
        self.scan_result: tree_core.ScanResult | None = None
        self.view_root = None
        self._thread: QThread | None = None
        self._worker = None
        self._cancel: threading.Event | None = None
        self._token = 0
        self._threads: list = []
        self.scan_thread_ids: list = []   # 測試用：記錄掃描實際執行的執行緒
        self.setWindowTitle(f"資料夾結構轉 Markdown v{tree_core.VERSION}")
        self.setAcceptDrops(True)
        w, h = (self.cfg.get("window") or [1280, 800])[:2]
        self.resize(int(w), int(h))
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self.save_settings)
        self._build()
        self._apply_config_to_widgets()
        self._refresh()

    # ------------------------------------------------------------ UI
    def _build(self):
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top = QFrame()
        top.setObjectName("TopBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.setSpacing(10)
        brand = QLabel("資料夾結構轉 Markdown")
        brand.setObjectName("Brand")
        tl.addWidget(brand)
        tl.addSpacing(12)
        self.pick_btn = _button("選擇資料夾")
        self.pick_btn.clicked.connect(self.choose_folder)
        tl.addWidget(self.pick_btn)
        self.path_label = QLabel("尚未選擇資料夾")
        self.path_label.setObjectName("Path")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        tl.addWidget(self.path_label, 1)
        self.rescan_btn = _button("重新掃描", small=True)
        self.rescan_btn.clicked.connect(self.rescan)
        self.rescan_btn.setEnabled(False)
        tl.addWidget(self.rescan_btn)
        self.cancel_btn = _button("取消掃描", small=True)
        self.cancel_btn.clicked.connect(self.cancel_scan)
        self.cancel_btn.hide()
        tl.addWidget(self.cancel_btn)
        outer.addWidget(top)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        body.addWidget(self._build_content(), 1)
        outer.addLayout(body, 1)

        bottom = QFrame()
        bottom.setObjectName("BottomBar")
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(16, 6, 16, 6)
        self.status = QLabel("就緒")
        self.status.setObjectName("Status")
        bl.addWidget(self.status, 1)
        self.skip_label = QLabel("")
        self.skip_label.setObjectName("Warn")
        bl.addWidget(self.skip_label)
        outer.addWidget(bottom)

    def _section(self, text):
        lab = QLabel(text)
        lab.setObjectName("SectionTitle")
        return lab

    def _build_sidebar(self):
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(272)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 16, 16, 16)
        sl.setSpacing(8)

        sl.addWidget(self._section("顯示模式"))
        seg, self.mode_btns, self.mode_group = _segment(["只列資料夾", "資料夾＋檔案"])
        self.mode_group.idClicked.connect(lambda _i: self._options_changed())
        sl.addWidget(seg)
        self.size_check = QCheckBox("顯示檔案大小")
        self.size_check.toggled.connect(lambda _c: self._options_changed())
        sl.addWidget(self.size_check)
        sl.addSpacing(8)

        sl.addWidget(self._section("最多往下幾層"))
        row = QHBoxLayout()
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(0, 99)
        self.depth_spin.setSpecialValueText("不限")
        self.depth_spin.valueChanged.connect(lambda _v: self._options_changed())
        row.addWidget(self.depth_spin)
        hint = QLabel("0 表示不限")
        hint.setObjectName("Hint")
        row.addWidget(hint)
        row.addStretch(1)
        sl.addLayout(row)
        sl.addSpacing(8)

        sl.addWidget(self._section("排除名稱"))
        self.exclude_list = QListWidget()
        self.exclude_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.exclude_list.setToolTip("支援萬用字元，例如 *.tmp")
        sl.addWidget(self.exclude_list, 1)
        add_row = QHBoxLayout()
        self.exclude_edit = QLineEdit()
        self.exclude_edit.setPlaceholderText("名稱或萬用字元，例如 *.tmp")
        self.exclude_edit.returnPressed.connect(self.add_exclude)
        add_row.addWidget(self.exclude_edit, 1)
        add_btn = _button("新增", small=True)
        add_btn.clicked.connect(self.add_exclude)
        add_row.addWidget(add_btn)
        sl.addLayout(add_row)
        rm_row = QHBoxLayout()
        rm_btn = _button("移除選取", small=True)
        rm_btn.clicked.connect(self.remove_exclude)
        rm_row.addWidget(rm_btn)
        reset_btn = _button("還原預設", small=True)
        reset_btn.clicked.connect(self.reset_excludes)
        rm_row.addWidget(reset_btn)
        rm_row.addStretch(1)
        sl.addLayout(rm_row)
        ex_hint = QLabel("支援萬用字元 * 與 ?，不分大小寫")
        ex_hint.setObjectName("Hint")
        sl.addWidget(ex_hint)
        sl.addSpacing(8)

        sl.addWidget(self._section("Markdown"))
        self.mermaid_check = QCheckBox("附加 Mermaid 圖")
        self.mermaid_check.toggled.connect(self._mermaid_toggled)
        sl.addWidget(self.mermaid_check)
        self.mermaid_style = QComboBox()
        self.mermaid_style.addItem("graph LR（左至右）", "graph")
        self.mermaid_style.addItem("mindmap（心智圖）", "mindmap")
        self.mermaid_style.currentIndexChanged.connect(lambda _i: self._options_changed())
        sl.addWidget(self.mermaid_style)
        return side

    def _build_content(self):
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(16, 8, 16, 12)
        self.stack = QStackedWidget()
        empty = QLabel(EMPTY_HINT)
        empty.setObjectName("Empty")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label = empty
        self.stack.addWidget(empty)

        self.tabs = QTabWidget()
        # --- Markdown 分頁
        md = QWidget()
        ml = QVBoxLayout(md)
        ml.setContentsMargins(0, 10, 0, 0)
        ml.setSpacing(10)
        self.md_view = QPlainTextEdit()
        self.md_view.setReadOnly(True)
        self.md_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        ml.addWidget(self.md_view, 1)
        mrow = QHBoxLayout()
        self.md_info = QLabel("")
        self.md_info.setObjectName("Hint")
        mrow.addWidget(self.md_info, 1)
        self.copy_btn = _button("複製到剪貼簿")
        self.copy_btn.clicked.connect(self.copy_markdown)
        mrow.addWidget(self.copy_btn)
        self.save_btn = _button("另存 .md", kind="primary")
        self.save_btn.clicked.connect(self.save_markdown)
        mrow.addWidget(self.save_btn)
        ml.addLayout(mrow)
        self.tabs.addTab(md, "Markdown")

        # --- 圖像分頁
        img = QWidget()
        il = QVBoxLayout(img)
        il.setContentsMargins(0, 10, 0, 0)
        il.setSpacing(8)
        trow = QHBoxLayout()
        seg2, self.img_btns, self.img_group = _segment(["樹狀圖", "方塊圖"])
        self.img_group.idClicked.connect(self._image_view_changed)
        trow.addWidget(seg2)
        trow.addSpacing(8)
        self.crumb_box = QWidget()
        self.crumb_lay = QHBoxLayout(self.crumb_box)
        self.crumb_lay.setContentsMargins(0, 0, 0, 0)
        self.crumb_lay.setSpacing(0)
        trow.addWidget(self.crumb_box)
        trow.addStretch(1)
        self.expand_btn = _button("全部展開", small=True)
        self.expand_btn.clicked.connect(lambda: self.tree_view.expand_all())
        trow.addWidget(self.expand_btn)
        self.collapse_btn = _button("全部收合", small=True)
        self.collapse_btn.clicked.connect(lambda: self.tree_view.collapse_all())
        trow.addWidget(self.collapse_btn)
        self.fit_btn = _button("符合視窗", small=True)
        self.fit_btn.clicked.connect(lambda: self.tree_view.fit())
        trow.addWidget(self.fit_btn)
        self.png_btn = _button("匯出 PNG", small=True)
        self.png_btn.clicked.connect(self.export_png)
        trow.addWidget(self.png_btn)
        self.svg_btn = _button("匯出 SVG", small=True)
        self.svg_btn.clicked.connect(self.export_svg)
        trow.addWidget(self.svg_btn)
        il.addLayout(trow)
        self.img_stack = QStackedWidget()
        self.tree_view = TreeDiagramView()
        self.tree_view.min_fit_zoom = 0.8
        self.treemap = TreemapView()
        self.treemap.zoom_changed.connect(self._update_crumbs)
        self.img_stack.addWidget(self.tree_view)
        self.img_stack.addWidget(self.treemap)
        il.addWidget(self.img_stack, 1)
        self.img_hint = QLabel("")
        self.img_hint.setObjectName("Hint")
        il.addWidget(self.img_hint)
        self.tabs.addTab(img, "圖像")
        self.stack.addWidget(self.tabs)
        wl.addWidget(self.stack, 1)
        return wrap

    # ------------------------------------------------------------ settings
    def _apply_config_to_widgets(self):
        widgets = [self.depth_spin, self.size_check, self.mermaid_check, self.mermaid_style]
        for w in widgets:
            w.blockSignals(True)
        self.mode_btns[0 if self.cfg["mode"] == tree_core.MODE_FOLDERS else 1].setChecked(True)
        self.size_check.setChecked(bool(self.cfg["show_size"]))
        self.depth_spin.setValue(int(self.cfg["max_depth"]))
        self.exclude_list.clear()
        self.exclude_list.addItems(self.cfg["excludes"])
        self.mermaid_check.setChecked(bool(self.cfg["mermaid"]))
        self.mermaid_style.setCurrentIndex(0 if self.cfg["mermaid_style"] == "graph" else 1)
        self.img_btns[0 if self.cfg["image_view"] == "tree" else 1].setChecked(True)
        for w in widgets:
            w.blockSignals(False)
        self._sync_enabled()
        self._image_view_changed(0 if self.cfg["image_view"] == "tree" else 1, save=False)

    def _sync_enabled(self):
        files_mode = self.mode_btns[1].isChecked()
        self.size_check.setEnabled(files_mode)
        self.mermaid_style.setEnabled(self.mermaid_check.isChecked())

    def options(self) -> tree_core.Options:
        return tree_core.Options(
            mode=tree_core.MODE_ALL if self.mode_btns[1].isChecked() else tree_core.MODE_FOLDERS,
            show_size=self.size_check.isChecked(),
            max_depth=self.depth_spin.value(),
            excludes=[self.exclude_list.item(i).text() for i in range(self.exclude_list.count())],
            mermaid=self.mermaid_check.isChecked(),
            mermaid_style=self.mermaid_style.currentData() or "graph",
            mermaid_max_nodes=int(self.cfg.get("mermaid_max_nodes", 150)),
        )

    def save_settings(self):
        o = self.options()
        self.cfg.update(mode=o.mode, show_size=o.show_size, max_depth=o.max_depth, excludes=o.excludes,
                        mermaid=o.mermaid, mermaid_style=o.mermaid_style,
                        image_view="treemap" if self.img_btns[1].isChecked() else "tree")
        tree_core.save_config(self.config_path, self.cfg)

    def _options_changed(self):
        self._sync_enabled()
        self._refresh(keep_view=True)
        self._save_timer.start()

    def _mermaid_toggled(self, _c):
        self._options_changed()

    def add_exclude(self):
        text = self.exclude_edit.text().strip()
        if not text:
            return
        existing = [self.exclude_list.item(i).text() for i in range(self.exclude_list.count())]
        if text not in existing:
            self.exclude_list.addItem(text)
            self._options_changed()
        self.exclude_edit.clear()

    def remove_exclude(self):
        items = self.exclude_list.selectedItems()
        if not items:
            return
        for it in items:
            self.exclude_list.takeItem(self.exclude_list.row(it))
        self._options_changed()

    def reset_excludes(self):
        self.exclude_list.clear()
        self.exclude_list.addItems(tree_core.DEFAULT_CONFIG["excludes"])
        self._options_changed()

    def _image_view_changed(self, idx, save=True):
        self.img_stack.setCurrentIndex(idx)
        tree = idx == 0
        for b in (self.expand_btn, self.collapse_btn, self.fit_btn, self.svg_btn):
            b.setVisible(tree)
        self.crumb_box.setVisible(not tree)
        self.img_hint.setText("點選資料夾節點可收合或展開；滾輪縮放，拖曳平移" if tree
                              else "方塊大小代表佔用空間；點選資料夾方塊可放大，點選上方路徑可返回")
        if not tree:
            self._update_crumbs()
        if save:
            self._save_timer.start()

    def _update_crumbs(self):
        while self.crumb_lay.count():
            item = self.crumb_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, n in enumerate(self.treemap.stack):
            if i:
                sep = QLabel("›")
                sep.setObjectName("Hint")
                self.crumb_lay.addWidget(sep)
            b = QPushButton(n.name)
            b.setObjectName("Crumb")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setEnabled(i != len(self.treemap.stack) - 1)
            b.clicked.connect(lambda _c=False, k=i: self.treemap.go_to(k))
            self.crumb_lay.addWidget(b)

    # ------------------------------------------------------------ folder / scan
    def choose_folder(self):
        start = self.folder or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "選擇資料夾", start)
        if path:
            self.open_folder(path)

    def open_folder(self, path: str):
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            self.status.setText("請選擇資料夾，而非檔案")
            return
        self.folder = path
        self.path_label.setText(path)
        self.path_label.setToolTip(path)
        self.rescan_btn.setEnabled(True)
        self.start_scan()

    def rescan(self):
        if self.folder:
            self.start_scan()

    def start_scan(self):
        if self._cancel is not None:
            self._cancel.set()
        self._token += 1
        token = self._token
        self._cancel = threading.Event()
        thread = QThread(self)
        worker = _ScanWorker(self.folder, self._cancel, token)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_scanned)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        self._threads.append(thread)
        thread.finished.connect(lambda t=thread: self._threads.remove(t) if t in self._threads else None)
        self._thread, self._worker = thread, worker
        self.cancel_btn.show()
        self.status.setText("掃描中…")
        thread.start()

    def cancel_scan(self):
        if self._cancel is not None:
            self._cancel.set()
        self.status.setText("正在取消掃描…")

    def _on_progress(self, n: int):
        if self._thread is not None and self.sender() is self._worker:
            self.status.setText(f"掃描中… 已讀取 {n} 個項目")

    def _on_scanned(self, res: tree_core.ScanResult, token: int):
        self.scan_thread_ids.append(int(QThread.currentThreadId()) if hasattr(QThread, "currentThreadId") else 0)
        if token != self._token:
            return
        self.cancel_btn.hide()
        if res.cancelled:
            self.status.setText("掃描已取消")
            return
        if res.root is None or res.error:
            self.scan_result = None
            self.view_root = None
            self.status.setText(res.error or "無法讀取資料夾")
            self._refresh()
            return
        self.scan_result = res
        self._refresh()

    # ------------------------------------------------------------ render
    def markdown_text(self) -> str:
        return self.md_view.toPlainText()

    def _refresh(self, keep_view=False):
        res = self.scan_result
        if res is None or res.root is None:
            self.stack.setCurrentIndex(0)
            self.skip_label.setText("")
            return
        self.stack.setCurrentIndex(1)
        opt = self.options()
        self.view_root = tree_core.build_view(res.root, opt)
        md = tree_core.render_markdown(self.view_root, opt)
        self.md_view.setPlainText(md)
        d, f = tree_core.count_view(self.view_root)
        parts = [f"{d} 個資料夾"]
        if opt.mode == tree_core.MODE_ALL:
            parts.append(f"{f} 個檔案")
        parts.append(f"總大小 {tree_core.human_size(res.root.size)}")
        self.md_info.setText("・".join(parts))
        self.status.setText(f"掃描完成：{'・'.join(parts)}")
        self.skip_label.setText(f"略過 {res.skipped} 個無法讀取的資料夾" if res.skipped else "")
        self.tree_view.set_tree(self.view_root, keep_collapsed=keep_view)
        self.treemap.set_tree(self.view_root, opt, keep_zoom=keep_view)
        has = True
        for b in (self.copy_btn, self.save_btn, self.png_btn, self.svg_btn):
            b.setEnabled(has)

    # ------------------------------------------------------------ output
    def copy_markdown(self):
        QGuiApplication.clipboard().setText(self.markdown_text())
        self.status.setText("已複製到剪貼簿")

    def default_output_dir(self) -> str:
        # 預設存在所選資料夾的上一層，避免輸出檔出現在結構裡
        return os.path.dirname(self.folder.rstrip("/\\")) if self.folder else os.path.expanduser("~")

    def save_markdown_to(self, path: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(self.markdown_text())
            self.status.setText(f"已儲存：{path}")
            return True
        except OSError as e:
            self.status.setText(f"儲存失敗：{e.strerror or e}")
            return False

    def save_markdown(self):
        if not self.folder or self.view_root is None:
            return
        name = tree_core.default_md_name(self.view_root.name)
        path, _ = QFileDialog.getSaveFileName(self, "另存 .md", os.path.join(self.default_output_dir(), name),
                                              "Markdown (*.md)")
        if path:
            self.save_markdown_to(path)

    def _export_default(self, ext: str) -> str:
        base = self.view_root.name if self.view_root else "folder"
        kind = "方塊圖" if self.img_btns[1].isChecked() else "樹狀圖"
        return os.path.join(self.default_output_dir(), f"{base}_{kind}.{ext}")

    def export_png_to(self, path: str) -> bool:
        ok = self.treemap.export_png(path) if self.img_btns[1].isChecked() else self.tree_view.export_png(path)
        self.status.setText(f"已匯出：{path}" if ok else "匯出失敗")
        return ok

    def export_svg_to(self, path: str) -> bool:
        ok = self.tree_view.export_svg(path)
        self.status.setText(f"已匯出：{path}" if ok else "匯出失敗")
        return ok

    def export_png(self):
        if self.view_root is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "匯出 PNG", self._export_default("png"), "PNG 圖檔 (*.png)")
        if path:
            self.export_png_to(path)

    def export_svg(self):
        if self.view_root is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "匯出 SVG", self._export_default("svg"), "SVG 圖檔 (*.svg)")
        if path:
            self.export_svg_to(path)

    # ------------------------------------------------------------ drag & drop
    @staticmethod
    def _dropped_folder(mime) -> str | None:
        if not mime.hasUrls():
            return None
        for u in mime.urls():
            p = u.toLocalFile()
            if p and os.path.isdir(p):
                return p
        return None

    def dragEnterEvent(self, e):
        if self._dropped_folder(e.mimeData()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        self.dragEnterEvent(e)

    def dropEvent(self, e):
        p = self._dropped_folder(e.mimeData())
        if p:
            e.acceptProposedAction()
            self.open_folder(p)
        else:
            e.ignore()

    def closeEvent(self, e):
        if self._cancel is not None:
            self._cancel.set()
        for t in list(self._threads):
            t.quit()
            t.wait(3000)
        self.cfg["window"] = [self.width(), self.height()]
        self.save_settings()
        super().closeEvent(e)
