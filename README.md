# napari-activity-monitor

[![License BSD-3](https://img.shields.io/pypi/l/napari-activity-monitor.svg?color=green)](https://github.com/ClementCaporal/napari-activity-monitor/raw/main/LICENSE)
[![PyPI](https://img.shields.io/pypi/v/napari-activity-monitor.svg?color=green)](https://pypi.org/project/napari-activity-monitor)
[![Python Version](https://img.shields.io/pypi/pyversions/napari-activity-monitor.svg?color=green)](https://python.org)
[![tests](https://github.com/ClementCaporal/napari-activity-monitor/workflows/tests/badge.svg)](https://github.com/ClementCaporal/napari-activity-monitor/actions)
[![codecov](https://codecov.io/gh/ClementCaporal/napari-activity-monitor/branch/main/graph/badge.svg)](https://codecov.io/gh/ClementCaporal/napari-activity-monitor)
[![napari hub](https://img.shields.io/endpoint?url=https://api.napari-hub.org/shields/napari-activity-monitor)](https://napari-hub.org/plugins/napari-activity-monitor)
[![npe2](https://img.shields.io/badge/plugin-npe2-blue?link=https://napari.org/stable/plugins/index.html)](https://napari.org/stable/plugins/index.html)
[![Copier](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/copier-org/copier/master/img/badge/badge-grayscale-inverted-border-purple.json)](https://github.com/copier-org/copier)
Monitor and record interactions in napari with live filtering and export.

## What This Plugin Does

`napari-activity-monitor` tracks viewer and layer events while you work in napari.
It helps you inspect activity in real time, focus on specific event types, and save logs for reproducibility, debugging, or user studies.

![Activity Monitor interface preview](docs/media/activity-monitor-screenshot.png)

> This is a lightweight illustration of the widget layout. Replace it with a real screenshot or short GIF anytime by keeping the same path (`docs/media/activity-monitor-ui.svg`) or updating the image link above.

## Key Capabilities

| Capability | What it gives you |
| --- | --- |
| Live event capture | Records viewer and layer events with timestamp, source, and attributes |
| Pause and clear controls | Temporarily stop logging or reset the in-memory event list |
| Filter presets | Quickly switch between `All`, `Navigation`, `Editing`, and `None` |
| Custom event filtering | Allow/block events via checkboxes or regex rules |
| Event log window | Inspect recent events in a live, refreshable table |
| Export to file | Save logs as `.jsonl` or `.json` |
| Auto-save | Periodically writes logs to disk without blocking the UI |

## Typical Workflow

1. Open napari and launch **Activity Monitor** from the plugin menu.
2. Choose a filter preset or create a custom filter.
3. Perform actions in napari and inspect events in the log window.
4. Set an export path, then export once or enable auto-save.

## Installation

You can install `napari-activity-monitor` via [pip]:

```bash
pip install napari-activity-monitor
```

If napari is not already installed, you can install `napari-activity-monitor` with napari and Qt via:

```bash
pip install "napari-activity-monitor[all]"
```



## Contributing

Contributions are very welcome. Tests can be run with [tox], please ensure
the coverage at least stays the same before you submit a pull request.

## License

Distributed under the terms of the [BSD-3] license,
"napari-activity-monitor" is free and open source software

## Issues

If you encounter any problems, please [file an issue] along with a detailed description.

[napari]: https://github.com/napari/napari
[MIT]: http://opensource.org/licenses/MIT
[BSD-3]: http://opensource.org/licenses/BSD-3-Clause
[GNU GPL v3.0]: http://www.gnu.org/licenses/gpl-3.0.txt
[GNU LGPL v3.0]: http://www.gnu.org/licenses/lgpl-3.0.txt
[Apache Software License 2.0]: http://www.apache.org/licenses/LICENSE-2.0
[Mozilla Public License 2.0]: https://www.mozilla.org/media/MPL/2.0/index.txt

[tox]: https://tox.readthedocs.io/en/latest/
[pip]: https://pypi.org/project/pip/
[PyPI]: https://pypi.org/
