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
from gui import palettes, theme
from gui.i18n import LANGUAGES, NATIVE_NAMES, resolve, set_language, tr
from gui.views import TreeDiagramView, TreemapView

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")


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
        self._status = ("ready", {})      # 狀態列目前的文字（key, 參數），切換語言時重新翻譯
        self._skip_n = 0
        self._scan_error = ""
        set_language(resolve(self.cfg.get("language", "system")))
        self.theme_name = theme.resolve_theme(self.cfg.get("theme", "system"))
        theme.set_theme(self.theme_name)
        self.setAcceptDrops(True)
        w, h = (self.cfg.get("window") or [1280, 800])[:2]
        self.resize(int(w), int(h))
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self.save_settings)
        self._build()
        self._apply_config_to_widgets()
        self.retranslate()
        self.apply_theme()
        self._refresh()
        self._watch_system_theme()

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
        self.brand = QLabel()
        self.brand.setObjectName("Brand")
        tl.addWidget(self.brand)
        tl.addSpacing(12)
        self.pick_btn = _button("")
        self.pick_btn.clicked.connect(self.choose_folder)
        tl.addWidget(self.pick_btn)
        self.path_label = QLabel()
        self.path_label.setObjectName("Path")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        tl.addWidget(self.path_label, 1)
        self.rescan_btn = _button("", small=True)
        self.rescan_btn.clicked.connect(self.rescan)
        self.rescan_btn.setEnabled(False)
        tl.addWidget(self.rescan_btn)
        self.cancel_btn = _button("", small=True)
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
        self.status = QLabel()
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
        side.setMinimumWidth(272)
        side.setMaximumWidth(380)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 16, 16, 16)
        sl.setSpacing(8)

        self.sec_mode = self._section("")
        sl.addWidget(self.sec_mode)
        seg, self.mode_btns, self.mode_group = _segment(["", ""])
        self.mode_group.idClicked.connect(lambda _i: self._options_changed())
        sl.addWidget(seg)
        self.size_check = QCheckBox()
        self.size_check.toggled.connect(lambda _c: self._options_changed())
        sl.addWidget(self.size_check)
        sl.addSpacing(8)

        self.sec_depth = self._section("")
        sl.addWidget(self.sec_depth)
        row = QHBoxLayout()
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(0, 99)
        
        self.depth_spin.valueChanged.connect(lambda _v: self._options_changed())
        row.addWidget(self.depth_spin)
        hint = QLabel()
        self.depth_hint = hint
        hint.setObjectName("Hint")
        row.addWidget(hint)
        row.addStretch(1)
        sl.addLayout(row)
        sl.addSpacing(8)

        self.sec_excludes = self._section("")
        sl.addWidget(self.sec_excludes)
        self.exclude_list = QListWidget()
        self.exclude_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        
        sl.addWidget(self.exclude_list, 1)
        add_row = QHBoxLayout()
        self.exclude_edit = QLineEdit()
        
        self.exclude_edit.returnPressed.connect(self.add_exclude)
        add_row.addWidget(self.exclude_edit, 1)
        add_btn = _button("", small=True)
        self.add_btn = add_btn
        add_btn.clicked.connect(self.add_exclude)
        add_row.addWidget(add_btn)
        sl.addLayout(add_row)
        rm_row = QHBoxLayout()
        rm_btn = _button("", small=True)
        self.rm_btn = rm_btn
        rm_btn.clicked.connect(self.remove_exclude)
        rm_row.addWidget(rm_btn)
        reset_btn = _button("", small=True)
        self.reset_btn = reset_btn
        reset_btn.clicked.connect(self.reset_excludes)
        rm_row.addWidget(reset_btn)
        rm_row.addStretch(1)
        sl.addLayout(rm_row)
        ex_hint = QLabel()
        ex_hint.setWordWrap(True)
        self.ex_hint = ex_hint
        ex_hint.setObjectName("Hint")
        sl.addWidget(ex_hint)
        sl.addSpacing(8)

        sl.addWidget(self._section("Markdown"))
        self.mermaid_check = QCheckBox()
        self.mermaid_check.toggled.connect(self._mermaid_toggled)
        sl.addWidget(self.mermaid_check)
        self.mermaid_style = QComboBox()
        self.mermaid_style.addItem("", "graph")
        self.mermaid_style.addItem("", "mindmap")
        self.mermaid_style.currentIndexChanged.connect(lambda _i: self._options_changed())
        sl.addWidget(self.mermaid_style)
        sl.addSpacing(8)

        # 語言／外觀／匯出背景
        self.sec_language = self._section("")
        sl.addWidget(self.sec_language)
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("", "system")
        for code in LANGUAGES:
            self.lang_combo.addItem(NATIVE_NAMES[code], code)
        self.lang_combo.currentIndexChanged.connect(self._language_changed)
        sl.addWidget(self.lang_combo)
        row2 = QHBoxLayout()
        col_a = QVBoxLayout()
        col_a.setSpacing(4)
        self.sec_appearance = self._section("")
        col_a.addWidget(self.sec_appearance)
        self.theme_combo = QComboBox()
        for code in ("dark", "light", "system"):
            self.theme_combo.addItem("", code)
        self.theme_combo.currentIndexChanged.connect(self._theme_changed)
        col_a.addWidget(self.theme_combo)
        row2.addLayout(col_a, 1)
        col_p = QVBoxLayout()
        col_p.setSpacing(4)
        self.sec_palette = self._section("")
        col_p.addWidget(self.sec_palette)
        self.palette_combo = QComboBox()
        for code in palettes.PALETTE_IDS:
            self.palette_combo.addItem("", code)
        self.palette_combo.currentIndexChanged.connect(self._palette_changed)
        col_p.addWidget(self.palette_combo)
        row2.addLayout(col_p, 1)
        sl.addLayout(row2)
        self.sec_export_bg = self._section("")
        sl.addWidget(self.sec_export_bg)
        self.bg_combo = QComboBox()
        for code in ("current", "dark", "light", "transparent"):
            self.bg_combo.addItem("", code)
        self.bg_combo.currentIndexChanged.connect(self._export_bg_changed)
        sl.addWidget(self.bg_combo)
        return side

    def _build_content(self):
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(16, 8, 16, 12)
        self.stack = QStackedWidget()
        empty = QLabel()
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
        self.copy_btn = _button("")
        self.copy_btn.clicked.connect(self.copy_markdown)
        mrow.addWidget(self.copy_btn)
        self.save_btn = _button("", kind="primary")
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
        seg2, self.img_btns, self.img_group = _segment(["", ""])
        self.img_group.idClicked.connect(self._image_view_changed)
        trow.addWidget(seg2)
        trow.addSpacing(8)
        self.crumb_box = QWidget()
        self.crumb_lay = QHBoxLayout(self.crumb_box)
        self.crumb_lay.setContentsMargins(0, 0, 0, 0)
        self.crumb_lay.setSpacing(0)
        trow.addWidget(self.crumb_box)
        trow.addStretch(1)
        self.expand_btn = _button("", small=True)
        self.expand_btn.clicked.connect(lambda: self.tree_view.expand_all())
        trow.addWidget(self.expand_btn)
        self.collapse_btn = _button("", small=True)
        self.collapse_btn.clicked.connect(lambda: self.tree_view.collapse_all())
        trow.addWidget(self.collapse_btn)
        self.fit_btn = _button("", small=True)
        self.fit_btn.clicked.connect(lambda: self.tree_view.fit())
        trow.addWidget(self.fit_btn)
        self.png_btn = _button("", small=True)
        self.png_btn.clicked.connect(self.export_png)
        trow.addWidget(self.png_btn)
        self.svg_btn = _button("", small=True)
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
        self.tabs.addTab(img, "")
        self.stack.addWidget(self.tabs)
        wl.addWidget(self.stack, 1)
        return wrap


    # ------------------------------------------------------------ language / theme
    @staticmethod
    def _md_labels() -> dict:
        return {"unreadable": tr("md_unreadable"), "mermaid_truncated": tr("mermaid_truncated"),
                "md_suffix": tr("md_suffix"), "files_group": tr("files_group")}

    def set_status(self, key: str, **kw):
        self._status = (key, kw)
        self.status.setText(tr(key, **kw))

    def _summary(self) -> str:
        c = getattr(self, "_counts", None)
        if not c:
            return ""
        d, f, files_mode, size = c
        parts = [tr("folders_n", n=d)]
        if files_mode:
            parts.append(tr("files_n", n=f))
        parts.append(tr("total_size", size=tree_core.human_size(size)))
        return tr("sep").join(parts)

    def _update_skip(self):
        self.skip_label.setText(tr("skipped_n", n=self._skip_n) if self._skip_n else "")

    def retranslate(self):
        """依目前語言重新設定所有介面文字。"""
        title = f"{tr('app_title')} v{tree_core.VERSION}"
        self.setWindowTitle(title)
        self.brand.setText(tr("app_title"))
        self.pick_btn.setText(tr("choose_folder"))
        if not self.folder:
            self.path_label.setText(tr("no_folder"))
        self.rescan_btn.setText(tr("rescan"))
        self.cancel_btn.setText(tr("cancel_scan"))
        self.sec_mode.setText(tr("display_mode"))
        self.mode_btns[0].setText(tr("folders_only"))
        self.mode_btns[1].setText(tr("folders_files"))
        self.size_check.setText(tr("show_size"))
        self.sec_depth.setText(tr("max_depth"))
        self.depth_spin.setSpecialValueText(tr("unlimited"))
        self.depth_hint.setText(tr("depth_hint"))
        self.sec_excludes.setText(tr("excludes"))
        self.exclude_list.setToolTip(tr("exclude_tip"))
        self.exclude_edit.setPlaceholderText(tr("exclude_placeholder"))
        self.add_btn.setText(tr("add"))
        self.rm_btn.setText(tr("remove_selected"))
        self.reset_btn.setText(tr("reset_defaults"))
        self.ex_hint.setText(tr("wildcard_hint"))
        self.mermaid_check.setText(tr("append_mermaid"))
        self.mermaid_style.setItemText(0, tr("mermaid_graph"))
        self.mermaid_style.setItemText(1, tr("mermaid_mindmap"))
        self.sec_language.setText(tr("language"))
        self.lang_combo.setItemText(0, tr("follow_system"))
        self.sec_appearance.setText(tr("appearance"))
        for i, key in enumerate(("theme_dark", "theme_light", "follow_system")):
            self.theme_combo.setItemText(i, tr(key))
        self.sec_palette.setText(tr("palette"))
        for i, code in enumerate(palettes.PALETTE_IDS):
            self.palette_combo.setItemText(i, tr("palette_" + code))
        self.sec_export_bg.setText(tr("export_bg"))
        for i, key in enumerate(("bg_current", "theme_dark", "theme_light", "bg_transparent")):
            self.bg_combo.setItemText(i, tr(key))
        self.empty_label.setText(tr("empty_hint"))
        self.tabs.setTabText(0, "Markdown")
        self.tabs.setTabText(1, tr("tab_diagram"))
        self.copy_btn.setText(tr("copy"))
        self.save_btn.setText(tr("save_md"))
        self.img_btns[0].setText(tr("tree_diagram"))
        self.img_btns[1].setText(tr("treemap"))
        self.expand_btn.setText(tr("expand_all"))
        self.collapse_btn.setText(tr("collapse_all"))
        self.fit_btn.setText(tr("fit"))
        self.png_btn.setText(tr("export_png"))
        self.svg_btn.setText(tr("export_svg"))
        self._image_view_changed(self.img_stack.currentIndex(), save=False)
        self.status.setText(tr(*self._status[:1], **self._status[1]))
        self._update_skip()
        if self.scan_result is not None and self.view_root is not None:
            self.md_info.setText(self._summary())
            if self._status[0] == "scan_done":
                self.set_status("scan_done", summary=self._summary())
        # 樹狀圖節點的提示文字在建立節點時產生，重新建立以套用語言
        if self.tree_view.view_root is not None:
            self.tree_view.rebuild(fit=False)
        self.treemap.update()

    def set_language_choice(self, choice: str):
        idx = self.lang_combo.findData(choice)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)

    def _language_changed(self, _i=0):
        set_language(resolve(self.lang_combo.currentData() or "system"))
        self.retranslate()
        self._refresh(keep_view=True)
        self.save_settings()

    def apply_theme(self):
        theme.set_theme(self.theme_name)
        app = QGuiApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.qss())
        self.tree_view.viewport().update()
        self.treemap.update()
        if self.tree_view.view_root is not None:
            self.tree_view.rebuild(fit=False)

    def _theme_changed(self, _i=0):
        self.theme_name = theme.resolve_theme(self.theme_combo.currentData() or "system")
        self.apply_theme()
        self.save_settings()

    def _palette_changed(self, _i=0):
        palettes.set_palette(self.palette_combo.currentData() or palettes.DEFAULT_PALETTE)
        if self.tree_view.view_root is not None:
            self.tree_view.rebuild(fit=False)
        self.treemap.update()
        self.save_settings()

    def _export_bg_changed(self, _i=0):
        self.save_settings()

    def _watch_system_theme(self):
        try:
            hints = QGuiApplication.styleHints()
            if hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(self._system_theme_changed)
        except Exception:
            pass

    def _system_theme_changed(self, *_a):
        if (self.theme_combo.currentData() or "system") == "system":
            self.theme_name = theme.resolve_theme("system")
            self.apply_theme()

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
        for combo, key in ((self.lang_combo, "language"), (self.theme_combo, "theme"), (self.bg_combo, "export_bg"),
                         (self.palette_combo, "palette")):
            combo.blockSignals(True)
            idx = combo.findData(self.cfg.get(key))
            combo.setCurrentIndex(max(0, idx))
            combo.blockSignals(False)
        for w in widgets:
            w.blockSignals(False)
        palettes.set_palette(self.cfg.get("palette", palettes.DEFAULT_PALETTE))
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
                        image_view="treemap" if self.img_btns[1].isChecked() else "tree",
                        language=self.lang_combo.currentData() or "system",
                        theme=self.theme_combo.currentData() or "system",
                        export_bg=self.bg_combo.currentData() or "current",
                        palette=self.palette_combo.currentData() or palettes.DEFAULT_PALETTE)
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
        self.img_hint.setText(tr("hint_tree") if tree else tr("hint_treemap"))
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
        path = QFileDialog.getExistingDirectory(self, tr("choose_folder"), start)
        if path:
            self.open_folder(path)

    def open_folder(self, path: str):
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            self.set_status("choose_folder_not_file")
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
        self.set_status("scanning")
        thread.start()

    def cancel_scan(self):
        if self._cancel is not None:
            self._cancel.set()
        self.set_status("cancelling")

    def _on_progress(self, n: int):
        if self._thread is not None and self.sender() is self._worker:
            self.set_status("scanning_n", n=n)

    def _on_scanned(self, res: tree_core.ScanResult, token: int):
        self.scan_thread_ids.append(int(QThread.currentThreadId()) if hasattr(QThread, "currentThreadId") else 0)
        if token != self._token:
            return
        self.cancel_btn.hide()
        if res.cancelled:
            self.set_status("scan_cancelled")
            return
        if res.root is None or res.error:
            self.scan_result = None
            self.view_root = None
            self._scan_error = res.error or "cannot_read"
            self.set_status("cannot_read")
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
        md = tree_core.render_markdown(self.view_root, opt, self._md_labels())
        self.md_view.setPlainText(md)
        d, f = tree_core.count_view(self.view_root)
        self._counts = (d, f, opt.mode == tree_core.MODE_ALL, res.root.size)
        self._skip_n = res.skipped
        self.md_info.setText(self._summary())
        self.set_status("scan_done", summary=self._summary())
        self._update_skip()
        self.tree_view.set_tree(self.view_root, keep_collapsed=keep_view)
        self.treemap.set_tree(self.view_root, opt, keep_zoom=keep_view)
        has = True
        for b in (self.copy_btn, self.save_btn, self.png_btn, self.svg_btn):
            b.setEnabled(has)

    # ------------------------------------------------------------ output
    def copy_markdown(self):
        QGuiApplication.clipboard().setText(self.markdown_text())
        self.set_status("copied")

    def default_output_dir(self) -> str:
        # 預設存在所選資料夾的上一層，避免輸出檔出現在結構裡
        return os.path.dirname(self.folder.rstrip("/\\")) if self.folder else os.path.expanduser("~")

    def save_markdown_to(self, path: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(self.markdown_text())
            self.set_status("saved", path=path)
            return True
        except OSError as e:
            self.set_status("save_failed", error=e.strerror or str(e))
            return False

    def save_markdown(self):
        if not self.folder or self.view_root is None:
            return
        name = tree_core.default_md_name(self.view_root.name, tr("md_suffix"))
        path, _ = QFileDialog.getSaveFileName(self, tr("dlg_save_md"), os.path.join(self.default_output_dir(), name),
                                              "Markdown (*.md)")
        if path:
            self.save_markdown_to(path)

    def _export_default(self, ext: str) -> str:
        base = self.view_root.name if self.view_root else "folder"
        kind = tr("treemap") if self.img_btns[1].isChecked() else tr("tree_diagram")
        return os.path.join(self.default_output_dir(), f"{base}_{kind}.{ext}")

    def export_png_to(self, path: str) -> bool:
        bg = self.cfg.get("export_bg", "current")
        ok = self.treemap.export_png(path, bg=bg) if self.img_btns[1].isChecked() else self.tree_view.export_png(path, bg=bg)
        self.set_status("exported", path=path) if ok else self.set_status("export_failed")
        return ok

    def export_svg_to(self, path: str) -> bool:
        ok = self.tree_view.export_svg(path, bg=self.cfg.get("export_bg", "current"))
        self.set_status("exported", path=path) if ok else self.set_status("export_failed")
        return ok

    def export_png(self):
        if self.view_root is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("dlg_export_png"), self._export_default("png"), tr("filter_png"))
        if path:
            self.export_png_to(path)

    def export_svg(self):
        if self.view_root is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("dlg_export_svg"), self._export_default("svg"), tr("filter_svg"))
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
