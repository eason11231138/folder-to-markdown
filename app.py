# -*- coding: utf-8 -*-
"""folder-to-markdown 進入點。"""
import os
import sys

if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
    sys.path.insert(0, sys._MEIPASS)
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _attach_parent_console() -> None:
    """Windowed (--noconsole) builds have no console; attach to the parent if present."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        import ctypes
        if ctypes.windll.kernel32.AttachConsole(-1):
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
    except Exception:
        pass


def _print_version() -> int:
    from tree_core import VERSION
    print(f"folder-to-markdown {VERSION}")
    return 0


def _selftest() -> int:
    """Load bundled resources, start Qt, and exit without opening a window."""
    import paths
    from gui.i18n import FILES, load_table
    from tree_core import VERSION

    missing = []
    for fn in FILES.values():
        path = paths.resource_path("i18n", fn)
        if not os.path.isfile(path):
            missing.append(path)
    for name in ("icon.ico", "icon.png", "icon.svg"):
        path = paths.resource_path("assets", name)
        if not os.path.isfile(path):
            missing.append(path)
    if missing:
        print("missing:" + ",".join(missing))
        return 1
    try:
        load_table("en")
        load_table("zh-TW")
        paths.config_dir()
        from PySide6.QtWidgets import QApplication
        from gui.main_window import app_icon
        app = QApplication.instance() or QApplication([])
        icon = app_icon()
        if icon.isNull():
            print("icon-missing")
            return 1
        app.setWindowIcon(icon)
    except Exception as exc:
        print(f"selftest-failed:{exc}")
        return 1
    print(f"folder-to-markdown {VERSION} selftest ok")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--version" in args or "-V" in args:
        _attach_parent_console()
        return _print_version()
    if "--selftest" in args:
        _attach_parent_console()
        return _selftest()

    from PySide6.QtWidgets import QApplication

    from gui import theme
    from gui.main_window import app_icon
    from gui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("folder-to-markdown")
    theme.load_fonts()
    app.setFont(theme.ui_font(13))
    app.setWindowIcon(app_icon())
    app.setStyleSheet(theme.qss())
    win = MainWindow()
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):
        win.open_folder(sys.argv[1])
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
