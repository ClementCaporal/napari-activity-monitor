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

`napari-activity-monitor` tracks viewer and layer events while you work in napari.
It helps you inspect activity in real time, focus on specific event types, and save logs for reproducibility, debugging, or user studies.

![Activity Monitor interface preview](docs/media/activity-monitor-screenshot.png)

## Features

With `napari-activity-monitor`, you can:
- Record viewer and layer events with timestamps, sources, and attributes.
- Pause logging or clear the in-memory event list.
- Quickly switch between filter presets for `All`, `Navigation`, `Editing`, or `None`.
- Create custom event filters using checkboxes or regex rules.
- Export logs to `.jsonl` or `.json` files, or enable auto-save to periodically write logs to disk.

Other repo might also be of interest if you want to record user interactions in napari:
- [napari-event-monitor](https://github.com/ian-coccimiglio/napari-event-monitor) - a similar plugin that records events in napari, but without filtering or exporting features.
- You can also check this issue on the napari repo: https://github.com/napari/napari/issues/8118 pointing to the [Performance monitoring](https://napari.org/stable/howtos/perfmon.html) in napari if that is your goal.

## Installation

Quick test of the plugin can be done by running napari with the plugin enabled:

```bash
uv run --with 'napari-activity-monitor[all]' napari --with napari-activity-monitor
```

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
