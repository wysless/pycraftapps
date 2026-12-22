# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Shared CustomTkinter widgets, Pillow 4x LANCZOS anti-aliased rendering engine,
Windows DPI/DWM titlebar fixes, cross-platform helpers, BaseApp window class,
and application runner for PyCraftApps.
"""
from __future__ import annotations

import ctypes
import os
import queue
import sys
import tkinter as tk
import traceback
from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image, ImageDraw

from . import __version__, theme
from .i18n import LANGS, t
from .icons import RESAMPLE, apply_window_icons, write_icon
from .paths import resolve_app_icon, resolve_brand_logo
from .settings import (
    IS_WIN,
    THEMES,
    acquire_single_instance,
    load_settings,
    log,
    save_settings,
    scale_pct,
)

_OPEN_POPUP = None
_RGB_CACHE: dict[str, tuple[int, int, int]] = {}
_PIL_IMG_CACHE: dict[tuple, Image.Image] = {}
_BRAND_LOGO_CACHE: dict[str, Image.Image] = {}
_MAX_PIL_CACHE = 512


def _load_brand_logo_image(logo_path: str) -> Image.Image:
    """Load and cache the brand logo RGBA image, closing the file handle cleanly."""
    cached = _BRAND_LOGO_CACHE.get(logo_path)
    if cached is not None:
        return cached
    with Image.open(logo_path) as im:
        rgba = im.convert("RGBA")
    _BRAND_LOGO_CACHE[logo_path] = rgba
    return rgba

_PIL_TAGS = {
    "inner_parts",
    "border_parts",
    "inner_parts_left",
    "inner_parts_right",
    "progress_parts",
    "slider_parts",
    "scrollbar_parts",
    "checkmark",
    "dropdown_arrow",
}


def close_open_popup(restore_focus: bool = True) -> None:
    if _OPEN_POPUP is not None:
        _OPEN_POPUP.close_popup(restore_focus=restore_focus)


_win_u32 = None
_win_dwm = None


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("rcMonitor", _RECT), ("rcWork", _RECT), ("dwFlags", ctypes.c_uint)]


def _win32_apis():
    global _win_u32, _win_dwm
    if _win_u32 is None:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetParent.restype = ctypes.c_void_p
        u.SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        u.SetWindowPos.restype = ctypes.c_int
        u.RedrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
        u.RedrawWindow.restype = ctypes.c_int
        u.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        u.MonitorFromWindow.restype = ctypes.c_void_p
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MONITORINFO)]
        u.GetMonitorInfoW.restype = ctypes.c_int
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        u.GetWindowThreadProcessId.restype = ctypes.c_ulong
        _win_u32 = u

        d = ctypes.WinDLL("dwmapi", use_last_error=True)
        d.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        d.DwmSetWindowAttribute.restype = ctypes.c_long
        _win_dwm = d
    return _win_u32, _win_dwm


def _monitor_work_area(win) -> tuple[int, int, int, int]:
    """Return physical (left, top, right, bottom) work area of the monitor containing `win`."""
    if IS_WIN:
        try:
            user32, _ = _win32_apis()
            hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
            hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
            if hmon:
                mi = _MONITORINFO()
                mi.cbSize = ctypes.sizeof(_MONITORINFO)
                if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                    r = mi.rcWork
                    if r.right > r.left and r.bottom > r.top:
                        return (r.left, r.top, r.right, r.bottom)
        except Exception:
            pass
    try:
        return (0, 0, win.winfo_screenwidth(), win.winfo_screenheight())
    except Exception:
        return (0, 0, 1920, 1080)


def _app_is_foreground() -> bool:
    """Return True if a top-level window belonging to this process holds OS foreground focus."""
    if not IS_WIN:
        return True
    try:
        user32, _ = _win32_apis()
        fg = user32.GetForegroundWindow()
        if not fg:
            return False
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
        return int(pid.value) == os.getpid()
    except Exception:
        return False


def apply_titlebar_theme(win) -> None:
    """Synchronize the Windows DWM dark/light titlebar attribute with CustomTkinter's active mode.

    Calling tk.Tk.resizable(win, False, False) recreates the Win32 frame style and clears DWM
    attributes, which would otherwise leave non-resizable windows with a white titlebar in Dark mode.
    """
    if not IS_WIN:
        return
    try:
        if not win.winfo_exists():
            return
        win.update_idletasks()
        user32, dwmapi = _win32_apis()
        hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
        is_dark = ctypes.c_int(1 if ctk.get_appearance_mode() == "Dark" else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (Win11 / Win10 20H1+ and older Win10)
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                attr,
                ctypes.byref(is_dark),
                ctypes.sizeof(is_dark),
            )
        # Force non-client frame repaint without changing size, position, or activation
        user32.SetWindowPos(
            hwnd,
            None,
            0, 0, 0, 0,
            0x0020 | 0x0002 | 0x0001 | 0x0004 | 0x0010,  # SWP_FRAMECHANGED|NOMOVE|NOSIZE|NOZORDER|NOACTIVATE
        )
        user32.RedrawWindow(hwnd, None, None, 0x0400 | 0x0001)  # RDW_FRAME | RDW_INVALIDATE
    except Exception:
        pass


# --------------------------------------------------------------------------
# Pillow 4x LANCZOS Supersampled Rendering Engine for CustomTkinter
# --------------------------------------------------------------------------
def _tk_rgb(widget, color: Optional[str], fallback: tuple[int, int, int] = (128, 128, 128)) -> tuple[int, int, int]:
    if not color or color == "transparent":
        return fallback
    cached = _RGB_CACHE.get(color)
    if cached is not None:
        return cached
    try:
        r, g, b = widget.winfo_rgb(color)
        rgb = (r // 256, g // 256, b // 256)
        _RGB_CACHE[color] = rgb
        return rgb
    except Exception:
        return fallback


def _draw_round_rect(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int, fill: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    if x1 < x0 or y1 < y0:
        return
    if radius > 0:
        r = min(radius, (x1 - x0 + 1) // 2, (y1 - y0 + 1) // 2)
        d.rounded_rectangle(box, radius=r, fill=fill)
    else:
        d.rectangle(box, fill=fill)


def _draw_round_polyline(
    d: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int],
    width: int,
) -> None:
    d.line(pts, fill=color, width=width)
    rad = max(1.0, (width - 1) / 2.0)
    for px, py in pts:
        d.ellipse((px - rad, py - rad, px + rad, py + rad), fill=color)


def _build_pil_image(
    shape: tuple,
    chk: Optional[tuple],
    arr: Optional[tuple],
    bg: tuple[int, int, int],
    c_map: dict[str, tuple[int, int, int]],
) -> Optional[Image.Image]:
    kind = shape[0]
    w, h = shape[1], shape[2]
    if w <= 2 or h <= 2:
        return None

    inner = c_map.get("inner_parts", bg)
    border = c_map.get("border_parts", inner)
    if kind == "rect" and shape[4] == 0 and inner == bg and chk is None:
        return None

    k = 2 if (w * h > 160_000) else 4
    W, H = w * k, h * k
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    if kind == "rect":
        _, _, _, r, bw = shape
        if bw > 0:
            _draw_round_rect(d, (0, 0, W - 1, H - 1), r * k, border)
            if w > 2 * bw and h > 2 * bw:
                ir = max(0, r - bw)
                _draw_round_rect(d, (bw * k, bw * k, (w - bw) * k - 1, (h - bw) * k - 1), ir * k, inner)
        else:
            _draw_round_rect(d, (0, 0, W - 1, H - 1), r * k, inner)
        if chk is not None:
            cw, ch, _ = chk
            chk_c = c_map.get("checkmark", (255, 255, 255))
            p1 = (cw * 0.26 * k, ch * 0.52 * k)
            p2 = (cw * 0.44 * k, ch * 0.70 * k)
            p3 = (cw * 0.75 * k, ch * 0.32 * k)
            lw = max(2, round(ch * 0.115 * k))
            _draw_round_polyline(d, [p1, p2, p3], chk_c, lw)

    elif kind == "vsplit":
        _, _, _, r, _bw, lx = shape
        left_c = c_map.get("inner_parts_left", bg)
        right_c = c_map.get("inner_parts_right", left_c)
        fg = Image.new("RGB", (W, H), left_c)
        ImageDraw.Draw(fg).rectangle((lx * k, 0, W - 1, H - 1), fill=right_c)
        mask = Image.new("L", (W, H), 0)
        _draw_round_rect(ImageDraw.Draw(mask), (0, 0, W - 1, H - 1), r * k, 255)
        img.paste(fg, (0, 0), mask)
        if arr is not None:
            ax, ay, asize = arr
            arr_c = c_map.get("dropdown_arrow", (255, 255, 255))
            dx, dy = asize * 0.46 * k, asize * 0.24 * k
            p1 = (ax * k - dx, ay * k - dy * 0.75)
            p2 = (ax * k, ay * k + dy * 1.05)
            p3 = (ax * k + dx, ay * k - dy * 0.75)
            lw = max(2, round(asize * 0.19 * k))
            _draw_round_polyline(d, [p1, p2, p3], arr_c, lw)

    elif kind == "progressbar":
        _, _, _, r, bw, v1, v2, orient = shape
        prog_c = c_map.get("progress_parts", inner)
        if bw > 0:
            _draw_round_rect(d, (0, 0, W - 1, H - 1), r * k, border)
        ir = max(0, r - bw)
        tx0, ty0, tx1, ty1 = bw * k, bw * k, (w - bw) * k - 1, (h - bw) * k - 1
        _draw_round_rect(d, (tx0, ty0, tx1, ty1), ir * k, inner)
        if v2 > v1 + 0.002 and tx1 > tx0 and ty1 > ty0:
            p_img = Image.new("RGB", (W, H), inner)
            pd = ImageDraw.Draw(p_img)
            if orient == "w":
                px0 = tx0 + round((tx1 - tx0) * v1)
                px1 = max(px0 + ir * k, tx0 + round((tx1 - tx0) * v2))
                _draw_round_rect(pd, (px0, ty0, min(tx1, px1), ty1), ir * k, prog_c)
            else:
                py0 = ty0 + round((ty1 - ty0) * (1.0 - v2))
                py1 = ty0 + round((ty1 - ty0) * (1.0 - v1))
                _draw_round_rect(pd, (tx0, max(ty0, py0), tx1, min(ty1, py1)), ir * k, prog_c)
            t_mask = Image.new("L", (W, H), 0)
            _draw_round_rect(ImageDraw.Draw(t_mask), (tx0, ty0, tx1, ty1), ir * k, 255)
            img.paste(p_img, (0, 0), t_mask)

    elif kind == "slider":
        _, _, _, r, bw, bl, br, val, orient = shape
        prog_c = c_map.get("progress_parts", inner)
        thumb_c = c_map.get("slider_parts", (255, 255, 255))
        if bw > 0 and border != bg:
            _draw_round_rect(d, (0, 0, W - 1, H - 1), r * k, border)
        ir = max(0, r - bw)
        tx0, ty0, tx1, ty1 = bw * k, bw * k, (w - bw) * k - 1, (h - bw) * k - 1
        _draw_round_rect(d, (tx0, ty0, tx1, ty1), ir * k, inner)
        sx = r + (bl / 2.0) + (w - 2 * r - bl) * val
        if val > 0.002 and tx1 > tx0 and ty1 > ty0:
            p_img = Image.new("RGB", (W, H), inner)
            pd = ImageDraw.Draw(p_img)
            px1 = min(tx1, round(sx * k))
            if px1 > tx0:
                _draw_round_rect(pd, (tx0, ty0, px1, ty1), ir * k, prog_c)
                t_mask = Image.new("L", (W, H), 0)
                _draw_round_rect(ImageDraw.Draw(t_mask), (tx0, ty0, tx1, ty1), ir * k, 255)
                img.paste(p_img, (0, 0), t_mask)
        bx0 = max(0, round((sx - bl / 2.0 - br) * k))
        bx1 = min(W - 1, round((sx + bl / 2.0 + br) * k) - 1)
        _draw_round_rect(d, (bx0, 0, bx1, H - 1), br * k, thumb_c)

    elif kind == "scrollbar":
        _, _, _, r, bs, sv, ev, orient, ah, hp = shape
        sb_c = c_map.get("scrollbar_parts", inner)
        hov_c = c_map.get("scrollbar_hover", sb_c)
        if orient == "vertical":
            pad = min(bs * k, max(0, (W - 4) // 2))
            tw = max(2, W - 2 * pad)
            ir = min(r * k, tw // 2)
            if ah > 0 and h > ah * 2 + 10:
                cx = W / 2.0
                ax = min(W * 0.25, ah * 0.30 * k)
                ay = ah * 0.17 * k
                cy_up = ah * 0.52 * k
                up_c = hov_c if hp == "up" else sb_c
                d.polygon([(cx, cy_up - ay), (cx - ax, cy_up + ay), (cx + ax, cy_up + ay)], fill=up_c)
                cy_dn = (h - ah * 0.52) * k
                dn_c = hov_c if hp == "down" else sb_c
                d.polygon([(cx - ax, cy_dn - ay), (cx + ax, cy_dn - ay), (cx, cy_dn + ay)], fill=dn_c)
                t_top, t_bot = ah + 2, h - ah - 2
            else:
                t_top, t_bot = 0, h
            th_px = max(1, t_bot - t_top)
            y0_px = max(t_top, min(t_bot - 1, t_top + round(th_px * sv)))
            y1_px = max(min(t_bot, y0_px + max(2, w - 2 * bs)), min(t_bot, t_top + round(th_px * ev)))
            y0 = y0_px * k
            y1 = max(y0 + ir * 2 - 1, y1_px * k - 1)
            th_c = hov_c if hp == "thumb" else sb_c
            _draw_round_rect(d, (pad, max(t_top * k, y0), W - 1 - pad, min(t_bot * k - 1, y1)), ir, th_c)
            if ah > 0:
                return img.resize((w, h), RESAMPLE)
        else:
            pad = min(bs * k, max(0, (H - 4) // 2))
            th = max(2, H - 2 * pad)
            ir = min(r * k, th // 2)
            x0_px = max(0, min(w - 1, round(w * sv)))
            x1_px = max(min(w, x0_px + max(2, h - 2 * bs)), min(w, round(w * ev)))
            x0 = x0_px * k
            x1 = max(x0 + ir * 2 - 1, x1_px * k - 1)
            _draw_round_rect(d, (max(0, x0), pad, min(W - 1, x1), H - 1 - pad), ir, sb_c)
        return img.resize((w, h), getattr(Image, "BOX", RESAMPLE))

    return img.resize((w, h), RESAMPLE)


def _pil_render_canvas(canvas) -> None:
    shape = getattr(canvas, "_pil_shape", None)
    if shape is None:
        return
    try:
        if not canvas.winfo_exists():
            return
    except Exception:
        return

    raw_colors = getattr(canvas, "_pil_colors", None)
    if not raw_colors:
        return

    bg_str = getattr(canvas, "_pil_bg", None)
    if not bg_str:
        try:
            bg_str = canvas.cget("bg")
        except Exception:
            bg_str = None
    bg_rgb = _tk_rgb(canvas, bg_str)
    c_map = {k: _tk_rgb(canvas, v, bg_rgb) for k, v in raw_colors.items()}
    chk = getattr(canvas, "_pil_checkmark", None)
    arr = getattr(canvas, "_pil_arrow", None)

    cache_key = (shape, chk, arr, bg_rgb, tuple(sorted(c_map.items())))
    photo_cache = getattr(canvas, "_pil_photos", None)
    if photo_cache is None:
        photo_cache = {}
        canvas._pil_photos = photo_cache

    photo = photo_cache.get(cache_key)
    if photo is None:
        pil_img = _PIL_IMG_CACHE.get(cache_key)
        if pil_img is None:
            pil_img = _build_pil_image(shape, chk, arr, bg_rgb, c_map)
            if pil_img is None:
                item_id = getattr(canvas, "_pil_item", None)
                if item_id is not None:
                    try:
                        canvas.delete(item_id)
                    except Exception:
                        pass
                    canvas._pil_item = None
                return
            if len(_PIL_IMG_CACHE) >= _MAX_PIL_CACHE:
                _PIL_IMG_CACHE.pop(next(iter(_PIL_IMG_CACHE)), None)
            _PIL_IMG_CACHE[cache_key] = pil_img
        from PIL import ImageTk
        try:
            photo = ImageTk.PhotoImage(pil_img, master=canvas)
        except Exception:
            return
        if len(photo_cache) >= 8:
            photo_cache.pop(next(iter(photo_cache)), None)
        photo_cache[cache_key] = photo

    canvas._pil_active_photo = photo
    item_id = getattr(canvas, "_pil_item", None)
    try:
        if item_id is None or not canvas.find_withtag("pil_aa_img"):
            canvas._pil_item = canvas.create_image(0, 0, image=photo, anchor="nw", tags=("pil_aa_img",))
            canvas.tag_lower("pil_aa_img")
        else:
            canvas.itemconfigure(item_id, image=photo)
    except Exception:
        pass


def _install_ctk_fixes() -> None:
    """Install CustomTkinter patches:
    1. Integer widget scaling (prevents fractional pixel clipping).
    2. Pillow 4x LANCZOS anti-aliased rendering in DrawEngine & CTkCanvas.
    3. Auto-hiding 18px CTkScrollbar, card-snapped smooth scrolling, width sync, and Linux wheel bindings in CTkScrollableFrame.
    4. Unregister scaling callbacks in DropdownMenu.destroy (prevents TclError after UI rebuilds).
    """
    try:
        from customtkinter.windows.widgets.scaling.scaling_base_class import CTkScalingBaseClass
        original_scale = CTkScalingBaseClass._apply_widget_scaling

        def whole(self, value):
            result = original_scale(self, value)
            return int(round(result)) if isinstance(result, float) else result

        CTkScalingBaseClass._apply_widget_scaling = whole
    except Exception:
        CTkScalingBaseClass = None

    try:
        from customtkinter.windows.widgets.core_rendering.ctk_canvas import CTkCanvas
        from customtkinter.windows.widgets.core_rendering.draw_engine import DrawEngine

        orig_canvas_cfg = CTkCanvas.configure
        orig_canvas_itemcfg = CTkCanvas.itemconfig
        orig_canvas_delete = CTkCanvas.delete

        def canvas_configure(self, *args, **kwargs):
            bg = kwargs.get("bg") or kwargs.get("background")
            if bg is not None:
                self._pil_bg = bg
            res = orig_canvas_cfg(self, *args, **kwargs)
            if bg is not None and getattr(self, "_pil_shape", None) is not None:
                _pil_render_canvas(self)
            return res

        def canvas_itemconfig(self, tagOrId, *args, **kwargs):
            if isinstance(tagOrId, str) and tagOrId in _PIL_TAGS and getattr(self, "_pil_shape", None) is not None:
                color = kwargs.get("fill") or kwargs.get("outline")
                if color is not None:
                    colors = getattr(self, "_pil_colors", None)
                    if colors is None:
                        colors = {}
                        self._pil_colors = colors
                    if colors.get(tagOrId) != color:
                        colors[tagOrId] = color
                        _pil_render_canvas(self)
                return None
            return orig_canvas_itemcfg(self, tagOrId, *args, **kwargs)

        def canvas_delete(self, *args):
            if "checkmark" in args and getattr(self, "_pil_checkmark", None) is not None:
                self._pil_checkmark = None
                _pil_render_canvas(self)
            return orig_canvas_delete(self, *args)

        CTkCanvas.configure = canvas_configure
        CTkCanvas.config = canvas_configure
        CTkCanvas.itemconfig = canvas_itemconfig
        CTkCanvas.itemconfigure = canvas_itemconfig
        CTkCanvas.delete = canvas_delete

        engine_init = DrawEngine.__init__

        def init(self, *args, **kwargs):
            engine_init(self, *args, **kwargs)
            self._round_width_to_even_numbers = False
            self._round_height_to_even_numbers = False

        def draw_bg_corners(self, width, height):
            return False

        def draw_rect(self, width, height, corner_radius, border_width, overwrite_preferred_drawing_method=None):
            w, h = max(1, round(width)), max(1, round(height))
            r = max(0, min(round(corner_radius), w // 2, h // 2))
            bw = max(0, round(border_width))
            new_shape = ("rect", w, h, r, bw)
            if getattr(self._canvas, "_pil_shape", None) != new_shape:
                self._canvas._pil_shape = new_shape
                _pil_render_canvas(self._canvas)
            return True

        def draw_vsplit(self, width, height, corner_radius, border_width, left_section_width):
            w, h = max(1, round(width)), max(1, round(height))
            r = max(0, min(round(corner_radius), w // 2, h // 2))
            bw = max(0, round(border_width))
            lx = max(r, min(w - r, round(left_section_width)))
            new_shape = ("vsplit", w, h, r, bw, lx)
            if getattr(self._canvas, "_pil_shape", None) != new_shape:
                self._canvas._pil_shape = new_shape
                _pil_render_canvas(self._canvas)
            return True

        def draw_prog(self, width, height, corner_radius, border_width, progress_value_1, progress_value_2, orientation):
            w, h = max(1, round(width)), max(1, round(height))
            r = max(0, min(round(corner_radius), w // 2, h // 2))
            bw = max(0, round(border_width))
            new_shape = ("progressbar", w, h, r, bw, round(float(progress_value_1), 3), round(float(progress_value_2), 3), orientation)
            if getattr(self._canvas, "_pil_shape", None) != new_shape:
                self._canvas._pil_shape = new_shape
                _pil_render_canvas(self._canvas)
            return True

        def draw_slider(self, width, height, corner_radius, border_width, button_length, button_corner_radius, slider_value, orientation):
            w, h = max(1, round(width)), max(1, round(height))
            r = max(0, min(round(corner_radius), w // 2, h // 2))
            bw = max(0, round(border_width))
            bl = max(0, round(button_length))
            br = max(0, min(round(button_corner_radius), w // 2, h // 2))
            new_shape = ("slider", w, h, r, bw, bl, br, round(float(slider_value), 3), orientation)
            if getattr(self._canvas, "_pil_shape", None) != new_shape:
                self._canvas._pil_shape = new_shape
                _pil_render_canvas(self._canvas)
            return True

        def draw_scroll(self, width, height, corner_radius, border_spacing, start_value, end_value, orientation):
            w, h = max(1, round(width)), max(1, round(height))
            r = max(0, min(round(corner_radius), w // 2, h // 2))
            bs = max(0, round(border_spacing))
            ah, hp = getattr(self._canvas, "_pil_sb_meta", (0, ""))
            new_shape = ("scrollbar", w, h, r, bs, round(float(start_value), 3), round(float(end_value), 3), orientation, ah, hp)
            if getattr(self._canvas, "_pil_shape", None) != new_shape:
                self._canvas._pil_shape = new_shape
                _pil_render_canvas(self._canvas)
            return True

        def draw_chk(self, width, height, size):
            chk = (max(1, round(width)), max(1, round(height)), max(1, round(size)))
            if getattr(self._canvas, "_pil_checkmark", None) != chk:
                self._canvas._pil_checkmark = chk
                _pil_render_canvas(self._canvas)
            return True

        def draw_arr(self, x_position, y_position, size):
            arr = (round(x_position), round(y_position), max(1, round(size)))
            if getattr(self._canvas, "_pil_arrow", None) != arr:
                self._canvas._pil_arrow = arr
                _pil_render_canvas(self._canvas)
            return True

        DrawEngine.__init__ = init
        DrawEngine.draw_background_corners = draw_bg_corners
        DrawEngine.draw_rounded_rect_with_border = draw_rect
        DrawEngine.draw_rounded_rect_with_border_vertical_split = draw_vsplit
        DrawEngine.draw_rounded_progress_bar_with_border = draw_prog
        DrawEngine.draw_rounded_slider_with_border_and_button = draw_slider
        DrawEngine.draw_rounded_scrollbar = draw_scroll
        DrawEngine.draw_checkmark = draw_chk
        DrawEngine.draw_dropdown_arrow = draw_arr
    except Exception:
        pass

    try:
        from customtkinter.windows.widgets.appearance_mode.appearance_mode_base_class import (
            CTkAppearanceModeBaseClass,
        )
        from customtkinter.windows.widgets.ctk_scrollable_frame import CTkScrollableFrame
        from customtkinter.windows.widgets.ctk_scrollbar import CTkScrollbar

        orig_sb_init = CTkScrollbar.__init__
        orig_sb_bindings = CTkScrollbar._create_bindings
        orig_sb_draw = CTkScrollbar._draw
        orig_sb_enter = CTkScrollbar._on_enter
        orig_sb_leave = CTkScrollbar._on_leave
        orig_sb_set = CTkScrollbar.set
        orig_sb_destroy = CTkScrollbar.destroy

        def sb_init(self, *args, **kwargs):
            if kwargs.get("width") is None and kwargs.get("orientation", "vertical").lower() == "vertical":
                kwargs["width"] = 18
            if kwargs.get("border_spacing") is None:
                kwargs["border_spacing"] = 6
            self._motion_center_offset = 0.0
            self._owner_scrollable = None
            self._sb_hover_part = ""
            self._dragging_arrow = False
            self._arrow_repeat_id = None
            orig_sb_init(self, *args, **kwargs)
            try:
                self._canvas.configure(cursor="hand2")
            except Exception:
                pass

        def _sb_arrow_h(self) -> int:
            if self._orientation != "vertical":
                return 0
            h = self._canvas.winfo_height()
            if h < 56:
                return 0
            return max(12, round(16 * self._apply_widget_scaling(1.0)))

        def _sb_cancel_repeat(self) -> None:
            aid = getattr(self, "_arrow_repeat_id", None)
            if aid is not None:
                try:
                    self.after_cancel(aid)
                except Exception:
                    pass
                self._arrow_repeat_id = None

        def _sb_step_arrow(self, direction: int) -> None:
            sf = getattr(self, "_owner_scrollable", None)
            if sf is not None and hasattr(sf, "_compute_scroll_stops"):
                _handle_snap_wheel(sf, sf._parent_canvas, type("_ArrowEv", (), {"delta": -120 * direction, "num": None})())
            elif self._command is not None:
                self._command("scroll", direction, "units")

        def _sb_repeat_arrow(self, direction: int) -> None:
            self._arrow_repeat_id = None
            if not getattr(self, "_dragging_arrow", False):
                return
            try:
                if not self.winfo_exists():
                    return
            except Exception:
                return
            _sb_step_arrow(self, direction)
            self._arrow_repeat_id = self.after(90, lambda d=direction: _sb_repeat_arrow(self, d))

        def sb_draw(self, no_color_updates=False):
            ah = _sb_arrow_h(self)
            hp = getattr(self, "_sb_hover_part", "")
            self._canvas._pil_sb_meta = (ah, hp)
            colors = getattr(self._canvas, "_pil_colors", None)
            if colors is None:
                colors = {}
                self._canvas._pil_colors = colors
            norm_c = self._apply_appearance_mode(self._button_color)
            hov_c = self._apply_appearance_mode(self._button_hover_color)
            colors["scrollbar_parts"] = norm_c
            colors["scrollbar_hover"] = hov_c
            if self._orientation == "vertical" and ah > 0:
                self._hover_state = False
            orig_sb_draw(self, no_color_updates)

        def sb_enter(self, event=0):
            if self._orientation == "vertical" and _sb_arrow_h(self) > 0:
                return
            orig_sb_enter(self, event)

        def sb_hover_motion(self, event):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            ah = _sb_arrow_h(self)
            h = max(1, self._canvas.winfo_height())
            if ah > 0:
                if event.y < ah:
                    part = "up"
                elif event.y >= h - ah:
                    part = "down"
                else:
                    part = "thumb"
                if part != self._sb_hover_part:
                    self._sb_hover_part = part
                    self._draw(no_color_updates=True)

        def sb_leave(self, event=0):
            self._dragging_arrow = False
            _sb_cancel_repeat(self)
            if self._sb_hover_part:
                self._sb_hover_part = ""
                self._draw(no_color_updates=True)
            orig_sb_leave(self, event)

        def sb_release(self, _event=None):
            self._dragging_arrow = False
            _sb_cancel_repeat(self)

        def _sb_y_to_val(self, y: float) -> float:
            h = max(1, self._canvas.winfo_height())
            ah = _sb_arrow_h(self)
            if ah > 0 and h > ah * 2 + 10:
                t_top, t_bot = ah + 2, h - ah - 2
                return max(0.0, min(1.0, (y - t_top) / max(1, t_bot - t_top)))
            return y / h

        def sb_press(self, event):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            _sb_cancel_repeat(self)
            self._dragging_arrow = False
            sf = getattr(self, "_owner_scrollable", None)
            sf_alive = sf is not None and (not hasattr(sf, "winfo_exists") or sf.winfo_exists())
            if sf_alive and hasattr(sf, "_cancel_smooth_scroll"):
                sf._cancel_smooth_scroll()
            if self._orientation == "vertical":
                h = max(1, self._canvas.winfo_height())
                ah = _sb_arrow_h(self)
                if ah > 0 and event.y < ah:
                    self._dragging_arrow = True
                    _sb_step_arrow(self, -1)
                    self._arrow_repeat_id = self.after(350, lambda: _sb_repeat_arrow(self, -1))
                    return
                if ah > 0 and event.y >= h - ah:
                    self._dragging_arrow = True
                    _sb_step_arrow(self, 1)
                    self._arrow_repeat_id = self.after(350, lambda: _sb_repeat_arrow(self, 1))
                    return
                val = _sb_y_to_val(self, event.y)
            else:
                w = max(1, self._canvas.winfo_width())
                val = event.x / w
            sv, ev = self._get_scrollbar_values_for_minimum_pixel_size()
            if sv <= val <= ev:
                center = self._start_value + (self._end_value - self._start_value) * 0.5
                self._motion_center_offset = center - val
            else:
                self._motion_center_offset = 0.0
                self._on_motion(event)

        def sb_motion(self, event):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            if getattr(self, "_dragging_arrow", False):
                return
            sf = getattr(self, "_owner_scrollable", None)
            sf_alive = sf is not None and (not hasattr(sf, "winfo_exists") or sf.winfo_exists())
            if sf_alive and hasattr(sf, "_cancel_smooth_scroll"):
                sf._cancel_smooth_scroll()
            if self._orientation == "vertical":
                val = _sb_y_to_val(self, event.y) + getattr(self, "_motion_center_offset", 0.0)
            else:
                w = max(1, self._canvas.winfo_width())
                val = (event.x / w) + getattr(self, "_motion_center_offset", 0.0)
            length = self._end_value - self._start_value
            val = max(length * 0.5, min(val, 1.0 - length * 0.5))
            start_val = val - length * 0.5

            if sf_alive and self._orientation == "vertical" and hasattr(sf, "_compute_scroll_stops"):
                stops, max_scroll = sf._compute_scroll_stops()
                if max_scroll > 0 and len(stops) > 1:
                    canvas = sf._parent_canvas
                    try:
                        if not canvas.winfo_exists():
                            return
                        ratio = start_val / max(1e-6, 1.0 - length)
                        desired_y = max(0.0, min(float(max_scroll), ratio * max_scroll))
                        snap_y = min(stops, key=lambda sy: abs(sy - desired_y))
                        cur_y = round(canvas.canvasy(0))
                        if snap_y != cur_y:
                            canvas.yview_scroll(int(snap_y - cur_y), "units")
                        return
                    except tk.TclError:
                        return

            self._start_value = start_val
            self._end_value = val + length * 0.5
            self._draw()
            if self._command is not None:
                self._command("moveto", self._start_value)

        def sb_create_bindings(self, sequence=None):
            orig_sb_bindings(self, sequence=sequence)
            if sequence is None or sequence == "<Button-1>":
                self._canvas.bind("<Button-1>", self._clicked_or_track)
                self._canvas.bind("<ButtonRelease-1>", lambda e: sb_release(self, e), add="+")
                self._canvas.bind("<Motion>", lambda e: sb_hover_motion(self, e), add="+")

        def sb_destroy(self):
            _sb_cancel_repeat(self)
            orig_sb_destroy(self)

        def sb_wheel(self, event=None):
            sf = getattr(self, "_owner_scrollable", None)
            if sf is not None:
                return
            if self._command is not None and event is not None:
                delta = -1 if (getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0) else 1
                self._command("scroll", delta, "units")

        def _sf_sync_width(sf):
            sf._width_sync_id = None
            if getattr(sf, "_in_width_sync", False):
                return
            sf._in_width_sync = True
            try:
                for _ in range(4):
                    if (
                        not sf.winfo_exists()
                        or not sf._parent_frame.winfo_ismapped()
                        or not sf._parent_canvas.winfo_ismapped()
                        or getattr(sf, "_orientation", "vertical") != "vertical"
                    ):
                        break
                    pc = sf._parent_canvas
                    pc_w = pc.winfo_width()
                    if pc_w <= 1 or sf.winfo_width() == pc_w:
                        break
                    pc.itemconfigure(sf._create_window_id, width=pc_w)
                    pc.update_idletasks()
                    if sf.winfo_exists() and sf.winfo_width() != pc_w:
                        pc.itemconfigure(sf._create_window_id, width=max(1, pc_w - 1))
                        pc.itemconfigure(sf._create_window_id, width=pc_w)
                        pc.update_idletasks()
            except Exception:
                pass
            finally:
                sf._in_width_sync = False

        def _sf_schedule_width_sync(sf):
            try:
                if (
                    not getattr(sf, "_in_width_sync", False)
                    and getattr(sf, "_width_sync_id", None) is None
                    and sf.winfo_exists()
                    and sf._parent_frame.winfo_ismapped()
                    and sf._parent_canvas.winfo_ismapped()
                ):
                    sf._width_sync_id = sf.after_idle(lambda s=sf: _sf_sync_width(s))
            except Exception:
                pass

        def sb_set(self, start_value, end_value):
            sv, ev = float(start_value), float(end_value)
            sf = getattr(self, "_owner_scrollable", None)
            if sf is not None and hasattr(sf, "_parent_frame") and getattr(sf, "_orientation", "vertical") == "vertical":
                need = not (sv <= 0.0005 and ev >= 0.9995)
                if getattr(sf, "_sb_visible", None) != need:
                    sf._sb_visible = need
                    bs = sf._apply_widget_scaling(sf._parent_frame.cget("corner_radius") + sf._parent_frame.cget("border_width"))
                    if need:
                        sf._parent_canvas.grid_configure(padx=(bs, 0), pady=bs)
                        self.grid_configure(padx=0, pady=bs)
                        self.grid()
                    else:
                        self.grid_remove()
                        sf._parent_canvas.grid_configure(padx=(bs, bs), pady=bs)
                    _sf_schedule_width_sync(sf)
            orig_sb_set(self, start_value, end_value)

        CTkScrollbar.__init__ = sb_init
        CTkScrollbar._draw = sb_draw
        CTkScrollbar._on_enter = sb_enter
        CTkScrollbar._on_leave = sb_leave
        CTkScrollbar._clicked_or_track = sb_press
        CTkScrollbar._on_motion = sb_motion
        CTkScrollbar._create_bindings = sb_create_bindings
        CTkScrollbar._mouse_scroll_event = sb_wheel
        CTkScrollbar.set = sb_set
        CTkScrollbar.destroy = sb_destroy

        orig_sf_init = CTkScrollableFrame.__init__
        orig_sf_grid = CTkScrollableFrame._create_grid

        def sf_init(self, *args, **kwargs):
            self._sb_visible = None
            self._smooth_target_y = None
            self._smooth_after_id = None
            self._width_sync_id = None
            self._sync_width = lambda: _sf_sync_width(self)
            before_b4 = before_b5 = ""
            if not IS_WIN:
                master = args[0] if args else kwargs.get("master")
                if master is not None and hasattr(master, "bind_all"):
                    try:
                        before_b4 = master.bind_all("<Button-4>") or ""
                        before_b5 = master.bind_all("<Button-5>") or ""
                    except Exception:
                        pass
            orig_sf_init(self, *args, **kwargs)
            self._scrollbar._owner_scrollable = self
            self._parent_canvas.configure(xscrollincrement=1, yscrollincrement=1)
            orig_pf_destroy = self._parent_frame.destroy

            def _pf_destroy(pf=self._parent_frame, orig=orig_pf_destroy):
                if getattr(pf, "_destroying_pf", False):
                    return
                pf._destroying_pf = True
                orig()

            self._parent_frame.destroy = _pf_destroy
            if not IS_WIN:
                if (self.bind_all("<Button-4>") or "") == before_b4:
                    self.bind_all("<Button-4>", self._mouse_wheel_all, add="+")
                if (self.bind_all("<Button-5>") or "") == before_b5:
                    self.bind_all("<Button-5>", self._mouse_wheel_all, add="+")
            self.bind("<Configure>", self._update_scrollregion)
            self._parent_canvas.bind("<Configure>", self._update_scrollregion, add="+")
            self._parent_canvas.bind("<Map>", lambda _e, s=self: _sf_schedule_width_sync(s), add="+")
            self.after_idle(self._update_scrollregion)

        def sf_create_grid(self):
            orig_sf_grid(self)
            self._sb_visible = None
            if getattr(self, "_orientation", "vertical") == "vertical":
                bs = self._apply_widget_scaling(self._parent_frame.cget("corner_radius") + self._parent_frame.cget("border_width"))
                self._scrollbar.grid_configure(padx=0, pady=bs)

        def sf_update_scrollregion(self, _event=None):
            try:
                if not self.winfo_exists():
                    return
                if getattr(self, "_orientation", "vertical") == "vertical":
                    pc_w = self._parent_canvas.winfo_width()
                    if pc_w > 1 and self.winfo_width() != pc_w:
                        _sf_schedule_width_sync(self)
                children = [c for c in self.winfo_children() if c.winfo_ismapped()]
                if not children:
                    self._parent_canvas.configure(scrollregion=(0, 0, 0, 0))
                    self._scrollbar.set(*self._parent_canvas.yview())
                    return
                if any(c.winfo_height() <= 1 and c.winfo_reqheight() > 1 for c in children):
                    bbox = self._parent_canvas.bbox("all")
                    if bbox:
                        self._parent_canvas.configure(scrollregion=bbox)
                    self.after_idle(self._update_scrollregion)
                    return
                max_y = max(c.winfo_y() + c.winfo_height() for c in children)
                w = max(1, self.winfo_width())
                self._parent_canvas.configure(scrollregion=(0, 0, w, max_y))
                self._scrollbar.set(*self._parent_canvas.yview())
            except Exception:
                pass

        def sf_compute_stops(self) -> tuple[list[int], int]:
            try:
                if not self.winfo_exists():
                    return [0], 0
                self._update_scrollregion()
                canvas = self._parent_canvas
                if not canvas.winfo_exists():
                    return [0], 0
                children = [c for c in self.winfo_children() if c.winfo_ismapped() and c.winfo_height() > 1]
                if not children:
                    return [0], 0
                canvas_h = max(1, canvas.winfo_height())
                content_h = max(c.winfo_y() + c.winfo_height() for c in children)
                max_scroll = max(0, content_h - canvas_h)
                if max_scroll <= 0:
                    return [0], 0
                card_ys = sorted(set(max(0, c.winfo_y()) for c in children))
                if not card_ys or card_ys[0] != 0:
                    card_ys.insert(0, 0)
                stops = [y for y in card_ys if y < max_scroll]
                if not stops or (max_scroll - stops[-1] >= 8):
                    stops.append(max_scroll)
                else:
                    stops[-1] = max_scroll
                return stops, max_scroll
            except tk.TclError:
                return [0], 0

        def sf_cancel_smooth(self):
            self._smooth_target_y = None
            aid = getattr(self, "_smooth_after_id", None)
            if aid is not None:
                try:
                    self._parent_canvas.after_cancel(aid)
                except Exception:
                    pass
                self._smooth_after_id = None

        def sf_reset_scroll(self):
            self._cancel_smooth_scroll()
            try:
                self._parent_canvas.yview_moveto(0.0)
                self._update_scrollregion()
            except Exception:
                pass

        def sf_smooth_step(self):
            _advance_smooth_scroll(self, self._parent_canvas)

        def sf_mouse_wheel_all(self, event):
            try:
                if not self.winfo_exists():
                    return
                if not self._parent_frame.winfo_ismapped():
                    return
                w = getattr(event, "widget", None)
                inside = False
                while w is not None:
                    if w == self._parent_frame:
                        inside = True
                        break
                    w = getattr(w, "master", None)
                if not inside:
                    return
                _handle_snap_wheel(self, self._parent_canvas, event)
            except Exception:
                pass

        def sf_destroy(self):
            if getattr(self, "_destroying", False):
                return
            self._destroying = True
            try:
                self._cancel_smooth_scroll()
            except Exception:
                pass
            wid = getattr(self, "_width_sync_id", None)
            if wid is not None:
                try:
                    self.after_cancel(wid)
                except Exception:
                    pass
                self._width_sync_id = None
            pf = getattr(self, "_parent_frame", None)
            try:
                tk.Frame.destroy(self)
            except tk.TclError:
                pass
            try:
                CTkAppearanceModeBaseClass.destroy(self)
            except Exception:
                pass
            try:
                if CTkScalingBaseClass is not None:
                    CTkScalingBaseClass.destroy(self)
            except Exception:
                pass
            if pf is not None and not getattr(pf, "_destroying_pf", False):
                pf._destroying_pf = True
                try:
                    pf.destroy()
                except tk.TclError:
                    pass

        CTkScrollableFrame.__init__ = sf_init
        CTkScrollableFrame._create_grid = sf_create_grid
        CTkScrollableFrame._update_scrollregion = sf_update_scrollregion
        CTkScrollableFrame._compute_scroll_stops = sf_compute_stops
        CTkScrollableFrame._cancel_smooth_scroll = sf_cancel_smooth
        CTkScrollableFrame._reset_scroll = sf_reset_scroll
        CTkScrollableFrame._smooth_scroll_step = sf_smooth_step
        CTkScrollableFrame._mouse_wheel_all = sf_mouse_wheel_all
        CTkScrollableFrame.destroy = sf_destroy
    except Exception:
        pass

    try:
        from customtkinter.windows.widgets.core_widget_classes.dropdown_menu import DropdownMenu
        original_destroy = DropdownMenu.destroy

        def destroy(self):
            try:
                if CTkScalingBaseClass is not None:
                    CTkScalingBaseClass.destroy(self)
            except Exception:
                pass
            original_destroy(self)

        DropdownMenu.destroy = destroy
    except Exception:
        pass

    try:
        orig_top_mode = ctk.CTkToplevel._set_appearance_mode

        def top_titlebar_color(self, color_mode: str) -> None:
            if not IS_WIN:
                return
            apply_titlebar_theme(self)

        def top_set_mode(self, mode_string: str) -> None:
            orig_top_mode(self, mode_string)
            apply_titlebar_theme(self)
            if IS_WIN:
                ico = getattr(getattr(self, "master", None), "icon_path", None)
                if ico:
                    apply_window_icons(self, ico)

        ctk.CTkToplevel._windows_set_titlebar_color = top_titlebar_color
        ctk.CTkToplevel._set_appearance_mode = top_set_mode
    except Exception:
        pass


def _wheel_steps(event) -> int:
    if getattr(event, "num", None) == 4:
        return -1
    if getattr(event, "num", None) == 5:
        return 1
    delta = getattr(event, "delta", 0)
    if delta != 0:
        steps = -int(round(delta / 120))
        return steps if steps != 0 else (-1 if delta > 0 else 1)
    return 0


def _advance_smooth_scroll(ctrl, canvas) -> None:
    ctrl._smooth_after_id = None
    try:
        if not canvas.winfo_exists():
            ctrl._smooth_target_y = None
            return
        target = getattr(ctrl, "_smooth_target_y", None)
        if target is None:
            return
        cur = round(canvas.canvasy(0))
        diff = target - cur
        if abs(diff) <= 1:
            if diff != 0:
                canvas.yview_scroll(int(diff), "units")
            ctrl._smooth_target_y = None
            return
        step = round(diff * 0.34)
        if step == 0:
            step = 1 if diff > 0 else -1
        canvas.yview_scroll(int(step), "units")
        if round(canvas.canvasy(0)) == cur:
            ctrl._smooth_target_y = None
            return
        ctrl._smooth_after_id = canvas.after(12, ctrl._smooth_scroll_step)
    except Exception:
        ctrl._smooth_target_y = None


def _handle_snap_wheel(ctrl, canvas, event) -> None:
    steps = _wheel_steps(event)
    if not steps:
        return
    stops, max_scroll = ctrl._compute_scroll_stops()
    if max_scroll <= 0 or len(stops) <= 1:
        return
    cur_y = round(canvas.canvasy(0))
    base_y = getattr(ctrl, "_smooth_target_y", None)
    if base_y is None:
        base_y = cur_y
    base_y = max(0, min(max_scroll, base_y))
    if steps > 0:
        idx = 0
        for i, sy in enumerate(stops):
            if sy <= base_y + 1:
                idx = i
            else:
                break
        target_idx = min(len(stops) - 1, idx + steps)
    else:
        idx = len(stops) - 1
        for i in range(len(stops) - 1, -1, -1):
            if stops[i] >= base_y - 1:
                idx = i
            else:
                break
        target_idx = max(0, idx + steps)
    ctrl._smooth_target_y = stops[target_idx]
    if getattr(ctrl, "_smooth_after_id", None) is None:
        ctrl._smooth_scroll_step()


_install_ctk_fixes()


def fit_and_center(win, min_w: float = 0, max_h_margin: int = 80) -> None:
    """Size a small window to its content and center it on the active monitor."""
    win.update_idletasks()
    try:
        s = win._get_window_scaling()
    except Exception:
        s = 1.0
    ml, mt, mr, mb = _monitor_work_area(getattr(win, "master", None) or win)
    mw, mh = max(1, mr - ml), max(1, mb - mt)
    w = max(win.winfo_reqwidth(), int(min_w * s))
    h = min(win.winfo_reqheight(), max(100, mh - int(max_h_margin * s)))
    x = ml + max(0, (mw - w) // 2)
    y = mt + max(0, (mh - h) // 3)
    win.geometry(f"{round(w / s)}x{round(h / s)}+{x}+{y}")


def bind_mousewheel(scrollable_frame: ctk.CTkScrollableFrame, widget=None) -> None:
    """Refresh scrollregion for card-by-card smooth scrolling in a CTkScrollableFrame."""
    if hasattr(scrollable_frame, "_update_scrollregion"):
        try:
            scrollable_frame._update_scrollregion()
        except Exception:
            pass


# --------------------------------------------------------------------------
# Segmented Switch
# --------------------------------------------------------------------------
class Segmented(ctk.CTkFrame):
    """Anti-aliased segmented switch styled from theme.py (supports rounded and square modes)."""

    def __init__(self, master, values, command=None, height: int = theme.HEIGHT.control):
        super().__init__(master, height=height, fg_color="transparent", corner_radius=0, border_width=0)
        self.pack_propagate(False)
        self._values = list(values)
        self._command = command
        self._sel = 0
        self._hover_idx: Optional[int] = None
        self._enabled = True
        self._photo = None
        self._cv = tk.Canvas(self, highlightthickness=0, bd=0, height=10, cursor="hand2")
        self._cv.pack(fill="both", expand=True)
        self._cv.bind("<Configure>", lambda e: self._redraw())
        self._cv.bind("<Button-1>", self._on_click)
        self._cv.bind("<Motion>", self._on_motion)
        self._cv.bind("<Leave>", self._on_leave)

    def _rgb(self, color):
        c = self._apply_appearance_mode(color)
        r, g, b = self.winfo_rgb(c)
        return (r // 256, g // 256, b // 256)

    def _on_motion(self, e) -> None:
        if not self._enabled or not self._values:
            return
        w = max(1, self._cv.winfo_width())
        i = min(len(self._values) - 1, max(0, int(e.x * len(self._values) / w)))
        if i != self._hover_idx:
            self._hover_idx = i
            self._redraw()

    def _on_leave(self, _e=None) -> None:
        if self._hover_idx is not None:
            self._hover_idx = None
            self._redraw()

    def _redraw(self) -> None:
        w, h = self._cv.winfo_width(), self._cv.winfo_height()
        if w < 20 or h < 10 or not self._values:
            return
        try:
            scale = ctk.ScalingTracker.get_widget_scaling(self) or 1.0
            bg = self._rgb(self._detect_color_of_master())
            grey = self._rgb(theme.SEGMENTED.bg)
            hover_grey = self._rgb(theme.NEUTRAL.hover)
            accent = self._rgb(theme.PRIMARY.hover if self._hover_idx == self._sel and self._enabled else theme.PRIMARY.bg)
            ring = max(2, round(2 * scale))
            rad = 0 if theme.RADIUS.segmented <= 0 else max(3, round(theme.RADIUS.segmented * scale))
            n, k = len(self._values), 4
            img = Image.new("RGB", (w * k, h * k), bg)
            d = ImageDraw.Draw(img)
            if rad > 0:
                d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), radius=rad * k, fill=grey)
            else:
                d.rectangle((0, 0, w * k - 1, h * k - 1), fill=grey)

            if self._enabled and self._hover_idx is not None and self._hover_idx != self._sel:
                hx0, hx1 = round(self._hover_idx * w / n), round((self._hover_idx + 1) * w / n)
                h_rect = ((hx0 + ring) * k, ring * k, (hx1 - ring) * k - 1, (h - ring) * k - 1)
                if rad > 0:
                    d.rounded_rectangle(h_rect, radius=max(rad - ring, 2) * k, fill=hover_grey)
                else:
                    d.rectangle(h_rect, fill=hover_grey)

            x0, x1 = round(self._sel * w / n), round((self._sel + 1) * w / n)
            inner_rect = ((x0 + ring) * k, ring * k, (x1 - ring) * k - 1, (h - ring) * k - 1)
            if rad > 0:
                d.rounded_rectangle(inner_rect, radius=max(rad - ring, 2) * k, fill=accent)
            else:
                d.rectangle(inner_rect, fill=accent)

            from PIL import ImageTk
            self._photo = ImageTk.PhotoImage(img.resize((w, h), RESAMPLE), master=self._cv)
            self._cv.delete("all")
            self._cv.configure(
                bg=self._apply_appearance_mode(self._detect_color_of_master()),
                cursor="hand2" if self._enabled else "",
            )
            self._cv.create_image(0, 0, image=self._photo, anchor="nw")

            font = self._apply_font_scaling(ctk.CTkFont(size=theme.FONT.base))
            norm_txt = self._apply_appearance_mode(theme.SEGMENTED.text if self._enabled else theme.SEGMENTED.text_disabled)
            sel_txt = self._apply_appearance_mode(theme.SEGMENTED.selected_text if self._enabled else theme.SEGMENTED.text_disabled)
            y_mid = h / 2 - max(1, round(1 * scale))

            for i, v in enumerate(self._values):
                fill_c = sel_txt if i == self._sel else norm_txt
                self._cv.create_text((i + 0.5) * w / n, y_mid, text=v, fill=fill_c, font=font)
        except tk.TclError:
            pass

    def _on_click(self, e) -> None:
        if not self._enabled or not self._values:
            return
        w = max(1, self._cv.winfo_width())
        i = min(len(self._values) - 1, max(0, int(e.x * len(self._values) / w)))
        if i != self._sel:
            self._sel = i
            self._redraw()
        if self._command:
            self._command(self._values[i])

    def set(self, value) -> None:
        if value in self._values:
            self._sel = self._values.index(value)
            self._redraw()

    def get(self):
        return self._values[self._sel] if self._values else None

    def configure(self, require_redraw=False, **kwargs):
        if "state" in kwargs:
            self._enabled = kwargs.pop("state") != tk.DISABLED
            if not self._enabled:
                self._hover_idx = None
            self._redraw()
        if kwargs or require_redraw:
            super().configure(require_redraw=require_redraw, **kwargs)

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self._redraw()


# --------------------------------------------------------------------------
# Dropdown Menu (Option + PopRow)
# --------------------------------------------------------------------------
class PopRow(tk.Canvas):
    """Single row of a custom drop-down list with crisp hover/selection highlight and optional icon."""

    INSET = 2

    def __init__(
        self, master, text, bg, hover, fg, selected, command, font, width, height, radius,
        icon_img: Optional[Image.Image] = None, icon_size: int = 0,
    ):
        super().__init__(master, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._text, self._bg, self._hover, self._fg = text, bg, hover, fg
        self._font, self._radius, self._command = font, radius, command
        self._icon_img = icon_img
        self._icon_size = max(0, int(icon_size))
        self._icon_photo = None
        self._lit = selected
        self._selected = selected
        self._photo = None
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Enter>", lambda e: self._set_lit(True))
        self.bind("<Leave>", lambda e: self._set_lit(False))
        self.bind("<Button-1>", lambda e: self._command())

    def _set_lit(self, on: bool) -> None:
        self._lit = on or self._selected
        self._redraw()

    def _redraw(self) -> None:
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10 or h < 10:
            return
        self.delete("all")
        if self._lit:
            from PIL import ImageTk
            k = 4
            c = self.winfo_rgb(self._bg)
            img = Image.new("RGB", (w * k, h * k), (c[0] // 256, c[1] // 256, c[2] // 256))
            c = self.winfo_rgb(self._hover)
            rect = (self.INSET * k, 0, (w - self.INSET) * k - 1, h * k - 1)
            fill = (c[0] // 256, c[1] // 256, c[2] // 256)
            if self._radius > 0:
                ImageDraw.Draw(img).rounded_rectangle(rect, radius=self._radius * k, fill=fill)
            else:
                ImageDraw.Draw(img).rectangle(rect, fill=fill)
            self._photo = ImageTk.PhotoImage(img.resize((w, h), RESAMPLE), master=self)
            self.create_image(0, 0, image=self._photo, anchor="nw")
        x_txt = self.INSET + 10
        if self._icon_size > 0:
            if self._icon_img is not None:
                from PIL import ImageTk
                im = self._icon_img
                if im.size != (self._icon_size, self._icon_size):
                    im = im.resize((self._icon_size, self._icon_size), RESAMPLE)
                self._icon_photo = ImageTk.PhotoImage(im, master=self)
                self.create_image(self.INSET + 8, h / 2, image=self._icon_photo, anchor="w")
            x_txt = self.INSET + 8 + self._icon_size + 8
        self.create_text(x_txt, h / 2, text=self._text, fill=self._fg, font=self._font, anchor="w")


class _PopupScrollController:
    """Adapter exposing card/row-snapped smooth scrolling for long Option popup lists."""

    def __init__(self, canvas: tk.Canvas, row_step: int, content_h: int):
        self._parent_canvas = canvas
        self._row_step = max(1, row_step)
        self._content_h = max(1, content_h)
        self._smooth_target_y: Optional[int] = None
        self._smooth_after_id = None

    def _compute_scroll_stops(self) -> tuple[list[int], int]:
        ch = max(1, self._parent_canvas.winfo_height())
        max_scroll = max(0, self._content_h - ch)
        if max_scroll <= 0:
            return [0], 0
        stops = list(range(0, max_scroll, self._row_step))
        if not stops or (max_scroll - stops[-1] >= 4):
            stops.append(max_scroll)
        else:
            stops[-1] = max_scroll
        return stops, max_scroll

    def _cancel_smooth_scroll(self) -> None:
        self._smooth_target_y = None
        aid = self._smooth_after_id
        if aid is not None:
            try:
                self._parent_canvas.after_cancel(aid)
            except Exception:
                pass
            self._smooth_after_id = None

    def _smooth_scroll_step(self) -> None:
        _advance_smooth_scroll(self, self._parent_canvas)


class Option(ctk.CTkOptionMenu):
    """Option menu with two-tone button shade, optional icons, and a 1 px bordered popup list."""

    def __init__(self, master, values, command=None, width: int = 110):
        self._popup = None
        self._popup_ctrl: Optional[_PopupScrollController] = None
        self._focus_watch_id = None
        self._popup_was_fg = False
        self._picking = False
        self._icons: dict[str, Image.Image] = {}
        self._show_icons: bool = False
        self._btn_icon_photo = None
        super().__init__(
            master,
            values=list(values),
            command=command,
            width=width,
            height=theme.HEIGHT.control,
            dynamic_resizing=False,
            fg_color=theme.PRIMARY.bg,
            button_color=theme.PRIMARY.arrow_bg,
            button_hover_color=theme.PRIMARY.arrow_hover,
            corner_radius=max(0, theme.RADIUS.option),
        )
        self.fit_radius()

    def fit_radius(self) -> None:
        self.configure(corner_radius=max(0, theme.RADIUS.option))

    def set_icons(self, icons_map: dict[str, Image.Image], show: bool = True) -> None:
        """Attach optional PIL icons (keyed by item label) shown in both button and popup list."""
        self._icons = dict(icons_map or {})
        self._show_icons = bool(show)
        self._refresh_btn_icon()

    def _refresh_btn_icon(self) -> None:
        lbl = getattr(self, "_text_label", None)
        if lbl is None:
            return
        try:
            if not lbl.winfo_exists():
                return
        except tk.TclError:
            return
        if not self._show_icons:
            self._btn_icon_photo = None
            lbl.configure(image="", compound="none", anchor="center")
            return
        im = self._icons.get(self._current_value)
        if im is None:
            self._btn_icon_photo = None
            lbl.configure(image="", compound="none", anchor="w")
            return
        from PIL import ImageTk
        scale = ctk.ScalingTracker.get_widget_scaling(self) or 1.0
        icon_px = max(14, round(18 * scale))
        gap_px = max(5, round(7 * scale))
        im_resized = im if im.size == (icon_px, icon_px) else im.resize((icon_px, icon_px), RESAMPLE)
        padded = Image.new("RGBA", (icon_px + gap_px, icon_px), (0, 0, 0, 0))
        padded.paste(im_resized.convert("RGBA"), (0, 0), im_resized.convert("RGBA"))
        self._btn_icon_photo = ImageTk.PhotoImage(padded, master=lbl)
        lbl.configure(image=self._btn_icon_photo, compound="left", anchor="w")

    def set(self, value: str) -> None:
        super().set(value)
        self._refresh_btn_icon()

    def _dropdown_callback(self, value: str):
        super()._dropdown_callback(value)
        self._refresh_btn_icon()

    def _set_scaling(self, *args, **kwargs):
        super()._set_scaling(*args, **kwargs)
        self._refresh_btn_icon()

    def _on_enter(self, event=0):
        super()._on_enter(event)
        if self._hover is True and self._state == tk.NORMAL and len(self._values) > 0:
            hover_left = self._apply_appearance_mode(theme.PRIMARY.hover)
            self._canvas.itemconfig("inner_parts_left", outline=hover_left, fill=hover_left)
            self._text_label.configure(bg=hover_left)

    def _on_leave(self, event=0):
        super()._on_leave(event)
        norm_left = self._apply_appearance_mode(self._fg_color)
        self._canvas.itemconfig("inner_parts_left", outline=norm_left, fill=norm_left)
        self._text_label.configure(bg=norm_left)

    def _clicked(self, event=0):
        if self._state == tk.DISABLED or not self._values:
            return
        if self._popup is not None:
            self.close_popup(restore_focus=True)
        else:
            self._open_popup()

    def _open_popup(self) -> None:
        global _OPEN_POPUP
        close_open_popup(restore_focus=False)
        menu = self._dropdown_menu
        bg, hover, fg = menu.cget("fg_color"), menu.cget("hover_color"), menu.cget("text_color")
        bg_hex = self._apply_appearance_mode(bg)
        hover_hex = self._apply_appearance_mode(hover)
        fg_hex = self._apply_appearance_mode(fg)

        top = self.winfo_toplevel()
        pop = tk.Toplevel(top)
        pop.withdraw()
        pop.overrideredirect(True)
        try:
            pop.transient(top)
            if bool(int(top.attributes("-topmost") or 0)):
                pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        pop.configure(bg=self._apply_appearance_mode(theme.SURFACE.popup_border))
        frame = tk.Frame(pop, bg=bg_hex, bd=0, highlightthickness=0)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        scale = ctk.ScalingTracker.get_widget_scaling(self) or 1.0
        icon_sz = max(14, round(18 * scale)) if self._show_icons else 0
        need = round((max((len(v) for v in self._values), default=4) * 8 + 32) * scale) + (icon_sz + 10 if icon_sz else 0)
        font = self._apply_font_scaling(ctk.CTkFont(size=theme.FONT.base))
        rad = 0 if theme.RADIUS.pop_row <= 0 else round(theme.RADIUS.pop_row * scale)
        row_h = round(26 * scale)
        row_step = row_h + 1

        ml, mt, mr, mb = _monitor_work_area(self.winfo_toplevel())
        max_avail_h = max(row_h * 4, int((mb - mt) * 0.60))
        max_visible = min(12, max(4, (max_avail_h - 6) // row_step))
        scrollable = len(self._values) > max_visible
        last = len(self._values) - 1

        if not scrollable:
            rows_parent = frame
            ctrl = None
            cv = None
        else:
            frame.grid_columnconfigure(0, weight=1)
            frame.grid_rowconfigure(0, weight=1)
            view_h = max_visible * row_step + 3
            content_h = len(self._values) * row_step + 3
            cv = tk.Canvas(
                frame, height=view_h, width=need, bg=bg_hex,
                highlightthickness=0, bd=0, yscrollincrement=1,
            )
            cv.grid(row=0, column=0, sticky="nsew")
            sb = ctk.CTkScrollbar(
                frame, orientation="vertical", width=18, border_spacing=6,
                fg_color=bg_hex, command=cv.yview,
            )
            sb.grid(row=0, column=1, sticky="ns", padx=(0, 2), pady=2)
            ctrl = _PopupScrollController(cv, row_step, content_h)
            sb._owner_scrollable = ctrl
            cv.configure(yscrollcommand=sb.set, scrollregion=(0, 0, need, content_h))
            rows_parent = tk.Frame(cv, bg=bg_hex, bd=0, highlightthickness=0)
            win_id = cv.create_window((0, 0), window=rows_parent, anchor="nw")
            cv.bind("<Configure>", lambda e, c=cv, wid=win_id: c.itemconfigure(wid, width=e.width), add="+")

        rows = []
        for i, v in enumerate(self._values):
            row = PopRow(
                rows_parent, v, bg_hex, hover_hex, fg_hex,
                v == self._current_value, lambda val=v: self._pick(val),
                font, need, row_h, rad,
                icon_img=self._icons.get(v) if icon_sz else None,
                icon_size=icon_sz,
            )
            row.pack(fill="x", pady=(2 if i == 0 else 0, 2 if i == last else 1))
            rows.append(row)

        if scrollable and ctrl is not None and cv is not None:
            self._popup_ctrl = ctrl

            def _wheel(e, c=ctrl, canv=cv):
                _handle_snap_wheel(c, canv, e)
                return "break"

            for target in (pop, cv, rows_parent, *rows):
                target.bind("<MouseWheel>", _wheel, add="+")
                target.bind("<Button-4>", _wheel, add="+")
                target.bind("<Button-5>", _wheel, add="+")
            pop.bind("<Up>", lambda _e, c=ctrl, canv=cv: _handle_snap_wheel(c, canv, type("_K", (), {"delta": 120, "num": None})()))
            pop.bind("<Down>", lambda _e, c=ctrl, canv=cv: _handle_snap_wheel(c, canv, type("_K", (), {"delta": -120, "num": None})()))

        pop.update_idletasks()
        w = max(self.winfo_width(), pop.winfo_reqwidth())
        h = (max_visible * row_step + 5) if scrollable else pop.winfo_reqheight()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        if y + h > mb - 8:
            y = max(mt, self.winfo_rooty() - h - 2)
        if IS_WIN:
            x = max(ml, min(x, mr - w - 4))
        else:
            sw = pop.winfo_screenwidth()
            if 0 <= x < sw:
                x = max(0, min(x, sw - w - 4))
        pop.geometry(f"{w}x{h}+{x}+{y}")

        if scrollable and cv is not None and self._current_value in self._values:
            sel_idx = self._values.index(self._current_value)
            if sel_idx >= max_visible:
                max_scroll = max(1, (len(self._values) * row_step + 3) - (max_visible * row_step + 3))
                target_y = min(max_scroll, max(0, (sel_idx - max_visible // 2) * row_step))
                cv.yview_moveto(target_y / (len(self._values) * row_step + 3))

        pop.bind("<Escape>", lambda e: self.close_popup(restore_focus=True))
        pop.bind("<FocusOut>", lambda e: self.after(80, self._check_focus))
        self._popup = pop
        _OPEN_POPUP = self
        pop.deiconify()
        pop.lift()
        try:
            pop.focus_force()
        except tk.TclError:
            pass
        self._popup_was_fg = _app_is_foreground()
        try:
            self._focus_watch_id = self.after(120, self._watch_popup_focus)
        except tk.TclError:
            self._focus_watch_id = None

    def _watch_popup_focus(self) -> None:
        self._focus_watch_id = None
        pop = self._popup
        if pop is None:
            return
        try:
            if not pop.winfo_exists():
                self.close_popup(restore_focus=False)
                return
        except tk.TclError:
            self.close_popup(restore_focus=False)
            return
        if IS_WIN:
            is_fg = _app_is_foreground()
            if is_fg:
                self._popup_was_fg = True
            elif self._popup_was_fg:
                self.close_popup(restore_focus=False)
                return
        else:
            try:
                if pop.focus_displayof() is None and self.winfo_toplevel().focus_displayof() is None:
                    self.close_popup(restore_focus=False)
                    return
            except (tk.TclError, KeyError):
                self.close_popup(restore_focus=False)
                return
        try:
            self._focus_watch_id = self.after(120, self._watch_popup_focus)
        except tk.TclError:
            self._focus_watch_id = None

    def _check_focus(self) -> None:
        pop = self._popup
        if pop is None:
            return
        if IS_WIN and not _app_is_foreground():
            self.close_popup(restore_focus=False)
            return
        try:
            focused = pop.focus_displayof()
        except (tk.TclError, KeyError):
            focused = None
        if focused is None:
            self.close_popup(restore_focus=False)

    def _pick(self, value: str) -> None:
        if self._picking:
            return
        self._picking = True
        self.after(130, lambda: self._finish_pick(value))

    def _finish_pick(self, value: str) -> None:
        self._picking = False
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.close_popup(restore_focus=True)
        self._dropdown_callback(value)

    def close_popup(self, restore_focus: bool = True) -> None:
        global _OPEN_POPUP
        fid, self._focus_watch_id = self._focus_watch_id, None
        was_fg = self._popup_was_fg
        self._popup_was_fg = False
        if fid is not None:
            try:
                self.after_cancel(fid)
            except Exception:
                pass
        ctrl, self._popup_ctrl = self._popup_ctrl, None
        if ctrl is not None:
            ctrl._cancel_smooth_scroll()
        pop, self._popup = self._popup, None
        if _OPEN_POPUP is self:
            _OPEN_POPUP = None
        if pop is not None:
            try:
                pop.destroy()
            except tk.TclError:
                pass
            if restore_focus and not (IS_WIN and was_fg and not _app_is_foreground()):
                try:
                    top = self.winfo_toplevel()
                    if top.winfo_exists() and not getattr(top, "_closing", False) and top.winfo_ismapped():
                        top.focus_force()
                except tk.TclError:
                    pass

    def destroy(self):
        self.close_popup(restore_focus=False)
        super().destroy()


def make_option(master, values, command, width: int = 110) -> Option:
    return Option(master, values, command, width)


# --------------------------------------------------------------------------
# Card & Dialog & Stepper
# --------------------------------------------------------------------------
class Card(ctk.CTkFrame):
    """Standard themed container card."""

    def __init__(self, master, **kwargs):
        kwargs.setdefault("corner_radius", theme.RADIUS.card)
        kwargs.setdefault("fg_color", theme.SURFACE.card)
        super().__init__(master, **kwargs)


class Dialog(ctk.CTkToplevel):
    """Small non-blocking message / confirm dialog that follows the app theme."""

    def __init__(self, app, title, message, buttons, cancel_value=None, callback=None):
        close_open_popup(restore_focus=False)
        super().__init__(app)
        self.withdraw()
        self._app = app
        self._cb, self._cancel, self._done = callback, cancel_value, False
        self.title(title)
        self.resizable(False, False)
        try:
            self.transient(app)
        except tk.TclError:
            pass
        ctk.CTkLabel(
            self, text=message, wraplength=310, justify="left", anchor="w",
            font=ctk.CTkFont(size=theme.FONT.base),
        ).pack(padx=20, pady=(20, 14), anchor="w")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(padx=18, pady=(0, 18), anchor="e")
        for text, value, kind in buttons:
            ctk.CTkButton(
                row, text=text, width=92, height=theme.HEIGHT.action_btn,
                command=lambda v=value: self._close(v),
                **theme.BTN_STYLES[kind],
            ).pack(side="left", padx=4)
        self.protocol("WM_DELETE_WINDOW", lambda: self._close(self._cancel))
        self.bind("<Escape>", lambda e: self._close(self._cancel))
        if buttons:
            primary_val = buttons[0][1]
            self.bind("<Return>", lambda e: self._close(primary_val))
        app._active_dialog = self
        app.style_window(self, min_w=340)

    def _close(self, value):
        if self._done:
            return
        self._done = True
        app = self._app
        if getattr(app, "_active_dialog", None) is self:
            app._active_dialog = None
        try:
            self.destroy()
        except tk.TclError:
            pass
        try:
            if (
                app is not None
                and app.winfo_exists()
                and not getattr(app, "_closing", False)
                and app.winfo_ismapped()
                and (not IS_WIN or _app_is_foreground())
            ):
                app.focus_force()
        except tk.TclError:
            pass
        if self._cb:
            self._cb(value)


class Stepper(ctk.CTkFrame):
    """[-] [ 12 ] [+] integer input bound to a tk.IntVar."""

    def __init__(
        self, master, variable: tk.IntVar, minimum: int, maximum: int,
        wrap: bool = False, step: int = 1, on_change=None,
    ):
        super().__init__(master, fg_color="transparent")
        self.var, self.min, self.max = variable, minimum, maximum
        self.wrap, self.step, self.on_change = wrap, step, on_change
        self._enabled = True
        self._guard = False
        self._text = tk.StringVar(value=f"{variable.get():02d}")

        btn = dict(
            width=34, height=36, corner_radius=theme.RADIUS.btn,
            fg_color=theme.NEUTRAL.bg, hover_color=theme.NEUTRAL.hover,
            text_color=theme.NEUTRAL.text, text_color_disabled=theme.NEUTRAL.text_disabled,
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.minus = ctk.CTkButton(self, text="−", command=lambda: self.bump(-self.step), **btn)
        self.plus = ctk.CTkButton(self, text="+", command=lambda: self.bump(self.step), **btn)
        self.entry = ctk.CTkEntry(
            self, textvariable=self._text, width=52, height=36,
            justify="center", corner_radius=theme.RADIUS.entry,
            font=ctk.CTkFont(size=19, weight="bold"),
        )
        self.minus.grid(row=0, column=0, padx=(0, 4))
        self.entry.grid(row=0, column=1)
        self.plus.grid(row=0, column=2, padx=(4, 0))

        self._text.trace_add("write", self._filter)
        self.entry.bind("<Return>", lambda e: self._commit_and_unfocus())
        self.entry.bind("<FocusOut>", lambda e: self._commit())
        self.entry.bind("<Up>", lambda e: self.bump(self.step))
        self.entry.bind("<Down>", lambda e: self.bump(-self.step))
        self.entry.bind("<MouseWheel>", lambda e: self.bump(self.step if e.delta > 0 else -self.step))
        self.entry.bind("<Button-4>", lambda e: self.bump(self.step))
        self.entry.bind("<Button-5>", lambda e: self.bump(-self.step))
        self.entry.bind("<FocusIn>", lambda e: self.entry.after(10, self._select_all))

    def _commit_and_unfocus(self) -> None:
        self._commit()
        try:
            self.winfo_toplevel().focus_set()
        except Exception:
            pass

    def _select_all(self):
        try:
            self.entry.select_range(0, "end")
        except Exception:
            pass

    def _filter(self, *_):
        if self._guard:
            return
        txt = self._text.get()
        clean = "".join(c for c in txt if c.isdigit())[:3]
        if clean != txt:
            self._guard = True
            self._text.set(clean)
            self._guard = False

    def _set_text(self, v: int):
        self._guard = True
        self._text.set(f"{v:02d}")
        self._guard = False

    def peek(self) -> int:
        try:
            v = int(self._text.get())
        except ValueError:
            v = self.var.get()
        return max(self.min, min(self.max, v))

    def _apply(self, v: int, notify: bool) -> int:
        changed = v != self.var.get()
        self.var.set(v)
        self._set_text(v)
        if changed and notify and self.on_change:
            self.on_change()
        return v

    def _commit(self) -> int:
        return self._apply(self.peek(), notify=True)

    def get(self) -> int:
        return self._commit()

    def set(self, v: int) -> None:
        self._apply(max(self.min, min(self.max, int(v))), notify=False)

    def bump(self, delta: int) -> None:
        if not self._enabled:
            return
        v = self.peek() + delta
        if self.wrap:
            v = (v - self.min) % (self.max - self.min + 1) + self.min
        else:
            v = max(self.min, min(self.max, v))
        self._apply(v, notify=True)

    def set_enabled(self, flag: bool) -> None:
        self._enabled = flag
        state = "normal" if flag else "disabled"
        for w in (self.minus, self.plus, self.entry):
            w.configure(state=state)


# --------------------------------------------------------------------------
# BaseApp - Shared Window Frame for All PyCraftApps
# --------------------------------------------------------------------------
class BaseApp(ctk.CTk):
    """Base window class providing unified localization, theming, scaling,
    navigation shell/pages, window geometry management, settings UI, brand logo footer,
    DWM titlebar sync, and cross-platform icon handling.
    """

    TICK_MS = 100
    CONFIGURE_DEBOUNCE_MS = 40

    def __init__(self, settings: dict, app_meta: dict, icon_path: Optional[str] = None):
        super().__init__()
        self.s = settings
        self.meta = app_meta
        self.app_id = app_meta["id"]
        self.app_name = app_meta["name"]
        self.app_version = app_meta["version"]

        self.base_w = int(app_meta.get("base_w", 0))
        self.base_h = int(app_meta.get("base_h", 0))
        self.min_w = int(app_meta.get("min_w", 300))
        self.min_h = int(app_meta.get("min_h", 240))

        self.lang = settings["language"]
        self.ui_pct = settings["ui_scale"]
        self.ui_factor = self.ui_pct / 100

        self.title(self.app_name)
        self.icon_path = icon_path
        self._tk_icon_photo = None
        self._set_icon(self)
        self._sync_titlebar(self)

        self.cmdq: queue.Queue = queue.Queue()
        self._closing = False
        self._page = 0
        self.pages: list[ctk.CTkFrame] = []
        self._nav_values: list[str] = []
        self.nav: Optional[Segmented] = None
        self.shell = None
        self._cfg_job = None
        self._last_size = (0, 0)
        self._last_pos = None
        self._applied_resizable: Optional[bool] = None
        self._settings_desc_labels: list = []
        self._logo_img = None
        self._active_dialog = None

        self.v_theme = tk.StringVar(value=settings["theme"])
        self.v_resizable = tk.BooleanVar(value=settings["resizable"])
        self.v_scale = tk.IntVar(value=settings["ui_scale"])
        self.bind("<Configure>", self._on_win_move_or_resize, add="+")
        self.bind("<Button-1>", self._on_any_click, add="+")
        self.bind("<FocusOut>", self._on_win_focus_out, add="+")
        self.bind("<Unmap>", lambda _e: close_open_popup(restore_focus=False), add="+")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_win_focus_out(self, e) -> None:
        if e.widget is self and _OPEN_POPUP is not None:
            try:
                self.after(40, lambda: _OPEN_POPUP is not None and _OPEN_POPUP._check_focus())
            except tk.TclError:
                pass

    # ---- translation & logging helpers ------------------------------------
    def _t(self, key: str, **kw) -> str:
        return t(key, lang=self.lang, app_name=self.app_name, **kw)

    def report_callback_exception(self, exc, val, tb):
        log(self.app_name, "ERROR in Tk callback:\n" + "".join(traceback.format_exception(exc, val, tb)))

    def _win_scale(self) -> float:
        try:
            return self._get_window_scaling()
        except Exception:
            return 1.0

    def _sync_titlebar(self, win=None) -> None:
        target = win or self
        apply_titlebar_theme(target)
        for ms in (30, 180):
            try:
                target.after(ms, lambda w=target: apply_titlebar_theme(w))
            except Exception:
                pass

    def _windows_set_titlebar_color(self, color_mode: str) -> None:
        if not IS_WIN:
            return
        if not getattr(self, "_window_exists", False):
            try:
                tk.Tk.withdraw(self)
            except Exception:
                pass
        apply_titlebar_theme(self)

    def _set_appearance_mode(self, mode_string: str) -> None:
        super()._set_appearance_mode(mode_string)
        self._sync_titlebar(self)
        if IS_WIN and self.icon_path:
            apply_window_icons(self, self.icon_path)
            self.after(60, lambda: self.winfo_exists() and apply_window_icons(self, self.icon_path))
        self.after(20, self._resync_widgets)

    def _set_icon(self, win) -> None:
        if not self.icon_path:
            return
        if not IS_WIN:
            try:
                from PIL import ImageTk
                if self._tk_icon_photo is None and os.path.isfile(self.icon_path):
                    pil_ico = Image.open(self.icon_path).convert("RGBA")
                    self._tk_icon_photo = ImageTk.PhotoImage(pil_ico, master=self)
                if self._tk_icon_photo is not None:
                    win.iconphoto(win is self, self._tk_icon_photo)
            except Exception:
                pass
            return

        def basic():
            try:
                win.iconbitmap(self.icon_path)
                if win is self:
                    win.iconbitmap(default=self.icon_path)
            except Exception:
                pass

        def sharp():
            try:
                if win.winfo_exists():
                    apply_window_icons(win, self.icon_path)
            except tk.TclError:
                pass

        basic()
        for ms in (60, 350, 900):
            win.after(ms, sharp)

    def style_window(self, win, min_w: float = 0) -> None:
        fit_and_center(win, min_w * self.ui_factor)
        self._set_icon(win)
        self._sync_titlebar(win)
        try:
            win.deiconify()
            win.lift()
            win.focus_force()
        except tk.TclError:
            pass

    @staticmethod
    def _set_label(label, text: str) -> None:
        if label.cget("text") != text:
            label.configure(text=text)

    def _focus_active_dialog(self) -> bool:
        dlg = getattr(self, "_active_dialog", None)
        if dlg is not None:
            try:
                if dlg.winfo_exists():
                    dlg.deiconify()
                    dlg.lift()
                    dlg.focus_force()
                    return True
            except tk.TclError:
                pass
            self._active_dialog = None
        return False

    def _message(self, text: str, title_key: str = "err_title") -> None:
        if self._focus_active_dialog():
            return
        Dialog(self, self._t(title_key), text, [(self._t("ok"), True, "primary")])

    def _on_win_move_or_resize(self, e) -> None:
        if e.widget is not self:
            return
        pos = (e.x, e.y, e.width, e.height)
        if self._last_pos is not None and pos != self._last_pos:
            close_open_popup(restore_focus=False)
        self._last_pos = pos
        size = (e.width, e.height)
        if size == self._last_size:
            return
        self._last_size = size
        self._cancel_cfg_job()
        self._cfg_job = self.after(self.CONFIGURE_DEBOUNCE_MS, self._run_dynamic)

    def _cancel_cfg_job(self) -> None:
        if self._cfg_job is not None:
            try:
                self.after_cancel(self._cfg_job)
            except Exception:
                pass
            self._cfg_job = None

    def _run_dynamic(self) -> None:
        self._cfg_job = None
        if not self._closing and self.shell is not None:
            self._sync_settings_desc_wrap()
            self._apply_dynamic()

    def _sync_settings_desc_wrap(self) -> None:
        if not self._settings_desc_labels:
            return
        sc = self._win_scale() * self.ui_factor
        w = self.winfo_width()
        if w < 300:
            w = round((self.base_w or 390) * self.ui_factor * self._win_scale())
        wl = max(170, int(w / sc) - 165)
        for lbl in list(self._settings_desc_labels):
            try:
                if lbl.winfo_exists():
                    lbl.configure(wraplength=wl)
            except tk.TclError:
                pass

    def _on_any_click(self, e) -> None:
        closed_popup = False
        opt = _OPEN_POPUP
        if opt is not None:
            w, p = str(e.widget), str(opt)
            if w != p and not w.startswith(p + "."):
                opt.close_popup(restore_focus=True)
                closed_popup = True
        try:
            if (
                isinstance(e.widget, (tk.Entry, tk.Text))
                and str(e.widget.cget("state")) != "disabled"
                and (closed_popup or (self.focus_get() is None and (not IS_WIN or _app_is_foreground())))
            ):
                e.widget.focus_force()
        except tk.TclError:
            pass

    def _create_shell_pages(self, nav_labels: list[str]) -> list[ctk.CTkFrame]:
        """Build the padded root shell, top navigation bar, and empty tab frames."""
        close_open_popup(restore_focus=False)
        self._settings_desc_labels = []
        if self.shell is not None:
            self.shell.destroy()
        self.shell = ctk.CTkFrame(self, fg_color="transparent")
        self.shell.pack(fill="both", expand=True, padx=12, pady=12)

        self._nav_values = list(nav_labels)
        self.nav = Segmented(self.shell, self._nav_values, command=self._on_nav, height=theme.HEIGHT.nav)
        self.nav.pack(fill="x", pady=(0, 12))
        self.pages = [ctk.CTkFrame(self.shell, fg_color="transparent") for _ in self._nav_values]
        return self.pages

    def _sync_page_scrollables(self, page) -> None:
        if self._closing or page is None:
            return
        try:
            if not self.winfo_ismapped():
                return
            scrollables = [
                w for w in self._walk_widgets(page)
                if hasattr(w, "_sync_width") and hasattr(w, "_parent_canvas")
            ]
            if not scrollables:
                return
            self.update_idletasks()
            for sf in scrollables:
                if sf.winfo_exists():
                    sf._sync_width()
                    if hasattr(sf, "_update_scrollregion"):
                        sf._update_scrollregion()
        except tk.TclError:
            pass

    def _show_page(self, idx: int) -> None:
        self._page = idx
        for p in self.pages:
            p.pack_forget()
        if 0 <= idx < len(self.pages):
            self.pages[idx].pack(fill="both", expand=True)
            self._sync_page_scrollables(self.pages[idx])

    def _on_nav(self, label: str) -> None:
        if label in self._nav_values:
            idx = self._nav_values.index(label)
            if idx != self._page:
                try:
                    if self.focus_displayof() is not None:
                        self.focus_set()
                except (tk.TclError, KeyError):
                    pass
            self._show_page(idx)
            self.after(60, self._resync_widgets)

    def _apply_window_geometry(
        self,
        w: int,
        h: int,
        min_w: int,
        min_h: int,
        max_w: int = 10000,
        max_h: int = 10000,
        center: bool = False,
    ) -> None:
        """Apply geometry, resizable bounds, DWM titlebar sync, and widget redraws."""
        s = self._win_scale()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        ml, mt, mr, mb = _monitor_work_area(self)
        pw, ph = round(w * s), round(h * s)
        if center:
            x = ml + max(0, (mr - ml - pw) // 2)
            y = mt + max(0, (mb - mt - ph) // 3)
        elif IS_WIN:
            x = min(max(ml, self.winfo_x()), max(ml, mr - pw))
            y = min(max(mt, self.winfo_y()), max(mt, mb - ph))
        else:
            cx, cy = self.winfo_x(), self.winfo_y()
            if 0 <= cx < sw and 0 <= cy < sh:
                x = min(max(0, cx), max(0, sw - pw))
                y = min(max(0, cy), max(0, sh - ph - int(60 * s)))
            else:
                x, y = cx, cy
        want_resizable = bool(self.v_resizable.get())
        if want_resizable:
            self.minsize(min_w, min_h)
            self.maxsize(max_w, max_h)
        else:
            self.minsize(1, 1)
            self.maxsize(10000, 10000)
        if want_resizable != self._applied_resizable:
            self._applied_resizable = want_resizable
            tk.Tk.resizable(self, want_resizable, want_resizable)
            self._set_icon(self)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self._last_size = (0, 0)
        self._sync_titlebar(self)
        self.after(30, self._run_dynamic)
        self.after(250, self._resync_widgets)
        self.after(1200, self._resync_widgets)

    def _walk_widgets(self, root=None):
        root = root or self.shell
        if root is None:
            return
        yield root
        for c in root.winfo_children():
            yield from self._walk_widgets(c)

    def _resync_widgets(self) -> None:
        """Re-read the real size of every visible CustomTkinter widget and redraw it."""
        if self._closing or self.shell is None:
            return
        try:
            self.update_idletasks()
            for w in self._walk_widgets(self.shell):
                try:
                    if hasattr(w, "_sync_width") and hasattr(w, "_parent_canvas") and w._parent_canvas.winfo_ismapped():
                        w._sync_width()
                except Exception:
                    pass
            for w in self._walk_widgets(self.shell):
                try:
                    if (
                        hasattr(w, "_reverse_widget_scaling")
                        and hasattr(w, "_current_width")
                        and hasattr(w, "_draw")
                        and w.winfo_ismapped()
                    ):
                        w._current_width = w._reverse_widget_scaling(w.winfo_width())
                        w._current_height = w._reverse_widget_scaling(w.winfo_height())
                        w._draw()
                except Exception:
                    pass
        except tk.TclError:
            pass

    # ---- shared settings builder ------------------------------------------
    def settings_row(self, page, text: str, desc: str = "", pady: int = 5) -> ctk.CTkFrame:
        """Create a unified two-column settings row with optional 1-sentence muted description."""
        r = ctk.CTkFrame(page, fg_color="transparent")
        r.pack(fill="x", pady=pady)
        left = ctk.CTkFrame(r, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkLabel(left, text=text, height=0, anchor="w").pack(anchor="w")
        if desc:
            sub = ctk.CTkLabel(
                left, text=desc, text_color=theme.TEXT.muted,
                font=ctk.CTkFont(size=max(10, theme.FONT.base - 1)),
                height=0, anchor="w", justify="left", wraplength=225,
            )
            sub.pack(anchor="w", pady=(2, 0))
            self._settings_desc_labels.append(sub)
        return r

    def settings_switch_row(
        self, page, text: str, variable: tk.BooleanVar, command, desc: str = "",
    ) -> ctk.CTkSwitch:
        """Create a unified two-column settings row with label on the left and switch centered under 110px dropdowns."""
        r = self.settings_row(page, text, desc=desc)
        sw = ctk.CTkSwitch(
            r, text="", width=36, switch_width=36, switch_height=18,
            variable=variable, command=command,
        )
        sw.grid_columnconfigure(1, minsize=0)
        if getattr(sw, "_text_label", None) is not None:
            sw._text_label.grid_forget()
        sw.pack(side="right", anchor="n", padx=(0, (110 - 36) // 2), pady=(1, 0))
        return sw

    def build_common_settings(
        self,
        page,
        extra_builder: Optional[Callable[[ctk.CTkFrame], None]] = None,
    ) -> None:
        """Populate the shared Settings tab (Language, Theme, UI Scale, app extras, single Logo & Version)."""
        r = self.settings_row(page, self._t("language"), desc=self._t("desc_language"))
        self.opt_lang = make_option(r, list(LANGS.values()), self._on_language)
        self.opt_lang.pack(side="right", anchor="n")
        self.opt_lang.set(LANGS[self.lang])

        r = self.settings_row(page, self._t("theme"), desc=self._t("desc_theme"))
        self._theme_labels = [self._t("theme_" + k) for k in THEMES]
        self.opt_theme = make_option(r, self._theme_labels, self._on_theme)
        self.opt_theme.pack(side="right", anchor="n")
        self.opt_theme.set(self._theme_labels[THEMES.index(self.v_theme.get())])

        r = self.settings_row(page, self._t("ui_scale"), desc=self._t("desc_ui_scale"))
        scale_col = ctk.CTkFrame(r, fg_color="transparent")
        scale_col.pack(side="right", anchor="n")
        n_steps = (theme.SCALE.max - theme.SCALE.min) // theme.SCALE.step
        self.slider = ctk.CTkSlider(
            scale_col, from_=theme.SCALE.min, to=theme.SCALE.max, number_of_steps=n_steps,
            width=110, command=self._on_scale_slide,
        )
        self.slider.pack(pady=(2, 1))
        self.slider.set(self.v_scale.get())
        self.slider.bind("<ButtonRelease-1>", lambda e: self.after(30, self._apply_scale))
        self.lbl_scale = ctk.CTkLabel(scale_col, text=f"{self.v_scale.get()}%", width=110, height=0, anchor="center")
        self.lbl_scale.pack()

        if extra_builder is not None:
            extra_builder(page)
        else:
            self.settings_switch_row(
                page, self._t("resizable"), self.v_resizable, self._on_resizable,
                desc=self._t("desc_resizable"),
            )

        # Footer: single PyCraftApps brand logo + app version + PyCraftApps Core version
        footer = ctk.CTkFrame(page, fg_color="transparent")
        footer.pack(side="bottom", pady=(12, 0))

        logo_path = resolve_brand_logo()
        if logo_path:
            try:
                pil_logo = _load_brand_logo_image(logo_path)
                max_h = 38
                ratio = max_h / max(1, pil_logo.height)
                lw = max(1, round(pil_logo.width * ratio))
                self._logo_img = ctk.CTkImage(light_image=pil_logo, dark_image=pil_logo, size=(lw, max_h))
                ctk.CTkLabel(footer, text="", image=self._logo_img).pack(pady=(0, 4))
            except Exception:
                pass

        ver_text = f"{self._t('version', v=self.app_version)}  ·  Core {__version__}"
        ctk.CTkLabel(
            footer,
            text=ver_text,
            text_color=theme.TEXT.muted,
        ).pack()
        self._sync_settings_desc_wrap()

    # ---- common settings callbacks ----------------------------------------
    def _on_language(self, label: str) -> None:
        lang = [k for k, v in LANGS.items() if v == label][0]
        if lang == self.lang:
            return
        self.lang = lang
        self._save()
        self.after(30, self._rebuild_ui)

    def _on_theme(self, label: str) -> None:
        key = THEMES[self._theme_labels.index(label)]
        self.v_theme.set(key)
        ctk.set_appearance_mode(key)
        self._sync_titlebar(self)
        self._save()

    def _on_resizable(self) -> None:
        self._save()
        self._relayout()

    def _on_scale_slide(self, value: float) -> None:
        pct = scale_pct(value)
        self.v_scale.set(pct)
        self._set_label(self.lbl_scale, f"{pct}%")

    def _apply_scale(self) -> None:
        pct = self.v_scale.get()
        if pct == self.ui_pct:
            return
        self.ui_pct = pct
        self.ui_factor = pct / 100
        ctk.set_widget_scaling(self.ui_factor)
        try:
            for w in self._walk_widgets(self.shell):
                if hasattr(w, "fit_radius") and callable(w.fit_radius):
                    w.fit_radius()
        except tk.TclError:
            pass
        self._save()
        self.after(30, self._relayout)
        self.after(120, self._run_dynamic)

    def _save_base(self) -> None:
        self.s.update({
            "language": self.lang,
            "theme": self.v_theme.get(),
            "ui_scale": self.ui_pct,
            "resizable": bool(self.v_resizable.get()),
        })

    # ---- hooks implemented or overridden by subclasses ---------------------
    def _build_ui(self) -> None:
        raise NotImplementedError

    def _save(self) -> None:
        self._save_base()
        save_settings(self.app_name, self.s)

    def _rebuild_ui(self) -> None:
        had_fg = _app_is_foreground()
        try:
            had_focus = self.focus_displayof() is not None
        except (tk.TclError, KeyError):
            had_focus = False
        self._build_ui()
        self._relayout()
        if had_focus and not self._closing and self.winfo_ismapped():
            if not (IS_WIN and had_fg and not _app_is_foreground()):
                try:
                    self.focus_force()
                except tk.TclError:
                    pass

    def _relayout(self, center: bool = False) -> None:
        s = self._win_scale()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        f = self.ui_factor
        w = max(300, min(round(self.base_w * f), int((sw - 20) / s)))
        h = max(300, min(round(self.base_h * f), int((sh - 90) / s)))
        mw, mh = min(round(self.min_w * f), w), min(round(self.min_h * f), h)
        self._apply_window_geometry(w, h, mw, mh, center=center)

    def _apply_dynamic(self) -> None:
        pass

    def _on_close(self) -> None:
        self._closing = True
        close_open_popup(restore_focus=False)
        self._cancel_cfg_job()
        try:
            self._save()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            try:
                self.tk.call("destroy", ".")
            except Exception:
                pass
        try:
            self.quit()
        except Exception:
            pass


# --------------------------------------------------------------------------
# Unified Application Entrypoint
# --------------------------------------------------------------------------
def run_app(
    app_cls,
    app_meta: dict,
    sanitize_fn: Callable[[dict], dict],
    app_dir: Optional[str] = None,
    fallback_icon_drawer: Optional[Callable] = None,
) -> None:
    """Standard bootstrapper for every PyCraftApps executable / script."""
    app_id = app_meta["id"]
    app_name = app_meta["name"]
    custom_ico = app_meta.get("icon", "icon.ico")
    mutex_name = app_meta.get("mutex_name")

    if "--make-icon" in sys.argv:
        if fallback_icon_drawer is None:
            print("No fallback icon drawer defined for", app_name)
            return
        out = os.path.join(app_dir or os.getcwd(), f"{app_name}.ico")
        write_icon(out, fallback_icon_drawer)
        print("Icon written:", out)
        return

    settings = load_settings(app_name, sanitize_fn)
    if not acquire_single_instance(app_name, mutex_name=mutex_name):
        msg_key = "already_tray" if (IS_WIN and app_meta.get("has_tray")) else "already"
        msg = t(msg_key, lang=settings["language"], app_name=app_name)
        if IS_WIN:
            ctypes.windll.user32.MessageBoxW(None, msg, app_name, 0x40)
        else:
            try:
                from tkinter import messagebox
                r = tk.Tk()
                r.withdraw()
                messagebox.showinfo(app_name, msg, parent=r)
                r.destroy()
            except Exception:
                print(msg)
        return

    if IS_WIN:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"PyCraftApps.{app_name}")
        except Exception:
            pass

    theme.apply_theme_to_ctk()
    ctk.set_appearance_mode(settings["theme"])
    ctk.set_widget_scaling(settings["ui_scale"] / 100)

    ico_path = resolve_app_icon(
        app_id=app_id,
        app_name=app_name,
        app_dir=app_dir,
        custom_ico_name=custom_ico,
        fallback_drawer=fallback_icon_drawer,
    )

    app = app_cls(settings, app_meta, icon_path=ico_path)
    app.mainloop()
