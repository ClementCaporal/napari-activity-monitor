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

        # Subscriptions, kept so that they can be disconnected again.
        self._subscriptions: dict[
            int, tuple[Any, list[tuple[Any, Callable]]]
        ] = {}

        self._watch_viewer()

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
    ):
        return self._append(name, source)

    def _watch_viewer(self):
        for layer in self.viewer.layers:
            self._watch_layer(layer)

    def _watch_layer(self, layer):
        self._watch(layer, 'layer', lambda: f'viewer.layers[{layer.name}]')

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
