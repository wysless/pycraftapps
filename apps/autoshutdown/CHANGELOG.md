# Changelog — AutoShutdown

[← Back to README](README.md) · [Root Core Changelog](../../CHANGELOG.md)

---

## [Unreleased]

---

## [1.0] - 2026-12-01

### [EN]
#### Added
* Initial `1.0` release built on the shared `pycraftapps_core` desktop framework for **Windows and Linux** with uniform window dimensions across all 5 languages (`base_h: 495`).
* Five supported power actions across platforms: Shut down (`shutdown /s` / `systemctl poweroff`), Restart (`shutdown /r` / `systemctl reboot`), Sign out (`shutdown /l` / `loginctl terminate-user`), Hibernate (`shutdown /h` / `systemctl hibernate`), and Sleep (`SetSuspendState` / `systemctl suspend`), with optional force-close (`/f` on Windows, `-i` on Linux).
* Dual scheduling modes: **In X time** (steppers, scroll wheel, keyboard input, and quick presets for 15 min, 30 min, 1 hour, 2 hours) and **At exact time** (automatically rolling over to tomorrow if the chosen time has already passed today).
* Always-on-top pre-action warning dialog with **Cancel**, **Postpone (+10 / +15 / +30 / +60 min)**, and **Now** actions, live language refresh, and UI scale synchronization.
* Background operation when closing while active (system tray with live remaining-time tooltip and cached icon restoration on Windows; safe taskbar minimize on Linux), sleep prevention while running (`SetThreadExecutionState` on Windows; `systemd-inhibit` on Linux), missed-schedule protection after sleep/hibernation, **Test mode** dry-run preview, helpful 1-sentence descriptions under every Settings option, and clean `BaseApp` window/navigation consolidation.

### [HU]
#### Hozzáadva
* Első kiadás (`1.0`) a közös `pycraftapps_core` asztali keretrendszerre építve **Windows és Linux** rendszerekre (`BaseApp` összevont oldal- és ablakgeometria-kezeléssel, egységes ablakmérettel mind az 5 nyelven: `base_h: 495`).
* 5 támogatott energiaművelet: Leállítás (`shutdown /s` / `systemctl poweroff`), Újraindítás (`shutdown /r` / `systemctl reboot`), Kijelentkezés (`shutdown /l` / `loginctl terminate-user`), Hibernálás (`shutdown /h` / `systemctl hibernate`) és Alvó mód (`SetSuspendState` / `systemctl suspend`), opcionális erőltetett alkalmazásbezárással (`/f` Windowson, `-i` Linuxon leállításnál/újraindításnál).
* Két időzítési mód: **X idő múlva** (léptetőgombokkal, görgővel, billentyűzettel és gyorsgombokkal: 15 perc, 30 perc, 1 óra, 2 óra) és **Pontos időpont** (automatikus másnapi átfordulással).
* Mindig legfelül maradó figyelmeztető ablak **Megszakítás**, **Halasztás (+10 / +15 / +30 / +60 perc)** és **Most** gombokkal, élő nyelv- és skálaszinkronizációval.
* Háttérfutás futó időzítő melletti bezáráskor (Windowson rendszertálca élő hátralévő idő kijelzéssel, Linuxon biztonságos tálcára minimalizálással), alvó mód tiltása futás közben (Windowson `SetThreadExecutionState`, Linuxon `systemd-inhibit`), kihagyott időpont elleni védelem, **Próbamód** előnézet és rövid leírás minden Beállítások opció alatt.
