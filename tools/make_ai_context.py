# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Bundle CORE_API.md, pycraftapps_core/theme.py, pycraftapps_core/locales/en.json,
and a reference application (apps/uploadchecker/main.py) into a single AI_CONTEXT.md file
so you can attach one file when asking an AI assistant to build a new PyCraftApps application.

Usage:
    python tools/make_ai_context.py
    python tools/make_ai_context.py --ref autoshutdown
"""
from __future__ import annotations

import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS_DIR)


def _read(rel_path: str) -> str:
    full = os.path.join(REPO_ROOT, rel_path)
    with open(full, "r", encoding="utf-8") as f:
        return f.read().strip()


def main() -> None:
    ref_app = "uploadchecker"
    args = sys.argv[1:]
    if "--ref" in args:
        idx = args.index("--ref")
        if idx + 1 < len(args):
            ref_app = args[idx + 1].strip()

    ref_main = f"apps/{ref_app}/main.py"
    ref_json = f"apps/{ref_app}/app.json"
    if not os.path.isfile(os.path.join(REPO_ROOT, ref_main)):
        print(f"[ERROR] Reference app '{ref_app}' not found at {ref_main}")
        sys.exit(1)

    parts = [
        "# PyCraftApps — Complete AI Development Context",
        "",
        "Attach this single file when requesting a new application for the **PyCraftApps** suite.",
        "Follow every rule in Section 1 (`CORE_API.md`), reuse existing keys from Section 3 (`en.json`),",
        "and match the architecture and coding style of the reference app in Section 4.",
        "",
        "---",
        "",
        "## Section 1: Developer Contract (`CORE_API.md`)",
        "",
        _read("CORE_API.md"),
        "",
        "---",
        "",
        "## Section 2: Central Visual Theme (`pycraftapps_core/theme.py`)",
        "",
        "```python",
        _read("pycraftapps_core/theme.py"),
        "```",
        "",
        "---",
        "",
        "## Section 3: Existing English Locale Keys (`pycraftapps_core/locales/en.json`)",
        "",
        "```json",
        _read("pycraftapps_core/locales/en.json"),
        "```",
        "",
        "---",
        "",
        f"## Section 4: Reference Application (`{ref_app}`)",
        "",
        f"### `{ref_json}`",
        "```json",
        _read(ref_json),
        "```",
        "",
        f"### `{ref_main}`",
        "```python",
        _read(ref_main),
        "```",
        "",
    ]

    out_path = os.path.join(REPO_ROOT, "AI_CONTEXT.md")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))

    size_kb = os.path.getsize(out_path) / 1024
    print(f"[OK] Generated {out_path} ({size_kb:.1f} KB, reference app: {ref_app})")


if __name__ == "__main__":
    main()
