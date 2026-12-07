from enum import Enum

import numpy as np
import pytest
from napari.utils.events import EventEmitter

from napari_activity_monitor._json_utils import _json_safe, _truncate


def test_truncate_string():
    assert _truncate('napari', 10) == 'napari'
    assert _truncate('napari', 6) == 'napari'
    assert _truncate('napari', 5) == 'napar…'
    assert _truncate('', 5) == ''


@pytest.mark.parametrize(
    'value',
    [
        None,
        True,
        False,
        123,
        12.5,
        'hello',
    ],
)
def test_json_safe_basic_types(value):
    assert _json_safe(value) == value


@pytest.mark.parametrize(
    'value, expected',
    [
        (float('nan'), 'nan'),
        (float('inf'), 'inf'),
        (float('-inf'), '-inf'),
    ],
)
def test_json_safe_non_finite_floats(value, expected):
    assert _json_safe(value) == expected


def test_json_safe_numpy_array():
    array = np.zeros((100, 200, 300), dtype=np.uint16)

    result = _json_safe(array)

    # drop the summary for brevity in the test, since it can be very long
    del result['summary']

    assert result == {
        'type': 'ndarray',
        'shape': [100, 200, 300],
        'dtype': 'uint16',
    }

    assert 'data' not in result


class ExampleEnum(Enum):
    FIRST = 1
    SECOND = 'second'


def test_json_safe_enum():
    result = _json_safe(ExampleEnum.FIRST)

    assert result == {
        'name': 'FIRST',
        'value': 1,
    }

    result = _json_safe(ExampleEnum.SECOND)

    assert result == {
        'name': 'SECOND',
        'value': 'second',
    }


def test_json_safe_nested_mapping():
    value = {
        'layer': {
            'name': 'image',
            'metadata': {
                'channel': 1,
            },
        }
    }

    assert _json_safe(value) == value


def test_json_safe_limit():
    result = _json_safe(list(range(100)), array_limit=50, mapping_limit=50)

    assert len(result) == 50
    assert result == list(range(50))

    value = {str(i): i for i in range(100)}

    result = _json_safe(value, array_limit=50, mapping_limit=20)

    assert len(result) == 20
    assert result == {str(i): i for i in range(20)}


def test_json_safe_max_depth():
    value = {'a': {'b': {'c': {'d': {'e': 1}}}}}

    result = _json_safe(value)

    # At maximum depth, the remaining object is represented by repr().
    assert isinstance(result['a']['b']['c']['d'], str)


def test_json_safe_napari_layer(make_napari_viewer):
    viewer = make_napari_viewer()
    layer = viewer.add_image(np.zeros((10, 10)), name='test_image')
    result = _json_safe(layer)

    assert result == {
        'type': type(layer).__name__,
        'name': 'test_image',
    }


def test_json_safe_event_emitted_by_event_emitter():
    class Source:
        pass

    source = Source()
    emitter = EventEmitter(
        source=source,
        type_name='ndim',
    )

    received_events = []

    def callback(event):
        received_events.append(event)

    emitter.connect(callback)

    emitter(value=3)
    event = received_events[0]

    result = _json_safe(event)

    assert isinstance(result, str)
