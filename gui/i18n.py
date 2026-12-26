# -*- coding: utf-8 -*-
"""多語言：每個語言一份 i18n/<code>.json，所有語言使用同一組 key。

用法：from gui.i18n import tr；tr("choose_folder")、tr("saved", path=p)。
英文與西班牙文可用 "<key>_one" 提供單數形式（呼叫時帶 n=1）。
"""
from __future__ import annotations

import json
import os
import sys

I18N_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "i18n")

LANGUAGES = ["zh-TW", "zh-CN", "en", "ja", "es"]
NATIVE_NAMES = {"zh-TW": "繁體中文", "zh-CN": "简体中文", "en": "English", "ja": "日本語", "es": "Español"}
FILES = {"zh-TW": "zh_TW.json", "zh-CN": "zh_CN.json", "en": "en.json", "ja": "ja.json", "es": "es.json"}
FALLBACK = "en"

_tables: dict = {}
_current = "zh-TW"


def load_table(lang: str) -> dict:
    if lang not in _tables:
        with open(os.path.join(I18N_DIR, FILES[lang]), "r", encoding="utf-8") as f:
            _tables[lang] = json.load(f)
    return _tables[lang]


def map_locale(name: str) -> str:
    """把系統語言代碼（如 zh_TW、zh-Hans-CN、ja_JP、es_MX、de_DE）對應到支援的語言。"""
    s = (name or "").replace("-", "_").lower()
    parts = [p for p in s.split("_") if p]
    if not parts:
        return FALLBACK
    lang = parts[0]
    if lang == "zh":
        rest = parts[1:]
        if "hant" in rest:
            return "zh-TW"
        if "hans" in rest:
            return "zh-CN"
        if any(r in ("tw", "hk", "mo") for r in rest):
            return "zh-TW"
        return "zh-CN"
    if lang == "ja":
        return "ja"
    if lang == "es":
        return "es"
    return FALLBACK


def system_language() -> str:
    from PySide6.QtCore import QLocale
    loc = QLocale.system()
    try:
        tags = list(loc.uiLanguages())
    except Exception:
        tags = []
    name = tags[0] if tags else loc.name()
    return map_locale(name or loc.name())


def resolve(choice: str) -> str:
    if choice in LANGUAGES:
        return choice
    return system_language()


def set_language(lang: str) -> None:
    global _current
    _current = lang if lang in LANGUAGES else FALLBACK


def current() -> str:
    return _current


def tr(key: str, **kw) -> str:
    table = load_table(_current)
    text = None
    if kw.get("n") == 1:
        text = table.get(key + "_one")
    if text is None:
        text = table.get(key)
    if text is None:
        text = load_table(FALLBACK).get(key, key)
    try:
        return text.format(**kw) if kw else text
    except (KeyError, IndexError, ValueError):
        return text
