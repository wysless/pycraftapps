# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Package a single PyCraftApps application into a standalone executable using PyInstaller.

Output goes to a per-platform folder (PyInstaller cannot cross-compile, so each
platform builds its own files):
    dist/windows/<AppName>.exe   (when run on Windows)
    dist/linux/<AppName>         (when run on Linux)

Usage:
    python build/build_one.py autoshutdown
    python build/build_one.py uploadchecker
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

BUILD_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BUILD_DIR)
APPS_DIR = os.path.join(REPO_ROOT, "apps")
DIST_DIR = os.path.join(REPO_ROOT, "dist")
WORK_DIR = os.path.join(BUILD_DIR, ".work")
SPEC_DIR = os.path.join(BUILD_DIR, ".spec")
ICON_CACHE_DIR = os.path.join(BUILD_DIR, ".icons")


def platform_dir() -> str:
    """Name of the dist/ sub-folder for the platform this build runs on."""
    return "windows" if os.name == "nt" else "linux"


def _child_env() -> dict:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = REPO_ROOT + (os.pathsep + existing if existing else "")
    return env


def find_or_generate_icon(app_dir: str, app_name: str, main_py: str, custom_ico: str) -> str | None:
    """Return path to a custom .ico in the app folder, or generate one from main.py --make-icon."""
    for candidate_name in (custom_ico, f"{app_name}.ico", "icon.ico"):
        if not candidate_name:
            continue
        p = os.path.join(app_dir, candidate_name)
        if os.path.isfile(p):
            print(f"  [icon] Using custom icon: {p}")
            return p

    os.makedirs(ICON_CACHE_DIR, exist_ok=True)
    generated_in_app = os.path.join(app_dir, f"{app_name}.ico")
    cached_ico = os.path.join(ICON_CACHE_DIR, f"{app_name}.ico")

    res = subprocess.run(
        [sys.executable, main_py, "--make-icon"],
        cwd=REPO_ROOT,
        env=_child_env(),
    )
    if res.returncode == 0 and os.path.isfile(generated_in_app):
        shutil.move(generated_in_app, cached_ico)
        print(f"  [icon] Generated fallback icon: {cached_ico}")
        return cached_ico

    print("  [icon] Warning: No icon available.")
    return None


def build_app(app_id: str) -> bool:
    app_dir = os.path.join(APPS_DIR, app_id)
    meta_path = os.path.join(app_dir, "app.json")
    main_py = os.path.join(app_dir, "main.py")

    if not os.path.isfile(meta_path) or not os.path.isfile(main_py):
        print(f"[ERROR] App '{app_id}' is missing app.json or main.py in {app_dir}")
        return False

    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    app_name = meta.get("name", app_id)
    custom_ico = meta.get("icon", "icon.ico")
    print(f"=== Building {app_name} ({app_id}) v{meta.get('version', '1.0')} ===")

    ico_path = find_or_generate_icon(app_dir, app_name, main_py, custom_ico)

    os.makedirs(DIST_DIR, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(SPEC_DIR, exist_ok=True)

    sep = ";" if os.name == "nt" else ":"
    locales_src = os.path.join(REPO_ROOT, "pycraftapps_core", "locales")
    assets_src = os.path.join(REPO_ROOT, "assets")
    license_src = os.path.join(REPO_ROOT, "LICENSE")
    third_party_src = os.path.join(REPO_ROOT, "THIRD-PARTY.md")
    licenses_src = os.path.join(REPO_ROOT, "licenses")

    hidden = ["PIL._tkinter_finder"]
    if meta.get("has_tray"):
        if os.name == "nt":
            hidden.extend(["pystray", "pystray._win32", "pystray._util", "pystray._util.win32"])
        else:
            hidden.extend([
                "pystray", "pystray._xorg", "pystray._appindicator", "pystray._gtk",
                "pystray._util", "pystray._util.gtk", "pystray._util.notify_dbus",
            ])
    for imp in meta.get("hidden_imports", []):
        if imp and imp not in hidden:
            hidden.append(imp)

    out_dir = os.path.join(DIST_DIR, platform_dir())
    os.makedirs(out_dir, exist_ok=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", app_name,
        "--paths", REPO_ROOT,
        "--distpath", out_dir,
        "--workpath", os.path.join(WORK_DIR, app_id),
        "--specpath", SPEC_DIR,
        "--add-data", f"{locales_src}{sep}pycraftapps_core/locales",
        "--add-data", f"{assets_src}{sep}assets",
        "--add-data", f"{meta_path}{sep}.",
        "--collect-all", "customtkinter",
    ]
    if os.path.isfile(license_src):
        cmd.extend(["--add-data", f"{license_src}{sep}."])
    if os.path.isfile(third_party_src):
        cmd.extend(["--add-data", f"{third_party_src}{sep}."])
    if os.path.isdir(licenses_src):
        cmd.extend(["--add-data", f"{licenses_src}{sep}licenses"])

    for imp in hidden:
        cmd.extend(["--hidden-import", imp])

    if ico_path and os.path.isfile(ico_path):
        if os.name == "nt":
            cmd.extend(["--icon", ico_path])
        cmd.extend(["--add-data", f"{ico_path}{sep}."])

    cmd.append(main_py)

    res = subprocess.run(cmd, cwd=REPO_ROOT, env=_child_env())
    if res.returncode != 0:
        print(f"[FAILED] PyInstaller exited with code {res.returncode} for {app_name}")
        return False

    print(f"[OK] Built: {os.path.join(out_dir, app_name + ('.exe' if os.name == 'nt' else ''))}\n")
    return True


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python build/build_one.py <app_id>")
        sys.exit(1)
    ok = build_app(sys.argv[1].strip())
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
