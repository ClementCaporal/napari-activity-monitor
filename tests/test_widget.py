import numpy as np

from napari_activity_monitor._widget import ActivityMonitorWidget


def test_monitor_stops_logging_after_close(make_napari_viewer):
    viewer = make_napari_viewer()
    widget = ActivityMonitorWidget(viewer)

    viewer.window.add_dock_widget(widget)
    monitor = widget.monitor

    viewer.add_points(np.random.rand(10, 2))

    initial_count = len(monitor.event_log)
    assert initial_count > 0

    widget.close()

    viewer.add_points(np.random.rand(10, 2))

    assert len(monitor.event_log) == initial_count
