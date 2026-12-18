"""Range parsing and fresh upstream stream resolution (no Flask imports)."""
from __future__ import annotations

import re
import time
import urllib.request

from .errors import NoStream
from .metadata import build_opts

RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def parse_range(header, *, size=None):
    """Return (start, end); end may be None for an open-ended range."""
    if not header:
        return None
    match = RANGE_RE.match(header.strip())
    if not match:
        return None
    raw_start, raw_end = match.group(1), match.group(2)
    if not raw_start and not raw_end:
        return None
    start = int(raw_start) if raw_start else None
    end = int(raw_end) if raw_end else None
    if start is None and end is not None:
        if size is None:
            return None
        start = max(0, size - end)
        end = size - 1
    if start is not None and end is not None and end < start:
        return None
    return start, end


def open_upstream(url, *, format_selector="bestaudio/best", cookiefile=None,
                  range_header=None, attempts=3):
    """Resolve a fresh direct URL and open it, returning response metadata.

    Direct CDN URLs expire within hours and can be IP-bound, so we resolve on
    every stream request instead of storing the direct URL in the playlist.
    YouTube's CDN intermittently returns 403 for an otherwise valid resolved
    URL; a fresh extraction usually clears it, so retry before giving up.
    """
    import yt_dlp

    last_error = None
    for attempt in range(attempts):
        try:
            with yt_dlp.YoutubeDL(build_opts(format_selector, cookiefile)) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    raise NoStream("No stream information returned by yt-dlp.")

                requested = info.get("requested_formats")
                if requested:
                    chosen = next(
                        (f for f in requested if f.get("acodec") not in (None, "none")),
                        requested[0],
                    )
                else:
                    chosen = info
                direct = chosen.get("url")
                if not direct:
                    raise NoStream("The selected format has no playable URL.")

                headers = dict(info.get("http_headers") or {})
                headers.update(chosen.get("http_headers") or {})
                headers.setdefault("User-Agent", "Mozilla/5.0")
                request = urllib.request.Request(direct, headers=headers)
                if range_header:
                    request.add_header("Range", range_header)
                response = ydl.urlopen(request)

                status = int(getattr(response, "status", None) or response.getcode() or 200)
                if status in (403, 429) and attempt < attempts - 1:
                    response.close()
                    last_error = f"HTTP {status}"
                    time.sleep(0.4 * (attempt + 1))
                    continue
                ctype = response.headers.get("Content-Type", "application/octet-stream")
                length = response.headers.get("Content-Length")
                content_range = response.headers.get("Content-Range")
                return response, status, ctype, length, content_range
        except NoStream:
            raise
        except Exception as exc:
            last_error = str(exc) or exc.__class__.__name__
            if attempt == attempts - 1:
                break
            time.sleep(0.4 * (attempt + 1))

    raise NoStream(f"Could not open a stream after {attempts} attempts: {last_error}")
