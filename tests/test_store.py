from radio.store import PlaylistStore


def make_track(store, title):
    return store.add(
        url=f"https://example.com/{title}",
        title=title,
        duration=12,
        thumbnail=None,
        source_url=f"https://example.com/{title}",
        extractor="fake",
    )


def test_add_get_and_persist_across_restart(tmp_path):
    path = tmp_path / "nested" / "playlist.json"
    store = PlaylistStore(path)
    first = make_track(store, "one")
    make_track(store, "two")
    assert store.get(first["id"])["title"] == "one"
    assert len(store.list()) == 2

    reloaded = PlaylistStore(path)
    assert [t["title"] for t in reloaded.list()] == ["one", "two"]


def test_remove_persists(tmp_path):
    path = tmp_path / "playlist.json"
    store = PlaylistStore(path)
    track = make_track(store, "one")
    assert store.remove(track["id"]) is True
    assert store.remove("missing") is False
    assert PlaylistStore(path).list() == []
