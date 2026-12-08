from napari_activity_monitor._activity_monitor import NapariActivityMonitor


def wait_for_file_with_content(path):
    return path.exists() and path.stat().st_size > 0


def get_nb_lines(path):
    if not path.exists():
        return 0
    return len(path.read_text().splitlines())


def test_init_activity_monitor(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)
    assert monitor.viewer == viewer


def test_setter_records_events(make_napari_viewer):
    viewer = make_napari_viewer()
    points = viewer.add_points()
    monitor = NapariActivityMonitor(viewer)

    assert len(monitor.event_log) == 0
    points.data = [(0, 0), (1, 1), (2, 2)]
    assert len(monitor.event_log) > 0


def test_layer_removal_records_event(make_napari_viewer):
    viewer = make_napari_viewer()
    points = viewer.add_points()
    monitor = NapariActivityMonitor(viewer)

    assert len(monitor.event_log) == 0
    viewer.layers.remove(points)
    assert len(monitor.event_log) > 0


def test_add_points_to_existing_layer_records_event(make_napari_viewer):
    viewer = make_napari_viewer()
    points = viewer.add_points()
    monitor = NapariActivityMonitor(viewer)

    assert len(monitor.event_log) == 0
    points.add([(0, 0), (1, 1), (2, 2)])
    assert len(monitor.event_log) > 0


def test_new_layer_addition_records_event(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    assert len(monitor.event_log) == 0
    point_layer = viewer.add_points()
    nb_event = len(monitor.event_log)
    point_layer.add([(0, 0), (1, 1), (2, 2)])
    assert len(monitor.event_log) > nb_event


def test_pause_toggle(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    assert not monitor.pause
    monitor.toggle_pause()
    viewer.add_points()
    assert monitor.pause
    assert len(monitor.event_log) == 0
    monitor.toggle_pause()
    viewer.add_points()
    assert len(monitor.event_log) > 0
    assert not monitor.pause


def test_clear_events(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    assert len(monitor.event_log) == 0
    viewer.add_points()
    assert len(monitor.event_log) > 0
    monitor.clear_events()
    assert len(monitor.event_log) == 0


def test_auto_save(make_napari_viewer, tmp_path, qtbot):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    export_path = tmp_path / 'activity_log.jsonl'
    monitor.export_path = str(export_path)
    monitor.auto_save = True

    viewer.add_points()

    qtbot.waitUntil(
        lambda: get_nb_lines(export_path) > 0,
        timeout=10000,
    )

    nb_lines = get_nb_lines(export_path)

    # No new events should be generated
    qtbot.wait(1000)
    assert get_nb_lines(export_path) == nb_lines

    viewer.add_shapes()

    qtbot.waitUntil(
        lambda: get_nb_lines(export_path) > nb_lines,
        timeout=10000,
    )


def test_export_events(make_napari_viewer, tmp_path, qtbot):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    # Add a layer to generate some events
    viewer.add_points()

    # Export the events to a temporary file
    export_path = tmp_path / 'exported_activity_log.jsonl'
    monitor.export_events(str(export_path))

    qtbot.waitUntil(
        lambda: wait_for_file_with_content(export_path),
        timeout=10000,
    )
    assert export_path.exists()
    with open(export_path) as f:
        lines = f.readlines()
        assert len(lines) > 0


def test_filter_events(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    # Set a filter to only allow events related to 'viewer.dims'
    from napari_activity_monitor._activity_filter import EventFilter, Rule

    filter_rule = Rule(pattern='viewer.dims.*', exact=False, allow=True)
    event_filter = EventFilter(preset='None', overrides=[filter_rule])
    monitor.event_filter = event_filter

    monitor.clear_events()  # Clear any existing events

    # Add a layer to generate events
    viewer.add_points()

    # Check that only events matching the filter are recorded
    for event in monitor.event_log:
        assert event['source'].startswith('viewer.dims')


def test_available_events(make_napari_viewer):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    available = monitor.available_events()

    assert isinstance(available, dict)
    assert 'viewer' in available
    assert isinstance(available['viewer'], list)


def test_late_added_layer_event_is_listed_and_logged(make_napari_viewer):
    viewer = make_napari_viewer()
    layer = viewer.add_points()
    monitor = NapariActivityMonitor(viewer)

    layer_label = f'viewer.layers.{type(layer).__name__}[{layer.name}]'
    available_before = monitor.available_events()
    assert layer_label in available_before
    assert ('proofread', 'layer.proofread') not in available_before[
        layer_label
    ]

    if not hasattr(layer.events, 'proofread'):
        layer.events.add(proofread=None)

    available_after = monitor.available_events()
    assert ('proofread', 'layer.proofread') in available_after[layer_label]

    monitor.clear_events()
    layer.events.proofread(action='accept', indices=[12])

    matching = [
        event
        for event in monitor.event_log
        if event['event'] == 'proofread' and event['source'] == layer_label
    ]
    assert matching
    assert matching[-1]['attributes']['action'] == 'accept'
    assert matching[-1]['attributes']['indices'] == [12]


def test_child_event_logged_once(make_napari_viewer):
    viewer = make_napari_viewer()
    pts = viewer.add_points([[0, 0]], name='pts')
    monitor = NapariActivityMonitor(viewer)

    pts.events.add(hello=None)
    pts.events.hello(action='accept')

    hits = [e for e in monitor.event_log if e['event'] == 'hello']
    assert len(hits) == 1
    assert 'Points[pts]' in hits[0]['source']
