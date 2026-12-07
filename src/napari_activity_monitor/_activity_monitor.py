import datetime
import json
import os
import tempfile
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import napari
from napari.qt.threading import thread_worker
from napari.utils.events import EmitterGroup
from napari.utils.notifications import show_warning
from qtpy.QtCore import QTimer

from ._activity_filter import EventFilter
from ._json_utils import _json_safe
from ._utils import build_emitter_key, iter_emitters

# on_event(name, display, source, attributes)
OnEvent = Callable[[str, str, str, Callable[[], Mapping[str, Any]]], None]


class EventStore:
    """Bounded in-memory buffer: pause, clear, sequential IDs."""

    def __init__(self, max_events: int = 10_000):
        self.event_log: deque = deque(maxlen=max_events)
        self.paused = False
        self.closed = False
        self._next_id = 0

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def clear(self) -> None:
        self.event_log.clear()

    def snapshot(self) -> list[dict[str, Any]]:
        return list(self.event_log)

    def add(
        self,
        display: str,
        source: str,
        attributes: Mapping[str, Any] | Callable[[], Mapping[str, Any]] | None,
    ) -> dict[str, Any] | None:
        """Store an event; return it, or None if paused/closed."""
        if self.closed or self.paused:
            return None

        try:
            attrs = (
                attributes() if callable(attributes) else (attributes or {})
            )
        except Exception as exc:  # noqa: BLE001
            attrs = {'attribute_error': repr(exc)}

        event = {
            'id': self._next_id,
            'timestamp': datetime.datetime.now().isoformat(timespec='seconds'),
            'event': display,
            'source': source,
            'attributes': dict(attrs),
        }
        self._next_id += 1
        self.event_log.append(event)
        return event


def _write_events(events: list[dict[str, Any]], path: Path) -> None:
    """Thread-safe: touches only its arguments. Atomic via temp file + replace."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as file:
            if path.suffix.lower() == '.json':
                json.dump(
                    events, file, indent=2, ensure_ascii=False, default=str
                )
            else:
                file.writelines(
                    json.dumps(r, ensure_ascii=False, default=str) + '\n'
                    for r in events
                )
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


class EventExporter:
    """Write events to disk without blocking the GUI thread."""

    def __init__(self):
        self._busy = False
        self._pending: tuple | None = None  # latest request only (coalesced)

    @staticmethod
    def export_sync(events: list[dict[str, Any]], path: str | None) -> None:
        """Blocking write, e.g. for a final flush on close."""
        if not path:
            return
        try:
            _write_events(events, Path(path))
        except OSError as exc:
            show_warning(f'Could not export activity log: {exc}')

    def export(self, events, path, on_done: Callable[[], None] | None = None):
        """Non-blocking write. If one is running, keep only the newest request."""
        if not path:
            return
        request = (events, Path(path), on_done)
        if self._busy:
            self._pending = request  # replaces any older pending request
            return

        self._busy = True
        worker = thread_worker(_write_events)(events, request[1])
        # Signals are delivered on the GUI thread, so show_warning is safe here.
        worker.errored.connect(
            lambda exc: show_warning(f'Could not export activity log: {exc}')
        )
        if on_done:
            worker.returned.connect(lambda _: on_done())
        worker.finished.connect(self._on_finished)
        worker.start()

    def _on_finished(self) -> None:
        self._busy = False
        if self._pending is not None:
            pending, self._pending = self._pending, None
            self.export(*pending)


@dataclass
class _Event:
    name: str
    key: str
    emitter: Any
    callback: Callable
    connected: bool = False

    def connect(self) -> None:
        if not self.connected:
            self.emitter.connect(self.callback)
            self.connected = True

    def disconnect(self) -> None:
        if self.connected:
            self.emitter.disconnect(self.callback)
            self.connected = False


@dataclass
class _Source:
    """A source of events, e.g. a viewer or layer."""

    owner: Any
    label: Callable[[], str]
    events: dict[str, _Event]


class EventCollector:
    """Connect/disconnect napari event callbacks; forward to ``on_event``."""

    def __init__(
        self,
        viewer: 'napari.Viewer',
        on_event: OnEvent,
        event_filter: EventFilter | None = None,
    ):
        self.viewer = viewer
        self._on_event = on_event
        self._event_filter = event_filter or EventFilter()

        self._sources: dict[
            int, _Source
        ] = {}  # all event sources we are currently watching, keyed by id(owner)
        self._internal: list[
            tuple[Any, Callable]
        ] = []  # (emitter, handler) for viewer/layer events we connect to

        self._watch_viewer()

    @property
    def event_filter(self) -> EventFilter:
        return self._event_filter

    @event_filter.setter
    def event_filter(self, new_filter: EventFilter) -> None:
        self._event_filter = new_filter
        for source in self._sources.values():
            for event in source.events.values():
                if new_filter.matches(event.key):
                    event.connect()
                else:
                    event.disconnect()

    def available_events(self) -> dict[str, list[tuple[str, str]]]:
        """source label -> [(event_name, key), ...], whether connected or not."""
        return {
            src.label(): [(e.name, e.key) for e in src.events.values()]
            for src in self._sources.values()
        }

    # napari viewer/layer event wiring
    def _watch_viewer(self) -> None:
        """Subscribe to every event emitter of the viewer and its layers."""

        # this list is not exhaustive; we can add more as needed, open a PR to napari if you find missing events
        # We might want to consider a recursive approach to watch all nested objects, but for now we will watch the main ones.
        self._watch(self.viewer, 'viewer', lambda: 'viewer')
        self._watch(self.viewer.dims, 'dims', lambda: 'viewer.dims')
        self._watch(self.viewer.canvas, 'canvas', lambda: 'viewer.canvas')
        self._watch(self.viewer.cursor, 'cursor', lambda: 'viewer.cursor')
        self._watch(self.viewer.tooltip, 'tooltip', lambda: 'viewer.tooltip')
        self._watch(self.viewer.scene, 'scene', lambda: 'viewer.scene')
        self._watch(
            self.viewer.scene.camera, 'camera', lambda: 'viewer.scene.camera'
        )
        self._watch(
            self.viewer.scene.overlays,
            'overlays',
            lambda: 'viewer.scene.overlays',
        )
        self._watch(self.viewer.layers, 'layers', lambda: 'viewer.layers')
        self._watch(
            self.viewer.layers.selection,
            'layers',
            lambda: 'viewer.layers.selection',
        )

        for layer in self.viewer.layers:
            self._watch_layer(layer)

        layer_events = self.viewer.layers.events
        for name, handler in (
            ('inserted', self._on_layer_inserted),
            ('removed', self._on_layer_removed),
        ):
            emitter = getattr(layer_events, name, None)
            if emitter is not None:
                emitter.connect(handler)
                self._internal.append((emitter, handler))

    def _watch_layer(self, layer) -> None:
        layer_type = type(layer).__name__
        self._watch(
            layer, 'layer', lambda: f'viewer.layers.{layer_type}[{layer.name}]'
        )

    def _on_layer_inserted(self, event: Any) -> None:
        layer = getattr(event, 'value', None)
        if layer is not None:
            self._watch_layer(layer)

    def _on_layer_removed(self, event: Any) -> None:
        layer = getattr(event, 'value', None)
        if layer is not None:
            self._unwatch(layer)

    # generic watch/unwatch

    def _watch(self, owner: Any, kind: str, label: Callable[[], str]) -> None:
        """Subscribe to every event emitter of ``owner.events``."""
        events = getattr(owner, 'events', None)
        if events is None or id(owner) in self._sources:
            return

        events_dict: dict[str, _Event] = {}
        for event_name, emitter in iter_emitters(events):

            def callback(event, event_name=event_name):
                key = build_emitter_key(label(), event_name)
                self._forward(key, label(), event)

            key = build_emitter_key(label(), event_name)
            event = _Event(event_name, key, emitter, callback)
            if self._event_filter.matches(key):
                event.connect()
            events_dict[event_name] = event

        self._sources[id(owner)] = _Source(owner, label, events_dict)

    def _unwatch(self, owner: Any) -> None:
        sources = self._sources.pop(id(owner), None)
        if sources is not None:
            for event in sources.events.values():
                event.disconnect()

    def _forward(self, name: str, source: str, event: Any) -> None:
        event_type = str(getattr(event, 'type', None) or name)

        def attributes():
            return {
                key: _json_safe(value)
                for key, value in getattr(event, '__dict__', {}).items()
                if not key.startswith('_') and not callable(value)
            }

        self._on_event(event_type, source, attributes)

    def close(self) -> None:
        """Disconnect all event subscriptions."""
        for source in list(self._sources.values()):
            self._unwatch(source.owner)
        self._sources.clear()
        for emitter, handler in self._internal:
            emitter.disconnect(handler)
        self._internal.clear()


class NapariActivityMonitor:
    """Facade that wires collector -> store -> exporter.

    Public API is unchanged from the previous version.
    """

    def __init__(
        self,
        viewer: 'napari.Viewer',
        max_events: int = 10_000,
        autosave_interval_ms: int = 500,
        event_filter: EventFilter | None = None,
    ):
        self.viewer = viewer
        self.max_events = max_events
        self.export_path: str | None = None
        self.events = EmitterGroup(source=self, updated=None)

        self._auto_save: bool = False
        self._autosave_timer = QTimer()
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(autosave_interval_ms)
        self._autosave_timer.timeout.connect(self._autosave_now)

        self._store = EventStore(max_events)
        self._exporter = EventExporter()
        self._collector = EventCollector(
            viewer, self._on_event, event_filter=event_filter
        )

    @property
    def auto_save(self) -> bool:
        return self._auto_save

    @auto_save.setter
    def auto_save(self, value: bool) -> None:
        self._auto_save = value
        if self._auto_save and self.export_path:
            self._maybe_autosave()
        else:
            self._autosave_timer.stop()

    @property
    def event_log(self) -> deque:
        return self._store.event_log

    @property
    def event_filter(self) -> EventFilter:
        return self._collector.event_filter

    @event_filter.setter
    def event_filter(self, new_filter: EventFilter) -> None:
        self._collector.event_filter = new_filter

    @property
    def pause(self) -> bool:
        """Get the paused state of the monitor."""
        return self._store.paused

    def toggle_pause(self) -> None:
        self._store.toggle_pause()

    def clear_events(self) -> None:
        self._store.clear()
        self._maybe_autosave()
        self.events.updated()

    def export_events(self, path: str) -> None:
        self.export_path = path
        self._exporter.export(self._store.snapshot(), path)

    def available_events(self):
        return self._collector.available_events()

    def close(self) -> None:
        """Disconnect all event subscriptions."""
        if self._store.closed:
            return
        self._collector.close()
        self._store.closed = True
        self._autosave_timer.stop()
        self.events.disconnect()

        if self.auto_save and self.export_path:
            self._exporter.export_sync(
                self._store.snapshot(), self.export_path
            )

    def _on_event(self, display, source, attributes) -> None:
        if self._store.add(display, source, attributes) is not None:
            self._maybe_autosave()
            self.events.updated()

    def _maybe_autosave(self) -> None:
        # Throttle (not debounce): at most one write per interval, even
        # during a continuous stream of events.
        if (
            self.auto_save
            and self.export_path
            and not self._autosave_timer.isActive()
        ):
            self._autosave_timer.start()

    def _autosave_now(self) -> None:
        if not self._store.closed:
            self.export_events(self.export_path)
