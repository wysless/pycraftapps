# -*- coding: utf-8 -*-
# Copyright 2026 wysless
# SPDX-License-Identifier: Apache-2.0
"""
UploadChecker - list the uploads (videos, live streams, shorts) of saved YouTube channels
between two dates, newest or oldest first, with thumbnails, and export the list to a TXT file.

Windows 10/11 & Linux — Python 3.10+
    pip install "customtkinter>=5.2.2,<7" pillow

Needs a free YouTube Data API v3 key (see the Settings page of the app).
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import sys
import threading
import tkinter as tk
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as dtime, timedelta, timezone
from io import BytesIO

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if not getattr(sys, "frozen", False):
    REPO_ROOT = os.path.dirname(os.path.dirname(APP_DIR))
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from pycraftapps_core import (
    BaseApp,
    Dialog,
    Segmented,
    base_sanitize,
    bind_mousewheel,
    data_dir,
    ensure_bool,
    log_exception,
    make_option,
    pick_choice,
    run_app,
    save_settings,
    theme,
)

TICK_MS = 100
THUMB_W, THUMB_H = 128, 72
AVATAR_PIL_PX = 48
AVATAR_ROW_PX = 32
MAX_THUMB_CACHE = 300

API_BASE = "https://www.googleapis.com/youtube/v3"
MAX_PLAYLIST_PAGES = 60                   # 60 x 50 = 3000 newest uploads at most
SHORT_MAX = 180                           # shorts can be up to 3 minutes long
DATE_FMT = "%Y.%m.%d"

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
NO_DURATION = "--:--"


# --------------------------------------------------------------------------
# App-specific fallback icon drawer (play + list symbol)
# --------------------------------------------------------------------------
def draw_uploadchecker_symbol(d: ImageDraw.ImageDraw, S: int, bold: bool) -> None:
    white = (255, 255, 255, 255)
    if bold:
        d.polygon([(330, 230), (330, 794), (800, 512)], fill=white)
    else:
        d.polygon([(360, 215), (360, 645), (770, 430)], fill=white)
        for y, x1 in ((730, 800), (850, 650)):
            d.rounded_rectangle([240, y - 36, x1, y + 36], radius=36, fill=white)


# --------------------------------------------------------------------------
# Date & channel helpers
# --------------------------------------------------------------------------
_DATE_RE = re.compile(r"^\s*(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})\s*\.?\s*$")


def parse_user_date(text):
    m = _DATE_RE.match(text or "")
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    if not (1971 <= y <= 2999):
        return None
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def default_from_date() -> str:
    return (date.today() - timedelta(days=14)).strftime(DATE_FMT)


def default_to_date() -> str:
    return date.today().strftime(DATE_FMT)


def _safe_cache_name(item_id: str) -> str:
    return re.sub(r"[^\w-]", "_", item_id or "item")[:80]


def pick_channel_avatar(thumbs) -> str:
    thumbs = thumbs if isinstance(thumbs, dict) else {}
    for k in ("default", "medium", "high"):
        u = (thumbs.get(k) or {}).get("url")
        if isinstance(u, str) and u.startswith("http"):
            return u
    return ""


def clean_channel(c):
    if not isinstance(c, dict):
        return None
    cid = c.get("id")
    if not (isinstance(cid, str) and re.fullmatch(r"UC[\w-]{22}", cid)):
        return None
    title = c.get("title")
    if not isinstance(title, str) or not title.strip():
        title = cid
    uploads = c.get("uploads")
    if not (isinstance(uploads, str) and uploads):
        uploads = "UU" + cid[2:]
    handle = c.get("handle") if isinstance(c.get("handle"), str) else ""
    avatar = c.get("avatar")
    if not (isinstance(avatar, str) and avatar.startswith("http")):
        avatar = ""
    return {"id": cid, "title": title.strip(), "handle": handle, "uploads": uploads, "avatar": avatar}


def sanitize(raw: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    s = base_sanitize(raw, default_resizable=True)
    channels, seen = [], set()
    for c in raw.get("channels", []) if isinstance(raw.get("channels"), list) else []:
        c = clean_channel(c)
        if c and c["id"] not in seen:
            seen.add(c["id"])
            channels.append(c)
    selected = raw.get("selected")
    if selected not in seen:
        selected = channels[0]["id"] if channels else ""
    today = date.today()
    d_from = parse_user_date(raw.get("from_date") if isinstance(raw.get("from_date"), str) else "")
    if d_from and d_from > today:
        d_from = today
    key = raw.get("api_key")
    watched_raw = raw.get("watched", [])
    s.update({
        "api_key": key.strip()[:200] if isinstance(key, str) else "",
        "channels": channels,
        "selected": selected,
        "from_date": d_from.strftime(DATE_FMT) if d_from else default_from_date(),
        "to_date": default_to_date(),  # Always start on today's date so new uploads are never missed
        "video": ensure_bool(raw.get("video"), True),
        "live": ensure_bool(raw.get("live"), True),
        "short": ensure_bool(raw.get("short"), False),
        "sort": pick_choice(raw.get("sort"), ["old", "new"], "old"),
        "cache_enabled": ensure_bool(raw.get("cache_enabled"), True),
        "watched": [x for x in watched_raw if isinstance(x, str)] if isinstance(watched_raw, list) else [],
    })
    return s


# --------------------------------------------------------------------------
# YouTube Data API v3 access
# --------------------------------------------------------------------------
class ApiError(Exception):
    """kind: 'key' | 'quota' | 'network' | 'other'."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}")
        self.kind, self.detail = kind, detail


def _error_from_http(e: urllib.error.HTTPError) -> ApiError:
    try:
        body = json.loads(e.read().decode("utf-8", "replace"))
    except Exception:
        body = {}
    err = body.get("error", {}) if isinstance(body, dict) else {}
    if not isinstance(err, dict):
        err = {}
    msg = re.sub(r"<[^>]+>", "", str(err.get("message") or e.reason or e.code)).strip()
    reasons = [str(x.get("reason", "")) for x in err.get("errors", []) if isinstance(x, dict)]
    reasons += [str(x.get("reason", "")) for x in err.get("details", []) if isinstance(x, dict)]
    if any(r in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded")
           for r in reasons):
        kind = "quota"
    elif (any(r in ("keyInvalid", "API_KEY_INVALID", "accessNotConfigured", "ipRefererBlocked",
                    "SERVICE_DISABLED", "API_KEY_HTTP_REFERRER_BLOCKED") for r in reasons)
          or "api key" in msg.lower()):
        kind = "key"
    elif e.code == 404 or any(r in ("playlistNotFound", "channelNotFound") for r in reasons):
        kind = "not_found"
    else:
        kind = "other"
    return ApiError(kind, f"HTTP {e.code}: {msg}")


def api_get(endpoint: str, params: dict, key: str, user_agent: str = "PyCraftApps/1.0", timeout: int = 20) -> dict:
    query = urllib.parse.urlencode({**params, "key": key})
    req = urllib.request.Request(
        f"{API_BASE}/{endpoint}?{query}",
        headers={"Accept": "application/json", "User-Agent": user_agent},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise _error_from_http(e) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError("network", str(getattr(e, "reason", e))) from None
    except ValueError:
        raise ApiError("other", "unreadable response") from None


def parse_channel_input(text: str):
    """Return ('id', 'UC...'), ('handle', '@name'), ('legacy', 'name') or None."""
    t = (text or "").strip()
    if not t:
        return None
    if re.fullmatch(r"UC[\w-]{22}", t):
        return ("id", t)
    m = re.search(r"youtube\.com/channel/(UC[\w-]{22})(?=$|[/?#\s])", t, re.IGNORECASE)
    if m:
        return ("id", m.group(1))
    m = re.search(r"youtube\.com/(@[^/?#\s]+)", t, re.IGNORECASE)
    if m:
        return ("handle", urllib.parse.unquote(m.group(1)))
    m = re.search(r"youtube\.com/(?:c|user)/([^/?#\s]+)", t, re.IGNORECASE)
    if m:
        return ("legacy", urllib.parse.unquote(m.group(1)))
    if re.search(r"https?://|/", t, re.IGNORECASE) or " " in t:
        return None
    return ("handle", t if t.startswith("@") else "@" + t)


def _channel_from_item(item: dict) -> dict:
    sn = item.get("snippet") or {}
    cd = item.get("contentDetails") or {}
    cid = item.get("id")
    uploads = (cd.get("relatedPlaylists") or {}).get("uploads") or ("UU" + cid[2:])
    return {
        "id": cid,
        "title": sn.get("title") or cid,
        "handle": sn.get("customUrl") or "",
        "uploads": uploads,
        "avatar": pick_channel_avatar(sn.get("thumbnails")),
    }


def fetch_channel_avatars(cids: list, key: str, user_agent: str = "PyCraftApps/1.0") -> dict[str, str]:
    """Batch-fetch channel avatar URLs (1 API unit per up to 50 channels)."""
    out: dict[str, str] = {}
    for i in range(0, len(cids), 50):
        chunk = [c for c in cids[i:i + 50] if c]
        if not chunk:
            continue
        d = api_get("channels", {"part": "snippet", "id": ",".join(chunk)}, key, user_agent=user_agent)
        for it in d.get("items") or []:
            cid = it.get("id")
            if cid:
                url = pick_channel_avatar((it.get("snippet") or {}).get("thumbnails"))
                if url:
                    out[cid] = url
    return out


def resolve_channel(parsed, key: str, user_agent: str = "PyCraftApps/1.0"):
    """Resolve channel dict {id, title, handle, uploads} or None when nothing matches."""
    kind, value = parsed
    base = {"part": "snippet,contentDetails"}
    if kind == "id":
        d = api_get("channels", {**base, "id": value}, key, user_agent=user_agent)
    elif kind == "handle":
        d = api_get("channels", {**base, "forHandle": value}, key, user_agent=user_agent)
    else:
        d = api_get("channels", {**base, "forUsername": value}, key, user_agent=user_agent)
        if not d.get("items"):
            s = api_get(
                "search",
                {"part": "snippet", "type": "channel", "q": value, "maxResults": 1},
                key,
                user_agent=user_agent,
            )
            hits = s.get("items") or []
            cid = (
                (hits[0].get("id") or {}).get("channelId")
                or (hits[0].get("snippet") or {}).get("channelId")
            ) if hits else None
            if not cid:
                return None
            d = api_get("channels", {**base, "id": cid}, key, user_agent=user_agent)
    items = d.get("items") or []
    return _channel_from_item(items[0]) if items else None


def parse_iso(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


_DUR_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def parse_duration(s) -> int:
    m = _DUR_RE.match(s or "")
    if not m:
        return 0
    d, h, mi, sec = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + sec


def day_start(d: date) -> datetime:
    """00:00 of that day in the local time zone."""
    return datetime.combine(d, dtime.min).astimezone()


def fmt_duration(sec: int) -> str:
    h, rem = divmod(max(0, int(sec)), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_time(dt: datetime) -> str:
    return dt.astimezone().strftime("%Y.%m.%d %H:%M")


def fmt_views(n) -> str:
    try:
        return f"{max(0, int(n)):,}".replace(",", " ")
    except (TypeError, ValueError):
        return "0"


def fetch_playlist_ids(uploads: str, key: str, oldest: datetime, user_agent: str = "PyCraftApps/1.0") -> list:
    """Video IDs of the playlist, newest first, until older than `oldest` (with 14-day margin)."""
    ids, seen, token, pages = [], set(), None, 0
    margin = oldest - timedelta(days=14)
    while pages < MAX_PLAYLIST_PAGES:
        params = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
        if token:
            params["pageToken"] = token
        try:
            d = api_get("playlistItems", params, key, user_agent=user_agent)
        except ApiError as e:
            if e.kind == "not_found":
                break
            raise
        items = d.get("items") or []
        known = []
        for it in items:
            cd = it.get("contentDetails") or {}
            vid = cd.get("videoId")
            if vid and vid not in seen:
                seen.add(vid)
                ids.append(vid)
            pub = parse_iso(cd.get("videoPublishedAt"))
            if pub is not None:
                known.append(pub)
        token = d.get("nextPageToken")
        pages += 1
        if not token or (known and all(p < margin for p in known)):
            break
    return ids


def pick_thumb(thumbs, vid: str) -> str:
    thumbs = thumbs if isinstance(thumbs, dict) else {}
    for k in ("medium", "high", "standard", "default", "maxres"):
        u = (thumbs.get(k) or {}).get("url")
        if u:
            return u
    return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"


def fetch_video_details(ids: list, key: str, user_agent: str = "PyCraftApps/1.0") -> list:
    out = []
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        d = api_get(
            "videos",
            {"part": "snippet,contentDetails,liveStreamingDetails,statistics", "id": ",".join(chunk)},
            key,
            user_agent=user_agent,
        )
        for it in d.get("items") or []:
            sn = it.get("snippet") or {}
            lsd = it.get("liveStreamingDetails")
            st = it.get("statistics") or {}
            raw_views = st.get("viewCount")
            try:
                views = int(raw_views) if raw_views is not None else None
            except (TypeError, ValueError):
                views = None
            state = sn.get("liveBroadcastContent") or "none"
            when = parse_iso(sn.get("publishedAt"))
            if lsd:
                when = (
                    parse_iso(lsd.get("actualStartTime"))
                    or parse_iso(lsd.get("scheduledStartTime"))
                    or when
                )
            if when is None or not it.get("id"):
                continue
            vid = it["id"]
            out.append({
                "id": vid,
                "title": (sn.get("title") or vid).strip(),
                "time": when.astimezone(),
                "duration": parse_duration((it.get("contentDetails") or {}).get("duration")),
                "views": views,
                "live": bool(lsd) or state in ("live", "upcoming"),
                "live_state": state if state in ("live", "upcoming") else "none",
                "thumb": pick_thumb(sn.get("thumbnails"), vid),
                "url": f"https://www.youtube.com/watch?v={vid}",
            })
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def is_short(video_id: str, duration: int, opener=None) -> bool:
    """Check whether a <= 3 min video is a Short (passing EU consent cookie to avoid redirects)."""
    if duration > SHORT_MAX:
        return False
    fallback = duration <= 62
    try:
        op = opener or urllib.request.build_opener(_NoRedirect)
        req = urllib.request.Request(
            f"https://www.youtube.com/shorts/{video_id}",
            method="HEAD",
            headers={"User-Agent": BROWSER_UA, "Cookie": "SOCS=CAI; CONSENT=YES+1"},
        )
        with op.open(req, timeout=10) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        loc = (e.headers.get("Location", "") if e.headers else "") or ""
        if 300 <= e.code < 400 and "/watch" in loc:
            return False
        return fallback
    except Exception:
        return fallback


def fetch_short_playlist_ids(uploads: str, key: str, oldest: datetime, user_agent: str = "PyCraftApps/1.0") -> set:
    """Fetch IDs from the channel's built-in Shorts playlist (UUSH...) via the API."""
    if not uploads.startswith("UU"):
        return set()
    shorts_playlist = "UUSH" + uploads[2:]
    try:
        return set(fetch_playlist_ids(shorts_playlist, key, oldest, user_agent=user_agent))
    except ApiError:
        return set()


def collect_items(
    uploads: str, key: str, start: datetime, end: datetime,
    user_agent: str = "PyCraftApps/1.0", opener=None, return_meta: bool = False,
):
    """All uploads with start <= time < end, each classified as 'video', 'live', or 'short'."""
    ids = fetch_playlist_ids(uploads, key, start, user_agent=user_agent)
    items = [d for d in fetch_video_details(ids, key, user_agent=user_agent) if start <= d["time"] < end]
    short_ids = fetch_short_playlist_ids(uploads, key, start, user_agent=user_agent) if items else set()
    for d in items:
        if d["id"] in short_ids:
            d["short"] = True
    cands = [d for d in items if not d["live"] and not d.get("short") and d["duration"] <= SHORT_MAX]
    if cands:
        with ThreadPoolExecutor(max_workers=8) as ex:
            flags = list(ex.map(lambda d: is_short(d["id"], d["duration"], opener), cands))
        for d, f in zip(cands, flags):
            d["short"] = f
    for d in items:
        d["type"] = "live" if d["live"] else ("short" if d.get("short") else "video")
    return (items, not bool(ids)) if return_meta else items


def download_bytes(url: str, timeout: int = 15, limit: int = 3_000_000):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(limit)
    except Exception:
        return None


def build_export_text(items: list, label_fn, views_fn=None) -> str:
    blocks = []
    for it in items:
        dur = NO_DURATION if it["live_state"] in ("live", "upcoming") else fmt_duration(it["duration"])
        parts = [fmt_time(it["time"]), dur, label_fn(it)]
        if views_fn is not None and it.get("views") is not None and it["live_state"] != "upcoming":
            v_txt = views_fn(it["views"])
            if v_txt:
                parts.append(v_txt)
        blocks.append(f"{it['title']}\n{it['url']}\n" + "  |  ".join(parts))
    return "\n----------\n".join(blocks) + "\n"


def safe_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:80] or "uploads"


_MASK_LOCK = threading.Lock()
_THUMB_MASK_CACHE: dict[tuple[int, int, int], Image.Image] = {}
_CIRCLE_MASK_CACHE: dict[int, Image.Image] = {}


def _get_thumb_mask(target_w: int, target_h: int, radius: int) -> Image.Image:
    key = (target_w, target_h, radius)
    with _MASK_LOCK:
        mask = _THUMB_MASK_CACHE.get(key)
        if mask is None:
            k = 4
            hi = Image.new("L", (target_w * k, target_h * k), 0)
            ImageDraw.Draw(hi).rounded_rectangle(
                (0, 0, target_w * k - 1, target_h * k - 1),
                radius=radius * k,
                fill=255,
            )
            mask = hi.resize((target_w, target_h), Image.LANCZOS)
            _THUMB_MASK_CACHE[key] = mask
        return mask


def _get_circle_mask(size_px: int) -> Image.Image:
    with _MASK_LOCK:
        mask = _CIRCLE_MASK_CACHE.get(size_px)
        if mask is None:
            k = 4
            hi = size_px * k
            canvas = Image.new("L", (hi, hi), 0)
            ImageDraw.Draw(canvas).ellipse((0, 0, hi - 1, hi - 1), fill=255)
            mask = canvas.resize((size_px, size_px), Image.LANCZOS)
            _CIRCLE_MASK_CACHE[size_px] = mask
        return mask


def round_thumbnail(img: Image.Image, target_w: int, target_h: int, radius: int) -> Image.Image:
    """Resize and crop thumbnail to exact target size with anti-aliased rounded corners."""
    src = img.convert("RGBA")
    sw, sh = src.size
    if sw > 0 and sh > 0:
        scale = max(target_w / sw, target_h / sh)
        nw, nh = max(1, round(sw * scale)), max(1, round(sh * scale))
        src = src.resize((nw, nh), Image.LANCZOS)
        left = max(0, (nw - target_w) // 2)
        top = max(0, (nh - target_h) // 2)
        src = src.crop((left, top, left + target_w, top + target_h))
    else:
        src = src.resize((target_w, target_h), Image.LANCZOS)

    if radius <= 0:
        return src
    src.putalpha(_get_thumb_mask(target_w, target_h, radius))
    return src


def round_circle_image(img: Image.Image, size_px: int) -> Image.Image:
    """Center-crop image to a square and mask into a 4x LANCZOS anti-aliased circle."""
    src = img.convert("RGBA")
    sw, sh = src.size
    if sw != sh and sw > 0 and sh > 0:
        side = min(sw, sh)
        left = (sw - side) // 2
        top = (sh - side) // 2
        src = src.crop((left, top, left + side, top + side))
    src = src.resize((size_px, size_px), Image.LANCZOS)
    src.putalpha(_get_circle_mask(size_px))
    return src


def _decode_thumb_pil(data: bytes) -> Image.Image | None:
    try:
        with Image.open(BytesIO(data)) as raw_img:
            return round_thumbnail(raw_img, THUMB_W * 2, THUMB_H * 2, theme.RADIUS.thumb * 2)
    except Exception:
        return None


def _decode_avatar_pils(data: bytes) -> tuple[Image.Image, Image.Image] | None:
    try:
        with Image.open(BytesIO(data)) as raw_img:
            pill_pil = round_circle_image(raw_img, AVATAR_PIL_PX)
            row_pil = round_circle_image(raw_img, AVATAR_ROW_PX * 2)
            return pill_pil, row_pil
    except Exception:
        return None


def make_placeholder_avatar(title: str, size_px: int) -> Image.Image:
    """Crisp circular monogram placeholder displayed before a channel's avatar downloads."""
    k = 4
    hi = size_px * k
    img = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bg_rgba = theme.hex_to_rgba(theme.PRIMARY.bg, 255)
    d.ellipse((0, 0, hi - 1, hi - 1), fill=bg_rgba)
    ch = next((c.upper() for c in (title or "").strip() if c.isalnum()), "?")
    font = None
    for fname in ("segoeuib.ttf", "segoeui.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            font = ImageFont.truetype(fname, round(hi * 0.48))
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=round(hi * 0.48))
        except TypeError:
            font = ImageFont.load_default()
    d.text((hi / 2, hi / 2), ch, fill=(255, 255, 255, 255), font=font, anchor="mm")
    return img.resize((size_px, size_px), Image.LANCZOS)


def clamp_title(text: str, wrap_px: int) -> str:
    """Normalize whitespace and clamp title to fit cleanly within 2 lines with '...'."""
    clean = " ".join((text or "").split())
    # Average bold Segoe UI 13px character width is ~7.4 px; reserve safety margin for wide capitals
    chars_per_line = max(24, int(wrap_px / 7.8))
    max_chars = chars_per_line * 2 - 3
    if len(clean) <= max_chars:
        return clean
    cut = clean[:max_chars].rstrip()
    if " " in cut[max(0, len(cut) - 18):]:
        cut = cut.rsplit(" ", 1)[0]
    return cut + "..."


# --------------------------------------------------------------------------
# Main Window
# --------------------------------------------------------------------------
class UploadCheckerApp(BaseApp):
    TICK_MS = TICK_MS
    CONFIGURE_DEBOUNCE_MS = 60

    def __init__(self, settings: dict, app_meta: dict, icon_path=None):
        super().__init__(settings, app_meta, icon_path=icon_path)
        self.user_agent = f"{self.app_name}/{self.app_version}"

        self.channels = list(settings["channels"])
        self.selected_id = settings["selected"]
        self.watched: set = set(settings.get("watched", []))
        self.all_items: list = []
        self._visible: list = []
        self.has_result = False
        self.channel_empty = False
        self.fetching = False
        self.adding = False
        self.fetch_title = ""
        self.fetch_range = ("", "")
        self.thumb_imgs: dict = {}
        self.thumb_tried: set = set()
        self._thumb_gen = 0
        self.thumb_labels: dict = {}
        self.title_labels: list = []
        self._render_gen = 0
        self._render_idx = 0
        self._results_dirty = False
        self._status_key = None
        self._status_kw: dict = {}
        self._add_key = None
        self._add_kw: dict = {}
        self._add_kind: str = "muted"
        self._chan_labels: list = []

        s = settings
        self.v_from = tk.StringVar(value=s["from_date"])
        self.v_to = tk.StringVar(value=s["to_date"])
        self.v_video = tk.BooleanVar(value=s["video"])
        self.v_live = tk.BooleanVar(value=s["live"])
        self.v_short = tk.BooleanVar(value=s["short"])
        self.v_sort = tk.StringVar(value=s["sort"])
        self.v_cache = tk.BooleanVar(value=s["cache_enabled"])
        self.v_key = tk.StringVar(value=s["api_key"])
        self._key_save_job = None
        self.v_key.trace_add("write", lambda *a: self._schedule_key_save())
        self._font_card_title = ctk.CTkFont(size=theme.FONT.title, weight="bold")

        self._cache_root = os.path.join(data_dir(self.app_name), "cache")
        self._cached_at: str | None = None
        self.avatar_pil: dict[str, Image.Image] = {}
        self.avatar_ctk: dict[str, ctk.CTkImage] = {}
        self.avatar_tried: set[str] = set()
        self.chan_avatar_labels: dict[str, ctk.CTkLabel] = {}
        self._avatar_urls_queried: set[str] = set()
        self._avatar_sync_attempted = False
        self._last_pruned_day: str = ""

        if self.v_cache.get():
            self._prune_old_cache()
            self._preload_cached_avatars()
            if self.selected_id:
                self._load_cached_list(self.selected_id)

        self._build_ui()
        self._relayout(center=True)
        self._ensure_avatars()
        self.after(self.TICK_MS, self._tick)

    def _error_text(self, e: ApiError) -> str:
        base = {
            "key": self._t("err_key"),
            "quota": self._t("err_quota"),
            "network": self._t("err_net"),
        }.get(e.kind)
        if base is None:
            return self._t("err_other", err=e.detail)
        return f"{base}\n\n{e.detail}" if (e.detail and e.kind != "network") else base

    def _type_label(self, it: dict) -> str:
        label = self._t("k_" + it["type"])
        if it["live_state"] == "live":
            label += f" ({self._t('live_now')})"
        elif it["live_state"] == "upcoming":
            label += f" ({self._t('upcoming')})"
        return label

    # ---- window sizing & UI construction -----------------------------------
    def _wrap_len(self) -> int:
        sc = self._win_scale() * self.ui_factor
        w = self.winfo_width()
        if w < 300:
            w = round(self.base_w * self.ui_factor * self._win_scale())
        # Subtract shell padx (24), list_frame border/scrollbar (~30), thumb (8+128+10), open btn (80+10), title padx (8)
        return max(160, int(w / sc) - 310)

    def _apply_dynamic(self) -> None:
        wl = self._wrap_len()
        for lab, raw_title in list(self.title_labels):
            try:
                lab.configure(wraplength=wl, text=clamp_title(raw_title, wl))
            except tk.TclError:
                pass
        sc = self._win_scale() * self.ui_factor
        w = self.winfo_width()
        if w < 300:
            w = round(self.base_w * self.ui_factor * self._win_scale())
        page_wl = max(240, int(w / sc) - 48)
        for lbl in (getattr(self, "lbl_add", None), getattr(self, "lbl_hint", None)):
            if lbl is not None:
                try:
                    lbl.configure(wraplength=page_wl)
                except tk.TclError:
                    pass

    def _build_ui(self) -> None:
        pending_add = ""
        if hasattr(self, "ent_add"):
            try:
                if self.ent_add.winfo_exists():
                    pending_add = self.ent_add.get()
            except tk.TclError:
                pass
        self._render_gen += 1
        self.title_labels = []
        self.thumb_labels = {}
        self._create_shell_pages([self._t("page_list"), self._t("page_channels"), self._t("page_settings")])
        self._build_list_page(self.pages[0])
        self._build_channels_page(self.pages[1])
        if pending_add:
            self.ent_add.insert(0, pending_add)
        self.build_common_settings(self.pages[2], extra_builder=self._build_extra_settings)

        self.nav.set(self._nav_values[self._page])
        self._show_page(self._page)
        self._refresh_channel_option()
        self._render_channels()
        self._refresh_fetch_button()
        self._refresh_add_button()
        self._apply_add_msg()
        self._render_results()
        self._status_render()
        self._apply_dynamic()

    def _show_page(self, idx: int) -> None:
        super()._show_page(idx)
        if idx == 0 and self._results_dirty:
            self._render_results()

    # ---- list page ---------------------------------------------------------
    def _build_list_page(self, page) -> None:
        r1 = ctk.CTkFrame(page, fg_color="transparent")
        r1.pack(fill="x", pady=(0, 8))
        lbl_chan = ctk.CTkLabel(r1, text=self._t("channel"), anchor="w")

        r2 = ctk.CTkFrame(page, fg_color="transparent")
        r2.pack(fill="x", pady=(0, 8))
        lbl_range = ctk.CTkLabel(r2, text=self._t("date_range"), anchor="w")

        sc = max(0.1, lbl_chan._apply_widget_scaling(1.0))
        lbl_w = max(
            round(lbl_chan._font.measure(self._t("channel")) / sc),
            round(lbl_range._font.measure(self._t("date_range")) / sc),
        ) + 2
        lbl_chan.configure(width=lbl_w)
        lbl_range.configure(width=lbl_w)

        lbl_chan.pack(side="left", padx=(0, 12))
        self.opt_channel = make_option(r1, [self._t("no_channels")], self._on_channel)
        self.opt_channel.pack(side="left", fill="x", expand=True)

        lbl_range.pack(side="left", padx=(0, 12))
        self.ent_from = ctk.CTkEntry(
            r2, textvariable=self.v_from, width=102, height=theme.HEIGHT.control,
            justify="center", placeholder_text=self._t("date_ph"),
        )
        self.ent_from.pack(side="left")
        from_sfx = self._t("from_date")
        if from_sfx:
            ctk.CTkLabel(r2, text=from_sfx).pack(side="left", padx=(6, 10))
        self.ent_to = ctk.CTkEntry(
            r2, textvariable=self.v_to, width=102, height=theme.HEIGHT.control,
            justify="center", placeholder_text=self._t("date_ph"),
        )
        self.ent_to.pack(side="left", padx=(0 if from_sfx else 10, 0))
        to_sfx = self._t("to_date")
        if to_sfx:
            ctk.CTkLabel(r2, text=to_sfx).pack(side="left", padx=(6, 0))
        for key, days in (("d30", 30), ("d14", 14), ("d7", 7)):
            ctk.CTkButton(
                r2, text=self._t(key), width=68, height=theme.HEIGHT.control,
                command=lambda n=days: self._quick_range(n),
                **theme.BTN_STYLES["neutral"],
            ).pack(side="right", padx=(5, 0))
        self.ent_from.bind("<FocusOut>", lambda e: self._commit_date_fields(unfocus=False))
        self.ent_to.bind("<FocusOut>", lambda e: self._commit_date_fields(unfocus=False))
        self.ent_from.bind("<Return>", lambda e: self._commit_date_fields(unfocus=True))
        self.ent_to.bind("<Return>", lambda e: self._commit_date_fields(unfocus=True))

        r3 = ctk.CTkFrame(page, fg_color="transparent")
        r3.pack(fill="x", pady=(0, 12))
        for key, var in (("t_video", self.v_video), ("t_live", self.v_live), ("t_short", self.v_short)):
            ctk.CTkCheckBox(
                r3, text=self._t(key), variable=var, command=self._on_types,
            ).pack(side="left", padx=(0, 14))
        self._sort_labels = [self._t("sort_old"), self._t("sort_new")]
        self.seg_sort = Segmented(r3, self._sort_labels, command=self._on_sort, height=theme.HEIGHT.control)
        self.seg_sort.configure(width=256)
        self.seg_sort.pack(side="right")
        self.seg_sort.set(self._sort_labels[0 if self.v_sort.get() == "old" else 1])

        self.btn_fetch = ctk.CTkButton(
            page, text="", height=theme.HEIGHT.hero_btn,
            font=ctk.CTkFont(size=theme.FONT.btn_lg, weight="bold"),
            command=self._on_fetch,
            **{**theme.BTN_STYLES["success"], "corner_radius": theme.RADIUS.btn_lg},
        )
        self.btn_fetch.pack(fill="x", pady=(0, 8))
        self.lbl_status = ctk.CTkLabel(page, text="", text_color=theme.TEXT.muted, anchor="w")
        self.lbl_status.pack(fill="x", padx=2, pady=(0, 6))

        bottom = ctk.CTkFrame(page, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(12, 0))
        self.btn_export = ctk.CTkButton(
            bottom, text=self._t("export"), height=theme.HEIGHT.action_btn, width=165,
            command=self._on_export, **theme.BTN_STYLES["primary"],
        )
        self.btn_export.pack(side="right")

        self.list_frame = ctk.CTkScrollableFrame(
            page, corner_radius=theme.RADIUS.card, fg_color=theme.SURFACE.card,
        )
        self.list_frame.pack(fill="both", expand=True)
        bind_mousewheel(self.list_frame)

    def _commit_date_fields(self, unfocus: bool = False) -> None:
        for var in (self.v_from, self.v_to):
            parsed = parse_user_date(var.get())
            if parsed is not None:
                var.set(parsed.strftime(DATE_FMT))
        self._save()
        if unfocus:
            try:
                self.focus_set()
            except Exception:
                pass

    def _build_extra_settings(self, page) -> None:
        self.settings_switch_row(
            page, self._t("resizable"), self.v_resizable, self._on_resizable,
            desc=self._t("desc_resizable"),
        )
        self.settings_switch_row(
            page, self._t("cache_enabled"), self.v_cache, self._on_cache_toggle,
            desc=self._t("desc_cache_enabled"),
        )

        ctk.CTkLabel(page, text=self._t("api_key"), anchor="w").pack(fill="x", padx=0, pady=(12, 4))
        self.ent_key = ctk.CTkEntry(page, textvariable=self.v_key, show="•", height=theme.HEIGHT.control)
        self.ent_key.pack(fill="x")
        self.ent_key.bind("<Return>", lambda e: self._flush_key_save(unfocus=True))
        self.ent_key.bind("<FocusOut>", lambda e: self._flush_key_save(unfocus=False))
        lbl_hint = ctk.CTkLabel(
            page, text=self._t("api_hint"), text_color=theme.TEXT.muted,
            anchor="w", justify="left", wraplength=620, cursor="hand2",
        )
        lbl_hint.pack(fill="x", padx=0, pady=(6, 0))
        lbl_hint.bind("<Button-1>", lambda e: webbrowser.open("https://console.cloud.google.com/"))
        self.lbl_hint = lbl_hint

    def _refresh_fetch_button(self) -> None:
        if self.fetching:
            self.btn_fetch.configure(text=self._t("fetching"), state="disabled", fg_color=theme.SUCCESS.hover)
            self.opt_channel.configure(state="disabled")
        else:
            self.btn_fetch.configure(text=self._t("fetch"), state="normal", fg_color=theme.SUCCESS.bg)
            self.opt_channel.configure(state="normal")

    def _refresh_add_button(self) -> None:
        self.btn_add.configure(
            state="disabled" if self.adding else "normal",
            fg_color=theme.SUCCESS.hover if self.adding else theme.SUCCESS.bg,
        )

    def _status(self, key, **kw) -> None:
        self._status_key, self._status_kw = key, kw
        self._status_render()

    def _status_render(self) -> None:
        text = self._t(self._status_key, **self._status_kw) if self._status_key else ""
        self._set_label(self.lbl_status, text)

    def _status_found(self, n: int) -> None:
        if self._cached_at:
            self._status("found_cached", n=n, time=self._cached_at)
        else:
            self._status("found", n=n)

    def _refresh_export(self) -> None:
        self.btn_export.configure(
            state="normal" if self._visible else "disabled",
            fg_color=theme.PRIMARY.bg if self._visible else theme.PRIMARY.hover,
        )

    def _clear_thumb_cache(self) -> None:
        self._thumb_gen += 1
        self.thumb_imgs.clear()
        self.thumb_tried.clear()

    # ---- daily disk cache & channel avatars --------------------------------
    @staticmethod
    def _today_str() -> str:
        return date.today().strftime("%Y-%m-%d")

    def _cache_dir(self, sub: str = "", day_str: str | None = None) -> str:
        day = day_str or self._today_str()
        return os.path.join(self._cache_root, day, sub) if sub else os.path.join(self._cache_root, day)

    def _prune_old_cache(self) -> None:
        if not os.path.isdir(self._cache_root):
            return
        today = self._today_str()
        try:
            for entry in os.listdir(self._cache_root):
                if entry != today:
                    shutil.rmtree(os.path.join(self._cache_root, entry), ignore_errors=True)
            self._last_pruned_day = today
        except OSError:
            pass

    def _wipe_disk_cache(self) -> None:
        try:
            if os.path.isdir(self._cache_root):
                shutil.rmtree(self._cache_root, ignore_errors=True)
        except OSError:
            pass

    def _cache_read_bytes(self, sub: str, item_id: str, day_str: str | None = None):
        path = os.path.join(self._cache_dir(sub, day_str), f"{_safe_cache_name(item_id)}.img")
        try:
            with open(path, "rb") as f:
                data = f.read()
            return data if data else None
        except OSError:
            return None

    def _cache_write_bytes(self, sub: str, item_id: str, data: bytes, day_str: str | None = None) -> None:
        if not data:
            return
        folder = self._cache_dir(sub, day_str)
        target = os.path.join(folder, f"{_safe_cache_name(item_id)}.img")
        tmp = f"{target}.tmp.{os.getpid()}.{threading.get_ident()}"
        try:
            os.makedirs(folder, exist_ok=True)
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, target)
        except OSError:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

    def _delete_channel_cache(self, cid: str) -> None:
        sname = _safe_cache_name(cid)
        for sub, ext in (("lists", ".json"), ("avatars", ".img")):
            try:
                p = os.path.join(self._cache_dir(sub), sname + ext)
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass

    def _save_cached_list(
        self, cid: str, items: list, channel_empty: bool, fetch_title: str, fetch_range: tuple[str, str],
    ) -> str:
        if self._last_pruned_day != self._today_str():
            self._prune_old_cache()
        folder = self._cache_dir("lists")
        target = os.path.join(folder, f"{_safe_cache_name(cid)}.json")
        tmp = f"{target}.tmp"
        fetched_at = datetime.now().strftime("%H:%M")
        serial_items = []
        for it in items:
            t_val = it["time"]
            serial_items.append({
                "id": it["id"],
                "title": it["title"],
                "time": t_val.isoformat() if isinstance(t_val, datetime) else str(t_val),
                "duration": int(it.get("duration", 0)),
                "views": it.get("views"),
                "live": bool(it.get("live", False)),
                "live_state": it.get("live_state", "none"),
                "thumb": it.get("thumb", ""),
                "url": it.get("url", ""),
                "type": it.get("type", "video"),
            })
        payload = {
            "channel_id": cid,
            "fetched_at": fetched_at,
            "fetch_title": fetch_title,
            "fetch_range": list(fetch_range),
            "channel_empty": bool(channel_empty),
            "items": serial_items,
        }
        try:
            os.makedirs(folder, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            os.replace(tmp, target)
        except OSError:
            pass
        return fetched_at

    def _load_cached_list(self, cid: str) -> bool:
        if not cid or not self.v_cache.get():
            self._cached_at = None
            return False
        path = os.path.join(self._cache_dir("lists"), f"{_safe_cache_name(cid)}.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or data.get("channel_id") != cid:
                return False
            fr = data.get("fetch_range")
            if not (isinstance(fr, list) and len(fr) == 2 and all(isinstance(x, str) for x in fr)):
                return False
            raw_items = data.get("items")
            if not isinstance(raw_items, list):
                return False
            items = []
            for raw_it in raw_items:
                dt = parse_iso(raw_it.get("time"))
                vid = raw_it.get("id")
                if dt is None or not vid:
                    continue
                items.append({
                    "id": vid,
                    "title": str(raw_it.get("title") or vid),
                    "time": dt.astimezone(),
                    "duration": int(raw_it.get("duration", 0)),
                    "views": raw_it.get("views"),
                    "live": bool(raw_it.get("live", False)),
                    "live_state": raw_it.get("live_state", "none"),
                    "thumb": str(raw_it.get("thumb") or ""),
                    "url": str(raw_it.get("url") or f"https://www.youtube.com/watch?v={vid}"),
                    "type": raw_it.get("type", "video"),
                })
            self.all_items = items
            self.channel_empty = bool(data.get("channel_empty", False))
            self.has_result = True
            self.fetch_title = str(data.get("fetch_title") or cid)
            self.fetch_range = (fr[0], fr[1])
            self._cached_at = str(data.get("fetched_at") or "")
            if parse_user_date(fr[0]) is not None:
                self.v_from.set(fr[0])
            if parse_user_date(fr[1]) is not None:
                self.v_to.set(fr[1])
            return True
        except Exception:
            try:
                if os.path.isfile(path):
                    os.remove(path)
            except OSError:
                pass
            self._cached_at = None
            return False

    def _store_avatar_pils(self, cid: str, pill_pil: Image.Image, row_pil: Image.Image) -> bool:
        try:
            self.avatar_pil[cid] = pill_pil
            self.avatar_ctk[cid] = ctk.CTkImage(light_image=row_pil, dark_image=row_pil, size=(AVATAR_ROW_PX, AVATAR_ROW_PX))
            return True
        except Exception:
            return False

    def _store_avatar_bytes(self, cid: str, data: bytes) -> bool:
        decoded = _decode_avatar_pils(data)
        if decoded is None:
            return False
        return self._store_avatar_pils(cid, decoded[0], decoded[1])

    def _preload_cached_avatars(self) -> None:
        for c in self.channels:
            cid = c["id"]
            data = self._cache_read_bytes("avatars", cid)
            if data and self._store_avatar_bytes(cid, data):
                self.avatar_tried.add(cid)

    def _get_channel_avatar_pil(self, ch: dict) -> Image.Image:
        cid = ch["id"]
        im = self.avatar_pil.get(cid)
        if im is not None:
            return im
        ph_key = f"_ph:{cid}:{ch['title']}"
        im = self.avatar_pil.get(ph_key)
        if im is None:
            im = make_placeholder_avatar(ch["title"], AVATAR_PIL_PX)
            self.avatar_pil[ph_key] = im
        return im

    def _get_channel_avatar_ctk(self, ch: dict) -> ctk.CTkImage:
        cid = ch["id"]
        ci = self.avatar_ctk.get(cid)
        if ci is not None:
            return ci
        ph_key = f"_ph:{cid}:{ch['title']}"
        ci = self.avatar_ctk.get(ph_key)
        if ci is None:
            ph = make_placeholder_avatar(ch["title"], AVATAR_ROW_PX * 2)
            ci = ctk.CTkImage(light_image=ph, dark_image=ph, size=(AVATAR_ROW_PX, AVATAR_ROW_PX))
            self.avatar_ctk[ph_key] = ci
        return ci

    def _refresh_avatar_widgets(self) -> None:
        if self._chan_labels:
            icons_map = {
                lbl: self._get_channel_avatar_pil(ch)
                for lbl, ch in zip(self._chan_labels, self.channels)
            }
            self.opt_channel.set_icons(icons_map, show=True)
        else:
            self.opt_channel.set_icons({}, show=False)
        for ch in self.channels:
            lbl = self.chan_avatar_labels.get(ch["id"])
            if lbl is not None:
                try:
                    if lbl.winfo_exists():
                        lbl.configure(image=self._get_channel_avatar_ctk(ch))
                except tk.TclError:
                    pass

    def _ensure_avatars(self) -> None:
        if self._closing or not self.channels:
            return
        use_cache = bool(self.v_cache.get())
        day_str = self._today_str()
        key = self.v_key.get().strip()

        sync_marker = os.path.join(self._cache_dir("avatars", day_str), ".urls_synced")
        need_daily_sync = use_cache and bool(key) and not self._avatar_sync_attempted and not os.path.isfile(sync_marker)
        if need_daily_sync:
            self._avatar_sync_attempted = True
            url_cids = [c["id"] for c in self.channels]
        else:
            url_cids = [c["id"] for c in self.channels if not c.get("avatar") and c["id"] not in self._avatar_urls_queried]

        if key and url_cids:
            self._avatar_urls_queried.update(url_cids)
        else:
            url_cids = []

        need_imgs = [
            (c["id"], c["avatar"])
            for c in self.channels
            if c.get("avatar") and c["id"] not in self.avatar_pil and c["id"] not in self.avatar_tried
        ]
        if need_imgs:
            self.avatar_tried.update(cid for cid, _ in need_imgs)
        if not url_cids and not need_imgs:
            return
        threading.Thread(
            target=self._avatar_worker,
            args=(url_cids, need_imgs, key, use_cache, day_str, sync_marker if need_daily_sync else ""),
            daemon=True,
        ).start()

    def _avatar_worker(
        self, url_cids: list, need_imgs: list, key: str, use_cache: bool, day_str: str, sync_marker: str,
    ) -> None:
        url_map: dict[str, str] = {}
        if url_cids and key and not self._closing:
            try:
                url_map = fetch_channel_avatars(url_cids, key, user_agent=self.user_agent)
                if url_map:
                    self.cmdq.put(("avatar_urls", url_map))
                if sync_marker:
                    os.makedirs(os.path.dirname(sync_marker), exist_ok=True)
                    with open(sync_marker, "w", encoding="utf-8") as f:
                        f.write(day_str)
            except Exception:
                pass

        by_cid = dict(need_imgs)
        for cid, u in url_map.items():
            if u:
                by_cid[cid] = u
        if not by_cid or self._closing:
            return

        def one(pair):
            if self._closing:
                return
            cid, url = pair
            data = self._cache_read_bytes("avatars", cid, day_str) if use_cache else None
            if data is None:
                data = download_bytes(url, timeout=10, limit=1_000_000)
                if data and use_cache:
                    self._cache_write_bytes("avatars", cid, data, day_str)
            if data and not self._closing:
                decoded = _decode_avatar_pils(data)
                if decoded is not None and not self._closing:
                    self.cmdq.put(("avatar", cid, decoded[0], decoded[1]))

        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                list(ex.map(one, list(by_cid.items())))
        except Exception:
            pass

    def _on_cache_toggle(self) -> None:
        self._save()
        if not self.v_cache.get():
            self._wipe_disk_cache()
            self._cached_at = None
            if self.has_result and not self.fetching:
                self._status_found(len(self._visible))
        else:
            self._prune_old_cache()
            if self.has_result and self.selected_id and not self.fetching:
                self._save_cached_list(
                    self.selected_id, self.all_items, self.channel_empty, self.fetch_title, self.fetch_range,
                )

    # ---- channels ----------------------------------------------------------
    def _channel_labels(self) -> list:
        titles = [c["title"] for c in self.channels]
        out = []
        for c in self.channels:
            label = c["title"]
            if titles.count(c["title"]) > 1:
                label += f" ({c['handle'] or c['id']})"
            out.append(label)
        return out

    def _selected_channel(self):
        for c in self.channels:
            if c["id"] == self.selected_id:
                return c
        return None

    def _refresh_channel_option(self) -> None:
        self._chan_labels = self._channel_labels()
        if not self._chan_labels:
            self.opt_channel.configure(values=[self._t("no_channels")])
            self.opt_channel.set(self._t("no_channels"))
            self.opt_channel.set_icons({}, show=False)
            return
        self.opt_channel.configure(values=self._chan_labels)
        sel = self._selected_channel() or self.channels[0]
        self.selected_id = sel["id"]
        self.opt_channel.set(self._chan_labels[self.channels.index(sel)])
        self._refresh_avatar_widgets()

    def _on_channel(self, label: str) -> None:
        if label not in self._chan_labels:
            return
        cid = self.channels[self._chan_labels.index(label)]["id"]
        if cid == self.selected_id:
            return
        self.selected_id = cid
        if not self.fetching:
            self._clear_thumb_cache()
            if not self._load_cached_list(cid):
                self.all_items, self.has_result, self.channel_empty = [], False, False
                self._cached_at = None
                self._status(None)
            self._save()
            self._render_results()
        else:
            self._save()

    def _build_channels_page(self, page) -> None:
        r = ctk.CTkFrame(page, fg_color="transparent")
        r.pack(fill="x", pady=(0, 12))
        self.btn_add = ctk.CTkButton(
            r, text=self._t("add_btn"), width=100, height=theme.HEIGHT.control,
            command=self._on_add, **theme.BTN_STYLES["success"],
        )
        self.btn_add.pack(side="right")
        self.ent_add = ctk.CTkEntry(r, placeholder_text=self._t("add_ph"), height=theme.HEIGHT.control)
        self.ent_add.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.ent_add.bind("<Return>", lambda e: self._on_add())
        self.lbl_add = ctk.CTkLabel(page, text="", anchor="center", justify="center", wraplength=620)
        self.chan_frame = ctk.CTkScrollableFrame(
            page, corner_radius=theme.RADIUS.card, fg_color=theme.SURFACE.card,
        )
        self.chan_frame.pack(fill="both", expand=True)
        bind_mousewheel(self.chan_frame)

    def _set_add_msg(self, key, kind: str = "muted", **kw) -> None:
        self._add_key, self._add_kind, self._add_kw = key, kind, kw
        self._apply_add_msg()

    def _apply_add_msg(self) -> None:
        text = self._t(self._add_key, **self._add_kw) if self._add_key else ""
        color = {
            "success": theme.TEXT.success,
            "error": theme.TEXT.danger,
        }.get(self._add_kind, theme.TEXT.muted)
        self.lbl_add.configure(text=text, text_color=color)
        if text:
            target = getattr(self.chan_frame, "_parent_frame", self.chan_frame)
            self.lbl_add.pack(before=target, fill="x", padx=2, pady=(0, 12))
        else:
            self.lbl_add.pack_forget()

    def _render_channels(self) -> None:
        self.chan_avatar_labels = {}
        for w in self.chan_frame.winfo_children():
            w.destroy()
        if not self.channels:
            ctk.CTkLabel(
                self.chan_frame, text=self._t("no_channels"), text_color=theme.TEXT.muted,
            ).pack(pady=30)
            if hasattr(self.chan_frame, "_reset_scroll"):
                self.chan_frame._reset_scroll()
            return
        for c in self.channels:
            row = ctk.CTkFrame(self.chan_frame, corner_radius=theme.RADIUS.row, fg_color=theme.SURFACE.row)
            row.pack(fill="x", pady=(0, 6), padx=0)
            ctk.CTkButton(
                row, text=self._t("remove"), width=80, height=theme.HEIGHT.control,
                command=lambda i=c["id"]: self._confirm_remove_channel(i),
                **theme.BTN_STYLES["danger"],
            ).pack(side="right", padx=10, pady=8)
            lbl_av = ctk.CTkLabel(
                row, text="", image=self._get_channel_avatar_ctk(c),
                width=AVATAR_ROW_PX, height=AVATAR_ROW_PX, fg_color="transparent",
            )
            lbl_av.pack(side="left", padx=(10, 10), pady=6)
            self.chan_avatar_labels[c["id"]] = lbl_av
            ctk.CTkLabel(
                row, text=c["title"], anchor="w",
                font=self._font_card_title,
            ).pack(side="left", padx=(0, 8), pady=10)
            ctk.CTkLabel(
                row, text=c["handle"] or c["id"], anchor="w", text_color=theme.TEXT.muted,
            ).pack(side="left")
        if self.chan_frame._parent_canvas.winfo_ismapped():
            self.chan_frame.update_idletasks()
            bind_mousewheel(self.chan_frame)
            if hasattr(self.chan_frame, "_sync_width"):
                self.chan_frame._sync_width()
        else:
            bind_mousewheel(self.chan_frame)

    def _confirm_remove_channel(self, cid: str) -> None:
        ch = next((c for c in self.channels if c["id"] == cid), None)
        if ch is None:
            return
        name = ch["title"]

        def done(confirmed):
            if confirmed:
                self._remove_channel(cid, name=name)

        if self._focus_active_dialog():
            return
        Dialog(
            self,
            self._t("remove"),
            self._t("remove_msg", name=name),
            [(self._t("yes"), True, "danger"), (self._t("no"), False, "neutral")],
            cancel_value=False,
            callback=done,
        )

    def _remove_channel(self, cid: str, name: str = "") -> None:
        removed_name = name or next((c["title"] for c in self.channels if c["id"] == cid), "")
        self.channels = [c for c in self.channels if c["id"] != cid]
        self._delete_channel_cache(cid)
        if removed_name:
            self._set_add_msg("removed", "error", name=removed_name)
        if self.selected_id == cid:
            self.selected_id = self.channels[0]["id"] if self.channels else ""
            self._clear_thumb_cache()
            if not self.fetching:
                if not self._load_cached_list(self.selected_id):
                    self.all_items, self.has_result, self.channel_empty = [], False, False
                    self._cached_at = None
                    self._status(None)
            else:
                self.all_items, self.has_result, self.channel_empty = [], False, False
                self._cached_at = None
        self._save()
        self.after(30, self._after_channels_changed)

    def _after_channels_changed(self) -> None:
        if self._closing or self.shell is None:
            return
        self._refresh_channel_option()
        self._render_channels()
        self._render_results()

    def _need_key(self) -> None:
        self._message(self._t("api_need"), "page_settings")
        self.nav.set(self._nav_values[2])
        self._show_page(2)

    def _on_add(self) -> None:
        if self.adding:
            return
        parsed = parse_channel_input(self.ent_add.get())
        if parsed is None:
            self._set_add_msg("not_found", "error")
            return
        key = self.v_key.get().strip()
        if not key:
            self._need_key()
            return
        self.adding = True
        self._refresh_add_button()
        self._set_add_msg("adding", "muted")
        threading.Thread(target=self._add_worker, args=(parsed, key), daemon=True).start()

    def _add_worker(self, parsed, key: str) -> None:
        try:
            self.cmdq.put(("added", resolve_channel(parsed, key, user_agent=self.user_agent)))
        except ApiError as e:
            self.cmdq.put(("add_error", e))
        except Exception:
            log_exception(self.app_name, "add channel")
            self.cmdq.put(("add_error", ApiError("other", traceback.format_exc().strip().splitlines()[-1])))

    # ---- persistence -------------------------------------------------------
    def _schedule_key_save(self) -> None:
        if self._closing:
            return
        if self._key_save_job is not None:
            try:
                self.after_cancel(self._key_save_job)
            except Exception:
                pass
        self._key_save_job = self.after(300, lambda: self._flush_key_save(unfocus=False))

    def _flush_key_save(self, unfocus: bool = False) -> None:
        if self._key_save_job is not None:
            try:
                self.after_cancel(self._key_save_job)
            except Exception:
                pass
            self._key_save_job = None
            self._save()
        if unfocus:
            try:
                self.focus_set()
            except Exception:
                pass

    def _on_close(self) -> None:
        if self._key_save_job is not None:
            try:
                self.after_cancel(self._key_save_job)
            except Exception:
                pass
            self._key_save_job = None
        super()._on_close()

    def _save(self) -> None:
        self._save_base()
        d_from_ok = parse_user_date(self.v_from.get())
        d_to_ok = parse_user_date(self.v_to.get())
        self.s.update({
            "api_key": self.v_key.get().strip(),
            "channels": self.channels,
            "selected": self.selected_id,
            "from_date": d_from_ok.strftime(DATE_FMT) if d_from_ok else self.s.get("from_date", default_from_date()),
            "to_date": d_to_ok.strftime(DATE_FMT) if d_to_ok else self.s.get("to_date", default_to_date()),
            "video": bool(self.v_video.get()),
            "live": bool(self.v_live.get()),
            "short": bool(self.v_short.get()),
            "sort": self.v_sort.get(),
            "cache_enabled": bool(self.v_cache.get()),
            "watched": list(self.watched),
        })
        save_settings(self.app_name, self.s)

    # ---- fetching ----------------------------------------------------------
    def _quick_range(self, days: int) -> None:
        today = date.today()
        self.v_from.set((today - timedelta(days=days)).strftime(DATE_FMT))
        self.v_to.set(today.strftime(DATE_FMT))
        self._save()

    def _types(self) -> set:
        out = set()
        if self.v_video.get():
            out.add("video")
        if self.v_live.get():
            out.add("live")
        if self.v_short.get():
            out.add("short")
        return out

    def _on_fetch(self) -> None:
        if self.fetching:
            return
        key = self.v_key.get().strip()
        if not key:
            self._need_key()
            return
        ch = self._selected_channel()
        if ch is None:
            self._message(self._t("need_channel"))
            return
        d_from = parse_user_date(self.v_from.get())
        d_to = parse_user_date(self.v_to.get()) if self.v_to.get().strip() else date.today()
        if d_from is None or d_to is None:
            self._message(self._t("bad_date"))
            return
        if d_from > d_to:
            self._message(self._t("range_order"))
            return
        if not self._types():
            self._message(self._t("no_types"))
            return
        self.v_from.set(d_from.strftime(DATE_FMT))
        self.v_to.set(d_to.strftime(DATE_FMT))
        self._save()
        start, end = day_start(d_from), day_start(d_to + timedelta(days=1))
        fetch_range = (d_from.strftime(DATE_FMT), d_to.strftime(DATE_FMT))
        self.fetching = True
        self._refresh_fetch_button()
        self._status("st_videos")
        self._ensure_avatars()
        threading.Thread(
            target=self._fetch_worker, args=(ch["id"], ch["uploads"], key, start, end, ch["title"], fetch_range), daemon=True,
        ).start()

    def _fetch_worker(
        self, cid: str, uploads: str, key: str, start: datetime, end: datetime,
        fetch_title: str, fetch_range: tuple[str, str],
    ) -> None:
        try:
            items, channel_empty = collect_items(
                uploads, key, start, end, user_agent=self.user_agent, return_meta=True,
            )
            self.cmdq.put(("done", cid, items, channel_empty, fetch_title, fetch_range))
        except ApiError as e:
            self.cmdq.put(("error", cid, e))
        except Exception:
            log_exception(self.app_name, "fetch")
            self.cmdq.put(("error", cid, ApiError("other", traceback.format_exc().strip().splitlines()[-1])))

    def _thumb_worker(self, need: list, gen: int, use_cache: bool, day_str: str) -> None:
        def one(pair):
            if gen != self._thumb_gen or self._closing:
                return
            vid, url = pair
            data = self._cache_read_bytes("thumbs", vid, day_str) if use_cache else None
            if data is None:
                data = download_bytes(url)
                if data and use_cache and gen == self._thumb_gen and not self._closing:
                    self._cache_write_bytes("thumbs", vid, data, day_str)
            if data and gen == self._thumb_gen and not self._closing:
                rounded = _decode_thumb_pil(data)
                if rounded is not None and gen == self._thumb_gen and not self._closing:
                    self.cmdq.put(("thumb", gen, vid, rounded))

        try:
            with ThreadPoolExecutor(max_workers=8) as ex:
                list(ex.map(one, need))
        except Exception:
            log_exception(self.app_name, "thumbs")

    def _ensure_thumbs(self) -> None:
        need = [
            (it["id"], it["thumb"])
            for it in self._visible
            if it["id"] not in self.thumb_imgs and it["id"] not in self.thumb_tried
        ]
        if not need:
            return
        self.thumb_tried.update(v for v, _ in need)
        threading.Thread(
            target=self._thumb_worker,
            args=(need, self._thumb_gen, bool(self.v_cache.get()), self._today_str()),
            daemon=True,
        ).start()

    # ---- results list ------------------------------------------------------
    def _on_types(self) -> None:
        self._save()
        self._render_results()

    def _on_sort(self, label: str) -> None:
        self.v_sort.set("old" if label == self._sort_labels[0] else "new")
        self._save()
        self._render_results()

    def _compute_visible(self) -> list:
        types = self._types()
        items = [it for it in self.all_items if it["type"] in types]
        items.sort(key=lambda it: it["time"], reverse=(self.v_sort.get() == "new"))
        return items

    def _render_results(self) -> None:
        self._render_gen += 1
        gen = self._render_gen
        self._visible = self._compute_visible()
        self._refresh_export()
        if self._page != 0:
            self._results_dirty = True
            if not self.fetching:
                if self._visible:
                    self._status_found(len(self._visible))
                elif self.has_result:
                    self._status_found(0)
            return
        self._results_dirty = False
        for w in self.list_frame.winfo_children():
            w.destroy()
        if hasattr(self.list_frame, "_reset_scroll"):
            self.list_frame._reset_scroll()
        self.title_labels = []
        self.thumb_labels = {}
        if not self._visible:
            if not self.has_result:
                msg = self._t("idle")
            elif self.channel_empty:
                msg = self._t("no_uploads")
            else:
                msg = self._t("none")
            ctk.CTkLabel(
                self.list_frame, text=msg, text_color=theme.TEXT.muted, wraplength=560,
            ).pack(pady=40)
            bind_mousewheel(self.list_frame)
            if self.has_result and not self.fetching:
                self._status_found(0)
            return
        if not self.fetching:
            self._status_found(len(self._visible))
        self._render_idx = 0
        self._render_chunk(gen)
        self._ensure_thumbs()

    def _render_chunk(self, gen: int) -> None:
        if gen != self._render_gen or self._closing:
            return
        if self._page != 0:
            self._results_dirty = True
            return
        first_chunk = self._render_idx == 0
        end = min(self._render_idx + 12, len(self._visible))
        for it in self._visible[self._render_idx:end]:
            self._add_row(it)
        self._render_idx = end
        if first_chunk:
            self.list_frame.update_idletasks()
        bind_mousewheel(self.list_frame)
        if first_chunk and hasattr(self.list_frame, "_sync_width"):
            self.list_frame._sync_width()
        if end < len(self._visible):
            self.after_idle(
                lambda g=gen: (not self._closing and g == self._render_gen)
                and self.after(15, lambda: self._render_chunk(g))
            )
        else:
            self.after(50, self._resync_widgets)

    def _add_row(self, it: dict) -> None:
        url = it["url"]
        vid = it["id"]
        row = ctk.CTkFrame(self.list_frame, corner_radius=theme.RADIUS.row, fg_color=theme.SURFACE.row, cursor="hand2")
        row.pack(fill="x", pady=(0, 6), padx=0)
        row.grid_columnconfigure(1, weight=1)
        row.grid_rowconfigure((0, 1), weight=1)

        img = self.thumb_imgs.get(vid)
        thumb_box = ctk.CTkFrame(
            row, width=THUMB_W, height=THUMB_H,
            corner_radius=theme.RADIUS.thumb,
            fg_color=theme.SURFACE.row if img else theme.SURFACE.thumb,
            cursor="hand2",
        )
        thumb_box.grid(row=0, column=0, rowspan=2, padx=(8, 10), pady=8)
        thumb_box.pack_propagate(False)
        lbl_img = ctk.CTkLabel(
            thumb_box, text="", image=img, width=THUMB_W, height=THUMB_H,
            fg_color="transparent", cursor="hand2",
        )
        lbl_img.pack(fill="both", expand=True)
        self.thumb_labels[vid] = (thumb_box, lbl_img)

        wl = self._wrap_len()
        title = ctk.CTkLabel(
            row, text=clamp_title(it["title"], wl), anchor="w", justify="left",
            wraplength=wl,
            font=self._font_card_title,
            text_color=theme.TEXT.watched if vid in self.watched else theme.TEXT.primary,
            cursor="hand2",
        )
        title.grid(row=0, column=1, sticky="sw", padx=(0, 8), pady=(8, 0))
        self.title_labels.append((title, it["title"]))

        dur = NO_DURATION if it["live_state"] in ("live", "upcoming") else fmt_duration(it["duration"])
        meta_parts = [self._type_label(it), dur, fmt_time(it["time"])]
        if it.get("views") is not None and it["live_state"] != "upcoming":
            meta_parts.append(self._t("views", n=fmt_views(it["views"])))
        meta = ctk.CTkLabel(
            row, text="   ·   ".join(meta_parts),
            anchor="w", text_color=theme.TEXT.muted, cursor="hand2",
        )
        meta.grid(row=1, column=1, sticky="nw", padx=(0, 8), pady=(2, 8))

        def open_link(_e=None, u=url, v=vid, lbl=title):
            webbrowser.open(u)
            if v not in self.watched:
                self.watched.add(v)
                self._save()
                try:
                    lbl.configure(text_color=theme.TEXT.watched)
                except tk.TclError:
                    pass

        def toggle_watched(_e=None, v=vid, lbl=title):
            if v in self.watched:
                self.watched.discard(v)
                color = theme.TEXT.primary
            else:
                self.watched.add(v)
                color = theme.TEXT.watched
            self._save()
            try:
                lbl.configure(text_color=color)
            except tk.TclError:
                pass

        def set_hover(on: bool, r=row, tb=thumb_box, v=vid):
            try:
                bg = theme.SURFACE.row_hover if on else theme.SURFACE.row
                r.configure(fg_color=bg)
                if v in self.thumb_imgs:
                    tb.configure(fg_color=bg)
            except tk.TclError:
                pass

        btn_open = ctk.CTkButton(
            row, text=self._t("open"), width=80, height=theme.HEIGHT.control,
            command=open_link, **theme.BTN_STYLES["card_btn"],
        )
        btn_open.grid(row=0, column=2, rowspan=2, padx=(0, 10))

        for w in (row, thumb_box, lbl_img, title, meta):
            w.bind("<Button-1>", open_link)
            w.bind("<Button-3>", toggle_watched)
            w.bind("<Enter>", lambda _e: set_hover(True))
            w.bind("<Leave>", lambda _e: set_hover(False))
        btn_open.bind("<Enter>", lambda _e: set_hover(True), add="+")
        btn_open.bind("<Leave>", lambda _e: set_hover(False), add="+")

    # ---- export ------------------------------------------------------------
    def _on_export(self) -> None:
        if not self._visible:
            return
        from tkinter import filedialog
        a, b = self.fetch_range
        name = safe_filename(f"{self.fetch_title}_{a}_{b}") + ".txt"
        path = filedialog.asksaveasfilename(
            parent=self, title=self._t("export_title"),
            defaultextension=".txt", initialfile=name,
            filetypes=[(self._t("txt_file"), "*.txt")],
        )
        if not path:
            return
        try:
            text = build_export_text(
                self._visible,
                self._type_label,
                views_fn=lambda v: self._t("views", n=fmt_views(v)),
            )
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            self._message(self._t("export_err", err=str(e)))
            return
        self._message(self._t("exported", path=path), "export_title")

    # ---- background queue --------------------------------------------------
    def _tick(self) -> None:
        if self._closing:
            return
        try:
            self._process_queue()
        except Exception:
            log_exception(self.app_name, "tick")
        finally:
            if not self._closing:
                self.after(self.TICK_MS, self._tick)

    def _process_queue(self) -> None:
        for _ in range(30):
            try:
                msg = self.cmdq.get_nowait()
            except queue.Empty:
                return
            kind = msg[0]
            if kind == "thumb":
                self._on_thumb(msg[1], msg[2], msg[3])
            elif kind == "done":
                cid, items = msg[1], msg[2]
                ch_empty = bool(msg[3]) if len(msg) > 3 else False
                f_title = msg[4] if len(msg) > 4 else ""
                f_range = msg[5] if len(msg) > 5 else ("", "")
                self.fetching = False
                self._refresh_fetch_button()
                if self.v_cache.get():
                    self._save_cached_list(cid, items, ch_empty, f_title, f_range)
                if cid == self.selected_id:
                    self._clear_thumb_cache()
                    self._cached_at = None
                    self.fetch_title = f_title
                    self.fetch_range = f_range
                    self.all_items = items
                    self.channel_empty = ch_empty
                    self.has_result = True
                    self._render_results()
                else:
                    self._status(None)
                    self._render_results()
            elif kind == "error":
                cid, err = msg[1], msg[2]
                self.fetching = False
                self._refresh_fetch_button()
                if self.has_result:
                    self._status_found(len(self._visible))
                else:
                    self._status(None)
                if cid == self.selected_id:
                    self._message(self._error_text(err))
            elif kind == "avatar_urls":
                url_map = msg[1]
                changed_u = False
                for c in self.channels:
                    u = url_map.get(c["id"])
                    if u and c.get("avatar") != u:
                        c["avatar"] = u
                        self.avatar_pil.pop(c["id"], None)
                        self.avatar_ctk.pop(c["id"], None)
                        self.avatar_tried.discard(c["id"])
                        changed_u = True
                if changed_u:
                    self._save()
            elif kind == "avatar":
                if self._store_avatar_pils(msg[1], msg[2], msg[3]):
                    self._refresh_avatar_widgets()
            elif kind == "added":
                self._on_added(msg[1])
            elif kind == "add_error":
                self.adding = False
                self._refresh_add_button()
                self._set_add_msg(None)
                self._message(self._error_text(msg[1]))

    def _on_thumb(self, gen: int, vid: str, rounded: Image.Image) -> None:
        if gen != self._thumb_gen:
            return
        ci = self.thumb_imgs.get(vid)
        if ci is None:
            try:
                ci = ctk.CTkImage(light_image=rounded, dark_image=rounded, size=(THUMB_W, THUMB_H))
            except Exception:
                return
            if len(self.thumb_imgs) >= MAX_THUMB_CACHE:
                oldest_key = next(iter(self.thumb_imgs))
                self.thumb_imgs.pop(oldest_key, None)
                self.thumb_tried.discard(oldest_key)
            self.thumb_imgs[vid] = ci
        pair = self.thumb_labels.get(vid)
        if pair is not None:
            box, lbl = pair
            try:
                row_fg = box.master.cget("fg_color") if getattr(box, "master", None) is not None else theme.SURFACE.row
                box.configure(fg_color=row_fg)
                lbl.configure(image=ci)
            except tk.TclError:
                pass

    def _on_added(self, ch) -> None:
        self.adding = False
        self._refresh_add_button()
        if ch is None:
            self._set_add_msg("not_found", "error")
            return
        prev_selected = self.selected_id
        if any(c["id"] == ch["id"] for c in self.channels):
            if not self.fetching:
                self.selected_id = ch["id"]
            self._set_add_msg("dup", "error")
        else:
            self.channels.append(ch)
            if not self.fetching:
                self.selected_id = ch["id"]
            self._set_add_msg("added", "success", name=ch["title"])
            self.ent_add.delete(0, "end")
        changed = self.selected_id != prev_selected
        if changed and not self.fetching:
            self._clear_thumb_cache()
            if not self._load_cached_list(self.selected_id):
                self.all_items, self.has_result, self.channel_empty = [], False, False
                self._cached_at = None
                self._status(None)
        self._save()
        self._refresh_channel_option()
        self._render_channels()
        if changed:
            self._render_results()
        self._ensure_avatars()


def main() -> None:
    with open(os.path.join(APP_DIR, "app.json"), "r", encoding="utf-8") as f:
        meta = json.load(f)
    run_app(
        UploadCheckerApp,
        app_meta=meta,
        sanitize_fn=sanitize,
        app_dir=APP_DIR,
        fallback_icon_drawer=draw_uploadchecker_symbol,
    )


if __name__ == "__main__":
    main()
