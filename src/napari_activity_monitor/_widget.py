import json
import re

import napari
from qtpy.QtCore import Qt, QTimer
from qtpy.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ._activity_filter import BUILTIN_PRESETS, EventFilter, Rule
from ._activity_monitor import NapariActivityMonitor


class EventLogWindow(QWidget):
    """Shows the latest N events (newest first), updated incrementally."""

    COLUMNS = ['id', 'time', 'event', 'source', 'attributes']

    def __init__(self, monitor, parent=None, n_events=100, interval_ms=250):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(f'Latest {n_events} events')
        self._monitor = monitor
        self._n = n_events
        self._last_id = -1  # newest event id currently displayed

        self._table = QTableWidget(0, len(self.COLUMNS))
        self._table.setHorizontalHeaderLabels(self.COLUMNS)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Interactive
        )

        refresh = QPushButton('Refresh')
        refresh.clicked.connect(self.refresh)
        self._live = QCheckBox('live')
        self._live.setChecked(True)
        self._live_connected = False
        self._live.toggled.connect(self._set_live)

        row = QHBoxLayout()
        row.addWidget(refresh)
        row.addWidget(self._live)
        row.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(self._table)

        # Throttle
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._flush)

    def refresh(self) -> None:
        """Full rebuild."""
        self._last_id = -1
        self._table.setRowCount(0)
        self._flush()

    def _on_events_changed(self, _event=None) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def _flush(self) -> None:
        """Add all events newer than the last displayed one, in one batch."""
        log = self._monitor.event_log
        if not log:
            self._table.setRowCount(0)
            return

        new = []
        for ev in reversed(log):  # newest first
            if ev['id'] <= self._last_id or len(new) >= self._n:
                break
            new.append(ev)
        if not new:
            return
        new.reverse()

        self._table.setUpdatesEnabled(False)
        try:
            if len(new) >= self._n:
                self._table.setRowCount(0)
            for ev in new:
                self._table.insertRow(0)
                attrs = json.dumps(ev['attributes'], default=str)
                if len(attrs) > 200:
                    attrs = attrs[:200] + '…'
                for c, value in enumerate(
                    (
                        ev['id'],
                        ev['timestamp'],
                        ev['event'],
                        ev['source'],
                        attrs,
                    )
                ):
                    self._table.setItem(0, c, QTableWidgetItem(str(value)))
            if self._table.rowCount() > self._n:
                self._table.setRowCount(self._n)  # drop the oldest
        finally:
            self._table.setUpdatesEnabled(True)
        self._last_id = new[-1]['id']

    def _connect_live(self) -> None:
        if not self._live_connected:
            self._monitor.events.updated.connect(self._on_events_changed)
            self._live_connected = True

    def _disconnect_live(self) -> None:
        if self._live_connected:
            self._monitor.events.updated.disconnect(self._on_events_changed)
            self._live_connected = False
        self._timer.stop()

    def _set_live(self, on: bool) -> None:
        if on and self.isVisible():
            self._connect_live()
            self._flush()
        else:
            self._disconnect_live()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._live.isChecked():
            self._connect_live()
            self._flush()

    def hideEvent(self, event) -> None:
        self._disconnect_live()
        super().hideEvent(event)


class EventFilterPanel(QWidget):
    """Choose a preset, toggle individual events, or select by regex."""

    CUSTOM = 'Custom'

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
        self._preset.setToolTip('Choose a built-in filter preset for events')

        # regex: live preview in the tree + apply as a rule
        self._regex_edit = QLineEdit()
        self._regex_edit.setPlaceholderText(r'Regex on events, e.g. dims\..*')
        self._regex_edit.setClearButtonEnabled(True)
        self._regex_edit.textChanged.connect(self._on_regex_changed)
        self._allow_btn = QPushButton('Allow')
        self._block_btn = QPushButton('Block')
        self._allow_btn.clicked.connect(lambda: self._apply_regex(True))
        self._block_btn.clicked.connect(lambda: self._apply_regex(False))
        self._allow_btn.setMaximumWidth(50)
        self._block_btn.setMaximumWidth(50)
        self._allow_btn.setToolTip(
            'Add a rule to ALLOW events matching the regex'
        )
        self._block_btn.setToolTip(
            'Add a rule to BLOCK events matching the regex'
        )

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
        if name == self.CUSTOM:
            # "Custom" is only a label; keep the current filter as is.
            return
        self._monitor.event_filter = EventFilter(name)
        # A real preset is selected again, so drop the "Custom" entry.
        idx = self._preset.findText(self.CUSTOM)
        if idx >= 0:
            self._preset.removeItem(idx)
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
        self._mark_custom()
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
        self._monitor.event_filter = self._monitor.event_filter.add_filter(
            text, exact=False, allow=allow
        )
        self._mark_custom()
        self._refresh_checks()

    def _mark_custom(self) -> None:
        """Show that the filter no longer matches a built-in preset."""
        if self._preset.currentText() == self.CUSTOM:
            return
        self._preset.blockSignals(True)
        try:
            if self._preset.findText(self.CUSTOM) < 0:
                self._preset.addItem(self.CUSTOM)
            self._preset.setCurrentText(self.CUSTOM)
        finally:
            self._preset.blockSignals(False)


class ActivityMonitorWidget(QWidget):
    """A widget to monitor activity in a napari viewer."""

    def __init__(self, viewer: 'napari.viewer.Viewer'):
        super().__init__()

        self.viewer = viewer
        self.monitor = NapariActivityMonitor(self.viewer)
        self._build_ui()

    def _build_ui(self) -> None:
        self._pause_button = QRadioButton()
        self._pause_button.setFixedSize(20, 20)
        self._pause_button.setAutoExclusive(False)
        self._pause_button.setToolTip('Pause recording')
        self._pause_button.setAccessibleName('Pause recording')
        self._status_label = QLabel()

        self._details_button = QPushButton('⋯')
        self._details_button.setFixedSize(24, 24)
        self._details_button.setCheckable(True)
        self._details_button.setToolTip('Show details')
        self._details_button.setAccessibleName('Show details')
        self._clear_button = QPushButton()
        self._clear_button.setIcon(
            self.style().standardIcon(QStyle.SP_TrashIcon)
        )
        self._clear_button.setFixedSize(24, 24)
        self._clear_button.setToolTip('Clear the current event log')
        self._log_window = None
        self._log_dock_widget = None
        self._log_button = QPushButton()
        self._log_button.setIcon(
            self.style().standardIcon(QStyle.SP_FileDialogDetailedView)
        )
        self._log_button.setFixedSize(24, 24)
        self._log_button.setToolTip('Show event log')
        self._log_button.setAccessibleName('Show event log')
        self._log_button_container = QWidget()
        self._log_button_container.setFixedSize(30, 30)
        log_button_layout = QGridLayout(self._log_button_container)
        log_button_layout.setContentsMargins(0, 0, 0, 0)
        log_button_layout.addWidget(self._log_button, 0, 0, Qt.AlignCenter)
        self._log_badge = QLabel(self._log_button_container)
        self._log_badge.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._log_badge.setAlignment(Qt.AlignCenter)
        self._log_badge.setFixedSize(18, 18)
        self._log_badge.setStyleSheet(
            'QLabel {'
            ' color: white;'
            ' background-color: #d32f2f;'
            ' border: 1px solid white;'
            ' border-radius: 9px;'
            ' font-size: 9px;'
            '}'
        )
        log_button_layout.addWidget(
            self._log_badge, 0, 0, Qt.AlignTop | Qt.AlignRight
        )
        self._log_badge.hide()
        self._unread_event_count = 0
        self._last_logged_event_id = (
            self.monitor.event_log[-1]['id'] if self.monitor.event_log else -1
        )
        self.monitor.events.updated.connect(self._on_events_updated)

        # Input field for the export path
        self._export_button = QPushButton()
        self._export_button.setIcon(
            self.style().standardIcon(QStyle.SP_DialogSaveButton)
        )
        self._export_button.setFixedSize(24, 24)
        self._export_button.setToolTip('Save the current event log')
        self._export_button.setAccessibleName('Save event log')
        self._export_path = QLineEdit()
        self._export_path.setPlaceholderText('Enter export file path...')
        self._auto_save_checkbox = QCheckBox('Auto-save new events')
        self._auto_save_checkbox.setToolTip(
            'Keep writing new events to the selected file while recording'
        )

        self._pause_button.clicked.connect(self._toggle_pause)
        self._clear_button.clicked.connect(self.monitor.clear_events)
        self._export_button.clicked.connect(self._export_events)
        self._export_path.editingFinished.connect(self._on_export_path_changed)
        self._auto_save_checkbox.stateChanged.connect(self.update_auto_save)
        self._log_button.clicked.connect(self._show_log)
        self._details_button.toggled.connect(self._toggle_details)
        self._auto_save_checkbox.setChecked(True)

        self._filter_panel = EventFilterPanel(self.monitor, self.viewer)

        status_row = QHBoxLayout()
        status_row.setContentsMargins(2, 2, 2, 2)
        status_row.setSpacing(6)
        status_row.addWidget(self._pause_button)
        status_row.addWidget(self._status_label)
        status_row.addStretch(1)
        status_row.addWidget(self._log_button_container)
        status_row.addWidget(self._clear_button)
        status_row.addWidget(self._export_button)
        status_row.addWidget(self._details_button)

        export_controls = QHBoxLayout()
        export_controls.addWidget(self._export_path)
        export_controls.addWidget(self._auto_save_checkbox)

        self._details_panel = QWidget()
        details_layout = QVBoxLayout(self._details_panel)
        details_layout.setContentsMargins(0, 2, 0, 0)
        details_layout.setSpacing(4)
        details_layout.addLayout(export_controls)
        details_layout.addWidget(self._filter_panel)
        self._details_panel.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        layout.addLayout(status_row)
        layout.addWidget(self._details_panel)

        self._update_recording_indicator()

    def _toggle_pause(self) -> None:
        self.monitor.toggle_pause()
        self._update_recording_indicator()

    def _update_recording_indicator(self) -> None:
        paused = self.monitor.pause
        state = 'Paused' if paused else 'Recording'
        action = 'Resume' if paused else 'Pause'
        self._status_label.setText(state)
        self._pause_button.setToolTip(f'{action} recording')
        self._pause_button.setAccessibleName(f'{action} recording')
        self._pause_button.setChecked(not paused)
        self._pause_button.setStyleSheet(
            'QRadioButton::indicator {background-color: red;}'
            if not paused
            else 'QRadioButton::indicator {background-color: grey;}'
        )

    def _toggle_details(self, show: bool) -> None:
        label = 'Hide details' if show else 'Show details'
        self._details_panel.setVisible(show)
        self._details_button.setToolTip(label)
        self._details_button.setAccessibleName(label)

    def _on_events_updated(self, _event=None) -> None:
        event_log = self.monitor.event_log
        count = len(event_log)
        self._log_badge.setText(str(count) if count <= 99 else '99+')
        self._log_badge.setVisible(count > 0)
        label = 'Show event log'
        if count:
            noun = 'event' if count == 1 else 'events'
            label = f'Show event log, {count} new {noun}'
        self._log_button.setToolTip(label)
        self._log_button.setAccessibleName(label)

    def _export_events(self) -> None:
        path = (
            self._export_path.text().strip()
            or self.monitor.export_path
            or 'napari_activity_log.jsonl'
        )
        dialog = QDialog(self)
        dialog.setWindowTitle('Save activity log')

        path_edit = QLineEdit(path, dialog)
        browse_button = QPushButton('Browse...', dialog)
        auto_save = QCheckBox('Keep saving new events to this file', dialog)
        auto_save.setChecked(self._auto_save_checkbox.isChecked())
        auto_save.setToolTip(
            'Automatically write new events to this file while recording'
        )

        def browse() -> None:
            selected, _ = QFileDialog.getSaveFileName(
                dialog,
                'Choose activity log file',
                path_edit.text(),
                'JSON Lines (*.jsonl);;JSON (*.json)',
            )
            if selected:
                path_edit.setText(selected)

        browse_button.clicked.connect(browse)

        path_row = QHBoxLayout()
        path_row.addWidget(path_edit, stretch=1)
        path_row.addWidget(browse_button)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel, parent=dialog
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel('Save the current event log to:'))
        layout.addLayout(path_row)
        layout.addWidget(auto_save)
        layout.addWidget(buttons)

        if dialog.exec() != QDialog.Accepted:
            return

        path = path_edit.text().strip()
        if not path:
            return

        self._export_path.setText(path)
        self.monitor.export_path = path
        self._auto_save_checkbox.setChecked(auto_save.isChecked())
        self.monitor.export_events(path)

    def _show_log(self) -> None:
        if self._log_window is None:
            self._log_window = EventLogWindow(self.monitor, parent=self)
            self._log_dock_widget = self.viewer.window.add_dock_widget(
                self._log_window, name='Event log', area='right'
            )
            self._log_dock_widget.setAttribute(Qt.WA_DeleteOnClose, False)
            self._log_dock_widget.destroyed.connect(
                self._on_log_dock_destroyed
            )
        self._log_dock_widget.show()
        self._log_dock_widget.raise_()
        self._log_dock_widget.activateWindow()
        self._log_window._flush()

    def _on_log_dock_destroyed(self, _object=None) -> None:
        self._log_dock_widget = None
        self._log_window = None

    def closeEvent(self, event):
        if self._log_dock_widget is not None:
            self._log_dock_widget.close()
        self._filter_panel.teardown()
        self.monitor.events.updated.disconnect(self._on_events_updated)
        self.monitor.close()
        super().closeEvent(event)

    def _on_export_path_changed(self) -> None:
        self.monitor.export_path = self._export_path.text().strip()

    def update_auto_save(self, state) -> None:
        self.monitor.auto_save = bool(state)
