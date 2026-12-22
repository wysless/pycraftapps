# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
AutoShutdown - schedule a shutdown, restart, sign-out, hibernate or sleep.

Windows 10/11 & Linux — Python 3.10+
    pip install "customtkinter>=5.2.2,<7" pystray pillow
"""
from __future__ import annotations

import ctypes
import getpass
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from datetime import datetime, time as dtime, timedelta

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if not getattr(sys, "frozen", False):
    REPO_ROOT = os.path.dirname(os.path.dirname(APP_DIR))
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)

import customtkinter as ctk
from PIL import Image, ImageDraw

from pycraftapps_core import (
    IS_WIN,
    BaseApp,
    Card,
    Dialog,
    Segmented,
    Stepper,
    base_sanitize,
    clamp_int,
    close_open_popup,
    ensure_bool,
    log,
    log_exception,
    make_option,
    pick_choice,
    run_app,
    save_settings,
    scale_pct,
    theme,
)
from pycraftapps_core.icons import make_tile_icon

try:
    import pystray
except Exception:
    pystray = None

try:
    import winsound
except ImportError:
    winsound = None

CREATE_NO_WINDOW = 0x08000000
MISSED_GRACE = 120      # seconds: if the target passed longer ago, do nothing
TICK_MS = 250
WRAP = 320              # default wrap width of long labels (logical px)

ACTIONS = ["shutdown", "restart", "logoff", "hibernate", "sleep"]
FORCE_ACTIONS = {"shutdown", "restart", "logoff"}
WARN_CHOICES = [0, 1, 5]
POSTPONE_CHOICES = [10, 15, 30, 60]


# --------------------------------------------------------------------------
# App-specific fallback icon drawer (power symbol)
# --------------------------------------------------------------------------
def draw_power_symbol(d: ImageDraw.ImageDraw, S: int, bold: bool) -> None:
    white = (255, 255, 255, 255)
    cx, cy = 512, 530
    R = 285 if bold else 300
    w = 124 if bold else 84
    d.arc([cx - R, cy - R, cx + R, cy + R], start=300, end=240, fill=white, width=w)
    rc = R - w / 2
    for ang in (300, 240):
        a = math.radians(ang)
        x, y = cx + rc * math.cos(a), cy + rc * math.sin(a)
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=white)
    d.line([(cx, 235), (cx, 490)], fill=white, width=w)
    for y in (235, 490):
        d.ellipse([cx - w / 2, y - w / 2, cx + w / 2, y + w / 2], fill=white)


# --------------------------------------------------------------------------
# Settings sanitization
# --------------------------------------------------------------------------
def sanitize(raw: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    s = base_sanitize(raw, default_resizable=False)
    s.update({
        "mode": pick_choice(raw.get("mode"), ["in", "at"], "in"),
        "in_hours": clamp_int(raw.get("in_hours"), 0, 99, 1),
        "in_minutes": clamp_int(raw.get("in_minutes"), 0, 59, 0),
        "at_hour": clamp_int(raw.get("at_hour"), 0, 23, 0),
        "at_minute": clamp_int(raw.get("at_minute"), 0, 59, 0),
        "action": pick_choice(raw.get("action"), ACTIONS, "shutdown"),
        "force": ensure_bool(raw.get("force"), False),
        "warn_minutes": pick_choice(raw.get("warn_minutes"), WARN_CHOICES, 1),
        "postpone_minutes": pick_choice(raw.get("postpone_minutes"), POSTPONE_CHOICES, 10),
        "prevent_sleep": ensure_bool(raw.get("prevent_sleep"), True),
        "dry_run": ensure_bool(raw.get("dry_run"), False),
    })
    return s


# --------------------------------------------------------------------------
# Pure helpers (time, commands)
# --------------------------------------------------------------------------
def target_for_clock(now_ts: float, hour: int, minute: int) -> float:
    """Next occurrence of hour:minute (today if still ahead, otherwise tomorrow)."""
    now = datetime.fromtimestamp(now_ts)
    t = datetime.combine(now.date(), dtime(hour, minute))
    if t.timestamp() <= now_ts:
        t = datetime.combine(now.date() + timedelta(days=1), dtime(hour, minute))
    return t.timestamp()


def fmt_hms(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    h, rem = divmod(total_seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def fmt_ms(seconds: float) -> str:
    total = max(0, math.ceil(seconds))
    m, s = divmod(total, 60)
    return f"{m:02d}:{s:02d}"


def build_command(action: str, force: bool):
    """Return the argument list, or None for Windows 'sleep' (done via the Win32 API)."""
    if IS_WIN:
        if action == "shutdown":
            cmd = ["shutdown", "/s", "/t", "0"]
        elif action == "restart":
            cmd = ["shutdown", "/r", "/t", "0"]
        elif action == "logoff":
            cmd = ["shutdown", "/l"]
        elif action == "hibernate":
            return ["shutdown", "/h"]
        else:
            return None
        if force:
            cmd.append("/f")
        return cmd

    # Linux (systemd / logind)
    if action == "shutdown":
        return ["systemctl", "poweroff", "-i"] if force else ["systemctl", "poweroff"]
    if action == "restart":
        return ["systemctl", "reboot", "-i"] if force else ["systemctl", "reboot"]
    if action == "logoff":
        try:
            user = getpass.getuser()
        except Exception:
            user = ""
        user = (user or os.environ.get("USER") or os.environ.get("LOGNAME") or "").strip()
        if user:
            return ["loginctl", "terminate-user", user]
        sid = (os.environ.get("XDG_SESSION_ID") or "").strip()
        return ["loginctl", "terminate-session", sid] if sid else []
    if action == "hibernate":
        return ["systemctl", "hibernate"]
    return ["systemctl", "suspend"]


def power_sleep() -> bool:
    if not IS_WIN:
        return False
    fn = ctypes.WinDLL("powrprof").SetSuspendState
    fn.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    fn.restype = ctypes.c_ubyte
    return bool(fn(0, 0, 0))


def decode_output(data: bytes) -> str:
    if not data:
        return ""
    for enc in ("oem", "utf-8"):
        try:
            return data.decode(enc).strip()
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("latin-1", errors="replace").strip()


def beep(widget=None) -> None:
    if winsound:
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            return
        except Exception:
            pass
    if widget is not None:
        try:
            widget.bell()
        except Exception:
            pass


# --------------------------------------------------------------------------
# Warning Window
# --------------------------------------------------------------------------
class WarningWindow(ctk.CTkToplevel):
    """Always-on-top countdown shown shortly before the action."""

    def __init__(self, app: AutoShutdownApp):
        super().__init__(app)
        self.withdraw()
        self._app = app
        self.title(app.app_name)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        action = app._t("act_" + app.run_action)
        self.lbl_head = ctk.CTkLabel(
            self, text=app._t("warn_head", action=action),
            font=ctk.CTkFont(size=theme.FONT.header, weight="bold"),
        )
        self.lbl_head.pack(padx=24, pady=(20, 2))
        self.lbl = ctk.CTkLabel(
            self, text="00:00", text_color=theme.TEXT.danger,
            font=ctk.CTkFont(size=theme.FONT.warn_countdown, weight="bold"),
        )
        self.lbl.pack(padx=24, pady=(0, 12))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(padx=20, pady=(0, 20), fill="x")
        self.btn_cancel = ctk.CTkButton(
            row, text=app._t("warn_cancel"), height=theme.HEIGHT.action_btn,
            command=app._warn_cancel, **theme.BTN_STYLES["success"],
        )
        self.btn_cancel.pack(side="left", expand=True, fill="x", padx=4)
        self.btn_postpone = ctk.CTkButton(
            row, text=app._t("warn_postpone", n=app.v_postpone.get()), height=theme.HEIGHT.action_btn,
            command=app._warn_postpone, **theme.BTN_STYLES["primary"],
        )
        self.btn_postpone.pack(side="left", expand=True, fill="x", padx=4)
        self.btn_now = ctk.CTkButton(
            row, text=app._t("warn_now"), height=theme.HEIGHT.action_btn,
            command=app._warn_now, **theme.BTN_STYLES["danger"],
        )
        self.btn_now.pack(side="left", expand=True, fill="x", padx=4)
        app.style_window(self, min_w=400)

    def refresh_texts(self) -> None:
        app = self._app
        try:
            if not self.winfo_exists():
                return
            action = app._t("act_" + app.run_action)
            self.lbl_head.configure(text=app._t("warn_head", action=action))
            self.btn_cancel.configure(text=app._t("warn_cancel"))
            self.btn_postpone.configure(text=app._t("warn_postpone", n=app.v_postpone.get()))
            self.btn_now.configure(text=app._t("warn_now"))
        except tk.TclError:
            pass

    def set_time(self, text: str) -> None:
        if self.lbl.cget("text") != text:
            self.lbl.configure(text=text)


# --------------------------------------------------------------------------
# Main Window
# --------------------------------------------------------------------------
class AutoShutdownApp(BaseApp):
    TICK_MS = TICK_MS
    CONFIGURE_DEBOUNCE_MS = 25

    def __init__(self, settings: dict, app_meta: dict, icon_path=None):
        super().__init__(settings, app_meta, icon_path=icon_path)
        self.min_width = int(app_meta.get("min_width", 390))
        self.max_grow = float(app_meta.get("max_grow", 2.2))

        self.running = False
        self.target = 0.0
        self.total = 1.0
        self.run_action = "shutdown"
        self.run_force = False
        self.warned = False
        self.warn_win = None
        self.tray = None
        self._tray_ready = False
        self._inhibit_proc = None
        self._quit_dialog = False
        self._bg_hint_shown = False
        self._last_tray = 0.0
        self._nat = (self.min_width, 470)
        self._wrap_labels: list = []
        self._count_size = theme.FONT.countdown

        s = settings
        self.v_mode = tk.StringVar(value=s["mode"])
        self.v_action = tk.StringVar(value=s["action"])
        self.v_force = tk.BooleanVar(value=s["force"])
        self.v_in_h = tk.IntVar(value=s["in_hours"])
        self.v_in_m = tk.IntVar(value=s["in_minutes"])
        self.v_at_h = tk.IntVar(value=s["at_hour"])
        self.v_at_m = tk.IntVar(value=s["at_minute"])
        self.v_warn = tk.IntVar(value=s["warn_minutes"])
        self.v_postpone = tk.IntVar(value=s["postpone_minutes"])
        self.v_prevent = tk.BooleanVar(value=s["prevent_sleep"])
        self.v_dry = tk.BooleanVar(value=s["dry_run"])
        self.font_count = ctk.CTkFont(size=theme.FONT.countdown, weight="bold")

        self._build_ui()
        self._relayout(center=True)
        self._start_tray()
        self.after(self.TICK_MS, self._tick)

    # ---- window sizing -----------------------------------------------------
    def _measure_natural(self) -> None:
        keep = self._page
        w = h = 0
        for i in (0, 1):
            self._show_page(i)
            self.update_idletasks()
            w, h = max(w, self.winfo_reqwidth()), max(h, self.winfo_reqheight())
        self._show_page(keep)
        self.update_idletasks()
        s = self._win_scale()
        w = max(w, round(self.min_width * self.ui_factor * s))
        if self.base_h > 0:
            h = max(h, round(self.base_h * self.ui_factor * s))
        self._nat = (w, h)

    def _relayout(self, center: bool = False) -> None:
        for lab in self._wrap_labels:
            lab.configure(wraplength=WRAP)
        s = self._win_scale()
        shrunk = False
        for _ in range(3):
            self._measure_natural()
            avail = self.winfo_screenheight() - int(90 * s)
            if self._nat[1] <= avail or self.ui_factor <= 0.3:
                break
            self.ui_factor *= avail / self._nat[1] * 0.97
            shrunk = True
            ctk.set_widget_scaling(self.ui_factor)
            self.update_idletasks()
        if shrunk:
            self.ui_pct = scale_pct(self.ui_factor * 100)
            self.v_scale.set(self.ui_pct)
            if hasattr(self, "slider"):
                self.slider.set(self.ui_pct)
            if hasattr(self, "lbl_scale"):
                self._set_label(self.lbl_scale, f"{self.ui_pct}%")
            try:
                for w in self._walk_widgets(self.shell):
                    if hasattr(w, "fit_radius") and callable(w.fit_radius):
                        w.fit_radius()
            except tk.TclError:
                pass
        nat_w, nat_h = self._nat
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(nat_w, sw - 20), min(nat_h, sh - int(90 * s))
        self._apply_window_geometry(
            round(w / s),
            round(h / s),
            round(nat_w / s),
            round(nat_h / s),
            round(nat_w * self.max_grow / s),
            round(nat_h * self.max_grow / s),
            center=center,
        )

    def _apply_dynamic(self) -> None:
        try:
            w, h = self.winfo_width(), self.winfo_height()
            sc = self._win_scale() * self.ui_factor
            wl = max(160, int(w / sc) - 70)
            for lab in self._wrap_labels:
                lab.configure(wraplength=wl)
            f = 1.0
            if self.v_resizable.get() and self._nat[0] > 0 and self._nat[1] > 0:
                f = max(1.0, min(w / self._nat[0], h / self._nat[1], self.max_grow))
            size = round(theme.FONT.countdown * f)
            if size != self._count_size:
                self._count_size = size
                self.font_count.configure(size=size)
        except tk.TclError:
            pass

    # ---- UI construction ---------------------------------------------------
    def _build_ui(self) -> None:
        self._wrap_labels = []
        self._count_size = theme.FONT.countdown
        self.font_count.configure(size=theme.FONT.countdown)
        self.page_timer, self.page_settings = self._create_shell_pages(
            [self._t("page_timer"), self._t("page_settings")]
        )
        self._build_timer_page(self.page_timer)
        self.build_common_settings(self.page_settings, extra_builder=self._build_extra_settings)

        self.nav.set(self._nav_values[self._page])
        self._show_page(self._page)
        self._refresh_all()

    def _build_timer_page(self, page) -> None:
        card = Card(page)
        card.pack(fill="both", expand=True, pady=(0, 12))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(expand=True, fill="x", pady=12)
        self.lbl_count = ctk.CTkLabel(inner, text="--:--:--", text_color=theme.TEXT.muted, font=self.font_count)
        self.lbl_count.pack()
        self.lbl_target = ctk.CTkLabel(
            inner, text="", text_color=theme.TEXT.muted, wraplength=WRAP,
            font=ctk.CTkFont(size=theme.FONT.base),
        )
        self.lbl_target.pack(pady=(2, 10), padx=12)
        self._wrap_labels.append(self.lbl_target)
        self.bar = ctk.CTkProgressBar(inner, height=6)
        self.bar.set(0)
        self.bar.pack(fill="x", padx=20)

        labels = [self._t("mode_in"), self._t("mode_at")]
        self._mode_labels = labels
        self.seg_mode = Segmented(page, labels, command=self._on_mode, height=theme.HEIGHT.control)
        self.seg_mode.pack(fill="x", pady=(0, 12))

        self.holder = ctk.CTkFrame(page, fg_color="transparent", height=108)
        self.holder.pack(fill="x")
        self.holder.pack_propagate(False)

        # --- "in X time"
        self.f_in = ctk.CTkFrame(self.holder, fg_color="transparent")
        row = ctk.CTkFrame(self.f_in, fg_color="transparent")
        row.pack()
        self.st_in_h = Stepper(row, self.v_in_h, 0, 99, wrap=False, step=1, on_change=self._save)
        self.st_in_m = Stepper(row, self.v_in_m, 0, 59, wrap=True, step=5, on_change=self._save)
        self.st_in_h.grid(row=0, column=0, padx=12)
        self.st_in_m.grid(row=0, column=1, padx=12)
        ctk.CTkLabel(row, text=self._t("hours"), text_color=theme.TEXT.muted).grid(row=1, column=0)
        ctk.CTkLabel(row, text=self._t("minutes"), text_color=theme.TEXT.muted).grid(row=1, column=1)
        quick = ctk.CTkFrame(self.f_in, fg_color="transparent")
        quick.pack(pady=(8, 0))
        self.quick_buttons = []
        for key, mins in (("q15", 15), ("q30", 30), ("q1h", 60), ("q2h", 120)):
            b = ctk.CTkButton(
                quick, text=self._t(key), width=76, height=theme.HEIGHT.control,
                command=lambda m=mins: self._quick(m),
                **theme.BTN_STYLES["neutral"],
            )
            b.pack(side="left", padx=4)
            self.quick_buttons.append(b)

        # --- "at exact time"
        self.f_at = ctk.CTkFrame(self.holder, fg_color="transparent")
        row2 = ctk.CTkFrame(self.f_at, fg_color="transparent")
        row2.pack()
        self.st_at_h = Stepper(row2, self.v_at_h, 0, 23, wrap=True, step=1, on_change=self._save)
        self.st_at_m = Stepper(row2, self.v_at_m, 0, 59, wrap=True, step=1, on_change=self._save)
        self.st_at_h.grid(row=0, column=0, padx=(12, 4))
        ctk.CTkLabel(row2, text=":", font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=1)
        self.st_at_m.grid(row=0, column=2, padx=(4, 12))
        hint = ctk.CTkLabel(self.f_at, text=self._t("at_hint"), text_color=theme.TEXT.muted, wraplength=WRAP)
        hint.pack(pady=(8, 0))
        self._wrap_labels.append(hint)

        # --- action
        arow = ctk.CTkFrame(page, fg_color="transparent")
        arow.pack(fill="x", pady=(10, 5))
        ctk.CTkLabel(arow, text=self._t("action")).pack(side="left", padx=(0, 12))
        self._action_labels = [self._t("act_" + a) for a in ACTIONS]
        self.opt_action = make_option(arow, self._action_labels, self._on_action)
        self.opt_action.pack(side="left", fill="x", expand=True)

        frow = ctk.CTkFrame(page, fg_color="transparent")
        frow.pack(fill="x", pady=(6, 0))
        self.chk_force = ctk.CTkCheckBox(
            frow, text=self._t("force"), variable=self.v_force, command=self._on_force,
        )
        self.chk_force.pack(side="left", padx=0)
        self.lbl_force = ctk.CTkLabel(frow, text="", text_color=theme.TEXT.danger)
        self.lbl_force.pack(side="left", padx=12)

        self.btn_main = ctk.CTkButton(
            page, text="", height=theme.HEIGHT.hero_btn, corner_radius=theme.RADIUS.btn_lg,
            font=ctk.CTkFont(size=theme.FONT.btn_lg, weight="bold"),
            command=self._toggle,
        )
        self.btn_main.pack(fill="x", pady=(12, 0))

    def _build_extra_settings(self, page) -> None:
        r = self.settings_row(page, self._t("warn_before"), desc=self._t("desc_warn_before"))
        self._warn_labels = [self._t("warn_off")] + [self._t("min_n", n=n) for n in WARN_CHOICES[1:]]
        self.opt_warn = make_option(r, self._warn_labels, self._on_warn)
        self.opt_warn.pack(side="right", anchor="n")
        self.opt_warn.set(self._warn_labels[WARN_CHOICES.index(self.v_warn.get())])

        r = self.settings_row(page, self._t("postpone_len"), desc=self._t("desc_postpone_len"))
        self._post_labels = [self._t("min_n", n=n) for n in POSTPONE_CHOICES]
        self.opt_post = make_option(r, self._post_labels, self._on_postpone)
        self.opt_post.pack(side="right", anchor="n")
        self.opt_post.set(self._post_labels[POSTPONE_CHOICES.index(self.v_postpone.get())])

        self.settings_switch_row(page, self._t("prevent_sleep"), self.v_prevent, self._on_prevent, desc=self._t("desc_prevent_sleep"))
        self.settings_switch_row(page, self._t("resizable"), self.v_resizable, self._on_resizable, desc=self._t("desc_resizable"))
        self.settings_switch_row(page, self._t("dry_run"), self.v_dry, self._save, desc=self._t("desc_dry_run"))

    def _refresh_all(self) -> None:
        self.seg_mode.set(self._mode_labels[0 if self.v_mode.get() == "in" else 1])
        self.opt_action.set(self._action_labels[ACTIONS.index(self.v_action.get())])
        self._apply_mode()
        self._refresh_running_ui()

    def _rebuild_ui(self) -> None:
        self._commit_inputs()
        super()._rebuild_ui()
        if self.warn_win is not None:
            self.warn_win.refresh_texts()
            self.after(40, self._resync_warn_win)
        self._update_tray_title(max(0.0, self.target - time.time()) if self.running else None)

    def _apply_scale(self) -> None:
        super()._apply_scale()
        if self.warn_win is not None:
            self.after(40, self._resync_warn_win)

    def _resync_warn_win(self) -> None:
        if not self._closing and self.warn_win is not None:
            try:
                if self.warn_win.winfo_exists():
                    self.style_window(self.warn_win, min_w=400)
            except tk.TclError:
                pass

    # ---- input handlers ----------------------------------------------------
    def _apply_mode(self) -> None:
        self.f_in.pack_forget()
        self.f_at.pack_forget()
        (self.f_in if self.v_mode.get() == "in" else self.f_at).pack(expand=True)

    def _on_mode(self, label: str) -> None:
        self.v_mode.set("in" if label == self._mode_labels[0] else "at")
        self._apply_mode()
        self._save()

    def _on_action(self, label: str) -> None:
        self.v_action.set(ACTIONS[self._action_labels.index(label)])
        self._sync_force_state()
        self._save()

    def _on_force(self) -> None:
        self._sync_force_state()
        self._save()

    def _sync_force_state(self) -> None:
        supported = self.v_action.get() in FORCE_ACTIONS
        self.chk_force.configure(state="normal" if (supported and not self.running) else "disabled")
        self._set_label(
            self.lbl_force,
            self._t("force_warn") if (supported and self.v_force.get()) else "",
        )

    def _quick(self, minutes: int) -> None:
        self.st_in_h.set(minutes // 60)
        self.st_in_m.set(minutes % 60)
        self._save()

    def _on_warn(self, label: str) -> None:
        self.v_warn.set(WARN_CHOICES[self._warn_labels.index(label)])
        self._save()

    def _on_postpone(self, label: str) -> None:
        self.v_postpone.set(POSTPONE_CHOICES[self._post_labels.index(label)])
        if self.warn_win is not None:
            self.warn_win.refresh_texts()
        self._save()

    def _on_prevent(self) -> None:
        self._apply_sleep_lock()
        self._save()

    def _commit_inputs(self) -> None:
        for st in (self.st_in_h, self.st_in_m, self.st_at_h, self.st_at_m):
            st.get()

    def _set_inputs_enabled(self, flag: bool) -> None:
        state = "normal" if flag else "disabled"
        self.seg_mode.configure(state=state)
        self.opt_action.configure(state=state)
        for b in self.quick_buttons:
            b.configure(state=state)
        for st in (self.st_in_h, self.st_in_m, self.st_at_h, self.st_at_m):
            st.set_enabled(flag)
        self._sync_force_state()

    # ---- settings persistence ----------------------------------------------
    def _save(self) -> None:
        self._save_base()
        self.s.update({
            "mode": self.v_mode.get(),
            "in_hours": self.v_in_h.get(),
            "in_minutes": self.v_in_m.get(),
            "at_hour": self.v_at_h.get(),
            "at_minute": self.v_at_m.get(),
            "action": self.v_action.get(),
            "force": bool(self.v_force.get()),
            "warn_minutes": self.v_warn.get(),
            "postpone_minutes": self.v_postpone.get(),
            "prevent_sleep": bool(self.v_prevent.get()),
            "dry_run": bool(self.v_dry.get()),
        })
        save_settings(self.app_name, self.s)

    # ---- timer -------------------------------------------------------------
    def _compute_target(self, now: float | None = None):
        now = time.time() if now is None else now
        if self.v_mode.get() == "in":
            secs = self.st_in_h.peek() * 3600 + self.st_in_m.peek() * 60
            return now + secs if secs > 0 else None
        return target_for_clock(now, self.st_at_h.peek(), self.st_at_m.peek())

    def _toggle(self) -> None:
        if self.running:
            self.stop_timer()
        else:
            self.start_timer()

    def start_timer(self) -> None:
        self._commit_inputs()
        now = time.time()
        target = self._compute_target(now)
        if target is None:
            Dialog(
                self, self._t("err_title"), self._t("err_zero"),
                [(self._t("ok"), True, "primary")],
            )
            return
        self.running = True
        self.target = target
        self.total = max(1.0, target - now)
        self.run_action = self.v_action.get()
        self.run_force = bool(self.v_force.get()) and self.run_action in FORCE_ACTIONS
        self.warned = False
        self._save()
        log(
            self.app_name,
            f"Timer started: {self.run_action} force={self.run_force} at "
            f"{datetime.fromtimestamp(target):%Y-%m-%d %H:%M:%S}",
        )
        self._apply_sleep_lock()
        self._refresh_running_ui()
        self._update_running_display(target - now, now)
        self._update_tray_title(target - now)

    def stop_timer(self) -> None:
        if self.running:
            log(self.app_name, "Timer stopped")
        self.running = False
        self._close_warning()
        self._apply_sleep_lock()
        self._refresh_running_ui()
        self._update_tray_title(None)

    def _apply_sleep_lock(self) -> None:
        if IS_WIN:
            try:
                ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
                fn = ctypes.windll.kernel32.SetThreadExecutionState
                fn.argtypes = [ctypes.c_uint]
                fn.restype = ctypes.c_uint
                flags = ES_CONTINUOUS
                if self.running and self.v_prevent.get():
                    flags |= ES_SYSTEM_REQUIRED
                fn(flags)
            except Exception:
                log_exception(self.app_name, "sleep lock")
            return

        active = self.running and self.v_prevent.get()
        if active:
            if self._inhibit_proc is None or self._inhibit_proc.poll() is not None:
                try:
                    self._inhibit_proc = subprocess.Popen(
                        [
                            "systemd-inhibit",
                            "--what=idle:sleep",
                            f"--who={self.app_name}",
                            "--why=Countdown timer active",
                            "--mode=block",
                            "sleep",
                            "infinity",
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except OSError:
                    self._inhibit_proc = None
        elif self._inhibit_proc is not None:
            proc, self._inhibit_proc = self._inhibit_proc, None
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _refresh_running_ui(self) -> None:
        if self.running:
            self.btn_main.configure(text=self._t("stop"), fg_color=theme.DANGER.bg, hover_color=theme.DANGER.hover)
            self.lbl_count.configure(text_color=theme.TEXT.primary)
            self.lbl_target.configure(text_color=theme.TEXT.primary)
        else:
            self.btn_main.configure(text=self._t("start"), fg_color=theme.SUCCESS.bg, hover_color=theme.SUCCESS.hover)
            self.lbl_count.configure(text_color=theme.TEXT.muted)
            self.lbl_target.configure(text_color=theme.TEXT.muted)
            self.bar.set(0)
        self._set_inputs_enabled(not self.running)

    def _target_line(self, action: str, target: float, now: float, seconds: bool) -> str:
        dt = datetime.fromtimestamp(target)
        diff = (dt.date() - datetime.fromtimestamp(now).date()).days
        if diff == 0:
            day = self._t("today")
        elif diff == 1:
            day = self._t("tomorrow")
        else:
            day = dt.strftime("%Y-%m-%d")
        clock = dt.strftime("%H:%M:%S" if (seconds and dt.second) else "%H:%M")
        return f"{self._t('act_' + action)}: {day}, {clock}"

    def _update_running_display(self, remaining: float, now: float) -> None:
        self._set_label(self.lbl_count, fmt_hms(math.ceil(remaining)))
        self._set_label(self.lbl_target, self._target_line(self.run_action, self.target, now, True))
        self.bar.set(min(1.0, max(0.0, 1 - remaining / self.total)))

    def _update_preview(self, now: float) -> None:
        target = self._compute_target(now)
        if target is None:
            self._set_label(self.lbl_count, "--:--:--")
            self._set_label(self.lbl_target, self._t("invalid"))
            return
        self._set_label(self.lbl_count, fmt_hms(math.ceil(target - now)))
        line = self._target_line(self.v_action.get(), target, now, False)
        self._set_label(self.lbl_target, f"{self._t('preview')}: {line}")

    def _tick(self) -> None:
        if self._closing:
            return
        try:
            self._process_queue()
            if not self._closing:
                now = time.time()
                if self.running:
                    self._tick_running(now)
                else:
                    self._update_preview(now)
        except Exception:
            log_exception(self.app_name, "tick")
        finally:
            if not self._closing:
                self.after(self.TICK_MS, self._tick)

    def _tick_running(self, now: float) -> None:
        remaining = self.target - now
        if remaining <= 0:
            late = -remaining
            action, force = self.run_action, self.run_force
            clock = datetime.fromtimestamp(self.target).strftime("%H:%M")
            self.stop_timer()
            if late > MISSED_GRACE:
                log(self.app_name, f"Missed target by {late:.0f}s, no action taken")
                self.show_window()
                Dialog(
                    self, self._t("err_title"), self._t("missed", time=clock),
                    [(self._t("ok"), True, "primary")],
                )
            else:
                self.after(100, lambda a=action, f=force: not self._closing and self._perform(a, f))
            return
        self._update_running_display(remaining, now)
        warn_secs = self.v_warn.get() * 60
        if warn_secs and not self.warned and remaining <= warn_secs:
            self.warned = True
            self._show_warning()
        if self.warn_win is not None:
            self.warn_win.set_time(fmt_ms(remaining))
        if now - self._last_tray >= 15:
            self._update_tray_title(remaining)

    # ---- warning window ----------------------------------------------------
    def _show_warning(self) -> None:
        if self.warn_win is not None:
            return
        self.warn_win = WarningWindow(self)
        beep(self)
        self._notify(self._t("warn_head", action=self._t("act_" + self.run_action)))

    def _close_warning(self) -> None:
        if self.warn_win is not None:
            try:
                self.warn_win.destroy()
            except tk.TclError:
                pass
            self.warn_win = None

    def _warn_cancel(self) -> None:
        self.stop_timer()

    def _warn_postpone(self) -> None:
        if not self.running:
            return
        extra = self.v_postpone.get() * 60
        self.target += extra
        self.total += extra
        self.warned = False
        self._close_warning()
        log(self.app_name, f"Postponed by {extra // 60} min")

    def _warn_now(self) -> None:
        if not self.running:
            return
        action, force = self.run_action, self.run_force
        self.stop_timer()
        self.after(100, lambda a=action, f=force: not self._closing and self._perform(a, f))

    # ---- the actual action -------------------------------------------------
    def _perform(self, action: str, force: bool) -> None:
        cmd = build_command(action, force)
        desc = " ".join(cmd) if cmd else ("SetSuspendState (sleep)" if cmd is None else "loginctl (unknown user/session)")
        if self.v_dry.get():
            log(self.app_name, f"TEST MODE, would execute: {desc}")
            self.show_window()
            Dialog(
                self, self._t("dry_title"), self._t("dry_msg", cmd=desc),
                [(self._t("ok"), True, "primary")],
            )
            return
        log(self.app_name, f"Executing: {desc}")
        ok, err = True, ""
        try:
            if cmd is None:
                ok = power_sleep()
                err = "SetSuspendState failed"
            elif not cmd:
                ok = False
                err = "Could not determine current Linux user or session"
            else:
                r = subprocess.run(
                    cmd, capture_output=True, timeout=30,
                    creationflags=CREATE_NO_WINDOW if IS_WIN else 0,
                )
                ok = r.returncode == 0
                err = decode_output(r.stderr) or decode_output(r.stdout) or f"exit code {r.returncode}"
        except Exception as e:
            ok, err = False, str(e)
        if not ok:
            log(self.app_name, f"Action failed: {err}")
            hint = self._t("hib_hint") if (IS_WIN and action == "hibernate") else ""
            self.show_window()
            Dialog(
                self, self._t("err_title"), self._t("err_exec", err=err) + hint,
                [(self._t("ok"), True, "primary")],
            )

    # ---- tray --------------------------------------------------------------
    def _start_tray(self) -> None:
        if pystray is None:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem(
                    lambda item: self._t("tray_open"),
                    lambda icon, item: self.cmdq.put("show"), default=True,
                ),
                pystray.MenuItem(
                    lambda item: self._t("tray_stop"),
                    lambda icon, item: self.cmdq.put("stop"),
                    enabled=lambda item: self.running,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    lambda item: self._t("tray_quit"),
                    lambda icon, item: self.cmdq.put("quit"),
                ),
            )
            tray_img = None
            if self.icon_path and os.path.isfile(self.icon_path):
                try:
                    with Image.open(self.icon_path) as im:
                        tray_img = im.convert("RGBA")
                except Exception:
                    tray_img = None
            if tray_img is None:
                tray_img = make_tile_icon(draw_power_symbol, 256)
            self.tray = pystray.Icon(
                self.app_name, tray_img, self.app_name, menu,
            )
            threading.Thread(target=self._run_tray, daemon=True).start()
        except Exception:
            log_exception(self.app_name, "tray")
            self.tray = None
            self._tray_ready = False

    def _on_tray_setup(self, icon) -> None:
        icon.visible = True
        self._tray_ready = True

    def _run_tray(self) -> None:
        tray = self.tray
        try:
            if tray is not None:
                tray.run(setup=self._on_tray_setup)
        except Exception:
            log_exception(self.app_name, "tray")
        finally:
            self._tray_ready = False
            self.tray = None

    def _update_tray_title(self, remaining) -> None:
        self._last_tray = time.time()
        tray = self.tray
        if not tray or not self._tray_ready:
            return
        try:
            if self.running and remaining is not None:
                tray.title = (
                    f"{self.app_name} - {self._t('act_' + self.run_action)} "
                    f"{fmt_hms(math.ceil(remaining))}"
                )
            else:
                tray.title = self.app_name
        except Exception:
            pass

    def _notify(self, message: str) -> None:
        tray = self.tray
        if tray and self._tray_ready:
            try:
                tray.notify(message, self.app_name)
            except Exception:
                pass

    def _process_queue(self) -> None:
        while True:
            try:
                cmd = self.cmdq.get_nowait()
            except queue.Empty:
                break
            if cmd == "show":
                self.show_window()
            elif cmd == "stop":
                self.stop_timer()
            elif cmd == "quit":
                self.request_quit()

    def show_window(self) -> None:
        self.deiconify()
        try:
            self.state("normal")
        except tk.TclError:
            pass
        self._set_icon(self)
        self._sync_titlebar(self)
        self.lift()
        self.attributes("-topmost", True)
        self.after(300, lambda: (not self._closing and self.winfo_exists()) and self.attributes("-topmost", False))
        self.focus_force()

    # ---- closing -----------------------------------------------------------
    def _on_close(self) -> None:
        if self.running:
            # Only Windows can reliably confirm that the tray icon is visible. On Linux the
            # pystray setup callback also fires when no tray host exists (e.g. stock GNOME),
            # so hiding the window there could make it unrecoverable: minimize instead.
            if IS_WIN and self.tray and self._tray_ready:
                self.withdraw()
                if not self._bg_hint_shown:
                    self._bg_hint_shown = True
                    self._notify(self._t("tray_bg"))
            else:
                self.iconify()
        else:
            self.request_quit()

    def request_quit(self) -> None:
        if not self.running:
            self._quit()
            return
        if self._quit_dialog:
            return
        self._quit_dialog = True
        self.show_window()

        def done(result):
            self._quit_dialog = False
            if result:
                self._quit()

        Dialog(
            self, self._t("quit_title"), self._t("quit_msg"),
            [(self._t("yes"), True, "danger"), (self._t("no"), False, "neutral")],
            cancel_value=False, callback=done,
        )

    def _quit(self) -> None:
        self._closing = True
        close_open_popup(restore_focus=False)
        self._cancel_cfg_job()
        try:
            self._commit_inputs()
            self._save()
        except Exception:
            pass
        self.running = False
        self._close_warning()
        self._apply_sleep_lock()
        tray = self.tray
        if tray:
            try:
                tray.visible = False
                tray.stop()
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


def main() -> None:
    with open(os.path.join(APP_DIR, "app.json"), "r", encoding="utf-8") as f:
        meta = json.load(f)
    run_app(
        AutoShutdownApp,
        app_meta=meta,
        sanitize_fn=sanitize,
        app_dir=APP_DIR,
        fallback_icon_drawer=draw_power_symbol,
    )


if __name__ == "__main__":
    main()
