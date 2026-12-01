# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Multi-size Windows .ico generator and crisp DPI-aware Win32 window icon loader.
"""
from __future__ import annotations

import ctypes
import os
import struct
import sys
from io import BytesIO
from typing import Callable

from PIL import Image, ImageDraw

from . import theme

IS_WIN = sys.platform == "win32"
RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS
ICON_SIZES = [16, 20, 24, 28, 32, 40, 48, 56, 64, 80, 96, 128, 256]


def make_tile_icon(draw_symbol_fn: Callable[[ImageDraw.ImageDraw, int, bool], None], size: int = 256) -> Image.Image:
    """Render a 1024x1024 icon tile using theme.ICON.bg and resize crisply to `size`."""
    S = 1024
    bold = size <= 32
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    ratio = theme.ICON.corner_ratio
    if ratio <= 0:
        radius = 0
    else:
        base_r = round(S * ratio)
        radius = max(0, round(base_r * 0.87)) if bold else base_r

    fill_rgba = theme.hex_to_rgba(theme.ICON.bg, 255)
    if radius > 0:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill=fill_rgba)
    else:
        d.rectangle([0, 0, S - 1, S - 1], fill=fill_rgba)

    draw_symbol_fn(d, S, bold)
    return img.resize((size, size), RESAMPLE)


def _ico_bmp_entry(img: Image.Image) -> bytes:
    """Classic 32-bit DIB icon image (understood by every Windows icon loader)."""
    w, h = img.size
    raw = img.convert("RGBA").tobytes("raw", "BGRA")
    stride = w * 4
    rows = [raw[i * stride:(i + 1) * stride] for i in range(h)]
    pixels = b"".join(reversed(rows))
    mask = b"\x00" * (((w + 31) // 32) * 4 * h)
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0)
    return header + pixels + mask


def write_icon(path: str, draw_symbol_fn: Callable[[ImageDraw.ImageDraw, int, bool], None]) -> None:
    """Write a multi-size .ico file: BMP frames below 256 px, PNG frame at 256 px."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    frames = []
    for size in ICON_SIZES:
        img = make_tile_icon(draw_symbol_fn, size)
        if size >= 256:
            buf = BytesIO()
            img.save(buf, format="PNG")
            frames.append((size, buf.getvalue()))
        else:
            frames.append((size, _ico_bmp_entry(img)))
    out = bytearray(struct.pack("<HHH", 0, 1, len(frames)))
    offset = 6 + 16 * len(frames)
    for size, data in frames:
        out += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for _, data in frames:
        out += data
    with open(path, "wb") as f:
        f.write(out)


_user32 = None
_ICON_CACHE: dict[tuple[str, int], int] = {}


def _get_user32():
    global _user32
    if _user32 is None:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetParent.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
            ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        u.LoadImageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        u.SendMessageW.restype = ctypes.c_void_p
        u.GetSystemMetrics.argtypes = [ctypes.c_int]
        u.GetSystemMetrics.restype = ctypes.c_int
        try:
            u.GetDpiForWindow.argtypes = [ctypes.c_void_p]
            u.GetDpiForWindow.restype = ctypes.c_uint
            u.GetSystemMetricsForDpi.argtypes = [ctypes.c_int, ctypes.c_uint]
            u.GetSystemMetricsForDpi.restype = ctypes.c_int
        except AttributeError:
            pass
        _user32 = u
    return _user32


def apply_window_icons(win, ico_path: str) -> None:
    """Give the window (title bar + taskbar) icons of the exact size Windows wants at this DPI."""
    if not IS_WIN or not ico_path:
        return
    try:
        u = _get_user32()
        hwnd = u.GetParent(win.winfo_id()) or win.winfo_id()
        dpi = 96
        if hasattr(u, "GetDpiForWindow"):
            dpi = u.GetDpiForWindow(hwnd) or 96

        def metric(index: int) -> int:
            if hasattr(u, "GetSystemMetricsForDpi"):
                v = u.GetSystemMetricsForDpi(index, dpi)
                if v:
                    return v
            return u.GetSystemMetrics(index)

        for which, index in ((1, 11), (0, 49)):  # ICON_BIG / SM_CXICON, ICON_SMALL / SM_CXSMICON
            size = metric(index)
            key = (ico_path, size)
            handle = _ICON_CACHE.get(key)
            if not handle:
                handle = u.LoadImageW(None, ico_path, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
                if handle:
                    _ICON_CACHE[key] = handle
            if handle:
                u.SendMessageW(hwnd, 0x0080, which, handle)  # WM_SETICON
    except Exception:
        pass
