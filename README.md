<p align="center">
  <img src="assets/logo.svg" alt="PyCraftApps Logo" width="320">
</p>

<h1 align="center">PyCraftApps</h1>

<p align="center">
  Unified, multilingual desktop utility suite for <strong>Windows and Linux</strong> powered by a shared Python/CustomTkinter framework (<code>pycraftapps_core</code>), Pillow 4× LANCZOS anti-aliased UI rendering, centralized theming, and one-click packaging.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.1-259A4C?style=flat-square" alt="Version 1.1">
  <img src="https://img.shields.io/badge/license-Apache--2.0-0078D4?style=flat-square" alt="Apache-2.0 License">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Windows%2010%2F11-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux">
  <img src="https://img.shields.io/badge/languages-EN%20%7C%20HU%20%7C%20DE%20%7C%20NO%20%7C%20ES-555555?style=flat-square" alt="5 Languages">
</p>

<p align="center">
  🌐 <strong>English (Primary)</strong> · <a href="README.hu.md">Magyar leírás (Hungarian) →</a>
</p>

---

## Application Catalog

Each application runs natively across **Windows** and **Linux** (with standalone Windows `.exe` and Linux binary builds available under [Releases](https://github.com/wysless/pycraftapps/releases)) and shares a unified interface, 5-language localization (English, Hungarian, German, Norwegian, Spanish), and Light/Dark appearance modes.

| Application | Version | Description | Documentation & Changelog | Download |
| :--- | :---: | :--- | :--- | :--- |
| **[AutoShutdown](apps/autoshutdown/README.md)** | `1.0` | Schedule a system shut down, restart, sign out, hibernate, or sleep with background mode and a postponable pre-action warning dialog. | [User Guide](apps/autoshutdown/README.md) · [Changelog](apps/autoshutdown/CHANGELOG.md) | [Releases](https://github.com/wysless/pycraftapps/releases) |
| **[UploadChecker](apps/uploadchecker/README.md)** | `1.1` | Browse regular videos, live streams, and Shorts of saved YouTube channels in one chronological timeline with exact timestamps, view counts, thumbnails, watched tracking, and TXT export. | [User Guide](apps/uploadchecker/README.md) · [Changelog](apps/uploadchecker/CHANGELOG.md) | [Releases](https://github.com/wysless/pycraftapps/releases) |

### Screenshots

<table>
  <tr>
    <td align="center" valign="top" width="36%">
      <strong><a href="apps/autoshutdown/README.md">AutoShutdown v1.0</a></strong><br><br>
      <img src="docs/screenshots/autoshutdown.png" alt="AutoShutdown v1.0 Screenshot" width="100%">
    </td>
    <td align="center" valign="top" width="64%">
      <strong><a href="apps/uploadchecker/README.md">UploadChecker v1.1</a></strong><br><br>
      <img src="docs/screenshots/uploadchecker.png" alt="UploadChecker v1.1 Screenshot" width="100%">
    </td>
  </tr>
</table>

---

## Quick Start

### For End Users (Standalone Executables)
1. Open the **[Releases](https://github.com/wysless/pycraftapps/releases)** page on the right side of this repository.
2. Download the desired archive/executable (`AutoShutdown.exe` / `UploadChecker.exe` on Windows, or `AutoShutdown-linux.tar.gz` / `UploadChecker-linux.tar.gz` on Linux).
3. Run it directly — no Python installation required. Settings are stored automatically in:
   * **Windows:** `%APPDATA%\<AppName>\settings.json`
   * **Linux:** `~/.config/<AppName>/settings.json` (or `$XDG_CONFIG_HOME/<AppName>/settings.json`)

> **Note on Windows SmartScreen & Antivirus:** Because the standalone `.exe` binaries are packaged with PyInstaller (`--onefile`) and are not digitally signed with a commercial code-signing certificate, Windows SmartScreen may show *"Windows protected your PC"* on first launch (click **More info → Run anyway**), and some antivirus engines may occasionally flag unsigned PyInstaller bundles as false positives. You can always inspect the full source code and build the executables yourself using the steps below.

### For Developers & Linux Users (Run from Source & Build)
1. Clone the repository and install dependencies:
   ```bash
   git clone https://github.com/wysless/pycraftapps.git
   cd pycraftapps
   pip install -r requirements-dev.txt
   ```
   *(On Debian/Ubuntu Linux, ensure `python3-tk` is installed via `sudo apt install python3-tk`.)*
2. Run any application directly from source on Windows or Linux:
   ```bash
   python apps/autoshutdown/main.py
   python apps/uploadchecker/main.py
   ```
3. Run the pre-flight check suite (`pyflakes`, structure, locales, and startup smoke tests):
   ```bash
   python tools/check.py
   ```
4. Package all applications into standalone binaries:
   * Double-click **`build/rebuild_all.bat`** on Windows (or run `python build/build_all.py` from the terminal on Windows or Linux).
   * Compiled binaries are placed in `dist/windows/` on Windows (`AutoShutdown.exe`, `UploadChecker.exe`) and `dist/linux/` on Linux (`AutoShutdown`, `UploadChecker`).
   * On GitHub, pushing a `v*` tag (e.g. `v1.0`) automatically builds both Windows and Linux binaries via GitHub Actions (`.github/workflows/release.yml`) and publishes them to the **Releases** page.

---

## Repository Structure

```text
PyCraftApps/
├── .github/workflows/
│   ├── check.yml                ← Fast CI validation (tools/check.py) on push & PR
│   └── release.yml              ← Automated Windows + Linux build & GitHub Release workflow
├── pycraftapps_core/            ← Shared desktop framework (v1.1)
│   ├── __init__.py              ← Framework version (__version__ = "1.1")
│   ├── theme.py                 ← Central (light, dark) color pairs, entry styles, corner radii
│   ├── widgets.py               ← BaseApp, Segmented, Option, Dialog, Stepper, Card, DWM titlebar sync
│   ├── i18n.py                  ← Centralized localization engine & supported LANGS registry
│   ├── settings.py              ← Atomic JSON settings persistence, rotating logs, single-instance lock
│   ├── paths.py                 ← PyInstaller-safe resource paths, .ico & brand logo resolution
│   ├── icons.py                 ← Multi-size .ico generator & DPI-aware Win32 window icon loader
│   └── locales/                 ← ALL UI strings in one place (en, hu, de, no, es)
├── apps/
│   ├── autoshutdown/            ← AutoShutdown v1.0 (main.py, app.json, README.md, CHANGELOG.md)
│   └── uploadchecker/           ← UploadChecker v1.1 (main.py, app.json, README.md, CHANGELOG.md)
├── assets/
│   ├── logo.svg                 ← Official PyCraftApps vector logo (used in READMEs)
│   └── logo.png                 ← High-res PNG export for desktop apps
├── docs/
│   └── screenshots/             ← Application screenshots for README documentation
├── licenses/                    ← Full third-party license texts (MIT, HPND, GPL-3.0, LGPL-3.0)
├── build/
│   ├── build_one.py             ← Package a single app into dist/windows/ or dist/linux/
│   ├── build_all.py             ← Package all apps into dist/windows/ or dist/linux/
│   └── rebuild_all.bat          ← One-click Windows build script
├── tools/
│   ├── add_locales.py           ← Merge new translation keys into all locale files
│   ├── check.py                 ← Pre-flight test runner (pyflakes + status + startup smoke tests)
│   ├── make_ai_context.py       ← Generate a single AI_CONTEXT.md bundle for building new apps
│   └── status.py                ← Suite structure, changelog & translation validator (--check)
├── CHANGELOG.md                 ← Shared framework (pycraftapps_core) changelog [EN / HU]
├── CORE_API.md                  ← Developer contract for creating new PyCraftApps modules
├── LICENSE                      ← Apache License 2.0 (Copyright 2026 wysless)
├── THIRD-PARTY.md               ← Third-party dependency licenses (MIT, HPND, LGPL-3.0)
├── .gitignore                   ← Excluded caches, build staging dirs & bundled binaries
├── README.md                    ← Main repository homepage (English)
├── README.hu.md                 ← Hungarian repository homepage (Magyar főoldal)
├── requirements.txt             ← Runtime dependencies (CustomTkinter, Pillow, pystray)
├── requirements-dev.txt         ← Development & build dependencies (PyInstaller, pyflakes)
└── pyproject.toml
```

---

## Customization & Adding New Apps

* **Suite-Wide Visual Theme (`pycraftapps_core/theme.py`):**
  Edit the role-based `PRIMARY`, `SUCCESS`, `DANGER`, `SURFACE`, `TEXT`, `ENTRY`, or `RADIUS` groups (or set `RADIUS` values to `0` for a sharp square design), then run `build/rebuild_all.bat` (or `python build/build_all.py`) to update every app at once. Record shared theme/core changes in the root [`CHANGELOG.md`](CHANGELOG.md).
* **Custom Application Icons:**
  Place an `icon.ico` file inside an app folder (e.g. `apps/autoshutdown/icon.ico`). Both runtime execution and PyInstaller automatically prioritize it over the built-in vector tile icon.
* **Adding a New Language:**
  Add the language code and display name to `LANGS` in `pycraftapps_core/i18n.py` and create `pycraftapps_core/locales/<lang>.json`. Both `tools/add_locales.py` and `tools/status.py` read `LANGS` automatically.
* **Building a New Application with AI:**
  1. Run `python tools/make_ai_context.py` to generate a single `AI_CONTEXT.md` file containing `CORE_API.md`, `theme.py`, `en.json`, and a reference app.
  2. Attach `AI_CONTEXT.md` in an AI session and describe the new app.
  3. Place the generated `app.json`, `main.py`, `README.md`, and `CHANGELOG.md` into `apps/<app_id>/`, merge translations via `python tools/add_locales.py locales_patch.json --delete`, and verify with `python tools/check.py`.

---

## License & Trademarks

* **Source Code:** Licensed under the **Apache License, Version 2.0** (see [`LICENSE`](LICENSE)).
* **Trademarks & Brand Assets:** Per Section 6 of the Apache License 2.0, this license does not grant permission to use the **"PyCraft"** / **"PyCraftApps"** trade names or the official logo (`assets/logo.svg`, `assets/logo.png`).
* **Third-Party Libraries:** Licensing details for bundled dependencies (`CustomTkinter` – MIT, `Pillow` – HPND, `pystray` – LGPL-3.0) and LGPL notices for standalone Windows `.exe` and Linux distributions are documented in [`THIRD-PARTY.md`](THIRD-PARTY.md).
