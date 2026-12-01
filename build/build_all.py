# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Discover and package every application under apps/ into standalone executables
in dist/windows/ (on Windows) or dist/linux/ (on Linux).
"""
from __future__ import annotations

import os
import sys

BUILD_DIR = os.path.dirname(os.path.abspath(__file__))
if BUILD_DIR not in sys.path:
    sys.path.insert(0, BUILD_DIR)

from build_one import APPS_DIR, build_app, platform_dir


def discover_apps() -> list[str]:
    if not os.path.isdir(APPS_DIR):
        return []
    found = []
    for entry in sorted(os.listdir(APPS_DIR)):
        sub = os.path.join(APPS_DIR, entry)
        if os.path.isdir(sub) and os.path.isfile(os.path.join(sub, "app.json")):
            found.append(entry)
    return found


def main() -> None:
    apps = discover_apps()
    if not apps:
        print("No applications found in apps/.")
        sys.exit(1)

    print(f"Found {len(apps)} app(s): {', '.join(apps)}\n")
    failed = []
    for app_id in apps:
        if not build_app(app_id):
            failed.append(app_id)

    print("========================================")
    if failed:
        print(f"Build finished WITH ERRORS in: {', '.join(failed)}")
        sys.exit(1)
    else:
        print(f"All {len(apps)} app(s) packaged successfully into dist/{platform_dir()}/!")
        sys.exit(0)


if __name__ == "__main__":
    main()
