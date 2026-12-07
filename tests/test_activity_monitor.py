from napari_activity_monitor._activity_monitor import NapariActivityMonitor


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

    # Set the export path to a temporary file
    export_path = tmp_path / 'activity_log.jsonl'
    monitor.export_path = str(export_path)
    monitor.auto_save = True

    # Add a layer to trigger an event and auto-save
    viewer.add_points()

    qtbot.waitUntil(export_path.exists, timeout=5000)
    assert export_path.exists()
    with open(export_path) as f:
        lines = f.readlines()
        nb_lines = len(lines)
        assert nb_lines > 0

    # wait a bit and check that the file has not changed (no new events)
    qtbot.wait(1000)
    with open(export_path) as f:
        lines_after_wait = f.readlines()
        assert len(lines_after_wait) == nb_lines

    # Add another layer to trigger another event and auto-save
    viewer.add_shapes()

    # wait 500 ms for the file to be updated
    qtbot.wait(500)

    with open(export_path) as f:
        lines = f.readlines()
        assert len(lines) > nb_lines


def test_export_events(make_napari_viewer, tmp_path, qtbot):
    viewer = make_napari_viewer()
    monitor = NapariActivityMonitor(viewer)

    # Add a layer to generate some events
    viewer.add_points()

    # Export the events to a temporary file
    export_path = tmp_path / 'exported_activity_log.jsonl'
    monitor.export_events(str(export_path))

    qtbot.waitUntil(export_path.exists, timeout=5000)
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
