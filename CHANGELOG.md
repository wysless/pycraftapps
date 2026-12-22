# Changelog — PyCraftApps (`pycraftapps_core` & Suite)

[← Back to README](README.md) · [Magyar leírás](README.hu.md) · [AutoShutdown Changelog](apps/autoshutdown/CHANGELOG.md) · [UploadChecker Changelog](apps/uploadchecker/CHANGELOG.md)

---

## [Unreleased]

---

## [1.1] - 2026-12-22

### [EN]
#### Changed
* Replaced the suite brand logo with the new vector master (`assets/logo.svg`, used directly in README files) and a freshly 2×-supersampled transparent rounded-corner raster export (`assets/logo.png`, `1024×354` RGBA).
* Increased the Settings tab footer logo height from `30 px` to `38 px` (`110×38 px` at `100%` scale) for sharper readability and clearer rounded corners across all apps.
* Cached the loaded brand logo RGBA image in memory (`_load_brand_logo_image` in `pycraftapps_core/widgets.py`) using a clean `with Image.open(...)` context manager so language switches no longer re-read `assets/logo.png` from disk.
* Updated `tools/status.py`, `assets/README.txt`, `pycraftapps_core/paths.py`, `CORE_API.md`, and app header docstrings (`customtkinter>=5.2.2,<7`) to stay in sync with the vector logo and dependency range.

### [HU]
#### Módosítva
* Lecseréltük a csomag logóját az új vektorgrafikus mesterfájlra (`assets/logo.svg`, amely közvetlenül a README fájlokban jelenik meg) és egy abból 2×-es túlmintavételezéssel készült, átlátszó lekerekített sarkú `assets/logo.png` (`1024×354` RGBA) változatra.
* A **Beállítások** fül alján megjelenő logó magasságát `30 px`-ről `38 px`-re növeltük (`110×38 px` `100%`-os skálázásnál) a jobb olvashatóság és a tisztább lekerekítés érdekében.
* A `pycraftapps_core/widgets.py` modul memóriában gyorsítótárazza a betöltött logót (`_load_brand_logo_image`, tiszta `with Image.open(...)` blokkal), így nyelvváltáskor nem olvassa újra lemezről az `assets/logo.png` fájlt.
* Szinkronba hoztuk a `tools/status.py`, `assets/README.txt`, `pycraftapps_core/paths.py`, `CORE_API.md` fájlokat és az app fejléc-docstringeket (`customtkinter>=5.2.2,<7`).

---

## [1.0] - 2026-12-01

### [EN]
#### Added
* Initial `1.0` release of the unified **PyCraftApps** desktop utility suite for **Windows and Linux** under the **Apache License 2.0** (`LICENSE` and `THIRD-PARTY.md`).
* Shared `pycraftapps_core` framework (`theme.py`, `widgets.py`, `i18n.py`, `settings.py`, `paths.py`, `icons.py`) with hierarchical frozen role-based theme groups (`PRIMARY`, `SUCCESS`, `DANGER`, `NEUTRAL`, `CARD_BTN`, `SURFACE`, `TEXT`, `ENTRY`, `SEGMENTED`, `ICON`, `HEIGHT`, `RADIUS`, `FONT`, `SCALE`), native `1.0x` (`100%`) widget scaling, Pillow 4× LANCZOS supersampled anti-aliased rendering across all controls (`DrawEngine` & `CTkCanvas`), unified `6 px` corner radii, `2 px` dropdown popup inset (`PopRow.INSET = 2`), `1 px` checkbox border, high-contrast Light & Dark mode palettes (`#FFFFFF` enabled and `#EAEFF5` disabled text), `BaseApp` shared shell/page/geometry/close lifecycle helpers (`_create_shell_pages`, `_apply_window_geometry`) with multi-monitor work-area awareness, compact two-line descriptive Settings rows (`settings_row` / `settings_switch_row`), `CTkScrollableFrame` & focus-safe `transient` `Option` row-snapped smooth scrolling (auto-closing on Alt+Tab, focus loss, or minimize) with ▲/▼ navigation arrow buttons and synchronized `.set_icons(...)` / `_dropdown_callback` button-icon support, single-bound Linux `<Button-4>/<Button-5>` wheel scrolling, centered `CTkSwitch` alignment beneath `110 px` dropdowns, flicker-free in-place Windows DWM titlebar sync (`_windows_set_titlebar_color` on both `CTk` and `CTkToplevel`) with cached DPI `HICON` handles, and cross-platform single-instance locking + config directories.
* Centralized JSON localization (`pycraftapps_core/locales/{en,hu,de,no,es}.json` — 127 keys including unified uppercase `FETCHING...`/`LEKÉRÉS...`, per-setting 1-sentence descriptions, automatic Windows/Linux language detection via `detect_language()` with English `"en"` fallback for unsupported languages, zero hardcoded UI strings in app modules), `tools/add_locales.py`, `tools/make_ai_context.py`, and `tools/check.py` pre-flight test runner (including module- and class-level AST checks, locale placeholder parity checks, and boolean sanitizer guards).
* Official `assets/logo.png` and `<App> 1.0  ·  Core 1.0` version line rendered at the bottom of the Settings tab in all apps and in the repository README files.
* Automated PyInstaller packaging (`build/build_one.py`, `build/build_all.py`, `build/rebuild_all.bat`) outputting into `dist/windows/` and `dist/linux/` with custom per-app `.ico` support, plus CI check (`.github/workflows/check.yml`) and automated GitHub Release (`.github/workflows/release.yml`) workflows.

### [HU]
#### Hozzáadva
* Első kiadás (`1.0`) — egységesített **PyCraftApps** asztali alkalmazáscsalád **Windows és Linux** rendszerekre **Apache License 2.0** licenc alatt (`LICENSE` és `THIRD-PARTY.md`).
* Közös `pycraftapps_core` keretrendszer (`theme.py`, `widgets.py`, `i18n.py`, `settings.py`, `paths.py`, `icons.py`) egységes, szerepalapú fagyasztott témacsoportokkal (`PRIMARY`, `SUCCESS`, `DANGER`, `NEUTRAL`, `CARD_BTN`, `SURFACE`, `TEXT`, `ENTRY`, `SEGMENTED`, `ICON`, `HEIGHT`, `RADIUS`, `FONT`, `SCALE`), natív `1.0x` (`100%`) skálázással, Pillow 4× LANCZOS élsimított megjelenítéssel minden vezérlőn (`DrawEngine` & `CTkCanvas`), egységes `6 px` sarokrádiusszal, `2 px`-es lenyíló menü keretmargóval (`PopRow.INSET = 2`), `1 px`-es checkbox kerettel, magas kontrasztú világos és sötét témával (`#FFFFFF` aktív és `#EAEFF5` letiltott gombszöveggel), `BaseApp`-ba összevont közös oldal-/ablak-/bezáráskezeléssel (`_create_shell_pages`, `_apply_window_geometry`) többmonitoros pozíciótartással, tömör kétsoros leírással ellátott beállítás-sorokkal (`settings_row` / `settings_switch_row`), ▲/▼ léptetőnyilakkal és kártya-/sorszintű görgetéssel bővített görgetősávokkal (`CTkScrollableFrame` + Alt+Tabra és fókuszvesztésre automatikusan bezáródó `transient` hosszú `Option` listák + szinkronizált `.set_icons(...)` / `_dropdown_callback` ikontámogatás), egyszeres Linux `<Button-4>/<Button-5>` görgetéssel, a `110 px` széles lenyílók alá középre igazított `CTkSwitch` kapcsolókkal, villogás- és tálcaikon-reset-mentes helyben frissülő Windows DWM címsor-szinkronnal (`_windows_set_titlebar_color` `CTk` és `CTkToplevel` ablakokon is + gyorsítótárazott `HICON` handlerekkel), valamint platformfüggetlen példányzárolással és konfigurációs mappákkal.
* Központosított JSON lokalizáció (`pycraftapps_core/locales/{en,hu,de,no,es}.json` — 127 kulcs egységes csupa nagybetűs `FETCHING...`/`LEKÉRÉS...` gombfelirattal és minden beállítás alatti 1 mondatos leírással, automatikus Windows/Linux nyelvfelismeréssel `detect_language()` és angol `"en"` tartalékkal nem támogatott nyelvek esetén, nulla beégetett szöveggel az appokban), `tools/add_locales.py`, `tools/make_ai_context.py` és `tools/check.py` előellenőrzővel (beleértve az osztályszintű AST-ellenőrzést, placeholder-egyezési és boolean szűrőteszteket).
* Hivatalos `assets/logo.png` és `<App> 1.0  ·  Core 1.0` verziósor megjelenítése az összes alkalmazás **Beállítások** fülének alján és a repó README fájljaiban.
* Automatizált PyInstaller csomagolás (`build/build_one.py`, `build/build_all.py`, `build/rebuild_all.bat`) `dist/windows/` és `dist/linux/` kimenettel, egyedi `.ico` támogatással, valamint CI-ellenőrző (`.github/workflows/check.yml`) és automatizált GitHub Release (`.github/workflows/release.yml`) munkafolyamatokkal.
