# Changelog — UploadChecker

[← Back to README](README.md) · [Root Core Changelog](../../CHANGELOG.md)

---

## [Unreleased]

---

## [1.1] - 2026-12-22

### [EN]
#### Changed
* Moved video thumbnail and channel avatar image decoding and 4× LANCZOS corner/circle masking onto background worker threads (`_decode_thumb_pil`, `_decode_avatar_pils`) with thread-safe mask caching (`_THUMB_MASK_CACHE`, `_CIRCLE_MASK_CACHE`), keeping the UI thread responsive during list loads and scrolling.
* Reused a single shared card title font (`self._font_card_title`) across all result and channel rows instead of allocating a new `CTkFont` per row.
* Debounced YouTube API key saves by `300 ms` (`_schedule_key_save` / `_flush_key_save`), flushing immediately on `<FocusOut>`, `<Return>`, and window close instead of rewriting `settings.json` on every keystroke.

### [HU]
#### Módosítva
* A videó-bélyegképek és csatornaavatarok dekódolását, valamint a 4× LANCZOS sarok-/körmaszkolást áthelyeztük a háttérszálakra (`_decode_thumb_pil`, `_decode_avatar_pils`) szálbiztos maszk-gyorsítótárral (`_THUMB_MASK_CACHE`, `_CIRCLE_MASK_CACHE`), így nagy listák betöltésekor és görgetéskor is reszponzív marad a felület.
* Minden találati és csatornasor egyetlen megosztott `CTkFont` példányt használ (`self._font_card_title`) soronkénti új font létrehozása helyett.
* A YouTube API-kulcs mentése `300 ms`-os debounce-ot kapott (`_schedule_key_save` / `_flush_key_save`), fókuszvesztéskor, `Enter` lenyomásakor és bezáráskor pedig azonnal kiíródik — így nem írja újra a `settings.json` fájlt minden egyes billentyűleütésnél.

---

## [1.0] - 2026-12-01

### [EN]
#### Added
* Initial `1.0` release built on the shared `pycraftapps_core` desktop framework for **Windows and Linux**.
* Unified chronological listing of saved YouTube channels' regular Videos, Live streams, and Shorts via YouTube Data API v3, with date range filtering (`Period [date] to [date]`, `Enter` saves & unfocuses date inputs without premature fetching), quick range presets (**7 days**, **14 days**, **30 days**), **Oldest first** / **Newest first** sorting, and formatted view counts (`views`).
* Accurate Shorts classification combining the channel's built-in `UUSH...` Shorts playlist and EU consent cookie (`SOCS=CAI`) checks, plus friendly empty-channel handling (`no_uploads`), channel-removal confirmation (`remove_msg`), and channel-selector lock with stale-result guard while fetching.
* Circular anti-aliased channel avatars displayed in both the channel dropdown (`Option.set_icons`) and the **Channels** tab, backed by a daily disk cache (`cache/YYYY-MM-DD/`) for today's video lists, thumbnails, and channel icons (enabled by default via the **Caching** toggle in Settings with 1-sentence explanations under every setting, auto-pruning prior days on startup).
* High-contrast YouTube-red watched-video tracking (`TEXT.watched`: `#B80024` / `#FF6680`) with row hover highlight (`SURFACE.row_hover`) and non-clipping chunked list layout (`_sync_width`), smooth card-snapped mouse-wheel and ▲/▼ arrow scrollbar scrolling across rows: left-click opens the video in the browser and marks it watched; right-click toggles watched/unwatched status without opening.
* Asynchronous thumbnail loader with bounded cache (`MAX_THUMB_CACHE = 300`, automatically re-fetching evicted thumbnails on re-sort/filter), clickable Google Cloud Console hint in Settings, always-today `To` date initialization on startup, and formatted `.txt` export (including view counts and native platform line endings).

### [HU]
#### Hozzáadva
* Első kiadás (`1.0`) a közös `pycraftapps_core` asztali keretrendszerre építve **Windows és Linux** rendszerekre (`BaseApp` közös ablak-/oldalkezeléssel).
* Mentett YouTube csatornák normál videóinak, élő adásainak és Shortjainak egységes, kronológiai listázása a YouTube Data API v3 segítségével, dátumszűréssel (`Idősáv [dátum] -tól [dátum] -ig`, `Enter` lenyomására a dátummező elmenti a dátumot és leveszi a fókuszt anélkül, hogy idő előtt lekérést indítana), gyorsgombokkal (**7 nap**, **14 nap**, **30 nap**), **Régebbi elöl** / **Újabb elöl** rendezéssel és formázott megtekintésszámmal (`views`).
* Pontos Short-felismerés a csatorna beépített `UUSH...` lejátszási listája és EU-s süti (`SOCS=CAI`) alapú ellenőrzés kombinációjával, barátságos üres-csatorna üzenettel (`no_uploads`), csatornatörlés előtti megerősítő ablakkal (`remove_msg`) és lekérés közbeni csatornazárolással / elavult eredmények szűrésével.
* Kerek, élsimított csatornaikonok megjelenítése mind a csatornaválasztó legördülőben (`Option.set_icons`), mind a **Csatornák** fülön, valamint napi lemezes gyorsítótárazás (`cache/YYYY-MM-DD/`) az aznapi videólistákhoz, bélyegképekhez és csatornaikonokhoz (a **Beállítások** fülön rövid leírásokkal ellátott **Gyorsítótárazás** kapcsolóval, induláskor automatikus előző napi tisztítással).
* Magas kontrasztú, YouTube-piros megtekintett-jelölés (`TEXT.watched`: `#B80024` / `#FF6680`), sorkiemeléssel (`SURFACE.row_hover`), vágásmentes csomagolt listaméretezéssel (`_sync_width`) és ▲/▼ léptetőnyilas, kártyánkénti folyamatos görgetéssel: bal kattintásra megnyitja a videót a böngészőben és elmenti látottként, jobb kattintásra megnyitás nélkül váltja a látott/nem látott állapotot.
* Aszinkron bélyegkép-betöltő memóriakorlátos gyorsítótárral (`MAX_THUMB_CACHE = 300`, újrarendezésnél/szűrésnél a kidobott képek automatikus újratöltésével), kattintható Google Cloud Console segédlinkkel a Beállításokban, induláskor mindig mai napra álló `Ig` dátummal és formázott `.txt` exportálással (megtekintésszámmal, natív platform szerinti sorvégekkel).
