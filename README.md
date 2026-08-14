# fan-ctrl

Python CLI and terminal UI for controlling a WITRN W96D fan over Bluetooth Low Energy.

The project targets the BLE protocol used by the vendor web control page, but runs locally from your machine. It keeps the UI layer thin: commands and the TUI call `FanDevice`, which handles validation, mode interactions, retries, and GATT reads/writes through the BLE transport.

## Requirements

- Python 3.10 or newer
- A Bluetooth adapter supported by [Bleak](https://github.com/hbldh/bleak)
- A WITRN W96D fan within BLE range

## Install

Create a virtual environment and install the package:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

For development and tests, install the dev extras instead:

```bash
python -m pip install -e '.[dev]'
```

After installation, the console entry point is:

```bash
fan-ctrl --help
```

If you do not activate the virtual environment, use the venv script directly:

```bash
.venv/bin/fan-ctrl --help
```

## Bluetooth permission on macOS

The first `fan-ctrl scan` from Terminal, iTerm, VS Code, or another IDE may trigger a Bluetooth permission prompt.
If discovery or connection fails immediately, check:

System Settings → Privacy & Security → Bluetooth

Make sure the terminal or IDE that launches `fan-ctrl` is allowed to use Bluetooth. If the device was open in the vendor web page, close that tab before connecting locally.

## Quick start

Scan for nearby W96D devices:

```bash
fan-ctrl scan
```

Read the current state and telemetry:

```bash
fan-ctrl status -a <device-address>
```

Open the interactive terminal UI:

```bash
fan-ctrl tui -a <device-address>
```

Run one-off controls from the CLI:

```bash
fan-ctrl power 3 -a <device-address>
fan-ctrl speed 60 -a <device-address>
fan-ctrl nature-wind on -a <device-address>
fan-ctrl turbo on -a <device-address>
fan-ctrl light off -a <device-address>
fan-ctrl timer set 30 -a <device-address>
```

If `--address` is omitted, commands that connect to a fan scan first and use the first W96D device found.

## Interactive TUI

Start the Textual UI with:

```bash
fan-ctrl tui -a <device-address>
```

![fan-ctrl TUI screenshot](docs/tui-screenshot.svg)

The TUI keeps a BLE connection open, refreshes state periodically, and serializes refresh/write operations so they do not overlap. It shows:

- power gear, speed, timer, light, nature wind, turbo, and shutdown delay
- speed calibration values
- battery voltage/current/capacity
- USB-C input/power status
- motor current, blocked flag, and voltage

Controls available in the TUI:

- Power: Off, Gear 1, Gear 2, Gear 3, Gear 4
- Speed: set a percentage from 0 to 100
- Mode toggles: Nature wind, Turbo, Light
- Timer: set minutes or cancel
- Turbo time: set turbo duration in seconds
- Shutdown delay: set sleep/shutdown delay in seconds
- Gear-down mode: step down or drop to zero

Keyboard shortcuts:

- `r`: refresh now
- `q`: quit

The app keeps an in-process state cache, then refreshes it from readable BLE characteristics. If you also control the fan with its physical buttons or the vendor web page, press `r` or wait for the next poll to resync the display.

## CLI command reference

### Discovery and status

```bash
fan-ctrl scan [--timeout 5]
fan-ctrl status [-a <address>] [--timeout 10]
fan-ctrl tui [-a <address>] [--timeout 10]
```

### Fan controls

```bash
fan-ctrl power <gear> [-a <address>]
fan-ctrl speed <percent> [-a <address>]
fan-ctrl light <on|off> [-a <address>]
fan-ctrl nature-wind <on|off> [-a <address>]
fan-ctrl turbo <on|off> [-a <address>]
```

`speed` powers the fan on when needed. Percent speed, turbo mode, and nature wind are mutually exclusive in the same way as the web UI: setting speed disables turbo/nature wind, and enabling turbo disables nature wind.

### Timers and settings

```bash
fan-ctrl timer get [-a <address>]
fan-ctrl timer set <minutes> [-a <address>]
fan-ctrl timer cancel [-a <address>]
fan-ctrl turbo-time <seconds> [-a <address>]
fan-ctrl turbo-remaining [-a <address>]
fan-ctrl shutdown-delay <seconds> [-a <address>]
fan-ctrl gear-down-mode <step|drop> [-a <address>]
fan-ctrl calibrate <g1> <g2> <g3> <g4> [-a <address>]
```

### Telemetry

```bash
fan-ctrl battery [-a <address>]
fan-ctrl power-status [-a <address>]
fan-ctrl motor-info [-a <address>]
```

### Advanced configuration

```bash
fan-ctrl battery set-capacity <mwh> [-a <address>]
fan-ctrl ble-sn <status|on|off> [-a <address>]
fan-ctrl wind-curve get [-a <address>]
fan-ctrl wind-curve set <path> [-a <address>]
```

`wind-curve set` reads whitespace-separated integer values from a file and writes them as the nature-wind curve.

## Parameter ranges and units

- `power <gear>`: `0` to `4`; `0` is off
- `speed <percent>`: `0` to `100`
- `timer set <minutes>`: `1` to `480`
- `turbo-time <seconds>`: `0` to `600`
- `shutdown-delay <seconds>`: `0`, or `10` to `65535`
- `calibrate <g1> <g2> <g3> <g4>`: four percentages, each `0` to `100`
- `wind-curve set <path>`: exactly 128 values, each `0` to `100`

All multi-byte protocol values are encoded big-endian to match the device protocol.

## Troubleshooting

### No W96D devices found

- Move closer to the fan and retry `fan-ctrl scan`.
- Make sure the fan has power and Bluetooth is enabled.
- Close the vendor web page or any other BLE client connected to the fan.
- On macOS, verify Bluetooth permission for the launching terminal or IDE.

### Connection fails or times out

- Retry with a longer timeout:
  ```bash
  fan-ctrl status -a <device-address> --timeout 20
  ```
- Toggle Bluetooth off/on if the OS BLE stack has stale connections.
- Make sure only one process is trying to connect to the device.

### A command succeeds but the display looks stale

The device layer updates local state optimistically after writes, while some values are only confirmed on readback. Run:

```bash
fan-ctrl status -a <device-address>
```

or press `r` in the TUI to refresh readable characteristics.

### Light or mode changes are flaky

The device can reject or drop occasional writes. `fan-ctrl` retries the operations that are known to need it, and falls back from write-without-response to write-with-response for fan speed.

## Development

Install in editable mode with test dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
```

Run tests:

```bash
python -m pytest
```

Project layering:

```text
cli/tui -> FanDevice -> BLETransport -> BleakTransport -> bleak
```

Tests use `FakeTransport` so protocol validation, state synchronization, retries, and command parsing can be exercised without real hardware.

## Scope notes

- This project focuses on the W96D fan controls and telemetry exposed by the vendor web page.
- Firmware DFU and unrelated device-info flows are intentionally out of scope for the initial CLI/TUI.
- The implementation avoids direct GATT writes in the UI layer so protocol behavior stays centralized in `FanDevice`.
