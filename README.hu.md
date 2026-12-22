<p align="center">
  <img src="assets/logo.svg" alt="PyCraftApps Logo" width="320">
</p>

<h1 align="center">PyCraftApps</h1>

<p align="center">
  Egységesített, többnyelvű <strong>Windows és Linux</strong> asztali segédprogram-család közös Python/CustomTkinter keretrendszerrel (<code>pycraftapps_core</code>), Pillow 4× LANCZOS élsimított megjelenítéssel, központi témázással és egykattintásos csomagolással.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/verzi%C3%B3-1.1-259A4C?style=flat-square" alt="Verzió 1.1">
  <img src="https://img.shields.io/badge/licenc-Apache--2.0-0078D4?style=flat-square" alt="Apache-2.0 Licenc">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Windows%2010%2F11-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux">
  <img src="https://img.shields.io/badge/nyelvek-EN%20%7C%20HU%20%7C%20DE%20%7C%20NO%20%7C%20ES-555555?style=flat-square" alt="5 nyelv">
</p>

<p align="center">
  🌐 <a href="README.md">← English Homepage (Elsődleges angol főoldal)</a> · <strong>Magyar leírás</strong>
</p>

---

## Alkalmazások katalógusa

Minden alkalmazás natívan fut **Windowson** és **Linuxon** (önálló, telepítés nélkül futtatható Windows `.exe` és Linux bináris kiadásokkal a [Releases](https://github.com/wysless/pycraftapps/releases) oldalon), és egységes kezelőfelülettel, 5 nyelvű támogatással (angol, magyar, német, norvég, spanyol), valamint világos/sötét témával rendelkezik.

| Alkalmazás | Verzió | Leírás | Útmutató és napló | Letöltés |
| :--- | :---: | :--- | :--- | :--- |
| **[AutoShutdown](apps/autoshutdown/README.md)** | `1.0` | Számítógép időzített leállítása, újraindítása, kijelentkeztetése, hibernálása vagy alvó módba helyezése háttérfutással és halasztható figyelmeztető ablakkal. | [Használati útmutató](apps/autoshutdown/README.md) · [Changelog](apps/autoshutdown/CHANGELOG.md) | [Releases](https://github.com/wysless/pycraftapps/releases) |
| **[UploadChecker](apps/uploadchecker/README.md)** | `1.1` | Mentett YouTube csatornák videóinak, élő adásainak és Shortjainak egységes, kronológiai listázása pontos dátummal, megtekintésszámmal, bélyegképekkel, megtekintett-jelöléssel és TXT exporttal. | [Használati útmutató](apps/uploadchecker/README.md) · [Changelog](apps/uploadchecker/CHANGELOG.md) | [Releases](https://github.com/wysless/pycraftapps/releases) |

### Képernyőképek

<table>
  <tr>
    <td align="center" valign="top" width="36%">
      <strong><a href="apps/autoshutdown/README.md">AutoShutdown v1.0</a></strong><br><br>
      <img src="docs/screenshots/autoshutdown.png" alt="AutoShutdown v1.0 képernyőkép" width="100%">
    </td>
    <td align="center" valign="top" width="64%">
      <strong><a href="apps/uploadchecker/README.md">UploadChecker v1.1</a></strong><br><br>
      <img src="docs/screenshots/uploadchecker.png" alt="UploadChecker v1.1 képernyőkép" width="100%">
    </td>
  </tr>
</table>

---

## Gyors indítás

### Felhasználóknak (kész futtatható fájlok)
1. Nyisd meg a repó jobb oldalán található **[Releases](https://github.com/wysless/pycraftapps/releases)** menüpontot.
2. Töltsd le a kívánt program fájlját (`AutoShutdown.exe` / `UploadChecker.exe` Windowson, illetve `AutoShutdown-linux.tar.gz` / `UploadChecker-linux.tar.gz` Linuxon).
3. Indítsd el közvetlenül — nincs szükség Python telepítésére. A beállítások automatikusan a rendszernek megfelelő mappába mentődnek:
   * **Windows:** `%APPDATA%\<AlkalmazásNeve>\settings.json`
   * **Linux:** `~/.config/<AlkalmazásNeve>/settings.json` (vagy `$XDG_CONFIG_HOME/<AlkalmazásNeve>/settings.json`)

> **Megjegyzés a Windows SmartScreen és vírusirtók jelzéseiről:** Mivel a kész `.exe` fájlok PyInstallerrel (`--onefile`) készülnek és nem rendelkeznek kereskedelmi kódaláíró tanúsítvánnyal, a Windows SmartScreen az első indításkor megjelenítheti a *„A Windows megvédte a számítógépet”* figyelmeztetést (kattints a **További információ → Futtatás mindenképp** gombra), és egyes vírusirtók téves riasztást adhatnak. A teljes forráskód nyílt, így bármikor ellenőrizheted és saját magad is lefordíthatod az alábbi lépésekkel.

### Fejlesztőknek és Linux felhasználóknak (futtatás forráskódból és fordítás)
1. Klónozd a repót, és telepítsd a függőségeket:
   ```bash
   git clone https://github.com/wysless/pycraftapps.git
   cd pycraftapps
   pip install -r requirements-dev.txt
   ```
   *(Debian/Ubuntu Linux rendszeren győződj meg róla, hogy a `python3-tk` telepítve van: `sudo apt install python3-tk`.)*
2. Indíts el egy alkalmazást közvetlenül Pythonból (Windows vagy Linux alatt):
   ```bash
   python apps/autoshutdown/main.py
   python apps/uploadchecker/main.py
   ```
3. Futtasd az előellenőrző tesztcsomagot (`pyflakes`, struktúra, fordítások, indítási füstteszt):
   ```bash
   python tools/check.py
   ```
4. Csomagold be az összes alkalmazást önálló futtatható fájlba:
   * Futtasd dupla kattintással a **`build/rebuild_all.bat`** fájlt Windowson (vagy parancssorból Windows/Linux alatt: `python build/build_all.py`).
   * A kész binárisok Windowson a `dist/windows/` (`AutoShutdown.exe`, `UploadChecker.exe`), Linuxon a `dist/linux/` (`AutoShutdown`, `UploadChecker`) mappába kerülnek.
   * GitHubon egy új verziócímke (pl. `v1.0`) létrehozásakor a GitHub Actions (`.github/workflows/release.yml`) automatikusan lefordítja a Windows és Linux csomagokat, és kiteszi őket a **Releases** fülre.

---

## Projektstruktúra

```text
PyCraftApps/
├── .github/workflows/
│   ├── check.yml                ← Gyors CI ellenőrzés (tools/check.py) push / PR esetén
│   └── release.yml              ← Automatikus Windows + Linux build és GitHub Release munkafolyamat
├── pycraftapps_core/            ← Közös keretrendszer (v1.1)
│   ├── __init__.py              ← Keretrendszer verziószáma (__version__ = "1.1")
│   ├── theme.py                 ← Központi színpárok (light/dark), beviteli mezők, sarokrádiuszok
│   ├── widgets.py               ← BaseApp, Segmented, Option, Dialog, Stepper, Card, DWM címsor-szinkron
│   ├── i18n.py                  ← Központi fordítómotor és támogatott nyelvek (LANGS)
│   ├── settings.py              ← Atomi JSON mentés/betöltés, logolás, egyetlen példány zárolása
│   ├── paths.py                 ← PyInstaller-biztos útvonalak, .ico és logó feloldás
│   ├── icons.py                 ← Többméretű .ico generátor és Win32 DPI ikonbetöltő
│   └── locales/                 ← ÖSSZES szöveg egy helyen (en, hu, de, no, es)
├── apps/
│   ├── autoshutdown/            ← AutoShutdown v1.0 (main.py, app.json, README.md, CHANGELOG.md)
│   └── uploadchecker/           ← UploadChecker v1.1 (main.py, app.json, README.md, CHANGELOG.md)
├── assets/
│   ├── logo.svg                 ← Hivatalos PyCraftApps vektoros logó (README-khez)
│   └── logo.png                 ← Nagy felbontású PNG változat az asztali appokhoz
├── docs/
│   └── screenshots/             ← Alkalmazás-képernyőképek a README dokumentációhoz
├── licenses/                    ← Külső függőségek teljes licencszövegei (MIT, HPND, GPL-3.0, LGPL-3.0)
├── build/
│   ├── build_one.py             ← Egy kiválasztott app csomagolása a dist/windows/ vagy dist/linux/ mappába
│   ├── build_all.py             ← Az összes app csomagolása a dist/windows/ vagy dist/linux/ mappába
│   └── rebuild_all.bat          ← Egykattintásos Windows build szkript
├── tools/
│   ├── add_locales.py           ← Új fordítási kulcsok befűzése az összes nyelvbe
│   ├── check.py                 ← Előellenőrző futtató (pyflakes + status + indítási tesztek)
│   ├── make_ai_context.py       ← Egyetlen AI_CONTEXT.md fájl generálása új appok készítéséhez
│   └── status.py                ← Teljes projekt-, changelog- és fordítás-ellenőrző (--check)
├── CHANGELOG.md                 ← A közös keretrendszer (pycraftapps_core) változásnaplója [EN / HU]
├── CORE_API.md                  ← Fejlesztői tervrajz új alkalmazások készítéséhez
├── LICENSE                      ← Apache License 2.0 (Copyright 2026 wysless)
├── THIRD-PARTY.md               ← Külső függőségek licencei (MIT, HPND, LGPL-3.0)
├── .gitignore                   ← Kihagyott cache-, build- és fordítási mappák listája
├── README.md                    ← Angol főoldal
├── README.hu.md                 ← Magyar főoldal
├── requirements.txt             ← Futtatási függőségek (CustomTkinter, Pillow, pystray)
├── requirements-dev.txt         ← Fejlesztői és build függőségek (PyInstaller, pyflakes)
└── pyproject.toml
```

---

## Testreszabás és bővítés

* **Központi dizájn módosítása (`pycraftapps_core/theme.py`):**
  Ha módosítod a szerepalapú `PRIMARY`, `SUCCESS`, `DANGER`, `SURFACE`, `TEXT`, `ENTRY` vagy `RADIUS` csoportokat (például `0`-ra állítod a sarokrádiuszokat), a `build/rebuild_all.bat` (vagy `python build/build_all.py`) futtatása után az összes alkalmazás új megjelenéssel fordul le. A közös változásokat a gyökér [`CHANGELOG.md`](CHANGELOG.md) fájlban tudod vezetni.
* **Egyedi alkalmazás-ikonok:**
  Helyezz el egy saját `icon.ico` fájlt az adott program mappájába (pl. `apps/autoshutdown/icon.ico`). A keretrendszer és a PyInstaller automatikusan ezt használja a beépített vektoros ikon helyett.
* **Új nyelv felvétele:**
  Vedd fel az új nyelvkódot és nevet a `pycraftapps_core/i18n.py` fájl `LANGS` szótárába, és hozd létre a `pycraftapps_core/locales/<nyelv>.json` fájlt — a `tools/add_locales.py` és a `tools/status.py` automatikusan innen olvassa a nyelveket.
* **Új alkalmazás készíttetése AI-val:**
  1. Futtasd a `python tools/make_ai_context.py` parancsot, ami egyetlen `AI_CONTEXT.md` fájlba összefűzi a `CORE_API.md`-t, a `theme.py`-t, az `en.json`-t és egy referencia-alkalmazást.
  2. Csatold az `AI_CONTEXT.md` fájlt egy új beszélgetésben, és írd le, mit tudjon az új program.
  3. Másold be a kapott `app.json`, `main.py`, `README.md` és `CHANGELOG.md` fájlokat az `apps/<app_id>/` mappába, fűzd be a fordításokat (`python tools/add_locales.py locales_patch.json --delete`), és ellenőrizd a `python tools/check.py` paranccsal.

---

## Licenc és védjegy

* **Forráskód:** A projekt az **Apache License, Version 2.0** feltételei szerint szabadon felhasználható és módosítható (részletek a [`LICENSE`](LICENSE) fájlban).
* **Védjegy és márkaelemek:** Az Apache 2.0 licenc 6. szakasza értelmében a **„PyCraft”** / **„PyCraftApps”** név és a hivatalos logó (`assets/logo.svg`, `assets/logo.png`) márkaelemekre a licenc nem ad védjegyhasználati engedélyt.
* **Harmadik féltől származó csomagok:** A felhasznált könyvtárak (`CustomTkinter` – MIT, `Pillow` – HPND, `pystray` – LGPL-3.0) licenceit és az önálló Windows `.exe` és Linux bináris terjesztésekre vonatkozó megjegyzéseket a [`THIRD-PARTY.md`](THIRD-PARTY.md) tartalmazza.
