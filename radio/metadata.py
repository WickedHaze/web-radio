"""yt-dlp metadata extraction. yt-dlp has no HTTP API, so embed the library."""
from __future__ import annotations

from urllib.parse import urlparse

from .errors import ExtractionFailed, InvalidURL, PrivateOrUnavailable, UnsupportedURL

ALLOWED_SCHEMES = {"http", "https"}
UNAVAILABLE_MARKERS = (
    "private video", "private", "sign in", "login required", "log in",
    "age", "geo", "not available", "removed", "404", "deleted", "unavailable",
)


def validate_media_url(url) -> str:
    if not isinstance(url, str) or not url.strip():
        raise InvalidURL("A media URL is required.")
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES or not parsed.netloc:
        raise InvalidURL("Only http(s) URLs are supported.")
    return url


def build_opts(format_selector="bestaudio/best", cookiefile=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "format": format_selector,
        "skip_download": True,
        "noplaylist": True,
        "retries": 2,
    }
    if cookiefile:
        opts["cookiefile"] = cookiefile
    return opts


def _classify(exc: Exception) -> ExtractionFailed:
    message = str(exc) or exc.__class__.__name__
    low = message.lower()
    if "unsupported url" in low or "no extractor" in low:
        return UnsupportedURL("This URL is not supported by yt-dlp.")
    if any(marker in low for marker in UNAVAILABLE_MARKERS):
        return PrivateOrUnavailable("This media is private, unavailable, or requires login.")
    return ExtractionFailed(f"Could not read media URL: {message}")


def extract(url, *, format_selector="bestaudio/best", cookiefile=None):
    """Return normalized metadata for a URL, or raise a RadioError."""
    import yt_dlp

    url = validate_media_url(url)
    try:
        with yt_dlp.YoutubeDL(build_opts(format_selector, cookiefile)) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise _classify(exc) from exc

    if not info:
        raise ExtractionFailed("yt-dlp returned no metadata for this URL.")
    if info.get("_type") in ("playlist", "multi_video"):
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            raise ExtractionFailed("The playlist contained no playable entries.")
        info = entries[0]

    return {
        "id": str(info.get("id") or ""),
        "title": info.get("title") or url,
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "webpage_url": info.get("webpage_url") or url,
        "extractor": info.get("extractor_key") or info.get("extractor") or "generic",
    }
