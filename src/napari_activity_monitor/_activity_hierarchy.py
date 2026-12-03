"""Hierarchical grouping of napari events, used to filter the activity log.

Categories are paths like ("Layer", "Appearance"). A filter that disables
("Layer",) hides every sub-category below it.
"""

from __future__ import annotations

from collections.abc import Iterable

Path = tuple[str, ...]


# kind -> {subgroup -> event names}
# Names follow https://napari.org/stable/guides/events_reference.html.
# Not exhaustive: will fall back to ("Other", "Other") for unrecognized events.
# Open a PR if you want to add more events to the hierarchy!
HIERARCHY: dict[str, dict[str, frozenset[str]]] = {
    'layer': {
        'Data': frozenset(
            {
                'data',
                'set_data',
                'features',
                'properties',
                'loaded',
                'extent',
                'size',
            }
        ),
        'Appearance': frozenset(
            {
                'opacity',
                'blending',
                'visible',
                'colormap',
                'contrast_limits',
                'contrast_limits_range',
                'gamma',
                'interpolation2d',
                'refresh',
                'interpolation3d',
                'rendering',
                'iso_threshold',
                'attenuation',
                'depiction',
                'plane',
                'face_color',
                'edge_color',
                'edge_width',
                'symbol',
                'out_of_slice_display',
                'thumbnail',
                'face_colormap',
                'vector_style',
                'n_dimensional',
                'canvas_size_limits',
                'border_color',
                'border_width',
                'border_width_is_relative',
                'current_border_color',
                'current_border_width',
                'current_edge_color',
                'current_face_color',
                'current_properties',
                'current_size',
                'current_symbol',
                'cursor_size',
                'antialiasing',
                '_extent_augmented',
                '_overlays',
                'auto_contrast',
                'axis_labels',
                'brush_shape',
                'brush_size',
                'color_by',
                'contiguous',
                'contour',
                'custom_interpolation_kernel_2d',
                'display_graph',
                'display_id',
                'display_tail',
                'edge_color_mode',
                'editable',
                'face_contrast_limits',
                'feature_defaults',
                'head_length',
                'help',
                'hide_completed_tracks',
                'interpolation',
                'iso_gradient_mode',
                'labels_update',
                'length',
                'locked',
                'locked_data_level',
                'n_edit_dimensions',
                'normals',
                'paint',
                'preserve_labels',
                'projection_mode',
                'rebuild_graph',
                'rebuild_tracks',
                'scale_factor',
                'selected_label',
                'shading',
                'show_selected_label',
                'tail_length',
                'tail_width',
                'texcoords',
                'texture',
                'wireframe',
            }
        ),
        'Transform': frozenset(
            {
                'scale',
                'translate',
                'rotate',
                'shear',
                'affine',
                'units',
            }
        ),
        'Metadata': frozenset({'name', 'metadata'}),
        'Interaction': frozenset(
            {
                'mode',
                'highlight',
                'cursor',
                'mouse_pan',
                'mouse_zoom',
                'reload',
                'status',
            }
        ),
    },
    'layers': {
        'Lifecycle': frozenset(
            {
                'inserting',
                'inserted',
                'removing',
                'removed',
                'moving',
                'moved',
                'reordered',
            }
        ),
        'Selection': frozenset({'begin_batch', 'end_batch'}),
        'Changed': frozenset({'changed', 'renamed'}),
        'Appearance': frozenset({'units'}),
    },
    'dims': {
        'Navigation': frozenset(
            {'point', 'order', 'ndisplay', 'ndim', 'current_step'}
        ),
        'Appearance': frozenset(
            {
                'thickness',
                'margin_left',
                'margin_right',
                'margin_left_step',
                'margin_right_step',
            }
        ),
        'Structure': frozenset(
            {
                'range',
                'axis_labels',
                'last_used',
                'displayed',
                'displayed_order',
                'not_displayed',
                'nsteps',
                'rollable',
                'units',
                'ndisplay',
                'thickness_step',
            }
        ),
    },
    'camera': {
        'View': frozenset(
            {
                'center',
                'zoom',
                'angles',
                'perspective',
                'mouse_pan',
                'mouse_zoom',
                'orientation',
                'orientation2d',
            }
        ),
        'Metadata': frozenset(
            {'handedness', 'synced', 'up_direction', 'view_direction'}
        ),
    },
    'viewer': {
        'Window': frozenset(
            {'status', 'help', 'title', 'theme', 'reset_view'}
        ),
        'Mouse': frozenset(
            {
                'mouse_double_click_callbacks',
                'mouse_drag_callbacks',
                'mouse_move_callbacks',
                'mouse_over_canvas',
                'mouse_wheel_callbacks',
            }
        ),
        'View': frozenset(
            {
                'text_overlay',
                'scale_bar',
                'grid',
                'camera',
                'experimental',
                'floating_axes',
                'axes',
            }
        ),
    },
}

TOP_LABELS = {
    'layer': 'Layer',
    'layers': 'Layer list',
    'dims': 'Dims',
    'camera': 'Camera',
    'viewer': 'Viewer',
}

# Reverse lookup built once: (kind, event_name) -> path
_LOOKUP: dict[tuple[str, str], Path] = {
    (kind, name): (TOP_LABELS[kind], group)
    for kind, groups in HIERARCHY.items()
    for group, names in groups.items()
    for name in names
}


def classify(kind: str, event_name: str) -> Path:
    """Return the category path for an event; never raises."""
    path = _LOOKUP.get((kind, event_name))
    if path is not None:
        return path
    return (TOP_LABELS.get(kind, kind.capitalize()), 'Other')


def all_paths() -> list[Path]:
    """Every known category path (for building a filter UI tree)."""
    paths: set[Path] = set()
    for kind, groups in HIERARCHY.items():
        top = TOP_LABELS[kind]
        paths.add((top,))
        paths.update((top, g) for g in groups)
        paths.add((top, 'Other'))
    return sorted(paths)


class ActivityFilter:
    """Set of *hidden* category paths; a hidden prefix hides its subtree."""

    def __init__(self, hidden: Iterable[Path] = ()):
        self.hidden: set[Path] = set(hidden)

    def set_visible(self, path: Path, visible: bool) -> None:
        # Drop redundant descendants so toggling a parent is predictable.
        self.hidden = {p for p in self.hidden if p[: len(path)] != path}
        if not visible:
            self.hidden.add(path)

    def is_visible(self, path: Path) -> bool:
        return not any(
            path[:i] in self.hidden for i in range(1, len(path) + 1)
        )

    def apply(self, events: Iterable[dict]) -> list[dict]:
        return [e for e in events if self.is_visible(tuple(e['category']))]
