"""Application factory and local dev entrypoint."""
from __future__ import annotations

from flask import Flask, jsonify, render_template

import config
from radio.errors import RadioError
from radio.routes import bp
from radio.state import PlaybackState, reconcile
from radio.store import PlaylistStore


def create_app(settings=None):
    settings = settings or config
    app = Flask(__name__)
    runtime = {
        "format": settings.FORMAT,
        "cookiefile": settings.COOKIE_FILE,
        "chunk_size": settings.CHUNK_SIZE,
    }
    store = PlaylistStore(settings.PLAYLIST_FILE)
    state = PlaybackState()
    reconcile(state, [t["id"] for t in store.list()])
    app.extensions["radio"] = {**runtime, "store": store, "state": state}

    @app.errorhandler(RadioError)
    def handle_radio_error(exc):
        return jsonify(exc.to_dict()), exc.status_code

    app.register_blueprint(bp)

    @app.get("/")
    def index():
        return render_template("index.html", poll_interval=settings.POLL_INTERVAL)

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True})

    return app


if __name__ == "__main__":
    create_app().run(host=config.HOST, port=config.PORT, debug=config.DEBUG, threaded=True)
