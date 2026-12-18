"""Thin Flask adapters over the pure radio modules."""
from __future__ import annotations

import urllib.request

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from .errors import RadioError, TrackNotFound
from .metadata import extract, validate_media_url
from .state import (
    effective_volume, next_id, pause, play, previous_id, reconcile, select,
    set_shuffle, set_volume, stop, toggle_mute,
)
from .streaming import open_upstream, parse_range

bp = Blueprint("radio", __name__)


def _ctx():
    return current_app.extensions["radio"]


def _ids(store):
    return [t["id"] for t in store.list()]


def _status():
    ctx = _ctx()
    snapshot = ctx["state"].snapshot()
    snapshot["playlist"] = ctx["store"].list()
    snapshot["effective_volume"] = effective_volume(ctx["state"])
    return snapshot


@bp.get("/api/status")
def status():
    return jsonify(_status())


@bp.post("/api/playlist")
def add_track():
    ctx = _ctx()
    payload = request.get_json(silent=True) or {}
    url = validate_media_url(payload.get("url"))
    meta = extract(url, format_selector=ctx["format"], cookiefile=ctx["cookiefile"])
    track = ctx["store"].add(
        url=meta["webpage_url"] or url,
        title=meta["title"],
        duration=meta["duration"],
        thumbnail=meta["thumbnail"],
        source_url=url,
        extractor=meta["extractor"],
    )
    reconcile(ctx["state"], _ids(ctx["store"]))
    return jsonify(track), 201


@bp.delete("/api/playlist/<track_id>")
def remove_track(track_id):
    ctx = _ctx()
    if not ctx["store"].remove(track_id):
        raise TrackNotFound(f"Track {track_id} not found.")
    reconcile(ctx["state"], _ids(ctx["store"]))
    return jsonify({"ok": True})


@bp.post("/api/playlist/<track_id>/select")
def select_track(track_id):
    ctx = _ctx()
    if not ctx["store"].get(track_id):
        raise TrackNotFound(f"Track {track_id} not found.")
    select(ctx["state"], track_id)
    return jsonify(_status())


@bp.post("/api/play")
def play_route():
    play(_ctx()["state"])
    return jsonify(_status())


@bp.post("/api/pause")
def pause_route():
    pause(_ctx()["state"])
    return jsonify(_status())


@bp.post("/api/stop")
def stop_route():
    stop(_ctx()["state"])
    return jsonify(_status())


@bp.post("/api/next")
def next_route():
    ctx = _ctx()
    target = next_id(ctx["state"])
    if target:
        select(ctx["state"], target)
    return jsonify(_status())


@bp.post("/api/previous")
def previous_route():
    ctx = _ctx()
    target = previous_id(ctx["state"])
    if target:
        select(ctx["state"], target)
    return jsonify(_status())


@bp.post("/api/shuffle")
def shuffle_route():
    ctx = _ctx()
    payload = request.get_json(silent=True) or {}
    enabled = payload.get("enabled")
    if enabled is None:
        enabled = not ctx["state"].shuffle
    set_shuffle(ctx["state"], enabled, _ids(ctx["store"]))
    return jsonify(_status())


@bp.put("/api/volume")
def volume_route():
    ctx = _ctx()
    payload = request.get_json(silent=True) or {}
    set_volume(ctx["state"], payload.get("value"))
    return jsonify(_status())


@bp.post("/api/mute")
def mute_route():
    ctx = _ctx()
    payload = request.get_json(silent=True) or {}
    toggle_mute(ctx["state"], payload.get("mute"))
    return jsonify(_status())


@bp.get("/api/stream/<track_id>")
def stream_track(track_id):
    """Proxy yt-dlp-resolved bytes. Direct CDN URLs expire and can be IP-bound,
    so every request resolves a fresh URL instead of storing it in the playlist.
    """
    ctx = _ctx()
    track = ctx["store"].get(track_id)
    if not track:
        raise TrackNotFound(f"Track {track_id} not found.")

    range_header = request.headers.get("Range")
    response, upstream, ctype, length, content_range = open_upstream(
        track["source_url"],
        format_selector=ctx["format"],
        cookiefile=ctx["cookiefile"],
        range_header=range_header,
    )
    size = int(length) if length and str(length).isdigit() else None
    bounds = parse_range(range_header, size=size)
    do_slice = bounds is not None and upstream != 206 and size is not None

    def generate():
        try:
            if not do_slice:
                while True:
                    chunk = response.read(ctx["chunk_size"])
                    if not chunk:
                        break
                    yield chunk
            else:
                start, end = bounds
                skip = start or 0
                remaining = (end - start + 1) if end is not None else None
                while skip > 0:
                    chunk = response.read(min(skip, ctx["chunk_size"]))
                    if not chunk:
                        break
                    skip -= len(chunk)
                sent = 0
                while remaining is None or sent < remaining:
                    want = ctx["chunk_size"] if remaining is None else min(ctx["chunk_size"], remaining - sent)
                    chunk = response.read(want)
                    if not chunk:
                        break
                    sent += len(chunk)
                    yield chunk
        finally:
            try:
                response.close()
            except Exception:
                pass

    headers = {
        "Content-Type": ctype,
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
    }
    status = 200
    if upstream == 206:
        status = 206
        if content_range:
            headers["Content-Range"] = content_range
        if length:
            headers["Content-Length"] = str(length)
    elif bounds is not None and size:
        start, end = bounds
        end = min(end, size - 1) if end is not None else size - 1
        status = 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        headers["Content-Length"] = str(end - start + 1)

    return Response(generate(), status=status, headers=headers)


@bp.get("/api/artwork/<track_id>")
def artwork(track_id):
    ctx = _ctx()
    track = ctx["store"].get(track_id)
    if not track:
        raise TrackNotFound(f"Track {track_id} not found.")
    url = track.get("thumbnail")
    if not url:
        return Response(status=404)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read()
            ctype = resp.headers.get("Content-Type", "image/jpeg")
    except Exception:
        return Response(status=502)
    return Response(data, mimetype=ctype.split(";")[0])
