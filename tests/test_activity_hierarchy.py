"""Drift tests for the activity hierarchy.

Creates one layer of each type plus the viewer-level event sources, walks every
event emitter, and reports anything that falls into the "Other" bucket.
"""

from __future__ import annotations

import warnings

import numpy as np
import pytest
from napari.components import ViewerModel

from napari_activity_monitor._activity_hierarchy import _LOOKUP, classify
from napari_activity_monitor._utils import iter_emitters

# Entries are (kind, layer_type_or_None, event_name).
ALLOWED_OTHER: set[tuple[str, str | None, str]] = set()


def _make_layers():
    """One minimal instance of every built-in layer type."""
    from napari.layers import (
        Image,
        Labels,
        Points,
        Shapes,
        Surface,
        Tracks,
        Vectors,
    )

    rng = np.random.default_rng(0)
    return [
        Image(rng.random((8, 8))),
        Labels(np.zeros((8, 8), dtype=int)),
        Points(rng.random((4, 2))),
        Shapes([np.array([[0, 0], [0, 4], [4, 4], [4, 0]])]),
        Surface(
            (
                np.array([[0, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 1]], float),
                np.array([[0, 1, 2], [1, 2, 3]]),
            )
        ),
        Tracks(np.array([[0, 0, 0, 0], [0, 1, 1, 1], [1, 0, 2, 2]], float)),
        Vectors(rng.random((4, 2, 2))),
    ]


def _sources():
    """Yield (kind, owner) for everything the monitor can watch."""
    viewer = ViewerModel()
    for layer in _make_layers():
        yield 'layer', layer
    yield 'layers', viewer.layers
    yield 'dims', viewer.dims
    yield 'camera', viewer.scene.camera
    yield 'viewer', viewer


def _collect():
    """Return list of (kind, event_name)."""
    found = []
    for kind, owner in _sources():
        for event_name, _emitter in iter_emitters(owner.events):
            found.append((kind, event_name))
    return found


def _is_other(kind: str, name: str) -> bool:
    return classify(kind, name)[1] == 'Other'


def test_no_unclassified_events():
    unclassified = sorted(
        {
            (kind, name)
            for kind, name in _collect()
            if _is_other(kind, name) and (kind, name) not in ALLOWED_OTHER
        },
        key=lambda t: (t[0], t[1]),
    )
    if unclassified:
        lines = [f'  {k:7} {"-":8} {n}' for k, n in unclassified]
        pytest.fail(
            f'{len(unclassified)} unclassified napari events. Add them to '
            'HIERARCHY / LAYER_TYPE_HIERARCHY or to ALLOWED_OTHER:\n'
            + '\n'.join(lines)
        )


def test_no_stale_table_entries():
    """Warn (not fail) about table entries napari no longer emits.

    Usually means an event was renamed or removed upstream.
    """
    observed = _collect()
    seen_shared = {(kind, name) for kind, name in observed}

    stale = [
        f'shared: {kind}.{name}'
        for (kind, name) in _LOOKUP
        if (kind, name) not in seen_shared
    ]

    if stale:
        warnings.warn(
            'Hierarchy entries never emitted by this napari version:\n  '
            + '\n  '.join(sorted(stale)),
            stacklevel=1,
        )
