# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
PyInstaller-safe resource path resolution for PyCraftApps.

Supports:
- Running directly from source (PyCraftApps/apps/<app>/main.py)
- Running as a frozen PyInstaller executable (sys._MEIPASS)
- Custom per-app .ico files (priority over generated fallback icons)
- Single shared brand logo in assets/logo.png (rasterized from assets/logo.svg)
"""
from __future__ import annotations

import hashlib
import os
import sys
from typing import Callable, Optional

from . import theme


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def meipass_dir() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))


def core_dir() -> str:
    if is_frozen():
        p = os.path.join(meipass_dir(), "pycraftapps_core")
        if os.path.isdir(p):
            return p
    return os.path.dirname(os.path.abspath(__file__))


def repo_root() -> str:
    if is_frozen():
        return meipass_dir()
    return os.path.dirname(core_dir())


def locales_dir() -> str:
    return os.path.join(core_dir(), "locales")


def assets_dir() -> str:
    return os.path.join(repo_root(), "assets")


def resolve_brand_logo() -> Optional[str]:
    """Return path to assets/logo.png if present."""
    p = os.path.join(assets_dir(), "logo.png")
    return p if os.path.isfile(p) else None


def resolve_app_icon(
    app_id: str,
    app_name: str,
    app_dir: Optional[str] = None,
    custom_ico_name: str = "icon.ico",
    fallback_drawer: Optional[Callable] = None,
) -> Optional[str]:
    """Locate the application's .ico file.

    Priority:
    1. Custom .ico bundled in frozen executable (_MEIPASS/<custom_ico_name> or <AppName>.ico)
    2. Custom .ico placed in the app's directory (apps/<app_id>/icon.ico or <AppName>.ico)
    3. Auto-generated multi-size .ico cached in AppData (regenerated automatically if theme accent changes)
    """
    names_to_check = []
    for n in (custom_ico_name, f"{app_name}.ico", "icon.ico"):
        if n and n not in names_to_check:
            names_to_check.append(n)

    search_dirs = []
    if is_frozen():
        search_dirs.append(meipass_dir())
        search_dirs.append(os.path.dirname(os.path.abspath(sys.executable)))
    if app_dir:
        search_dirs.append(app_dir)

    for folder in search_dirs:
        for fname in names_to_check:
            candidate = os.path.join(folder, fname)
            if os.path.isfile(candidate):
                return candidate

    if fallback_drawer is None:
        return None

    from .icons import write_icon
    from .settings import data_dir
    import tempfile

    sig = hashlib.sha1(f"{theme.ICON.bg}:{theme.ICON.corner_ratio}".encode("utf-8")).hexdigest()[:8]
    fname = f"{app_name}_{sig}.ico"
    for base in (data_dir(app_name), tempfile.gettempdir()):
        out_path = os.path.join(base, fname)
        try:
            if not os.path.isfile(out_path):
                write_icon(out_path, fallback_drawer)
            if os.path.isfile(out_path):
                return out_path
        except Exception:
            continue
    return None
