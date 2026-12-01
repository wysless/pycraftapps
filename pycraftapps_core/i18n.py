# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Centralized localization engine for PyCraftApps.

All user-facing strings across every application live in pycraftapps_core/locales/<lang>.json.
Editing a translation once updates every app in the suite.
"""
from __future__ import annotations

import ctypes
import json
import locale
import os
import sys
from typing import Dict

from .paths import locales_dir

IS_WIN = sys.platform == "win32"

LANGS: Dict[str, str] = {
    "en": "English",
    "hu": "Magyar",
    "de": "Deutsch",
    "no": "Norsk",
    "es": "Español",
}

WIN_LANG_IDS: Dict[int, str] = {
    0x0E: "hu",
    0x07: "de",
    0x14: "no",
    0x0A: "es",
}

POSIX_LANG_MAP: Dict[str, str] = {
    "en": "en",
    "hu": "hu",
    "de": "de",
    "no": "no",
    "nb": "no",
    "nn": "no",
    "es": "es",
}

_CACHE: Dict[str, Dict[str, str]] = {}


def detect_language() -> str:
    """Detect the OS UI language on Windows and Linux; fall back to 'en' if unsupported."""
    try:
        if IS_WIN:
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            lang = WIN_LANG_IDS.get(lid, "en")
            return lang if lang in LANGS else "en"
        lc_all = os.environ.get("LC_ALL")
        candidates = [lc_all]
        if not lc_all or lc_all.split(".")[0].upper() not in ("C", "POSIX"):
            lang_list = os.environ.get("LANGUAGE") or ""
            candidates.extend(part for part in lang_list.split(":") if part)
        candidates.extend([
            os.environ.get("LC_MESSAGES"),
            os.environ.get("LANG"),
        ])
        try:
            loc = locale.getlocale()[0]
            if loc:
                candidates.append(loc)
        except Exception:
            pass
        for raw in candidates:
            if not raw:
                continue
            code = raw.split(".")[0].split("_")[0].split("-")[0].lower()
            if code in POSIX_LANG_MAP:
                return POSIX_LANG_MAP[code]
    except Exception:
        pass
    return "en"


def load_locale(lang: str) -> Dict[str, str]:
    """Load and cache a language dictionary from pycraftapps_core/locales/<lang>.json."""
    if lang in _CACHE:
        return _CACHE[lang]
    path = os.path.join(locales_dir(), f"{lang}.json")
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            _CACHE[lang] = {str(k): str(v) for k, v in data.items()}
            return _CACHE[lang]
    except Exception:
        pass
    _CACHE[lang] = {}
    return _CACHE[lang]


def reload_locales() -> None:
    """Clear the locale cache so modified JSON files are re-read from disk."""
    _CACHE.clear()


def t(key: str, lang: str = "en", app_name: str = "", **kw) -> str:
    """Translate `key` into `lang` (with English fallback) and format placeholders."""
    table = load_locale(lang)
    text = table.get(key)
    if text is None:
        text = load_locale("en").get(key, key)
    if app_name and "app" not in kw:
        kw["app"] = app_name
    if kw:
        try:
            return text.format(**kw)
        except KeyError:
            return text
    return text
