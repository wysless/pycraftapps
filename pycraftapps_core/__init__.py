# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
PyCraftApps Core - Shared desktop UI framework, theming, i18n, settings, and window helpers.
"""
from __future__ import annotations

__version__ = "1.0"

from . import theme
from .i18n import LANGS, detect_language, t
from .paths import assets_dir, locales_dir, repo_root, resolve_app_icon, resolve_brand_logo
from .settings import (
    IS_WIN,
    acquire_single_instance,
    base_sanitize,
    clamp_int,
    data_dir,
    ensure_bool,
    load_settings,
    log,
    log_exception,
    pick_choice,
    save_settings,
    scale_pct,
)

_WIDGET_EXPORTS = {
    "BaseApp",
    "Card",
    "Dialog",
    "Option",
    "PopRow",
    "Segmented",
    "Stepper",
    "apply_titlebar_theme",
    "bind_mousewheel",
    "close_open_popup",
    "fit_and_center",
    "make_option",
    "run_app",
}


def __getattr__(name: str):
    if name in _WIDGET_EXPORTS:
        from . import widgets
        return getattr(widgets, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "__version__",
    "theme",
    "LANGS",
    "detect_language",
    "t",
    "assets_dir",
    "locales_dir",
    "repo_root",
    "resolve_app_icon",
    "resolve_brand_logo",
    "IS_WIN",
    "acquire_single_instance",
    "base_sanitize",
    "clamp_int",
    "data_dir",
    "ensure_bool",
    "load_settings",
    "log",
    "log_exception",
    "pick_choice",
    "save_settings",
    "scale_pct",
    "BaseApp",
    "Card",
    "Dialog",
    "Option",
    "PopRow",
    "Segmented",
    "Stepper",
    "apply_titlebar_theme",
    "bind_mousewheel",
    "close_open_popup",
    "fit_and_center",
    "make_option",
    "run_app",
]
