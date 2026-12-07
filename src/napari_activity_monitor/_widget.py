import re

import napari
from qtpy.QtCore import Qt
from qtpy.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ._activity_filter import BUILTIN_PRESETS, EventFilter, Rule
from ._activity_monitor import NapariActivityMonitor


class EventFilterPanel(QWidget):
    """Choose a preset, toggle individual events, or select by regex."""

    def __init__(self, monitor, viewer):
        super().__init__()
        self._monitor = monitor
        self._viewer = viewer
        self._updating = False
        self._regex: re.Pattern | None = None

        # preset
        self._preset = QComboBox()
        self._preset.addItems(list(BUILTIN_PRESETS))
        self._preset.setCurrentText(monitor.event_filter.name)
        self._preset.currentTextChanged.connect(self._on_preset_changed)

        # regex: live preview in the tree + apply as a rule
        self._regex_edit = QLineEdit()
        self._regex_edit.setPlaceholderText(
            r'Regex on events, e.g. viewer\.dims\..*'
        )
        self._regex_edit.setClearButtonEnabled(True)
        self._regex_edit.textChanged.connect(self._on_regex_changed)
        self._allow_btn = QPushButton('Allow')
        self._block_btn = QPushButton('Block')
        self._allow_btn.clicked.connect(lambda: self._apply_regex(True))
        self._block_btn.clicked.connect(lambda: self._apply_regex(False))
        self._allow_btn.setMaximumWidth(50)
        self._block_btn.setMaximumWidth(50)

        # tree
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setUniformRowHeights(True)
        self._tree.itemChanged.connect(self._on_item_changed)
        self._tree.setToolTip('Checkbox = allow')

        preset = QHBoxLayout()
        preset.addWidget(QLabel('Filter Preset:'))
        preset.addWidget(self._preset, stretch=1)

        regex_row = QHBoxLayout()
        regex_row.addWidget(self._regex_edit)
        regex_row.addWidget(self._allow_btn)
        regex_row.addWidget(self._block_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        layout.addLayout(preset)
        layout.addLayout(regex_row)
        layout.addWidget(self._tree)

        # rebuild when layers appear/disappear (the collector's own handlers
        # were connected first, so its sources are already up to date)
        viewer.layers.events.inserted.connect(self._rebuild_tree)
        viewer.layers.events.removed.connect(self._rebuild_tree)
        self._rebuild_tree()

    def teardown(self) -> None:
        self._viewer.layers.events.inserted.disconnect(self._rebuild_tree)
        self._viewer.layers.events.removed.disconnect(self._rebuild_tree)

    def _rebuild_tree(self, *_) -> None:
        # remember which sources are open, and where the user had scrolled
        expanded = {
            self._tree.topLevelItem(i).text(0)
            for i in range(self._tree.topLevelItemCount())
            if self._tree.topLevelItem(i).isExpanded()
        }
        scroll = self._tree.verticalScrollBar().value()

        self._updating = True
        self._tree.setUpdatesEnabled(False)
        try:
            self._tree.clear()
            for label, events in sorted(
                self._monitor.available_events().items()
            ):
                parent = QTreeWidgetItem(self._tree, [label])
                parent.setFlags(parent.flags() | Qt.ItemIsUserCheckable)
                for name, key in sorted(events):
                    child = QTreeWidgetItem(parent, [name])
                    child.setFlags(child.flags() | Qt.ItemIsUserCheckable)
                    child.setData(0, Qt.UserRole, key)
                # collapsed unless it was open before
                parent.setExpanded(label in expanded)
        finally:
            self._updating = False
            self._tree.setUpdatesEnabled(True)

        self._refresh_checks()
        self._apply_visibility()
        self._tree.verticalScrollBar().setValue(scroll)

    def _refresh_checks(self) -> None:
        """Set every checkbox from the current filter."""
        flt = self._monitor.event_filter
        self._updating = True
        try:
            for i in range(self._tree.topLevelItemCount()):
                parent = self._tree.topLevelItem(i)
                states = set()
                for j in range(parent.childCount()):
                    child = parent.child(j)
                    on = flt.matches(child.data(0, Qt.UserRole))
                    child.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
                    states.add(on)
                parent.setCheckState(
                    0,
                    Qt.PartiallyChecked
                    if len(states) > 1
                    else Qt.Checked
                    if states == {True}
                    else Qt.Unchecked,
                )
        finally:
            self._updating = False

    def _apply_visibility(self) -> None:
        """Hide events that don't match the regex (all visible if empty)."""
        for i in range(self._tree.topLevelItemCount()):
            parent = self._tree.topLevelItem(i)
            any_visible = False
            for j in range(parent.childCount()):
                child = parent.child(j)
                key = child.data(0, Qt.UserRole)
                show = self._regex is None or self._regex.search(key)
                child.setHidden(not show)
                any_visible |= bool(show)
            parent.setHidden(not any_visible)

    def _on_preset_changed(self, name: str) -> None:
        self._monitor.event_filter = EventFilter(name)
        self._refresh_checks()

    def _on_item_changed(self, item: QTreeWidgetItem, _col: int) -> None:
        if self._updating:
            return
        allow = item.checkState(0) == Qt.Checked
        if item.childCount():
            leaves = [
                item.child(i)
                for i in range(item.childCount())
                if not item.child(i).isHidden()
            ]
        else:
            leaves = [item]
        rules = [
            Rule(pattern=leaf.data(0, Qt.UserRole), exact=True, allow=allow)
            for leaf in leaves
        ]
        self._monitor.event_filter = self._monitor.event_filter.add_overrides(
            rules
        )
        self._refresh_checks()

    def _on_regex_changed(self, text: str) -> None:
        try:
            self._regex = re.compile(text) if text else None
            self._regex_edit.setStyleSheet('')
        except re.error:
            self._regex = None
            self._regex_edit.setStyleSheet('border: 1px solid red;')
            return
        self._apply_visibility()

    def _apply_regex(self, allow: bool) -> None:
        text = self._regex_edit.text()
        if not text or self._regex is None:
            return
        # A regex rule also covers events that don't exist yet
        # (e.g. layers added later).
        self._monitor.event_filter = self._monitor.event_filter.add_filter(
            text, exact=False, allow=allow
        )
        self._refresh_checks()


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

        self._filter_panel = EventFilterPanel(self.monitor, self.viewer)

        controls = QHBoxLayout()
        controls.addWidget(self._pause_button)
        controls.addWidget(self._clear_button)

        export_controls = QHBoxLayout()
        export_controls.addWidget(self._export_path)
        export_controls.addWidget(self._export_button)
        export_controls.addWidget(self._auto_save_checkbox)

        layout = QVBoxLayout()
        layout.addLayout(export_controls)
        layout.addLayout(controls)
        layout.addWidget(self._filter_panel)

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

    def closeEvent(self, event):
        self._filter_panel.teardown()
        self.monitor.close()
        super().closeEvent(event)

    def _on_export_path_changed(self) -> None:
        self.monitor.export_path = self._export_path.text().strip()

    def update_auto_save(self, state) -> None:
        self.monitor.auto_save = bool(state)
