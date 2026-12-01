# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
Merge new translation keys from a patch JSON file into pycraftapps_core/locales/*.json,
automatically skipping keys that already exist (unless --force is passed), sorting all keys
alphabetically, and running tools/status.py --check afterwards.

Supported languages are read directly from pycraftapps_core.i18n.LANGS.

Usage:
    python tools/add_locales.py locales_patch.json
    python tools/add_locales.py locales_patch.json --force
    python tools/add_locales.py locales_patch.json --delete
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS_DIR)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from pycraftapps_core.i18n import LANGS

LOCALES_DIR = os.path.join(REPO_ROOT, "pycraftapps_core", "locales")
EXPECTED_LANGS = tuple(LANGS.keys())


def normalize_patch(raw: dict) -> dict[str, dict[str, str]]:
    """Normalize either Format A (lang -> {key: val}) or Format B (key -> {lang: val})
    into {lang: {key: val}} for all languages defined in pycraftapps_core.i18n.LANGS.
    """
    if not isinstance(raw, dict) or not raw:
        raise ValueError("Patch JSON must be a non-empty JSON object.")

    by_lang: dict[str, dict[str, str]] = {lang: {} for lang in EXPECTED_LANGS}

    if set(raw.keys()) == set(EXPECTED_LANGS):
        for lang in EXPECTED_LANGS:
            block = raw.get(lang)
            if not isinstance(block, dict):
                raise ValueError(f"Missing or invalid '{lang}' section in patch file.")
            for k, v in block.items():
                if not isinstance(k, str) or not isinstance(v, str):
                    raise ValueError(f"Invalid key/value in '{lang}': {k!r}: {v!r}")
                by_lang[lang][k] = v
        all_keys = set(by_lang["en"].keys())
        for lang in EXPECTED_LANGS:
            diff = all_keys ^ set(by_lang[lang].keys())
            if diff:
                raise ValueError(f"Key mismatch between 'en' and '{lang}' in patch: {sorted(diff)}")
    else:
        for key, translations in raw.items():
            if not isinstance(key, str) or not isinstance(translations, dict):
                raise ValueError(f"Invalid entry for key {key!r}: expected object of language translations.")
            for lang in EXPECTED_LANGS:
                val = translations.get(lang)
                if not isinstance(val, str):
                    raise ValueError(f"Key '{key}' is missing translation for '{lang}'.")
                by_lang[lang][key] = val

    return by_lang


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    force = "--force" in flags
    delete_after = "--delete" in flags

    if not args:
        print("Usage: python tools/add_locales.py <patch.json> [--force] [--delete]")
        sys.exit(1)

    patch_path = os.path.abspath(args[0])
    if not os.path.isfile(patch_path):
        print(f"[ERROR] Patch file not found: {patch_path}")
        sys.exit(1)

    with open(patch_path, "r", encoding="utf-8") as f:
        raw_patch = json.load(f)

    try:
        patch_by_lang = normalize_patch(raw_patch)
    except ValueError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    current: dict[str, dict[str, str]] = {}
    for lang in EXPECTED_LANGS:
        lp = os.path.join(LOCALES_DIR, f"{lang}.json")
        with open(lp, "r", encoding="utf-8") as f:
            current[lang] = json.load(f)

    existing_keys = set(current["en"].keys())
    patch_keys = sorted(patch_by_lang["en"].keys())

    added_keys = []
    updated_keys = []
    skipped_keys = []

    for k in patch_keys:
        if k in existing_keys and not force:
            skipped_keys.append(k)
            continue
        if k in existing_keys:
            updated_keys.append(k)
        else:
            added_keys.append(k)
        for lang in EXPECTED_LANGS:
            current[lang][k] = patch_by_lang[lang][k]

    for lang in EXPECTED_LANGS:
        lp = os.path.join(LOCALES_DIR, f"{lang}.json")
        ordered = {k: current[lang][k] for k in sorted(current[lang].keys())}
        with open(lp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(ordered, f, indent=2, ensure_ascii=False)
            f.write("\n")

    print(f"Processed {len(patch_keys)} key(s) from {os.path.basename(patch_path)}:")
    print(f"  Added:   {len(added_keys)}" + (f" -> {added_keys}" if added_keys else ""))
    if updated_keys:
        print(f"  Updated: {len(updated_keys)} -> {updated_keys}")
    if skipped_keys:
        print(f"  Skipped (already exist): {len(skipped_keys)} -> {skipped_keys}")

    if delete_after:
        os.remove(patch_path)
        print(f"Deleted patch file: {patch_path}")

    print("\nRunning suite validation...")
    status_py = os.path.join(TOOLS_DIR, "status.py")
    res = subprocess.run([sys.executable, status_py, "--check"])
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
