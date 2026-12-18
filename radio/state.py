"""Pure playback state machine. No Flask imports and no I/O in this module."""
from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass
class PlaybackState:
    current_id: str | None = None
    playing: bool = False
    volume: int = 80
    mute: bool = False
    shuffle: bool = False
    order: list[str] = field(default_factory=list)

    def snapshot(self):
        return {
            "current_id": self.current_id,
            "playing": self.playing,
            "volume": self.volume,
            "mute": self.mute,
            "shuffle": self.shuffle,
            "order": list(self.order),
        }


def effective_volume(state: PlaybackState) -> int:
    return 0 if state.mute else state.volume


def set_volume(state: PlaybackState, value) -> None:
    try:
        level = int(value)
    except (TypeError, ValueError):
        return
    state.volume = max(0, min(100, level))


def toggle_mute(state: PlaybackState, value=None) -> None:
    state.mute = bool(value) if value is not None else not state.mute


def reconcile(state: PlaybackState, ids, *, rng=None) -> None:
    """Align play order with the current playlist ids."""
    ids = [str(i) for i in ids]
    known = [i for i in state.order if i in ids]
    added = [i for i in ids if i not in known]
    if state.shuffle:
        order = known[:]
        chooser = rng or random
        for item in added:
            order.insert(chooser.randrange(len(order) + 1), item)
        state.order = order
    else:
        state.order = ids
    if state.current_id not in ids:
        state.current_id = ids[0] if ids else None
        state.playing = False


def set_shuffle(state: PlaybackState, enabled, ids, *, rng=None) -> None:
    state.shuffle = bool(enabled)
    ids = [str(i) for i in ids]
    if state.shuffle:
        order = ids[:]
        (rng or random).shuffle(order)
        state.order = order
    else:
        state.order = ids


def select(state: PlaybackState, track_id: str) -> None:
    state.current_id = track_id
    state.playing = True


def play(state: PlaybackState) -> None:
    if state.current_id:
        state.playing = True


def pause(state: PlaybackState) -> None:
    state.playing = False


def stop(state: PlaybackState) -> None:
    state.playing = False


def next_id(state: PlaybackState):
    if not state.order or state.current_id not in state.order:
        return None
    idx = state.order.index(state.current_id)
    return state.order[(idx + 1) % len(state.order)]


def previous_id(state: PlaybackState):
    if not state.order or state.current_id not in state.order:
        return None
    idx = state.order.index(state.current_id)
    return state.order[(idx - 1) % len(state.order)]
