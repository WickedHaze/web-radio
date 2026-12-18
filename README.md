# Web Radio

Self-hosted web radio that plays music or video from URLs resolved by
[yt-dlp](https://github.com/yt-dlp/yt-dlp). Built from
[GDD-1](https://gdd.youtrack.cloud/issue/GDD-1): "Build self-hosted web radio
with yt-dlp streaming".

Reference experience: <https://www.aseanmotorclub.com/radio>. This delivers the
web stream only; in-game radio and Discord song requests are out of scope.

## Features

- Add any public http(s) URL supported by yt-dlp; title, duration and thumbnail
  come from yt-dlp metadata.
- Real browser playback through a backend-proxied stream. Direct CDN URLs are
  **not** handed to the browser: they expire within hours and can be IP-bound,
  so every stream request resolves a fresh URL through yt-dlp.
- HTTP Range support, so the seek bar actually moves playback position.
- Play/pause, stop, previous, next, shuffle, volume, mute, playlist add/remove
  with current-track highlight.
- Playlist persists to `data/playlist.json` across backend restarts.
- Media Session API for OS-level play/pause/next/previous controls.
- Actionable JSON errors for private, removed, or unsupported URLs.

## Quick start (local)

Python 3.10+ and `ffmpeg` are required.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:8000>. The default bind is `127.0.0.1` (localhost-first,
no auth for v1). To reach it from another machine, set `RADIO_HOST=0.0.0.0`.

### Configuration

All settings are environment variables; see `.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `RADIO_HOST` | `127.0.0.1` | Bind address |
| `PORT` / `RADIO_PORT` | `8000` | Bind port (`PORT` wins) |
| `RADIO_DATA_DIR` | `./data` | Directory holding `playlist.json` |
| `RADIO_PLAYLIST_FILE` | `<data dir>/playlist.json` | Exact playlist path |
| `RADIO_FORMAT` | `bestaudio/best` | yt-dlp format selector |
| `RADIO_COOKIE_FILE` | unset | Netscape cookie file for limited cases |
| `RADIO_CHUNK_SIZE` | `65536` | Proxy chunk size in bytes |
| `RADIO_POLL_INTERVAL` | `4000` | Frontend status poll in ms |
| `RADIO_DEBUG` | `0` | Flask debug mode |

## Deployment

### Docker

```bash
docker build -t web-radio .
docker run -d --name web-radio -p 8000:8000 \
  -v web-radio-data:/app/data web-radio
```

The image installs `ffmpeg`, runs under `waitress`, binds `0.0.0.0:8000`, and
keeps the playlist in a named volume.

### Plain WSGI server

```bash
python -m pip install -r requirements.txt
waitress-serve --host=0.0.0.0 --port=8000 --threads=8 wsgi:application
```

`wsgi.py` exposes both `application` and `app` for gunicorn/waitress. Put a
reverse proxy in front if you expose it publicly; v1 has no authentication.

### Deployed-away-from-local note

Datacenter and cloud IPs are frequently blocked by media sites. If you deploy
away from your own machine, test playback **from that host**. A URL that works
on your laptop may fail from a VPS.

## API

| Method | Path | Action |
|---|---|---|
| `GET` | `/api/status` | State plus playlist |
| `POST` | `/api/playlist` | Add from `{"url": "..."}` |
| `DELETE` | `/api/playlist/<id>` | Remove track |
| `POST` | `/api/playlist/<id>/select` | Select and play track |
| `POST` | `/api/play` / `/api/pause` / `/api/stop` | Playback control |
| `POST` | `/api/next` / `/api/previous` | Track navigation |
| `POST` | `/api/shuffle` | `{"enabled": true|false}` |
| `PUT` | `/api/volume` | `{"value": 0-100}` |
| `POST` | `/api/mute` | `{"mute": true|false}` |
| `GET` | `/api/stream/<id>` | Proxied bytes with Range support |
| `GET` | `/api/artwork/<id>` | Thumbnail proxy |
| `GET` | `/api/health` | Liveness check |

Errors return `{"error": "<code>", "message": "...", "details": {}}` with a
matching HTTP status.

## Updating yt-dlp

Extractors break when sites change. Update regularly:

```bash
python -m pip install -U yt-dlp
# With Docker: rebuild the image
docker build -t web-radio . && docker restart web-radio
```

Check the installed version with `python -m yt_dlp --version`.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python tests/smoke_local.py
```

`smoke_local.py` generates a WAV, serves it from localhost, and runs a real
yt-dlp extraction through add, stream, Range, controls, and restart-persistence.
No external network is needed.

## Constraints

- Public, yt-dlp-supported URLs only. Login-only, age-gated and private content
  is out of scope. `RADIO_COOKIE_FILE` is a follow-up escape hatch, not a
  supported v1 workflow.
- Direct media URLs (generic extractor) do not expose duration in yt-dlp
  metadata; the browser reads it from the audio element instead.
- Thumbnails are proxied from the URL yt-dlp returns; only use sources you
  trust, since this app has no authentication.
- `ffmpeg` is used by yt-dlp where remuxing or conversion is required.
