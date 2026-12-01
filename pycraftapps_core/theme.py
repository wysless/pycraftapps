# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Central hierarchical visual theme for all PyCraftApps applications.

Modify palettes, heights, corner radii, fonts, or scaling here, then run build/rebuild_all.bat
(Windows) or python build/build_all.py (Windows/Linux) to update the entire application suite at once.
"""
from __future__ import annotations

from dataclasses import dataclass
import sys

ColorPair = tuple[str, str]


@dataclass(frozen=True)
class Fonts:
    family: str
    base: int
    title: int
    header: int
    btn_lg: int
    countdown: int
    warn_countdown: int


@dataclass(frozen=True)
class ScaleBounds:
    min: int
    max: int
    step: int


@dataclass(frozen=True)
class Heights:
    nav: int
    control: int
    action_btn: int
    hero_btn: int


@dataclass(frozen=True)
class Radii:
    card: int
    btn: int
    btn_lg: int
    row: int
    entry: int
    thumb: int
    segmented: int
    option: int
    pop_row: int


@dataclass(frozen=True)
class PrimaryPalette:
    bg: ColorPair
    hover: ColorPair
    text: ColorPair
    text_disabled: ColorPair
    arrow_bg: ColorPair
    arrow_hover: ColorPair


@dataclass(frozen=True)
class RolePalette:
    bg: ColorPair
    hover: ColorPair
    text: ColorPair
    text_disabled: ColorPair
    fg: ColorPair


@dataclass(frozen=True)
class ButtonPalette:
    bg: ColorPair
    hover: ColorPair
    text: ColorPair
    text_disabled: ColorPair


@dataclass(frozen=True)
class SurfacePalette:
    window: ColorPair
    card: ColorPair
    row: ColorPair
    row_hover: ColorPair
    thumb: ColorPair
    popup_border: ColorPair


@dataclass(frozen=True)
class TextPalette:
    primary: ColorPair
    muted: ColorPair
    disabled: ColorPair
    on_accent: ColorPair
    danger: ColorPair
    success: ColorPair
    watched: ColorPair


@dataclass(frozen=True)
class EntryStyle:
    bg: ColorPair
    border: ColorPair
    border_width: int


@dataclass(frozen=True)
class SegmentedStyle:
    bg: ColorPair
    text: ColorPair
    text_disabled: ColorPair
    selected_text: ColorPair


@dataclass(frozen=True)
class IconStyle:
    bg: ColorPair
    corner_ratio: float


# --------------------------------------------------------------------------
# Typography, Scaling, Heights & Corner Radii (100% = native 1.0x scale)
# --------------------------------------------------------------------------
FONT = Fonts(
    family="Segoe UI" if sys.platform == "win32" else "DejaVu Sans",
    base=12,
    title=13,
    header=15,
    btn_lg=16,
    countdown=42,
    warn_countdown=48,
)

SCALE = ScaleBounds(min=70, max=130, step=10)

HEIGHT = Heights(
    nav=32,          # Primary top navigation tabs
    control=28,      # Secondary segmented switches, dropdowns, entries & small buttons
    action_btn=36,   # Standard dialog & export buttons
    hero_btn=42,     # Main START / STOP / FETCH action buttons
)

# Unified 6 px corner radii across all controls & cards; set to 0 for square design
RADIUS = Radii(
    card=6,
    btn=6,
    btn_lg=6,
    row=6,
    entry=6,
    thumb=6,
    segmented=6,
    option=6,
    pop_row=6,
)

# --------------------------------------------------------------------------
# Role-Based Color Palettes: (light_mode_color, dark_mode_color) pairs
# --------------------------------------------------------------------------
PRIMARY = PrimaryPalette(
    bg=("#0078D4", "#0078D4"),
    hover=("#0062AD", "#0062AD"),
    text=("#FFFFFF", "#FFFFFF"),
    text_disabled=("#EAEFF5", "#EAEFF5"),
    arrow_bg=("#0062AD", "#0062AD"),
    arrow_hover=("#004B84", "#004B84"),
)

SUCCESS = RolePalette(
    bg=("#259A4C", "#259A4C"),
    hover=("#1D7A3C", "#1D7A3C"),
    text=("#FFFFFF", "#FFFFFF"),
    text_disabled=("#EAEFF5", "#EAEFF5"),
    fg=("#156B33", "#34D399"),
)

DANGER = RolePalette(
    bg=("#B22E2E", "#B22E2E"),
    hover=("#892323", "#892323"),
    text=("#FFFFFF", "#FFFFFF"),
    text_disabled=("#EAEFF5", "#EAEFF5"),
    fg=("#B91C1C", "#FF7B6E"),
)

SURFACE = SurfacePalette(
    window=("#F4F5F7", "gray14"),
    card=("#E6E9EF", "gray12"),
    row=("#D5DAE2", "gray19"),
    row_hover=("#C5CCD7", "gray22"),
    thumb=("#C5CCD7", "gray30"),
    popup_border=("#9CA3AF", "gray40"),
)

TEXT = TextPalette(
    primary=("#111827", "gray90"),
    muted=("#4B5563", "gray62"),
    disabled=("#6B7280", "gray52"),
    on_accent=("#FFFFFF", "#FFFFFF"),
    danger=DANGER.fg,
    success=SUCCESS.fg,
    watched=("#B80024", "#FF6680"),
)

NEUTRAL = ButtonPalette(
    bg=SURFACE.row,
    hover=SURFACE.row_hover,
    text=TEXT.primary,
    text_disabled=TEXT.disabled,
)

CARD_BTN = ButtonPalette(
    bg=("#B6BFCC", "gray28"),
    hover=("#A3AEBF", "gray32"),
    text=TEXT.primary,
    text_disabled=TEXT.disabled,
)

ENTRY = EntryStyle(
    bg=("#FFFFFF", "#2B2B2B"),
    border=("#9CA3AF", "gray32"),
    border_width=1,
)

SEGMENTED = SegmentedStyle(
    bg=SURFACE.row,
    text=("#111827", "gray92"),
    text_disabled=TEXT.disabled,
    selected_text=TEXT.on_accent,
)

ICON = IconStyle(
    bg=PRIMARY.bg,
    corner_ratio=0.225 if RADIUS.card > 0 else 0.0,
)


def _btn_style(pal) -> dict:
    return {
        "fg_color": pal.bg,
        "hover_color": pal.hover,
        "text_color": pal.text,
        "text_color_disabled": pal.text_disabled,
        "corner_radius": RADIUS.btn,
    }


BTN_STYLES = {
    "primary": _btn_style(PRIMARY),
    "success": _btn_style(SUCCESS),
    "danger": _btn_style(DANGER),
    "neutral": _btn_style(NEUTRAL),
    "card_btn": _btn_style(CARD_BTN),
}


def color_pair(c) -> list[str]:
    """Normalize a color string or (light, dark) tuple into a 2-element [light, dark] list."""
    if isinstance(c, (tuple, list)) and len(c) >= 2:
        return [str(c[0]), str(c[1])]
    return [str(c), str(c)]


def hex_to_rgba(color, alpha: int = 255) -> tuple[int, int, int, int]:
    """Convert '#RRGGBB' (or the first entry of a (light, dark) tuple) into an (R, G, B, A) tuple."""
    if isinstance(color, (tuple, list)):
        color = color[0] if color else "#3B8ED0"
    h = str(color).lstrip("#")
    if len(h) != 6:
        return (59, 142, 208, alpha)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    except ValueError:
        return (59, 142, 208, alpha)


def apply_theme_to_ctk() -> None:
    """Apply the central PyCraftApps colors, font, sizes, and corner radii to CustomTkinter's theme."""
    import customtkinter as ctk

    ctk.set_default_color_theme("blue")
    tm = ctk.ThemeManager.theme
    try:
        tm["CTkFont"]["family"] = FONT.family
        tm["CTkFont"]["size"] = FONT.base
    except Exception:
        pass

    accent_pair = color_pair(PRIMARY.bg)
    accent_h_pair = color_pair(PRIMARY.hover)

    for key, updates in (
        ("CTk", {"fg_color": color_pair(SURFACE.window)}),
        ("CTkToplevel", {"fg_color": color_pair(SURFACE.window)}),
        ("CTkLabel", {"text_color": color_pair(TEXT.primary)}),
        ("CTkButton", {
            "fg_color": accent_pair,
            "hover_color": accent_h_pair,
            "text_color": color_pair(PRIMARY.text),
            "text_color_disabled": color_pair(PRIMARY.text_disabled),
            "corner_radius": RADIUS.btn,
        }),
        ("CTkCheckBox", {
            "fg_color": accent_pair,
            "hover_color": accent_h_pair,
            "border_color": ["#6B7280", "gray45"],
            "checkmark_color": color_pair(TEXT.on_accent),
            "text_color": color_pair(TEXT.primary),
            "text_color_disabled": color_pair(NEUTRAL.text_disabled),
            "checkbox_width": 20,
            "checkbox_height": 20,
            "border_width": 1,
            "corner_radius": RADIUS.option,
        }),
        ("CTkSwitch", {
            "fg_color": ["#AEB7C4", "gray32"],
            "progress_color": accent_pair,
            "button_color": ["#475569", "gray82"],
            "button_hover_color": ["#1E293B", "gray95"],
            "text_color": color_pair(TEXT.primary),
            "text_color_disabled": color_pair(NEUTRAL.text_disabled),
            "switch_width": 32,
            "switch_height": 16,
        }),
        ("CTkSlider", {
            "fg_color": ["#C5CCD7", "gray25"],
            "progress_color": accent_pair,
            "button_color": accent_pair,
            "button_hover_color": accent_h_pair,
            "height": 14,
        }),
        ("CTkProgressBar", {
            "fg_color": ["#C5CCD7", "gray25"],
            "progress_color": accent_pair,
        }),
        ("CTkOptionMenu", {
            "fg_color": accent_pair,
            "button_color": color_pair(PRIMARY.arrow_bg),
            "button_hover_color": color_pair(PRIMARY.arrow_hover),
            "text_color": color_pair(PRIMARY.text),
            "text_color_disabled": color_pair(PRIMARY.text_disabled),
            "corner_radius": RADIUS.option,
        }),
        ("CTkEntry", {
            "fg_color": color_pair(ENTRY.bg),
            "border_color": color_pair(ENTRY.border),
            "text_color": color_pair(TEXT.primary),
            "border_width": ENTRY.border_width,
            "corner_radius": RADIUS.entry,
        }),
        ("CTkFrame", {"corner_radius": RADIUS.card}),
        ("CTkScrollableFrame", {"corner_radius": RADIUS.card}),
        ("CTkScrollbar", {
            "corner_radius": RADIUS.option,
            "border_spacing": 6,
            "button_color": ["#949EAD", "gray42"],
            "button_hover_color": ["#737E91", "gray55"],
        }),
    ):
        if key in tm and isinstance(tm[key], dict):
            tm[key].update(updates)
