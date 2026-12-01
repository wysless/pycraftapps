# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Pre-flight CI & developer check runner for PyCraftApps.

Runs:
  1. Static code analysis (pyflakes if installed + built-in AST unused/undefined check)
  2. Suite structure, changelog, and locale consistency check (tools/status.py --check)
  3. Startup & CLI smoke tests across all apps (imports, sanitize(), language fallback, --make-icon)

Usage:
    python tools/check.py
"""
from __future__ import annotations

import ast
import builtins
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def _iter_py_files() -> list[str]:
    files = []
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".work", ".spec", ".icons", "dist", ".git")]
        for fn in filenames:
            if fn.endswith(".py"):
                files.append(os.path.join(dirpath, fn))
    return sorted(files)


def _ast_lint(py_files: list[str]) -> list[str]:
    """Check for unused imports and undefined names across modules and functions."""
    issues: list[str] = []
    builtin_names = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__", "__spec__", "__all__"}

    for full in py_files:
        rel = os.path.relpath(full, REPO_ROOT)
        with open(full, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src, filename=full)

        imported: dict[str, int] = {}
        used: set[str] = set()
        all_exports: set[str] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == "__all__" and isinstance(node.value, (ast.List, ast.Tuple)):
                        for elt in node.value.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                all_exports.add(elt.value)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.asname or alias.name.split(".")[0]
                    imported[name] = node.lineno
            elif isinstance(node, ast.ImportFrom):
                if node.module == "__future__":
                    continue
                for alias in node.names:
                    name = alias.asname or alias.name
                    imported[name] = node.lineno
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                used.add(node.id)

        for name in sorted(set(imported) - used - all_exports):
            issues.append(f"{rel}:{imported[name]}: '{name}' imported but unused")

        defined_top: set[str] = set(imported) | builtin_names

        def _collect_top(stmts: list[ast.stmt]) -> None:
            for node in stmts:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defined_top.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            defined_top.add(t.id)
                        elif isinstance(t, (ast.Tuple, ast.List)):
                            for elt in t.elts:
                                if isinstance(elt, ast.Name):
                                    defined_top.add(elt.id)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    defined_top.add(node.target.id)
                elif isinstance(node, ast.Try):
                    _collect_top(node.body)
                    for h in node.handlers:
                        if h.name:
                            defined_top.add(h.name)
                        _collect_top(h.body)
                    _collect_top(node.orelse)
                    _collect_top(node.finalbody)
                elif isinstance(node, ast.If):
                    _collect_top(node.body)
                    _collect_top(node.orelse)
                elif isinstance(node, (ast.With, ast.AsyncWith, ast.For, ast.AsyncFor)):
                    _collect_top(node.body)

        _collect_top(tree.body)

        def _check_fn(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, scope_label: str) -> None:
            local_defs = set(defined_top)
            for sub in ast.walk(fn_node):
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    local_defs.add(sub.name)
                    for a in sub.args.posonlyargs + sub.args.args + sub.args.kwonlyargs:
                        local_defs.add(a.arg)
                    if sub.args.vararg:
                        local_defs.add(sub.args.vararg.arg)
                    if sub.args.kwarg:
                        local_defs.add(sub.args.kwarg.arg)
                elif isinstance(sub, ast.Lambda):
                    for a in sub.args.posonlyargs + sub.args.args + sub.args.kwonlyargs:
                        local_defs.add(a.arg)
                    if sub.args.vararg:
                        local_defs.add(sub.args.vararg.arg)
                    if sub.args.kwarg:
                        local_defs.add(sub.args.kwarg.arg)
                elif isinstance(sub, ast.ClassDef):
                    local_defs.add(sub.name)
                elif isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Param)):
                    local_defs.add(sub.id)
                elif isinstance(sub, ast.ExceptHandler) and sub.name:
                    local_defs.add(sub.name)
                elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for alias in sub.names:
                        local_defs.add(alias.asname or alias.name.split(".")[0])
            for sub in ast.walk(fn_node):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                    if sub.id not in local_defs:
                        issues.append(f"{rel}:{sub.lineno}: undefined name '{sub.id}' in {scope_label}()")

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _check_fn(node, node.name)
            elif isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        _check_fn(item, f"{node.name}.{item.name}")
    return issues


def run_static_analysis(py_files: list[str]) -> bool:
    print("[1/3] Running static analysis (pyflakes + AST checks)...")
    issues = _ast_lint(py_files)
    if issues:
        for item in issues:
            print("  [ERROR]", item)
        return False

    if importlib.util.find_spec("pyflakes") is not None:
        res = subprocess.run([sys.executable, "-m", "pyflakes", *py_files], capture_output=True, text=True)
        if res.returncode != 0:
            print(res.stdout.strip())
            print(res.stderr.strip())
            return False
        print("  pyflakes + AST checks passed.")
    else:
        print("  AST checks passed (pyflakes not installed in this environment).")
    return True


def run_suite_status() -> bool:
    print("\n[2/3] Running suite status & localization check...")
    status_py = os.path.join(TOOLS_DIR, "status.py")
    res = subprocess.run([sys.executable, status_py, "--check"])
    return res.returncode == 0


_SMOKE_HARNESS = r"""
import importlib.util, json, os, sys, types
from datetime import date

# Provide minimal stub only when customtkinter is absent in headless CI
if importlib.util.find_spec("customtkinter") is None:
    ctk = types.ModuleType("customtkinter")
    for name in ("CTk", "CTkFrame", "CTkToplevel", "CTkOptionMenu", "CTkButton", "CTkLabel", "CTkEntry", "CTkFont", "CTkProgressBar", "CTkCheckBox", "CTkSwitch", "CTkSlider", "CTkScrollableFrame", "CTkImage"):
        setattr(ctk, name, type(name, (), {}))
    sys.modules["customtkinter"] = ctk
    for sub, cls_name in (
        ("customtkinter.windows", None),
        ("customtkinter.windows.widgets", None),
        ("customtkinter.windows.widgets.scaling", None),
        ("customtkinter.windows.widgets.scaling.scaling_base_class", "CTkScalingBaseClass"),
        ("customtkinter.windows.widgets.core_rendering", None),
        ("customtkinter.windows.widgets.core_rendering.draw_engine", "DrawEngine"),
        ("customtkinter.windows.widgets.core_widget_classes", None),
        ("customtkinter.windows.widgets.core_widget_classes.dropdown_menu", "DropdownMenu"),
    ):
        m = types.ModuleType(sub)
        if cls_name:
            setattr(m, cls_name, type(cls_name, (), {"_apply_widget_scaling": lambda s, v: v, "__init__": lambda s, *a, **k: None, "destroy": lambda s: None}))
        sys.modules[sub] = m

main_py, detected = sys.argv[1], sys.argv[2]
sys.argv = [main_py, "--make-icon"]
spec = importlib.util.spec_from_file_location("app_smoke", main_py)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.main()

sanitized = mod.sanitize({"language": "cz", "to_date": "2020.01.01"})
assert sanitized["language"] == detected, f"Expected {detected}, got {sanitized['language']}"
if "to_date" in sanitized:
    assert sanitized["to_date"] == date.today().strftime("%Y.%m.%d")
"""


def run_startup_smoke_tests() -> bool:
    print("\n[3/3] Running startup & CLI smoke tests...")
    from pycraftapps_core.i18n import LANGS, detect_language
    from pycraftapps_core.settings import base_sanitize, clamp_int, scale_pct

    detected = detect_language()
    assert detected in LANGS, f"detect_language() returned unsupported language: {detected}"
    s_default = base_sanitize({})
    assert s_default["language"] == detected
    s_cz = base_sanitize({"language": "cz"})
    assert s_cz["language"] == detected, f"Unsupported language 'cz' should fall back to {detected}, got {s_cz['language']}"
    assert clamp_int(True, 0, 10, 5) == 5, "clamp_int() must reject bool values"
    assert scale_pct(False) == 100, "scale_pct() must reject bool values"

    apps_dir = os.path.join(REPO_ROOT, "apps")
    app_ids = sorted(
        d for d in os.listdir(apps_dir)
        if os.path.isdir(os.path.join(apps_dir, d)) and os.path.isfile(os.path.join(apps_dir, d, "app.json"))
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        for app_id in app_ids:
            tmp_app_dir = os.path.join(tmpdir, app_id)
            shutil.copytree(os.path.join(apps_dir, app_id), tmp_app_dir)
            main_py = os.path.join(tmp_app_dir, "main.py")

            env = os.environ.copy()
            env["PYTHONPATH"] = REPO_ROOT
            res = subprocess.run(
                [sys.executable, "-c", _SMOKE_HARNESS, main_py, detected],
                cwd=tmpdir, env=env, capture_output=True, text=True,
            )
            if res.returncode != 0:
                print(f"  [ERROR] {app_id} startup smoke test failed:\n{res.stderr}")
                return False
            print(f"  {app_id}: import, sanitize(), and --make-icon OK.")

    return True


def main() -> None:
    py_files = _iter_py_files()
    ok = (
        run_static_analysis(py_files)
        and run_suite_status()
        and run_startup_smoke_tests()
    )
    print("\n" + "=" * 56)
    if ok:
        print("ALL PRE-FLIGHT CHECKS PASSED!")
        sys.exit(0)
    else:
        print("PRE-FLIGHT CHECKS FAILED!")
        sys.exit(1)


if __name__ == "__main__":
    main()
