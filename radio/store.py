"""Playlist persistence. All file writes live here so callers stay testable."""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import uuid
from pathlib import Path

SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def new_id():
    return uuid.uuid4().hex[:12]


def atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".playlist-", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class PlaylistStore:
    """Thread-safe, JSON-backed playlist. Survives backend restarts."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._tracks = []
        self._load()

    def _load(self):
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            data = data.get("tracks", [])
        if isinstance(data, list):
            self._tracks = [
                t for t in data
                if isinstance(t, dict) and SAFE_ID.match(str(t.get("id", "")))
            ]

    def _persist(self):
        atomic_write_json(self.path, {"version": 1, "tracks": self._tracks})

    def list(self):
        with self._lock:
            return [dict(t) for t in self._tracks]

    def get(self, track_id):
        with self._lock:
            for t in self._tracks:
                if t["id"] == track_id:
                    return dict(t)
        return None

    def add(self, *, url, title, duration, thumbnail, source_url, extractor):
        with self._lock:
            track = {
                "id": new_id(),
                "url": url,
                "title": title or url,
                "duration": duration,
                "thumbnail": thumbnail,
                "source_url": source_url,
                "extractor": extractor,
                "added_at": int(time.time()),
            }
            self._tracks.append(track)
            self._persist()
            return dict(track)

    def remove(self, track_id):
        with self._lock:
            before = len(self._tracks)
            self._tracks = [t for t in self._tracks if t["id"] != track_id]
            if len(self._tracks) == before:
                return False
            self._persist()
            return True
