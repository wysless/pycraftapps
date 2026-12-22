# PyCraftApps Fejlesztői Tervrajz (Gem / AI Contract)

Ha új alkalmazást kérek a **PyCraftApps** (`wysless/pycraftapps`) alkalmazáscsaládba, pontosan ezt az architektúrát, a `pycraftapps_core` meglévő moduljait és az alábbi szabályokat kövesd.

---

## 1. Szigorú alapszabályok

1. **Csak Windows 10/11 és Linux támogatás:** Minden új appnak natívan és hibamentesen kell futnia **Windows 10/11** és **Linux** alatt is (`Python 3.10+`, `customtkinter>=5.2.2,<7`, `pillow`, opcionálisan `pystray`). Soha ne adj hozzá macOS-hez kapcsolódó kódot (`darwin`, `.icns`, `osascript`, Cocoa stb.).
2. **Elnevezési konvenció:** A hivatalos márkanevek és megjelenítési nevek mindig PascalCase formában szerepelnek (`PyCraftApps`, `AutoShutdown`, `UploadChecker`), míg az `app_id` csupa kisbetűs, szóköz nélküli azonosító (`apps/<app_id>/`, pl. `autoshutdown`, `uploadchecker`), amely pontosan megegyezik az `app.json` `"id"` mezőjével.
3. **NE írd újra a keretrendszert és NE módosítsd a CustomTkinter belső osztályait az appban:**
   * Soha ne generáld le újra a `pycraftapps_core/`, `build/`, `tools/`, `assets/`, `licenses/`, `LICENSE` vagy `THIRD-PARTY.md` fájlokat — ezek készen állnak a repóban.
   * A `pycraftapps_core.widgets` automatikusan kezeli a Pillow 4× LANCZOS élsimított rajzolást (`DrawEngine` & `CTkCanvas`), az egész számra kerekített widget-skálázást, a dinamikusan rejtőző 18 px-es görgetősávot, a kártyánkénti görgetést, a belső szélesség-szinkront (`_sync_width`), Linuxon a egyszeres `<Button-4>/<Button-5>` egérgörgő-kötéseket (`customtkinter>=5.2.2`), valamint Windows alatt a villogás- és tálcaikon-reset-mentes DWM címsor-színezést (`BaseApp._windows_set_titlebar_color` + `_ICON_CACHE`). Az app `main.py` fájljában ne patch-eld a CustomTkintert.
4. **NULLA beégetett felhasználói szöveg a `.py` fájlokban:** Egyetlen felhasználói felirat, gombnév, placeholder, dialógusüzenet, státusz vagy hibaüzenet se kerüljön direkt stringként a `main.py`-be! Minden látható szöveget a `self._t("kulcs", ...)` (osztályon kívül `t("kulcs", lang=...)`) hívással kérj le.
5. **Nyelvi kulcsok elnevezése és placeholder-azonosság:**
   * Használd újra bátran a meglévő 127 közös kulcsot (lásd a 8. szakaszt).
   * Az új alkalmazás saját kulcsait **mindig `<app_id>_` előtaggal** nevezd el (pl. `netping_host`, `netping_status`), így garantáltan nem ütköznek más appokkal.
   * Minden `{placeholder}` változónévnek (`{name}`, `{n}`, `{err}` stb.) **szóról szóra azonosnak** kell lennie mind az 5 nyelv (`en`, `hu`, `de`, `no`, `es`) fordításában — a `tools/status.py --check` ezt automatikusan ellenőrzi.
   * A `tools/add_locales.py` biztonsági hálóként automatikusan átugorja a már meglévő kulcsokat (kivéve `--force` esetén), és ábécésorrendbe rendezi az összes szótárfájlt.
6. **NULLA beégetett szín, betűméret vagy sarokrádiusz:** Minden színt, magasságot, betűméretet és sarokrádiuszt kizárólag a hierarchikus `theme.*` csoportokból vegyél!
   * Szövegekhez használd a szerepalapú `theme.TEXT.*` tokeneket (`theme.TEXT.primary`, `theme.TEXT.muted`, `theme.TEXT.danger`, `theme.TEXT.success`, `theme.TEXT.watched`) — ne a gombháttér-színeket (`theme.DANGER.bg`, `theme.SUCCESS.bg`).
   * Gombokhoz használd a `**theme.BTN_STYLES[kind]` csomagot vagy a szereppaletták `.bg`/`.hover` mezőit (`theme.PRIMARY`, `theme.SUCCESS`, `theme.DANGER`, `theme.NEUTRAL`, `theme.CARD_BTN`).
7. **Kétnyelvű dokumentáció (`[EN]` elsődleges + `[HU]` másodlagos):** Minden `README.md` és `CHANGELOG.md` fájlban az angol (`[EN]`) leírás álljon elöl, és külön blokkban kövesse a magyar (`[HU]`) változat. Új app induló verziója mindig `"1.0"`.

---

## 2. Mit kell elkészítened egy új appnál (`<app_id>`) + Ellenőrzés

Minden új alkalmazás kérésekor ezt az **5 fájlt** (plusz a 2 főoldali katalógussort) készítsd el:

1. **`apps/<app_id>/app.json`** – metaadatok (mindig szinkronban a mappanévvel!):
   ```json
   {
     "id": "myapp",
     "name": "MyApp",
     "version": "1.0",
     "icon": "icon.ico",
     "has_tray": false,
     "hidden_imports": [],
     "base_w": 760,
     "base_h": 640,
     "min_w": 580,
     "min_h": 480,
     "default_resizable": true
   }
   ```
   * **Kötelező mezők:** `"id"` (`<app_id>`), `"name"` (`MyApp`), `"version"` (`"1.0"`).
   * **Opcionális / ajánlott mezők:**
     * `"icon"`: `"icon.ico"` (ha létezik `apps/<app_id>/icon.ico`, azt használja; különben a `fallback_icon_drawer` rajzol egyet).
     * `"has_tray"`: `true` / `false`. Ha `true`, a `build/build_one.py` automatikusan csomagolja a platformnak megfelelő `pystray` modulokat Windowsra és Linuxra is — ezért a **`"hidden_imports"` mezőt hagyd `[]`-ként**, kivéve ha extra külső csomag kell.
     * `"mutex_name"`: egyedi példányzár-azonosító Windowson (alapból `Local\<AppName>_SingleInstance`).
     * Ablakméret-konvenciók: fix/kis kompakt appoknál `"min_width"` (pl. `390`), egységes többnyelvű magassághoz `"base_h"` (pl. `495`), `"max_grow"` (pl. `2.2`), `"default_resizable": false` (egyedi `_relayout`-tal); normál/átméretezhető appoknál elég `"base_w"`, `"base_h"`, `"min_w"`, `"min_h"`, `"default_resizable": true` (a `BaseApp._relayout()` magától kezeli!).
2. **`apps/<app_id>/main.py`** – az alkalmazás teljes forráskódja (`BaseApp` leszármazottal, modulszintű `sanitize(raw)` és `main()` függvényekkel; a `REPO_ROOT` `sys.path`-hoz adása csak `if not getattr(sys, "frozen", False):` feltétellel!).
3. **`apps/<app_id>/README.md`** (opcionálisan `docs/screenshots/<app_id>.png`) – kétnyelvű (`[EN]` + `[HU]`) felhasználói útmutató a meglévő appok `README.md` felépítése alapján.
4. **`apps/<app_id>/CHANGELOG.md`** – kétnyelvű (`[EN]` + `[HU]`) változásnapló, amely **kötelezően** tartalmaz `## [Unreleased]` és `## [1.0] - YYYY-MM-DD` szakaszt (a `tools/status.py --check` ellenőrzi a `[{version}]` meglétét!).
5. **`locales_patch.json`** – az új alkalmazás kulcsainak fordítása mind az **5 nyelvre** (`en`, `hu`, `de`, `no`, `es`).
6. **1-1 Markdown táblázatsor** a gyökér `README.md` (`[EN]`) és `README.hu.md` (`[HU]`) *Application Catalog / Alkalmazások katalógusa* táblázatába.

### Beillesztési és ellenőrzési munkafolyamat
```bash
# 1. Új fordítások befűzése + patch fájl törlése + státusz ellenőrzése
python tools/add_locales.py locales_patch.json --delete

# 2. Teljes előellenőrzés (osztály- & modulszintű AST / pyflakes, lokalizáció + placeholderek, changelogok, --make-icon & sanitize füstteszt)
python tools/check.py

# 3. Opcionális helyi bináris csomagolás (Windowson dist/windows/<Name>.exe, Linuxon dist/linux/<Name>)
python build/build_one.py <app_id>
```
*(GitHubon a `.github/workflows/check.yml` minden push/PR-nél futtatja a `tools/check.py`-t, a `.github/workflows/release.yml` pedig `v*` tag pusholásakor automatikusan fordítja a Windows + Linux kiadásokat.)*

---

## 3. Elérhető importok a `pycraftapps_core` csomagból (`__all__` — mind a 35 export)

```python
from pycraftapps_core import (
    __version__,
    theme,
    LANGS,
    detect_language,
    t,
    assets_dir,
    locales_dir,
    repo_root,
    resolve_app_icon,
    resolve_brand_logo,
    IS_WIN,
    acquire_single_instance,
    base_sanitize,
    clamp_int,
    data_dir,
    ensure_bool,
    load_settings,
    log,
    log_exception,
    pick_choice,
    save_settings,
    scale_pct,
    BaseApp,
    Card,
    Dialog,
    Option,
    PopRow,
    Segmented,
    Stepper,
    apply_titlebar_theme,
    bind_mousewheel,
    close_open_popup,
    fit_and_center,
    make_option,
    run_app,
)
from pycraftapps_core.icons import make_tile_icon, write_icon, apply_window_icons
```

---

## 4. Központi hierarchikus téma (`pycraftapps_core/theme.py`) tokenek

Minden színtoken `(light_mode, dark_mode)` szín-pár, fagyasztott (`frozen`) szerepalapú csoportokba rendezve:

* **Szerepalapú paletták (`bg`, `hover`, `text`, `text_disabled`):**
  * `theme.PRIMARY` *(+ `.arrow_bg`, `.arrow_hover` a lenyíló menü nyíl-részéhez)* – márkaszínek (`#0078D4` Fluent kék)
  * `theme.SUCCESS` *(+ `.fg` olvasható zöld szöveghez)* – fő/siker műveletek (`START`, `FETCH` / `LEKÉRÉS`, `Hozzáadás`)
  * `theme.DANGER` *(+ `.fg` olvasható piros szöveghez)* – leállítás, törlés, figyelmeztető szöveg
  * `theme.NEUTRAL` – gyorsgombok, `Stepper` `−`/`+` léptetők
  * `theme.CARD_BTN` – lista/kártyasorokon belüli gombok (`Open` / `Megnyitás`)
* **Felületek (`theme.SURFACE`):**
  * `theme.SURFACE.window`, `theme.SURFACE.card`, `theme.SURFACE.row`, `theme.SURFACE.row_hover`, `theme.SURFACE.thumb`, `theme.SURFACE.popup_border`
* **Szövegszínek (`theme.TEXT`):**
  * `theme.TEXT.primary`, `theme.TEXT.muted`, `theme.TEXT.disabled`, `theme.TEXT.on_accent`, `theme.TEXT.danger` (`DANGER.fg`), `theme.TEXT.success` (`SUCCESS.fg`), `theme.TEXT.watched` *(WCAG AA YouTube-vörös megtekintett-jelölés)*
* **Speciális komponensek:**
  * `theme.ENTRY`: `.bg`, `.border`, `.border_width` (`1`)
  * `theme.SEGMENTED`: `.bg`, `.text`, `.text_disabled`, `.selected_text`
  * `theme.ICON`: `.bg`, `.corner_ratio`
* **Előre összeállított gombstílusok (`**theme.BTN_STYLES[kind]`):**
  * `"primary"`, `"success"`, `"danger"`, `"neutral"`, `"card_btn"`
  *(Mindegyik automatikusan tartalmazza a `fg_color`, `hover_color`, `text_color`, `text_color_disabled` és `corner_radius` kulcsokat — ne add át ezeket duplán!)*
* **Méretek, rádiuszok, fontok és skálázás:**
  * `theme.HEIGHT`: `.nav` (`32`), `.control` (`28`), `.action_btn` (`36`), `.hero_btn` (`42`)
  * `theme.RADIUS`: `.card`, `.btn`, `.btn_lg`, `.row`, `.entry`, `.thumb`, `.segmented`, `.option`, `.pop_row` *(egységesen `6` px)*
  * `theme.FONT`: `.family` (`"Segoe UI"` Windowson, `"DejaVu Sans"` Linuxon), `.base` (`12`), `.title` (`13`), `.header` (`15`), `.btn_lg` (`16`), `.countdown` (`42`), `.warn_countdown` (`48`)
  * `theme.SCALE`: `.min` (`70`), `.max` (`130`), `.step` (`10`)
* **Segédfüggvények:** `theme.color_pair(c)`, `theme.hex_to_rgba(color, alpha=255)`, `theme.apply_theme_to_ctk()`.

---

## 5. `BaseApp`, Widgetek, Szálkezelés és Platformszabályok

### `BaseApp(settings, app_meta, icon_path=None)`
* **Kész attribútumok:**
  `self.s`, `self.meta`, `self.app_id`, `self.app_name`, `self.app_version`, `self.base_w`, `self.base_h`, `self.min_w`, `self.min_h`, `self.lang`, `self.ui_pct`, `self.ui_factor`, `self.cmdq` (`queue.Queue`), `self._closing`, `self._page`, `self.pages`, `self._nav_values`, `self.nav`, `self.shell`, `self._cfg_job`, `self._last_size`, `self.v_theme`, `self.v_resizable`, `self.v_scale`, `TICK_MS = 100`, `CONFIGURE_DEBOUNCE_MS = 40`.
  *(A `<Configure>` átméretezés/elmozdulás, `<Button-1>`, `<FocusOut>`, `<Unmap>` popup-bezárás és a `WM_DELETE_WINDOW` (`self._on_close`) kötéseit a `BaseApp.__init__` automatikusan elvégzi — ne kösd be újra az alprogramban!)*
* **Örökölt UI- és ablakkezelő metódusok:**
  * `self._create_shell_pages(nav_labels: list[str]) -> list[ctk.CTkFrame]` – bezárja a nyitott popupot, újraépíti `self.shell`-t `12 px` margóval, létrehozza a felső `self.nav` (`Segmented`) lapváltót és az egyes oldalkereteket (`self.pages`).
  * `self._show_page(idx: int)` és `self._on_nav(label: str)` – készen adott lapváltás és `_resync_widgets` ütemezés.
  * `self._apply_window_geometry(w, h, min_w, min_h, max_w=10000, max_h=10000, center=False)` – képernyőhöz igazítás/középre helyezés, `minsize`/`maxsize`/`tk.Tk.resizable`, `geometry`, DWM címsor-szinkron (`_sync_titlebar`) és widget-újrarajzolás.
  * `self._relayout(center=False)` – **készen működik alapból** minden `app.json`-ban `base_w`/`base_h`/`min_w`/`min_h` méreteket használó ablaknál (csak akkor írd felül, ha `AutoShutdown`-szerű dinamikus természetes magasságmérés kell!).
  * `self._rebuild_ui()` – **készen működik alapból** nyelvváltáskor (`self._build_ui()` + `self._relayout()`).
  * `self._on_close()` – **készen működik alapból** normál ablakoknál (`_closing = True`, `close_open_popup()`, `_save()`, `destroy()` — csak tálcás/háttérfutásos appnál írd felül).
  * `self._t(key, **kw) -> str` – fordítás az aktuális nyelven (`{app}` automatikusan behelyettesítődik `self.app_name`-mel).
  * `self._message(text, title_key="err_title")` – témakövető értesítő `Dialog`.
  * `self.style_window(win, min_w=0)` – saját `CTkToplevel` ablak méretezése, középre igazítása, DPI-ikonozása és DWM címsor-szinkronja.
  * `self._sync_titlebar(win=None)` – Windows DWM világos/sötét címsor szinkronizálása.
  * `self.settings_row(page, text, desc="", pady=5) -> ctk.CTkFrame` – kétoszlopos beállítási sor (`height=0` tömör sorokkal) opcionális, írásjel (pont) nélküli rövid halványított (`theme.TEXT.muted`) leírással alul, dinamikus `wraplength`-kezeléssel.
  * `self.settings_switch_row(page, text, variable: tk.BooleanVar, command, desc="") -> ctk.CTkSwitch` – egységes beállítás-kapcsoló sor (opcionális leírással, a 110 px-es lenyílók alá középre igazított `36×18`-as kapcsolóval).
  * `self.build_common_settings(page, extra_builder=None)` – felépíti a közös **Beállítások** fület leírásokkal ellátva (*Nyelv*, *Téma*, *Felület mérete* csúszka, `extra_builder(page)` vagy alap *Átméretezhető ablak* kapcsoló, legalul pedig `assets/logo.png` (`assets/logo.svg` vektoros forrásból) + `<App> <v>  ·  Core <v>`).
  * `self._resync_widgets()`, `self._set_label(label, text)`, `self._save_base()`, `self._apply_dynamic()`.
* **Kötelezően megvalósítandó hookok:**
  * `_build_ui(self) -> None`: felépíti a felületet a `self._create_shell_pages([...])` használatával, beállítja `self.nav.set(...)` és `self._show_page(self._page)` hívásokat.
  * `_save(self) -> None`: meghívja `self._save_base()`, frissíti `self.s`-t az app saját változóival, majd meghívja `save_settings(self.app_name, self.s)`.

### Közös vezérlők (`pycraftapps_core.widgets`)
* `Segmented(master, values, command=None, height=theme.HEIGHT.control)` – `.set(value)`, `.get()`, `.configure(state=...)`
* `make_option(master, values, command, width=110) -> Option` – kétárnyalatú lenyíló menü `transient` 1 px szegélyű, hosszú listáknál görgethető (soronkénti megállópontokkal + ▲/▼ nyilakkal ellátott) felugró listával, amely Alt+Tab / fókuszvesztés / minimalizálás esetén automatikusan bezáródik; támogatja a `.set_icons(icons_map, show=True)` opcionális sor- és gombikonokat is (`_dropdown_callback` kattintáskor is frissíti a gomb ikont). A skálázáskori sarokrádiusz-igazítást a `BaseApp._apply_scale()` automatikusan végzi.
* `Card(master, **kwargs)` – alapértelmezetten `corner_radius=theme.RADIUS.card` és `fg_color=theme.SURFACE.card`.
* `Dialog(app, title, message, buttons, cancel_value=None, callback=None)` – `buttons` elemei: `(felirat, visszateresi_ertek, gomb_stilus)` (`"primary"`, `"success"`, `"danger"`, `"neutral"`).
* `Stepper(master, variable: tk.IntVar, minimum, maximum, wrap=False, step=1, on_change=None)` – `.get()`, `.set(v)`, `.peek()`, `.set_enabled(bool)`.
* `bind_mousewheel(scrollable_frame, widget=None)` – frissíti a `CTkScrollableFrame` `scrollregion`-jét és az önrejtő (▲/▼ nyilas) görgetősáv láthatóságát. Nagyobb lista darabolt betöltésekor az első csomag után hívd `sf.update_idletasks()` -> `bind_mousewheel(sf)` -> `sf._sync_width()`, a lista végén `self.after(50, self._resync_widgets)`, kiürítésekor `sf._reset_scroll()`.
* `fit_and_center(win, min_w=0, max_h_margin=80)` és `close_open_popup()`.

### Szálkezelés, beállítások és cross-platform szabályok
* **Háttérszálak:** Soha ne módosíts Tkinter/CTk widgetet háttérszálból! Küldj üzenetet `self.cmdq.put(...)` segítségével, és dolgozd fel `self.after(self.TICK_MS, self._tick)` ciklusban (`if self._closing: return`). Háttérművelet közben zárold a forrásválasztót vagy ellenőrizd az azonosítót (`cid == self.selected_id`), hogy ne keveredjen elavult eredmény.
* **Beállítás-fertőtlenítés (`sanitize(raw)`):** Használd a `base_sanitize(raw, default_resizable=...)`, `clamp_int()`, `pick_choice()`, `ensure_bool()` függvényeket — ezek elutasítják a hibás típusokat és a `bool`-okat szám helyett.
* **Jobb kattintás és fájlvégek:** Helyi menühöz / jelöléshez Windows és Linux alatt a `<Button-3>` eseményt használd. Szöveges exportnál az alapértelmezett `open(path, "w", encoding="utf-8")` használandó (Windowson CRLF, Linuxon LF).
* **Rendszertálca (`has_tray: true`):** Futó folyamatnál ablakbezáráskor **csak Windowson** használj `withdraw()`-t ellenőrzött `_tray_ready` jelzővel; Linuxon mindig `self.iconify()` fusson (`if IS_WIN and self.tray and self._tray_ready: ... else: self.iconify()`), visszanyitáskor (`show_window()`) hívd meg `self._set_icon(self)` és `self._sync_titlebar(self)`-t.
* **Ikon-rajzoló (`fallback_icon_drawer(d, S, bold)`):** `S = 1024` négyzetrácsra rajzol (`d: ImageDraw.ImageDraw`), a kis méreteknél (`bold == True`, <= 32 px) egyszerűbb/vastagabb vonalakkal. A `--make-icon` kapcsolót a `run_app()` automatikusan kezeli (`if __name__ == "__main__": main()`).

---

## 6. Minimális induló sablon (`apps/<app_id>/main.py`)

```python
# -*- coding: utf-8 -*-
"""
MyApp - rövid leírás.

Windows 10/11 & Linux — Python 3.10+
    pip install "customtkinter>=5.2.2,<7" pillow
"""
from __future__ import annotations

import json
import os
import queue
import sys
import tkinter as tk

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if not getattr(sys, "frozen", False):
    REPO_ROOT = os.path.dirname(os.path.dirname(APP_DIR))
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)

import customtkinter as ctk
from PIL import ImageDraw

from pycraftapps_core import (
    BaseApp,
    Card,
    base_sanitize,
    ensure_bool,
    log_exception,
    run_app,
    save_settings,
    theme,
)

TICK_MS = 100


def draw_myapp_symbol(d: ImageDraw.ImageDraw, S: int, bold: bool) -> None:
    white = (255, 255, 255, 255)
    pad = 240 if bold else 260
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=80, fill=white)


def sanitize(raw: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    s = base_sanitize(raw, default_resizable=True)
    s.update({
        "example_flag": ensure_bool(raw.get("example_flag"), True),
    })
    return s


class MyAppWindow(BaseApp):
    TICK_MS = TICK_MS
    CONFIGURE_DEBOUNCE_MS = 60

    def __init__(self, settings: dict, app_meta: dict, icon_path=None):
        super().__init__(settings, app_meta, icon_path=icon_path)
        self.v_flag = tk.BooleanVar(value=settings["example_flag"])
        self._build_ui()
        self._relayout(center=True)
        self.after(self.TICK_MS, self._tick)

    def _build_ui(self) -> None:
        self._create_shell_pages([self._t("myapp_tab_main"), self._t("page_settings")])

        card = Card(self.pages[0])
        card.pack(fill="both", expand=True)
        ctk.CTkLabel(
            card,
            text=self._t("myapp_hello"),
            font=ctk.CTkFont(size=theme.FONT.title, weight="bold"),
            text_color=theme.TEXT.primary,
        ).pack(pady=24)

        self.build_common_settings(self.pages[1], extra_builder=self._build_extra_settings)
        self.nav.set(self._nav_values[self._page])
        self._show_page(self._page)

    def _build_extra_settings(self, page) -> None:
        self.settings_switch_row(
            page, self._t("resizable"), self.v_resizable, self._on_resizable,
            desc=self._t("desc_resizable"),
        )
        self.settings_switch_row(
            page, self._t("myapp_opt"), self.v_flag, self._save,
            desc=self._t("desc_myapp_opt"),
        )

    def _save(self) -> None:
        self._save_base()
        self.s.update({"example_flag": bool(self.v_flag.get())})
        save_settings(self.app_name, self.s)

    def _tick(self) -> None:
        if self._closing:
            return
        try:
            while True:
                try:
                    _msg = self.cmdq.get_nowait()
                except queue.Empty:
                    break
        except Exception:
            log_exception(self.app_name, "tick")
        finally:
            if not self._closing:
                self.after(self.TICK_MS, self._tick)


def main() -> None:
    with open(os.path.join(APP_DIR, "app.json"), "r", encoding="utf-8") as f:
        meta = json.load(f)
    run_app(
        MyAppWindow,
        app_meta=meta,
        sanitize_fn=sanitize,
        app_dir=APP_DIR,
        fallback_icon_drawer=draw_myapp_symbol,
    )


if __name__ == "__main__":
    main()
```

---

## 7. `locales_patch.json` formátuma

Mind az 5 nyelvet (`en`, `hu`, `de`, `no`, `es`) add meg benne. A `tools/add_locales.py` támogatja a nyelv-alapú (**A formátum**) és a kulcs-alapú (**B formátum**, `{kulcs: {nyelv: szöveg}}`) szerkezetet is:
```json
{
  "en": {
    "myapp_status_ready": "Ready"
  },
  "hu": {
    "myapp_status_ready": "Kész"
  },
  "de": {
    "myapp_status_ready": "Bereit"
  },
  "no": {
    "myapp_status_ready": "Klar"
  },
  "es": {
    "myapp_status_ready": "Listo"
  }
}
```

---

## 8. Már létező közös nyelvi kulcsok (`pycraftapps_core/locales/*.json`)

Az alábbi **127 kulcs** már benne van mind az 5 nyelv szótárában (közvetlenül használhatók `self._t("...")`-vel):

`act_hibernate`, `act_logoff`, `act_restart`, `act_shutdown`, `act_sleep`, `action`, `add_btn`, `add_ph`, `added`, `adding`, `already`, `already_tray`, `api_hint`, `api_key`, `api_need`, `at_hint`, `bad_date`, `cache_enabled`, `channel`, `d14`, `d30`, `d7`, `date_ph`, `date_range`, `desc_cache_enabled`, `desc_dry_run`, `desc_language`, `desc_postpone_len`, `desc_prevent_sleep`, `desc_resizable`, `desc_theme`, `desc_ui_scale`, `desc_warn_before`, `dry_msg`, `dry_run`, `dry_title`, `dup`, `err_exec`, `err_key`, `err_net`, `err_other`, `err_quota`, `err_title`, `err_zero`, `export`, `export_err`, `export_title`, `exported`, `fetch`, `fetching`, `force`, `force_warn`, `found`, `found_cached`, `from_date`, `hib_hint`, `hours`, `idle`, `invalid`, `k_live`, `k_short`, `k_video`, `language`, `live_now`, `min_n`, `minutes`, `missed`, `mode_at`, `mode_in`, `need_channel`, `no`, `no_channels`, `no_types`, `no_uploads`, `none`, `not_found`, `ok`, `open`, `page_channels`, `page_list`, `page_settings`, `page_timer`, `postpone_len`, `prevent_sleep`, `preview`, `q15`, `q1h`, `q2h`, `q30`, `quit_msg`, `quit_title`, `range_order`, `remove`, `remove_msg`, `removed`, `resizable`, `sort_new`, `sort_old`, `st_videos`, `start`, `stop`, `t_live`, `t_short`, `t_video`, `theme`, `theme_dark`, `theme_light`, `theme_system`, `to_date`, `today`, `tomorrow`, `tray_bg`, `tray_open`, `tray_quit`, `tray_stop`, `txt_file`, `ui_scale`, `upcoming`, `version`, `views`, `warn_before`, `warn_cancel`, `warn_head`, `warn_now`, `warn_off`, `warn_postpone`, `yes`

### Paraméterezett kulcsok (`{placeholder}` referencia)
* `added` → `{name}` (`"Added: {name}"`)
* `already` / `already_tray` → `{app}` *(a `self._t()` automatikusan kitölti `self.app_name`-mel)*
* `dry_msg` → `{cmd}`
* `err_exec` / `err_other` / `export_err` → `{err}`
* `exported` → `{path}`
* `found` → `{n}` (`"{n} results"`)
* `found_cached` → `{n}`, `{time}` (`"{n} results · cached ({time})"`)
* `min_n` → `{n}` (`"{n} min"`)
* `missed` → `{time}`
* `remove_msg` → `{name}` (`"Are you sure you want to remove {name}?"`)
* `removed` → `{name}` (`"Removed: {name}"`)
* `version` → `{app}`, `{v}` *(`{app}` automatikus a `self._t()`-ben)*
* `views` → `{n}` (`"{n} views"`)
* `warn_head` → `{action}` (`"Coming up: {action}"`)
* `warn_postpone` → `{n}` (`"Postpone +{n} min"`)
