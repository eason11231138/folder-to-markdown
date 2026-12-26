# -*- coding: utf-8 -*-
"""Locate bundled resources and the writable config file.

Works both when running from source and when frozen with PyInstaller
(`sys.frozen` / `sys._MEIPASS`).
"""
from __future__ import annotations

import os
import sys

APP_NAME = "folder-to-markdown"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> str:
    """Directory that contains `i18n/` and `assets/`."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return meipass
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(*parts: str) -> str:
    return os.path.join(resource_dir(), *parts)


def _dir_writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".folder_to_markdown_write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except OSError:
        return False


def exe_dir() -> str:
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def appdata_dir() -> str:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, APP_NAME)


def config_dir() -> str:
    """Writable directory for `config.json`.

    Frozen builds prefer the folder next to the exe. If that folder is not
    writable, fall back to the per-user application-data directory.
    """
    preferred = exe_dir()
    if is_frozen() and not _dir_writable(preferred):
        fallback = appdata_dir()
        os.makedirs(fallback, exist_ok=True)
        return fallback
    return preferred


def config_path() -> str:
    return os.path.join(config_dir(), "config.json")
