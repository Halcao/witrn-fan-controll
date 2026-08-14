# fan-ctrl

Python CLI for controlling a WITRN W96D fan over Bluetooth Low Energy.

## Install

```bash
python -m pip install -e '.[dev]'
```

## Bluetooth permission on macOS

The first `fan-ctrl scan` from a terminal or IDE may trigger a Bluetooth permission prompt.
If discovery or connection fails immediately, check:

System Settings → Privacy & Security → Bluetooth

## Usage

```bash
fan-ctrl scan
fan-ctrl status -a <device-address>
fan-ctrl power 3 -a <device-address>
fan-ctrl speed 60 -a <device-address>
fan-ctrl timer set 30 -a <device-address>
fan-ctrl nature-wind on -a <device-address>
```

## Commands

Run `fan-ctrl --help` for the full command list.

## Notes

- This project targets the WITRN W96D BLE protocol used by the vendor web page.
- The CLI focuses on the main fan controls and telemetry.
- DFU/device-info framing from the page is intentionally left out of v1.
