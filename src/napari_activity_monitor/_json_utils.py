import math
from collections.abc import Mapping
from enum import Enum
from itertools import islice
from typing import Any

import numpy as np


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + '…'


def _json_safe(
    value: Any,
    max_string_length: int = 300,
    _depth: int = 0,
    array_limit: int = 50,
    mapping_limit: int = 50,
) -> Any:
    """Convert a value into a compact, JSON-serializable object."""
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return _truncate(value, max_string_length)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        # Never dump whole image / coordinate arrays into the log.
        return {
            'type': 'ndarray',
            'shape': list(value.shape),
            'dtype': str(value.dtype),
            'summary': _truncate(repr(value), max_string_length),
        }
    if isinstance(value, Enum):
        return {
            'name': value.name,
            'value': _json_safe(value.value, max_string_length, _depth + 1),
        }

    if _depth < 4:
        if isinstance(value, Mapping):
            return {
                str(k): _json_safe(v, max_string_length, _depth + 1)
                for k, v in islice(value.items(), mapping_limit)
            }
        if isinstance(value, (list, tuple, set, frozenset)):
            return [
                _json_safe(v, max_string_length, _depth + 1)
                for v in islice(value, array_limit)
            ]
        # napari layers are best identified by type and name.
        if type(value).__module__.startswith('napari.layers') and hasattr(
            value, 'name'
        ):
            return {'type': type(value).__name__, 'name': str(value.name)}

    try:
        return _truncate(repr(value), max_string_length)
    except Exception:  # noqa: BLE001 - arbitrary user objects
        return f'<{type(value).__name__}>'
