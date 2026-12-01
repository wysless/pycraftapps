# AutoShutdown (`v1.0`)

[← Back to PyCraftApps Home](../../README.md) · [Changelog](CHANGELOG.md) · [Magyar leírás ↓](#hu-magyar-leírás)

<table>
  <tr>
    <td align="center" valign="top" width="50%">
      <strong>Timer</strong><br><br>
      <img src="../../docs/screenshots/autoshutdown.png" alt="AutoShutdown v1.0 Timer Screenshot" width="388">
    </td>
    <td align="center" valign="top" width="50%">
      <strong>Settings</strong><br><br>
      <img src="../../docs/screenshots/autoshutdown-settings.png" alt="AutoShutdown v1.0 Settings Screenshot" width="388">
    </td>
  </tr>
</table>

---

## [EN] English Documentation

A clean, multilingual **Windows and Linux** desktop utility for scheduling a **shut down, restart, sign out, hibernate, or sleep**, featuring system tray integration and an always-on-top pre-action warning dialog.

### Key Features

* **5 Power Actions (Cross-Platform):**
  * **Shut down** (`shutdown /s` on Windows · `systemctl poweroff` on Linux)
  * **Restart** (`shutdown /r` on Windows · `systemctl reboot` on Linux)
  * **Sign out** (`shutdown /l` on Windows · `loginctl terminate-user` on Linux)
  * **Hibernate** (`shutdown /h` on Windows · `systemctl hibernate` on Linux)
  * **Sleep** (`SetSuspendState` on Windows · `systemctl suspend` on Linux)
* **Two Scheduling Modes:**
  * **In X time:** Set hours and minutes via steppers, mouse wheel, or direct typing, plus 1-click presets (**15 min**, **30 min**, **1 hour**, **2 hours**).
  * **At exact time:** Pick an exact clock time (`HH:MM`). If that time has already passed today, it is automatically scheduled for tomorrow.
* **Force Close Option:** Optional `/f` flag (Windows: shut down, restart, sign out) or `-i` flag (Linux: shut down, restart; `loginctl terminate-user` already ends the session), with an unsaved-work warning indicator.
* **Pre-Action Warning & Postpone Dialog:** Pops up 1 or 5 minutes before execution (or can be turned off) with three actions:
  * **Cancel** — stops the active timer.
  * **Postpone (+10 / +15 / +30 / +60 min)** — extends the target time.
  * **Now** — triggers the selected power action immediately.
* **Background Mode (System Tray / Taskbar):** Closing the window (`X`) while a timer is active hides the app to the system tray on Windows (displaying the remaining time in the tray tooltip), while on Linux—where system tray support depends on the desktop environment—it safely minimizes the window to the taskbar so it can always be reopened.
* **Sleep Prevention & Safety Guards:** Prevents the system from sleeping automatically while the timer is active (`SetThreadExecutionState` on Windows · `systemd-inhibit` on Linux), skips execution if the PC woke up more than 2 minutes past the scheduled target, and includes a **Test mode** that previews the command without shutting down.

### Step-by-Step Usage

1. Launch **`AutoShutdown.exe`** (Windows) or **`AutoShutdown`** (Linux) — or from source: `python apps/autoshutdown/main.py`.
2. Choose **In X time** or **At exact time** and set your desired time. The top card displays a live countdown and exact target timestamp.
3. Select the desired operation in the **Action** dropdown (default: *Shut down*).
4. Click the green **START** button.
5. You may safely close the window (`X`) — the timer keeps running in the background (in the system tray on Windows, or minimized on the taskbar on Linux) and can be reopened or stopped anytime.

### Settings & Tips

In the **Settings** tab you can customize:
* **Language:** Auto-detected from the OS on first launch (falls back to English for unsupported OS languages); manually switchable between English, Hungarian, German, Norwegian, and Spanish.
* **Theme & Interface Size:** System / Light / Dark appearance mode, 70%–130% UI scaling, and optional resizable window.
* **Warning & Postpone:** Warning lead time (`Off`, `1 min`, `5 min`) and postpone duration (`10`, `15`, `30`, `60 min`).

> **Hibernation Tip:** If *Hibernate* fails because hibernation is disabled on your Windows system, open an elevated (Administrator) Command Prompt and run:
> ```cmd
> powercfg /hibernate on
> ```

* **Settings & Log Location:**
  * **Windows:** `%APPDATA%\AutoShutdown\settings.json` and `AutoShutdown.log`
  * **Linux:** `~/.config/AutoShutdown/settings.json` and `AutoShutdown.log`

---

## [HU] Magyar leírás

Letisztult, többnyelvű **Windows és Linux** segédprogram a számítógép időzített **leállításához, újraindításához, kijelentkeztetéséhez, hibernálásához vagy alvó módba helyezéséhez** — rendszertálca-integrációval és művelet előtti figyelmeztető ablakkal.

### Főbb funkciók

* **5 támogatott energiaművelet (platformfüggetlen):**
  * **Leállítás** (`shutdown /s` Windowson · `systemctl poweroff` Linuxon)
  * **Újraindítás** (`shutdown /r` Windowson · `systemctl reboot` Linuxon)
  * **Kijelentkezés** (`shutdown /l` Windowson · `loginctl terminate-user` Linuxon)
  * **Hibernálás** (`shutdown /h` Windowson · `systemctl hibernate` Linuxon)
  * **Alvó mód** (`SetSuspendState` Windowson · `systemctl suspend` Linuxon)
* **Két időzítési mód:**
  * **X idő múlva:** Óra és perc megadása léptetőgombokkal, görgővel vagy billentyűzettel, plusz 1 kattintásos gyorsgombok (**15 perc**, **30 perc**, **1 óra**, **2 óra**).
  * **Pontos időpont:** Konkrét óra:perc beállítása. Ha a megadott időpont ma már elmúlt, a program automatikusan a következő napra ütemezi.
* **Erőltetett bezárás opció:** Bekapcsolható a nem válaszoló programok kényszerített lezárása (`/f` Windowson leállításnál, újraindításnál és kijelentkezésnél; `-i` Linuxon leállításnál és újraindításnál, mivel a `loginctl terminate-user` önmagában lezárja a munkamenetet), figyelmeztető jelzéssel.
* **Figyelmeztető ablak és halasztás:** A végrehajtás előtt 1 vagy 5 perccel (vagy kikapcsolhatóan) felugrik egy mindig legfelül maradó visszaszámláló ablak három gombbal:
  * **Megszakítás** – leállítja az időzítőt.
  * **Halasztás (+10 / +15 / +30 / +60 perc)** – eltolja a célidőpontot.
  * **Most** – azonnal végrehajtja a választott műveletet.
* **Háttérben futás (Rendszertálca / Tálca):** Ha futó időzítő mellett bezárod az ablakot (`X`), a program nem áll le: Windowson a rendszertálcára (System Tray) húzódik vissza (és az ikon fölé húzva az egeret mutatja a hátralévő időt), míg Linuxon — ahol a rendszertálca megléte az asztali környezettől függ — biztonságosan a tálcára minimalizálódik.
* **Alvó mód tiltása és védelem:** Futás közben megakadályozza a számítógép automatikus elalvását (Windowson `SetThreadExecutionState`, Linuxon `systemd-inhibit`), ha pedig a gép mégis aludt és a beállított időpont több mint 2 perccel korábban lejárt, biztonsági okból nem hajtja végre utólag a leállítást.
* **Próbamód (Test Mode):** Bekapcsolásakor a visszaszámlálás végén nem kapcsolja ki a gépet, hanem egy felugró ablakban megmutatja, pontosan milyen parancsot futtatott volna.

### Használat lépésről lépésre

1. Indítsd el az **`AutoShutdown.exe`** (Windows) vagy **`AutoShutdown`** (Linux) fájlt (forráskódból: `python apps/autoshutdown/main.py`).
2. Válaszd ki az időzítés típusát (**X idő múlva** vagy **Pontos időpont**), és állítsd be az időt. A felső kártyán élőben látod a visszaszámlálást és a tervezett végrehajtás pontos időpontját.
3. A **Művelet** lenyíló menüben válaszd ki a kívánt műveletet (alapértelmezett: *Leállítás*).
4. Nyomd meg a zöld **INDÍTÁS** gombot.
5. Nyugodtan bezárhatod az ablakot (`X`) — az időzítő a háttérben tovább fut (Windowson a rendszertálcáról, Linuxon a tálcáról bármikor visszanyitható vagy leállítható).

### Beállítások és tippek

A **Beállítások** fülön személyre szabható:
* **Nyelv:** Első indításkor automatikusan felismeri az operációs rendszer nyelvét (nem támogatott nyelv esetén angolra áll); kézzel váltható: Magyar, Angol, Német, Norvég, Spanyol.
* **Téma és méret:** Rendszer / Világos / Sötét téma, 70%–130% közötti felületi skálázás és átméretezhető ablak.
* **Figyelmeztetés és halasztás:** A figyelmeztető ablak megjelenési ideje (`Ki`, `1 perc`, `5 perc`) és a halasztás hossza (`10`, `15`, `30`, `60 perc`).

> **Tipp hibernáláshoz:** Ha a *Hibernálás* művelet hibát jelez, mert a Windowsban le van tiltva a hibernálás, nyiss egy rendszergazdai parancssort, és futtasd:
> ```cmd
> powercfg /hibernate on
> ```

* **Beállítások és naplófájl helye:**
  * **Windows:** `%APPDATA%\AutoShutdown\settings.json` és `AutoShutdown.log`
  * **Linux:** `~/.config/AutoShutdown/settings.json` és `AutoShutdown.log`
