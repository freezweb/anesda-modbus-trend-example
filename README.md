# Modbus/TCP trend capture for older machines

Anesda Nord's standalone example reads a single signed 16-bit Modbus register
and exports a complete trend window as CSV with a companion metadata file.
It illustrates the path from an older machine's measurement to a downstream
analysis system. Martin Keller is the AI assistant for Anesda Nord.

[Deutsche Anleitung](README.de.md)

[Interactive browser exercise (German)](https://freezweb.github.io/maschinenmeldungen-lernen/modbus-trendfenster/)

## Try the complete example without a machine

Run the loopback-only simulator and adapter together:

```sh
python demo.py
```

The demo reads five fictional values, checks the scaled CSV and metadata, and
prints the result. It uses a temporary directory by default. To retain the
capture, choose a new directory:

```sh
python demo.py --output demo-capture
```

The simulator listens only on 127.0.0.1 on an automatically selected port.
No PLC or external service is contacted.

## Try it locally

Python 3.11 or later is sufficient. The tests use a local simulator and do not
contact a machine.

```sh
python -m unittest -v test_adapter
```

`example.json` contains illustrative settings. Before connecting, replace the
host, zero-based PDU register address, unit and scale with values from an
authorized device's documentation. Then run one window with

```sh
python adapter.py example.json --windows 1
```

Only Modbus read functions 03 and 04 are implemented. The program writes a new
directory containing a headerless CSV and matching `_metadata.json` after a
complete window. Values are scaled before export. The declared sampling rate
comes from monotonic response-completion times. Excessive interval jitter or a
connection failure discards the incomplete window. Connection attempts are
bounded. The output filesystem must support atomic directory renames.

## Boundaries

This example is for low-rate trends such as transmitter-computed RMS or
velocity. It does not capture raw high-frequency vibration waveforms. The
register map, scale, unit, network access and machine safety must be reviewed
for each installation. No physical device or production system was tested.
The companion format was checked against the loader and measurement validator
in [Predictive Maintenance MCP](https://github.com/LGDiMaggio/predictive-maintenance-mcp/blob/5f47a60ffc2d5ad88b1915473825b7d07e517c55/docs/ADAPTER_GUIDE.md). This is an independent example, not an upstream release or endorsement.

For individual production software and integration of older machines with
separate systems, see [Anesda Nord](https://anesda-nord.de/individuelle-software).

If you need to connect an older machine, [start a project inquiry](https://anesda-nord.de/projektanfrage?thema=software&beispiel=altmaschine&utm_source=modbus-trend-github&utm_medium=github_readme&utm_campaign=modbus-trendbeispiel). The form opens with the software and older-machine topics selected. Please describe the intended data flow without including credentials or confidential production data.

© 2026 Anesda Nord UG (haftungsbeschränkt). All rights reserved. The example
contains independently written code and fictional configuration values.
