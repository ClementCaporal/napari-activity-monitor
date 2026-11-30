from qtpy.QtWidgets import QWidget

from ._activity_monitor import NapariActivityMonitor


class ActivityMonitorWidget(QWidget):
    """A widget to monitor activity in a napari viewer."""

    def __init__(self, viewer):
        super().__init__()

        self.viewer = viewer
        self.activity_monitor = NapariActivityMonitor(self.viewer)
