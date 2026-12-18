"""Configuration for the web radio. All values can be overridden by env vars."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("RADIO_DATA_DIR", BASE_DIR / "data")).resolve()
PLAYLIST_FILE = Path(os.environ.get("RADIO_PLAYLIST_FILE", DATA_DIR / "playlist.json")).resolve()
COOKIE_FILE = os.environ.get("RADIO_COOKIE_FILE") or None
FORMAT = os.environ.get("RADIO_FORMAT", "bestaudio/best")
HOST = os.environ.get("RADIO_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", os.environ.get("RADIO_PORT", "8000")))
DEBUG = os.environ.get("RADIO_DEBUG", "0") == "1"
CHUNK_SIZE = int(os.environ.get("RADIO_CHUNK_SIZE", "65536"))
POLL_INTERVAL = int(os.environ.get("RADIO_POLL_INTERVAL", "4000"))
