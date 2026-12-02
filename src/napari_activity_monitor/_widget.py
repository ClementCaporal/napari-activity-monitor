import napari
from qtpy.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ._activity_monitor import NapariActivityMonitor


class ActivityMonitorWidget(QWidget):
    """A widget to monitor activity in a napari viewer."""

    def __init__(self, viewer: 'napari.viewer.Viewer'):
        super().__init__()

        self.viewer = viewer
        self.monitor = NapariActivityMonitor(self.viewer)
        self._build_ui()

    def closeEvent(self, event):
        self.monitor.close()
        super().closeEvent(event)

    def _build_ui(self) -> None:
        self._pause_button = QPushButton('Pause')
        self._clear_button = QPushButton('Clear')

        # Input field for the export path
        self._export_button = QPushButton('Export…')
        self._export_path = QLineEdit()
        self._export_path.setPlaceholderText('Enter export file path...')
        self._auto_save_checkbox = QCheckBox('auto-save')

        self._pause_button.clicked.connect(self._toggle_pause)
        self._clear_button.clicked.connect(self.monitor.clear_events)
        self._export_button.clicked.connect(self._export_events)
        self._export_path.editingFinished.connect(self._on_export_path_changed)
        self._auto_save_checkbox.stateChanged.connect(self.update_auto_save)

        controls = QHBoxLayout()
        controls.addWidget(self._pause_button)
        controls.addWidget(self._clear_button)

        export_controls = QHBoxLayout()
        export_controls.addWidget(self._export_path)
        export_controls.addWidget(self._export_button)
        export_controls.addWidget(self._auto_save_checkbox)

        layout = QVBoxLayout()
        layout.addLayout(controls)
        layout.addLayout(export_controls)

        self.setLayout(layout)

    def _toggle_pause(self) -> None:
        self.monitor.toggle_pause()
        self._pause_button.setText('Resume' if self.monitor.pause else 'Pause')

    def _export_events(self) -> None:
        path = self._export_path.text().strip()

        if not path:
            path = 'napari_activity_log.jsonl'

        path, _ = QFileDialog.getSaveFileName(
            self,
            'Export activity log',
            path,
            'JSON Lines (*.jsonl);;JSON (*.json)',
        )

        self._export_path.setText(path)

        if path:
            self.monitor.export_events(path)

    def _on_export_path_changed(self, path: str) -> None:
        path = path.strip()
        self.monitor.export_path = path
        print(f'Export path set to: {path}')

    def update_auto_save(self, auto_save: bool) -> None:
        """Update the auto-save setting in the monitor."""
        self.monitor.auto_save = auto_save
