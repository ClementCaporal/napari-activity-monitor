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
