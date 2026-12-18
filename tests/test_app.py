import io

import pytest

from app import create_app


class Settings:
    HOST = "127.0.0.1"
    PORT = 8000
    DEBUG = False
    FORMAT = "bestaudio/best"
    COOKIE_FILE = None
    CHUNK_SIZE = 16
    POLL_INTERVAL = 4000

    def __init__(self, path):
        self.PLAYLIST_FILE = path


@pytest.fixture
def client(tmp_path, monkeypatch):
    meta = {
        "id": "remote-1", "title": "Test Tone", "duration": 10,
        "thumbnail": None, "webpage_url": "https://example.com/tone.mp3",
        "extractor": "fake",
    }
    monkeypatch.setattr("radio.routes.extract", lambda url, **kw: dict(meta))
    app = create_app(Settings(tmp_path / "playlist.json"))
    app.config["TESTING"] = True
    return app.test_client()


def add(client, url="https://example.com/tone.mp3"):
    return client.post("/api/playlist", json={"url": url})


def test_add_rejects_non_http_url(client):
    response = client.post("/api/playlist", json={"url": "file:///etc/passwd"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "invalid_url"


def test_add_status_and_controls(client):
    response = add(client)
    assert response.status_code == 201
    track_id = response.get_json()["id"]

    status = client.get("/api/status").get_json()
    assert len(status["playlist"]) == 1
    assert status["current_id"] == track_id

    assert client.post(f"/api/playlist/{track_id}/select").get_json()["playing"] is True
    assert client.post("/api/pause").get_json()["playing"] is False
    assert client.post("/api/play").get_json()["playing"] is True
    assert client.post("/api/stop").get_json()["playing"] is False

    assert client.put("/api/volume", json={"value": 150}).get_json()["volume"] == 100
    assert client.post("/api/mute", json={"mute": True}).get_json()["effective_volume"] == 0
    assert client.post("/api/shuffle", json={"enabled": True}).get_json()["shuffle"] is True
    assert client.post("/api/next").get_json()["current_id"] == track_id
    assert client.post("/api/previous").get_json()["current_id"] == track_id


def test_remove_is_reflected(client):
    track_id = add(client).get_json()["id"]
    assert client.delete(f"/api/playlist/{track_id}").get_json() == {"ok": True}
    assert client.get("/api/status").get_json()["playlist"] == []
    assert client.delete(f"/api/playlist/{track_id}").status_code == 404


def test_stream_range_proxy(client, monkeypatch):
    track_id = add(client).get_json()["id"]
    data = b"0123456789"

    def fake_open(url, **kw):
        response = io.BytesIO(data)
        response.status = 200
        return response, 200, "audio/mpeg", str(len(data)), None

    monkeypatch.setattr("radio.routes.open_upstream", fake_open)

    full = client.get(f"/api/stream/{track_id}")
    assert full.status_code == 200
    assert full.data == data
    assert full.headers["Accept-Ranges"] == "bytes"

    part = client.get(f"/api/stream/{track_id}", headers={"Range": "bytes=2-5"})
    assert part.status_code == 206
    assert part.data == b"2345"
    assert part.headers["Content-Range"] == "bytes 2-5/10"
    assert part.headers["Content-Length"] == "4"


def test_health_and_index(client):
    assert client.get("/api/health").get_json() == {"ok": True}
    assert client.get("/").status_code == 200
