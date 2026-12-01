# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Shared settings persistence, logging, sanitizers, and single-instance Mutex handling.
"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import traceback
from datetime import datetime
from typing import Callable, Dict, Optional

from . import theme
from .i18n import LANGS, detect_language

IS_WIN = sys.platform == "win32"
THEMES = ["system", "light", "dark"]

_DATA_DIRS: Dict[str, str] = {}
_MUTEX_HANDLES: Dict[str, object] = {}


def _base_config_dir() -> str:
    if IS_WIN:
        return os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def data_dir(app_name: str) -> str:
    """Return %APPDATA%/<app_name> (or ~/.config/<app_name>) and ensure it exists."""
    if app_name not in _DATA_DIRS:
        path = os.path.join(_base_config_dir(), app_name)
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            path = os.path.expanduser("~")
        _DATA_DIRS[app_name] = path
    return _DATA_DIRS[app_name]


def log(app_name: str, msg: str) -> None:
    """Append a timestamped log line to <app_name>.log (auto-rotating at 200 KB)."""
    try:
        path = os.path.join(data_dir(app_name), f"{app_name}.log")
        if os.path.exists(path) and os.path.getsize(path) > 200_000:
            with open(path, "w", encoding="utf-8"):
                pass
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except OSError:
        pass


def log_exception(app_name: str, where: str) -> None:
    log(app_name, f"ERROR in {where}:\n{traceback.format_exc()}")


def clamp_int(v, lo: int, hi: int, default: int) -> int:
    if isinstance(v, bool):
        return default
    try:
        v = int(v)
    except (TypeError, ValueError, OverflowError):
        return default
    return max(lo, min(hi, v))


def pick_choice(v, allowed, default):
    return v if v in allowed and not isinstance(v, bool) else default


def ensure_bool(v, default: bool) -> bool:
    return v if isinstance(v, bool) else default


def scale_pct(v) -> int:
    if isinstance(v, bool):
        return 100
    try:
        v = int(round(float(v) / theme.SCALE.step) * theme.SCALE.step)
    except (TypeError, ValueError, OverflowError):
        return 100
    return max(theme.SCALE.min, min(theme.SCALE.max, v))


def base_sanitize(raw: dict, default_resizable: bool = False) -> dict:
    """Sanitize shared settings; auto-detects OS language and falls back to 'en' if unsupported."""
    raw = raw if isinstance(raw, dict) else {}
    return {
        "language": pick_choice(raw.get("language"), list(LANGS), detect_language()),
        "theme": pick_choice(raw.get("theme"), THEMES, "system"),
        "ui_scale": scale_pct(raw.get("ui_scale", 100)),
        "resizable": ensure_bool(raw.get("resizable"), default_resizable),
    }


def settings_path(app_name: str) -> str:
    return os.path.join(data_dir(app_name), "settings.json")


def load_settings(app_name: str, sanitize_fn: Callable[[dict], dict]) -> dict:
    try:
        with open(settings_path(app_name), "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        raw = {}
    return sanitize_fn(raw)


def save_settings(app_name: str, s: dict) -> None:
    try:
        target = settings_path(app_name)
        tmp = target + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2, ensure_ascii=False)
        os.replace(tmp, target)
    except OSError:
        log_exception(app_name, "save_settings")


def acquire_single_instance(app_name: str, mutex_name: Optional[str] = None) -> bool:
    """Ensure only one instance of `app_name` runs per user session on Windows and Linux."""
    if IS_WIN:
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.restype = ctypes.c_void_p
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
            mname = mutex_name or f"Local\\{app_name}_SingleInstance"
            handle = k32.CreateMutexW(None, False, mname)
            _MUTEX_HANDLES[app_name] = handle
            return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
        except Exception:
            return True
    fp = None
    try:
        import fcntl
        lock_path = os.path.join(data_dir(app_name), ".instance.lock")
        fp = open(lock_path, "w", encoding="utf-8")
        fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _MUTEX_HANDLES[app_name] = fp
        return True
    except (OSError, ImportError):
        if fp is not None:
            try:
                fp.close()
            except Exception:
                pass
            return False
        return True
