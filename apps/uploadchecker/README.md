# UploadChecker (`v1.0`)

[← Back to PyCraftApps Home](../../README.md) · [Changelog](CHANGELOG.md) · [Magyar leírás ↓](#hu-magyar-leírás)

<p align="center">
  <img src="../../docs/screenshots/uploadchecker.png" alt="UploadChecker v1.0 List Screenshot" width="760">
</p>

<table>
  <tr>
    <td align="center" valign="top" width="50%">
      <strong>Channels</strong><br><br>
      <img src="../../docs/screenshots/uploadchecker-channels.png" alt="UploadChecker v1.0 Channels Screenshot" width="100%">
    </td>
    <td align="center" valign="top" width="50%">
      <strong>Settings</strong><br><br>
      <img src="../../docs/screenshots/uploadchecker-settings.png" alt="UploadChecker v1.0 Settings Screenshot" width="100%">
    </td>
  </tr>
</table>

---

## [EN] English Documentation

A **Windows and Linux** desktop YouTube channel tracker and chronological upload browser. It merges regular videos, live streams, and Shorts of any saved channel into a single chronological feed with exact upload timestamps, view counts, thumbnails, watched-status tracking, and `.txt` export.

### Why UploadChecker?

YouTube splits uploads across separate tabs (*Videos*, *Live*, *Shorts*) and shows vague relative dates (*"2 weeks ago"*, *"1 month ago"*). **UploadChecker** solves this by:
* Combining **Videos**, **Live** streams, and **Shorts** into one unified timeline with circular channel icons.
* Displaying exact local upload/start timestamps (`YYYY.MM.DD HH:MM`), video durations, and view counts.
* Keeping today's fetched lists, thumbnails, and channel icons in a daily cache (`Caching` in Settings, auto-cleared the next day) for instant reopening.
* Remembering which videos you have already watched (highlighted in red).

### Step 1: Get a Free YouTube Data API v3 Key

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and sign in with your Google account.
2. Create a new project (e.g. `UploadChecker`).
3. Go to **APIs & Services → Library**, search for **`YouTube Data API v3`**, and click **Enable**.
4. Go to **APIs & Services → Credentials**, click **+ Create Credentials → API key**, and copy your key (`AIza...`).
5. Launch **UploadChecker**, open the **Settings** tab, and paste the key into the **YouTube API key** field (saved automatically).

### Step 2: Using the App

1. **Add Channels (`Channels` tab):** Enter a channel `@handle`, full YouTube URL (e.g. `https://www.youtube.com/@ChannelName`), or `UC...` channel ID and press Enter or click **Add**. Removing a channel shows a confirmation dialog and clear status feedback (`Added` / `Removed`).
2. **Fetch & Filter (`List` tab):**
   * Select a saved channel from the dropdown.
   * Adjust the **From** and **To** dates (`YYYY.MM.DD`) or click **7 days**, **14 days**, or **30 days**. *(On startup, **To** always defaults to today so newly published uploads are never missed.)*
   * Toggle **Videos**, **Live**, and **Shorts** checkboxes (filters the loaded list immediately without extra API calls) and switch between **Oldest first** and **Newest first**.
   * Click **FETCH**.
3. **Track Watched Videos (Red Highlight):**
   * **Left-click** a row or the **Open** button to open the video in your browser and mark its title **red**.
   * **Right-click** any row to manually toggle its watched/unwatched state without opening it.
4. **Export to TXT:** Click **Export to TXT** at the bottom right to save the filtered list (title, URL, exact timestamp, duration, type, view count) to a `.txt` file.

* **Settings, Cache & Log Location:**
  * **Windows:** `%APPDATA%\UploadChecker\settings.json`, `cache\`, and `UploadChecker.log`
  * **Linux:** `~/.config/UploadChecker/settings.json`, `cache/`, and `UploadChecker.log`

---

## [HU] Magyar leírás

Asztali YouTube csatorna-figyelő és kronológiai feltöltés-listázó alkalmazás **Windows és Linux** rendszerekre. Egyetlen időrendi listában egyesíti egy kiválasztott csatorna normál videóit, élő adásait és Shortjait pontos dátummal, megtekintésszámmal, bélyegképekkel, megtekintési állapottal és TXT exportálással.

### Miért készült?

A YouTube webes felülete külön fülekre (*Videók*, *Élő*, *Shorts*) bontja a feltöltéseket, és csak pontatlan, relatív időjelzőket (*„2 hete”*, *„1 hónapja”*) mutat. Ha egy csatorna tartalmait szigorú időrendben szeretnéd végignézni, nehéz követni, mi mikor jelent meg és hol tartasz. Az **UploadChecker** ezt oldja meg:
* Összefésüli a **Videók**, **Élő** adások és **Shortok** listáját egyetlen nézetbe, kerek csatornaikonokkal.
* Minden elemnél kiírja a pontos feltöltési / kezdési dátumot és időt (`ÉÉÉÉ.HH.NN ÓÓ:PP`), a hosszt és a megtekintésszámot.
* Az aznapi lekért videólistákat, bélyegképeket és csatornaikonokat napi gyorsítótárban tárolja (**Gyorsítótárazás** kapcsoló a Beállításokban, másnap automatikusan törlődik), így azonnali a betöltés.
* Megjegyzi, mely videókat nézted már meg (piros címmel jelölve).

### Első lépés: Ingyenes YouTube API-kulcs beállítása

Az alkalmazás a hivatalos **YouTube Data API v3** felületet használja, amihez egy ingyenes Google API-kulcs szükséges:

1. Nyisd meg a [Google Cloud Console](https://console.cloud.google.com/) oldalt, és jelentkezz be a Google-fiókoddal.
2. Hozz létre egy új projektet (pl. `UploadChecker`).
3. A bal oldali menüben nyisd meg az **APIs & Services → Library** pontot, keress rá a **`YouTube Data API v3`** szolgáltatásra, és kattints az **Enable** (Engedélyezés) gombra.
4. Lépj az **APIs & Services → Credentials** menüpontba, kattints a **+ Create Credentials → API key** gombra, és másold ki a kapott kulcsot (`AIza...`).
5. Indítsd el az **UploadChecker** programot, válts a **Beállítások** fülre, és illeszd be a kulcsot a **YouTube API-kulcs** mezőbe (automatikusan mentődik).

### Használat lépésről lépésre

1. **Csatornák hozzáadása (`Csatornák` fül):** Írd be a csatorna `@felhasznalonev` azonosítóját, a teljes YouTube URL-jét (pl. `https://www.youtube.com/@CsatornaNeve`) vagy a `UC...` kezdetű csatornaazonosítóját, majd nyomj Entert vagy kattints a **Hozzáadás** gombra. Csatorna törlésekor rákérdezéssel véd a véletlen törlés ellen, és színes állapotüzenet jelzi a hozzáadást vagy törlést.
2. **Videók lekérése és szűrése (`Lista` fül):**
   * Válaszd ki a mentett csatornát a legördülő listából.
   * Add meg a **Tól** és **Ig** dátumokat (`ÉÉÉÉ.HH.NN`), vagy használd a gyorsgombokat (**7 nap**, **14 nap**, **30 nap**). *(Induláskor az **Ig** mező mindig a mai napra áll, így nem maradnak ki a legfrissebb feltöltések.)*
   * Pipáld ki, miket szeretnél látni (**Videók**, **Élő**, **Shortok**) — a pipa módosításakor a lista azonnal, újabb API-hívás nélkül frissül —, és válts a **Régebbi elöl** / **Újabb elöl** rendezés között.
   * Nyomd meg a **LEKÉRÉS** gombot.
3. **Megtekintett videók jelölése (Piros színkód):**
   * **Bal kattintás** a videó sorára vagy a **Megnyitás** gombra: megnyitja a videót az alapértelmezett böngészőben, a címét pedig azonnal **pirosra** váltja és elmenti.
   * **Jobb kattintás** bármelyik sorra: megnyitás nélkül is átválthatod a videó állapotát *látottra* (piros) vagy *nem látottra* (alapértelmezett szövegszín).
4. **Exportálás TXT-be:** A lista alján található **Exportálás TXT-be** gombbal a szűrt találatokat (cím, YouTube link, pontos dátum, hossz, típus, megtekintésszám) egy átlátható `.txt` fájlba mentheted.

* **Beállítások, gyorsítótár és naplófájl helye:**
  * **Windows:** `%APPDATA%\UploadChecker\settings.json`, `cache\` és `UploadChecker.log`
  * **Linux:** `~/.config/UploadChecker/settings.json`, `cache/` és `UploadChecker.log`
