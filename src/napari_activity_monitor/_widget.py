import napari
from qtpy.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ._activity_monitor import NapariActivityMonitor


class ActivityMonitorWidget(QWidget):
    """A widget to monitor activity in a napari viewer."""

    def __init__(self, viewer: 'napari.viewer.Viewer'):
        super().__init__()

        self.viewer = viewer
        self.monitor = NapariActivityMonitor(self.viewer)
        self._build_ui()

    def _build_ui(self) -> None:
        self._pause_button = QPushButton('Pause')
        self._clear_button = QPushButton('Clear')

        self._pause_button.clicked.connect(self._toggle_pause)
        self._clear_button.clicked.connect(self.monitor.clear_events)

        controls = QHBoxLayout()
        controls.addWidget(self._pause_button)
        controls.addWidget(self._clear_button)

        layout = QVBoxLayout()
        layout.addLayout(controls)
        self.setLayout(layout)

    def _toggle_pause(self) -> None:
        self.monitor.toggle_pause()
        self._pause_button.setText('Resume' if self.monitor.pause else 'Pause')
