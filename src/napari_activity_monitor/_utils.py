from collections.abc import Iterator
from contextlib import suppress
from typing import Any


def iter_emitters(events: Any) -> Iterator[tuple[str, Any]]:
    """Yield ``(name, emitter)`` for napari EmitterGroups and psygnal groups."""
    emitters = getattr(events, 'emitters', None)
    if emitters:
        yield from emitters.items()
        return
    with suppress(Exception):  # psygnal SignalGroup-like
        for name in list(events):
            yield name, events[name]


def build_emitter_key(owner_path: str, event_name: str) -> str:
    """Build the key of an emitter, e.g. ``('viewer.dims', 'point')``."""
    return f'{owner_path}.{event_name}'
