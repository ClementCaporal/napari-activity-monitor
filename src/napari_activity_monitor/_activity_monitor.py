import datetime
from collections import deque
from collections.abc import Callable
from typing import Any

import napari

from ._utils import iter_emitters


class NapariActivityMonitor:
    """A class to monitor activity in a napari viewer."""

    def __init__(self, viewer: 'napari.Viewer', max_events: int = 100):
        self.viewer = viewer
        self.max_events = max_events
        self.event_log: deque = deque(maxlen=self.max_events)

        self._next_id = 0
        self._paused = False

        # Subscriptions, kept so that they can be disconnected again.
        self._subscriptions: dict[
            int, tuple[Any, list[tuple[Any, Callable]]]
        ] = {}

        self._watch_viewer()

    @property
    def pause(self):
        """Get the paused state of the monitor."""
        return self._paused

    def toggle_pause(self):
        """Toggle the paused state of the monitor."""
        self._paused = not self._paused

    def clear_events(self):
        """Clear the event log."""
        self.event_log.clear()

    def _admit(self) -> bool:
        """Record an event if the monitor is not paused."""

        return not self.pause

    def _append(self, name: str, source: str):
        """Append a new event to the log."""
        event_id = self._next_id
        self._next_id += 1

        event = {
            'id': event_id,
            'timestamp': datetime.datetime.now().isoformat(
                timespec='milliseconds'
            ),
            'name': name,
            'source': source,
        }
        self.event_log.append(event)
        return event

    def _record(
        self,
        name: str,
        source: str,
    ) -> dict[str, Any] | None:
        if not self._admit():
            return None
        return self._append(name, source)

    def _watch_viewer(self):
        # watch existing layers
        for layer in self.viewer.layers:
            self._watch_layer(layer)

        # watch insertion and removal of layers
        layer_events = self.viewer.layers.events
        for name, handler in (
            ('inserted', self._on_layer_inserted),
            ('removed', self._on_layer_removed),
        ):
            emitter = getattr(layer_events, name, None)
            if emitter is not None:
                emitter.connect(handler)

    def _watch_layer(self, layer):
        self._watch(layer, 'layer', lambda: f'viewer.layers[{layer.name}]')

    def _on_layer_inserted(self, event: Any) -> None:
        layer = getattr(event, 'value', None)
        if layer is not None:
            self._watch_layer(layer)

    def _on_layer_removed(self, event: Any) -> None:
        layer = getattr(event, 'value', None)
        if layer is not None:
            self._unwatch(layer)

    def _watch(self, owner: Any, kind: str, label: Callable[[], str]) -> None:
        """Subscribe to every event emitter of ``owner.events``."""

        events = getattr(owner, 'events', None)
        if events is None or id(owner) in self._subscriptions:
            return

        subscriptions_pair: list[tuple[Any, Callable]] = []

        for event_name, emitter in iter_emitters(owner.events):

            def callback(event, event_name=event_name):
                self._record(event_name, label())

            emitter.connect(callback)
            subscriptions_pair.append((emitter, callback))

        self._subscriptions[id(owner)] = (owner, subscriptions_pair)

    def _unwatch(self, owner: Any) -> None:
        events, pairs = self._subscriptions.pop(id(owner), (None, []))
        for emitter, callback in pairs:
            emitter.disconnect(callback)
