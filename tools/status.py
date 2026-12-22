# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
PyCraftApps Suite Status & Health Checker.

Usage:
    python tools/status.py
    python tools/status.py --check
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from pycraftapps_core.i18n import LANGS

APPS_DIR = os.path.join(REPO_ROOT, "apps")
CORE_DIR = os.path.join(REPO_ROOT, "pycraftapps_core")
LOCALES_DIR = os.path.join(CORE_DIR, "locales")
EXPECTED_LANGS = tuple(LANGS.keys())
DYNAMIC_PREFIXES = ("act_", "k_", "t_", "theme_")


def get_core_version() -> str:
    init_py = os.path.join(CORE_DIR, "__init__.py")
    with open(init_py, "r", encoding="utf-8") as f:
        m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', f.read(), re.M)
    return m.group(1) if m else "unknown"


def inspect_core_imports(py_path: str) -> list[str]:
    with open(py_path, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=py_path)
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "pycraftapps_core":
                for alias in node.names:
                    used.add(alias.name)
            elif node.module.startswith("pycraftapps_core."):
                used.add(node.module.split(".", 1)[1])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("pycraftapps_core"):
                    used.add(alias.name)
    return sorted(used)


def collect_translation_calls(py_files: list[str]) -> tuple[set[str], set[str]]:
    """Return (static_keys, dynamic_prefixes) found in t(...) and self._t(...) calls."""
    static_keys: set[str] = set()
    dyn_prefixes: set[str] = set()
    for path in py_files:
        with open(path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = None
                if isinstance(node.func, ast.Name) and node.func.id == "t":
                    fn = "t"
                elif isinstance(node.func, ast.Attribute) and node.func.attr == "_t":
                    fn = "_t"
                if not fn or not node.args:
                    continue
                arg0 = node.args[0]
                if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                    static_keys.add(arg0.value)
                elif isinstance(arg0, ast.BinOp) and isinstance(arg0.op, ast.Add):
                    if isinstance(arg0.left, ast.Constant) and isinstance(arg0.left.value, str):
                        dyn_prefixes.add(arg0.left.value)
    return static_keys, dyn_prefixes


def main() -> None:
    errors: list[str] = []

    core_ver = get_core_version()
    print(f"PyCraftApps Core v{core_ver}")
    print("=" * 56)

    for req_file in ("LICENSE", "THIRD-PARTY.md", "CHANGELOG.md", "README.md", "README.hu.md", "CORE_API.md"):
        if not os.path.isfile(os.path.join(REPO_ROOT, req_file)):
            errors.append(f"Missing required root file: {req_file}")

    changelog_path = os.path.join(REPO_ROOT, "CHANGELOG.md")
    if os.path.isfile(changelog_path):
        with open(changelog_path, "r", encoding="utf-8") as f:
            if f"[{core_ver}]" not in f.read():
                errors.append(f"Root CHANGELOG.md does not contain an entry for [{core_ver}]")

    app_dirs = []
    if os.path.isdir(APPS_DIR):
        for entry in sorted(os.listdir(APPS_DIR)):
            sub = os.path.join(APPS_DIR, entry)
            if os.path.isdir(sub):
                app_dirs.append((entry, sub))

    print(f"Applications ({len(app_dirs)}):")
    for folder_id, sub in app_dirs:
        meta_path = os.path.join(sub, "app.json")
        main_py = os.path.join(sub, "main.py")
        readme_md = os.path.join(sub, "README.md")
        app_changelog = os.path.join(sub, "CHANGELOG.md")
        if not os.path.isfile(meta_path) or not os.path.isfile(main_py):
            errors.append(f"App '{folder_id}' is missing app.json or main.py")
            continue
        if not os.path.isfile(readme_md):
            errors.append(f"App '{folder_id}' is missing README.md")
        if not os.path.isfile(app_changelog):
            errors.append(f"App '{folder_id}' is missing CHANGELOG.md")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        if meta.get("id") != folder_id:
            errors.append(f"App '{folder_id}' app.json id mismatch: {meta.get('id')}")
        app_ver = str(meta.get("version", ""))
        if os.path.isfile(app_changelog) and app_ver:
            with open(app_changelog, "r", encoding="utf-8") as f:
                if f"[{app_ver}]" not in f.read():
                    errors.append(f"App '{folder_id}' CHANGELOG.md missing entry for [{app_ver}]")
        custom_ico = os.path.join(sub, meta.get("icon", "icon.ico"))
        ico_status = "custom icon.ico" if os.path.isfile(custom_ico) else "generated fallback"
        imports = inspect_core_imports(main_py)
        print(f"  - {meta.get('name')} (id={folder_id}, v{app_ver}, {ico_status})")
        print(f"    core imports: {', '.join(imports)}")

    py_files = []
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".work", ".spec", ".icons", "dist", ".git")]
        for fn in filenames:
            if fn.endswith(".py"):
                full = os.path.join(dirpath, fn)
                try:
                    with open(full, "r", encoding="utf-8") as f:
                        compile(f.read(), full, "exec")
                    py_files.append(full)
                except SyntaxError as e:
                    errors.append(f"Syntax error in {full}: {e}")

    locales = {}
    for lang in EXPECTED_LANGS:
        lp = os.path.join(LOCALES_DIR, f"{lang}.json")
        if not os.path.isfile(lp):
            errors.append(f"Missing locale file: {lp}")
            continue
        with open(lp, "r", encoding="utf-8") as f:
            locales[lang] = json.load(f)

    if "en" in locales:
        en_keys = set(locales["en"].keys())
        ph_re = re.compile(r"\{[^}]+\}")
        for lang, table in locales.items():
            missing = en_keys - set(table.keys())
            extra = set(table.keys()) - en_keys
            if missing:
                errors.append(f"Locale '{lang}.json' missing keys: {sorted(missing)}")
            if extra:
                errors.append(f"Locale '{lang}.json' has extra keys: {sorted(extra)}")
            if lang != "en":
                for k in sorted(en_keys & set(table.keys())):
                    en_ph = sorted(ph_re.findall(locales["en"][k]))
                    lang_ph = sorted(ph_re.findall(table[k]))
                    if en_ph != lang_ph:
                        errors.append(
                            f"Locale '{lang}.json' placeholder mismatch in '{k}': expected {en_ph}, got {lang_ph}"
                        )

        static_calls, dyn_prefixes = collect_translation_calls(py_files)
        missing_in_en = static_calls - en_keys
        if missing_in_en:
            errors.append(f"Code references undefined translation keys: {sorted(missing_in_en)}")

        all_prefixes = sorted(set(DYNAMIC_PREFIXES) | dyn_prefixes)
        for pref in all_prefixes:
            if not any(k.startswith(pref) for k in en_keys):
                errors.append(f"Dynamic translation prefix '{pref}*' has no matching keys in en.json")

        print(
            f"\nLocales: {len(locales)} languages, {len(en_keys)} keys, "
            f"{len(static_calls)} static calls & {len(all_prefixes)} dynamic prefixes verified."
        )

    logo_svg = os.path.join(REPO_ROOT, "assets", "logo.svg")
    logo_png = os.path.join(REPO_ROOT, "assets", "logo.png")
    print(f"Brand logo (assets/logo.svg): {'present' if os.path.isfile(logo_svg) else 'not set (optional)'}")
    print(f"Brand logo (assets/logo.png): {'present' if os.path.isfile(logo_png) else 'not set (optional)'}")

    print("=" * 56)
    if errors:
        print("STATUS: FAILED")
        for err in errors:
            print("  [ERROR]", err)
        sys.exit(1)
    else:
        print("STATUS: OK (all checks passed)")
        sys.exit(0)


if __name__ == "__main__":
    main()
