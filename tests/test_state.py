from radio.state import (
    PlaybackState, effective_volume, next_id, pause, play, previous_id,
    reconcile, select, set_shuffle, set_volume, stop, toggle_mute,
)


class FixedRng:
    def randrange(self, n):
        return 0

    def shuffle(self, seq):
        seq.reverse()


def test_reconcile_sets_defaults():
    state = PlaybackState()
    reconcile(state, ["a", "b", "c"])
    assert state.order == ["a", "b", "c"]
    assert state.current_id == "a"
    assert state.playing is False


def test_next_and_previous_wrap():
    state = PlaybackState()
    reconcile(state, ["a", "b", "c"])
    assert next_id(state) == "b"
    select(state, "c")
    assert next_id(state) == "a"
    assert previous_id(state) == "b"


def test_reconcile_resets_removed_current():
    state = PlaybackState()
    reconcile(state, ["a", "b"])
    select(state, "b")
    reconcile(state, ["a"])
    assert state.current_id == "a"
    assert state.playing is False


def test_shuffle_uses_injected_rng_and_can_be_disabled():
    state = PlaybackState()
    reconcile(state, ["a", "b", "c"])
    set_shuffle(state, True, ["a", "b", "c"], rng=FixedRng())
    assert state.order == ["c", "b", "a"]
    # Current track stays selected; "next" follows the shuffled order and wraps.
    assert next_id(state) == "c"
    set_shuffle(state, False, ["a", "b", "c"], rng=FixedRng())
    assert state.order == ["a", "b", "c"]


def test_volume_clamp_mute_and_transitions():
    state = PlaybackState()
    set_volume(state, 150)
    assert state.volume == 100
    set_volume(state, -5)
    assert state.volume == 0
    set_volume(state, 60)
    toggle_mute(state)
    assert effective_volume(state) == 0
    toggle_mute(state, False)
    assert effective_volume(state) == 60
    select(state, "a")
    assert state.playing is True
    pause(state)
    assert state.playing is False
    play(state)
    assert state.playing is True
    stop(state)
    assert state.playing is False
