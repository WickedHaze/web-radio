"""End-to-end smoke test with a real yt-dlp extraction over a local HTTP source.

Run: python tests/smoke_local.py
No external network is needed: a generated WAV is served from localhost and
yt-dlp's generic extractor resolves it, exercising add -> stream -> controls.
"""
from __future__ import annotations

import functools
import http.server
import math
import socketserver
import tempfile
import threading
import wave
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app


class Settings:
    HOST = "127.0.0.1"
    PORT = 8000
    DEBUG = False
    FORMAT = "bestaudio/best"
    COOKIE_FILE = None
    CHUNK_SIZE = 4096
    POLL_INTERVAL = 4000

    def __init__(self, playlist):
        self.PLAYLIST_FILE = playlist


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def make_wav(path: Path) -> None:
    rate = 8000
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        frames = bytearray()
        for i in range(rate * 3):
            value = int(6000 * math.sin(2 * math.pi * 440 * i / rate))
            frames.extend(value.to_bytes(2, "little", signed=True))
        out.writeframes(frames)


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="radio-smoke-"))
    make_wav(tmp / "tone.wav")

    handler = functools.partial(QuietHandler, directory=str(tmp))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/tone.wav"

    playlist = tmp / "playlist.json"
    app = create_app(Settings(playlist))
    app.config["TESTING"] = True
    client = app.test_client()

    print("source:", url)

    added = client.post("/api/playlist", json={"url": url})
    assert added.status_code == 201, (added.status_code, added.get_json())
    track = added.get_json()
    track_id = track["id"]
    print("added:", {k: track[k] for k in ("id", "title", "duration", "extractor")})
    assert track["title"] and track["extractor"]
    # Direct-file (generic) sources have no duration in yt-dlp metadata;
    # the browser reads it from the audio element instead.

    full = client.get(f"/api/stream/{track_id}")
    assert full.status_code == 200, full.status_code
    assert len(full.data) > 1000, len(full.data)
    print("stream full:", full.status_code, len(full.data), "bytes")

    part = client.get(f"/api/stream/{track_id}", headers={"Range": "bytes=100-199"})
    assert part.status_code == 206, (part.status_code, part.get_headers())
    assert len(part.data) == 100, len(part.data)
    assert part.headers["Content-Range"].startswith("bytes 100-199/")
    print("stream range:", part.status_code, part.headers["Content-Range"], len(part.data), "bytes")

    assert client.post(f"/api/playlist/{track_id}/select").get_json()["playing"] is True
    assert client.post("/api/pause").get_json()["playing"] is False
    assert client.post("/api/play").get_json()["playing"] is True
    assert client.post("/api/stop").get_json()["playing"] is False
    assert client.put("/api/volume", json={"value": 150}).get_json()["volume"] == 100
    assert client.post("/api/mute", json={"mute": True}).get_json()["effective_volume"] == 0
    assert client.post("/api/shuffle", json={"enabled": True}).get_json()["shuffle"] is True
    print("controls: select/play/pause/stop/volume/mute/shuffle OK")

    restarted = create_app(Settings(playlist))
    restarted.config["TESTING"] = True
    persisted = restarted.test_client().get("/api/status").get_json()
    assert len(persisted["playlist"]) == 1, persisted
    assert persisted["playlist"][0]["id"] == track_id
    print("persistence: playlist survived restart")

    server.shutdown()
    print("SMOKE PASS")


if __name__ == "__main__":
    main()
