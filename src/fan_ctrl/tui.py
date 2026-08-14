from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, Label, Static

from .device import FanDevice
from .discovery import scan_w96d
from .exceptions import FanCtrlError
from .protocol import StatusSnapshot
from .transport import BleakTransport


class FanControlApp(App[None]):
    CSS = """
    Screen {
        layout: vertical;
    }

    #status-line {
        dock: top;
        padding: 0 1;
        background: $accent;
        color: $text;
    }

    #main {
        height: 1fr;
        padding: 1;
    }

    .card {
        border: solid $primary;
        padding: 1 2;
        margin-bottom: 1;
    }

    .row {
        height: auto;
        margin-top: 1;
    }

    Input {
        width: 16;
        margin-right: 1;
    }

    Button {
        margin-right: 1;
    }
    """
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh"),
    ]

    def __init__(self, *, address: str | None, timeout: float = 10.0, poll_interval: float = 5.0) -> None:
        super().__init__()
        self.address = address
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.device: FanDevice | None = None
        self._lock = asyncio.Lock()
        self._poll_timer = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static("starting", id="status-line")
        with Container(id="main"):
            yield Static("Connecting to W96D...", id="snapshot", classes="card")
            with Vertical(classes="card"):
                yield Label("Primary controls")
                with Horizontal(classes="row"):
                    yield Button("Off", id="power-0")
                    yield Button("Gear 1", id="power-1")
                    yield Button("Gear 2", id="power-2")
                    yield Button("Gear 3", id="power-3")
                    yield Button("Gear 4", id="power-4")
                with Horizontal(classes="row"):
                    yield Input(placeholder="Speed 0-100", id="speed-input")
                    yield Button("Set speed", id="set-speed")
                    yield Button("Nature wind", id="toggle-nature")
                    yield Button("Turbo", id="toggle-turbo")
                    yield Button("Light", id="toggle-light")
                with Horizontal(classes="row"):
                    yield Button("Refresh", id="refresh")
            with Vertical(classes="card"):
                yield Label("Timers and settings")
                with Horizontal(classes="row"):
                    yield Input(placeholder="Timer minutes", id="timer-input")
                    yield Button("Set timer", id="set-timer")
                    yield Button("Cancel timer", id="cancel-timer")
                with Horizontal(classes="row"):
                    yield Input(placeholder="Turbo seconds", id="turbo-time-input")
                    yield Button("Set turbo time", id="set-turbo-time")
                with Horizontal(classes="row"):
                    yield Input(placeholder="Shutdown seconds", id="shutdown-input")
                    yield Button("Set shutdown", id="set-shutdown")
                with Horizontal(classes="row"):
                    yield Button("Step down", id="gear-step")
                    yield Button("Drop to zero", id="gear-drop")
        yield Footer()

    async def on_mount(self) -> None:
        self._set_status("connecting")
        self.run_worker(self._connect(), exclusive=True)

    async def on_unmount(self) -> None:
        if self._poll_timer is not None:
            self._poll_timer.stop()
        if self.device is not None:
            await self.device.disconnect()

    async def _connect(self) -> None:
        try:
            address = self.address
            if address is None:
                devices = await scan_w96d(timeout=self.timeout)
                if not devices:
                    raise FanCtrlError("no W96D device found")
                address = devices[0].address
                self.address = address
            transport = BleakTransport(address, timeout=self.timeout)
            self.device = FanDevice(transport)
            await self.device.connect()
            async with self._lock:
                await self.device.refresh_state()
                snapshot = await self.device.get_status()
            self._render_snapshot(snapshot)
            self._set_status(f"connected {address}")
            self._poll_timer = self.set_interval(self.poll_interval, self._poll, pause=False)
        except Exception as exc:
            self._set_status(f"error: {exc}")

    async def _poll(self) -> None:
        if self.device is None or self._lock.locked():
            return
        await self._run_operation("refresh", self._refresh_locked)

    async def action_refresh(self) -> None:
        await self._run_operation("refresh", self._refresh_locked)

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id.startswith("power-"):
            await self._run_operation(f"set {button_id}", lambda: self._set_power(int(button_id[-1])))
        elif button_id == "set-speed":
            await self._run_operation("set speed", self._set_speed)
        elif button_id == "toggle-nature":
            await self._run_operation("toggle nature wind", self._toggle_nature_wind)
        elif button_id == "toggle-turbo":
            await self._run_operation("toggle turbo", self._toggle_turbo)
        elif button_id == "toggle-light":
            await self._run_operation("toggle light", self._toggle_light)
        elif button_id == "refresh":
            await self.action_refresh()
        elif button_id == "set-timer":
            await self._run_operation("set timer", self._set_timer)
        elif button_id == "cancel-timer":
            await self._run_operation("cancel timer", self._cancel_timer)
        elif button_id == "set-turbo-time":
            await self._run_operation("set turbo time", self._set_turbo_time)
        elif button_id == "set-shutdown":
            await self._run_operation("set shutdown delay", self._set_shutdown_delay)
        elif button_id == "gear-step":
            await self._run_operation("set gear-down mode", lambda: self._set_gear_down_mode(False))
        elif button_id == "gear-drop":
            await self._run_operation("set gear-down mode", lambda: self._set_gear_down_mode(True))

    async def _run_operation(self, label: str, operation: Callable[[], Awaitable[None]]) -> None:
        if self.device is None:
            self._set_status("not connected")
            return
        try:
            self._set_status(f"{label}...")
            async with self._lock:
                await operation()
                snapshot = await self.device.get_status()
            self._render_snapshot(snapshot)
            self._set_status(f"{label} done")
        except Exception as exc:
            self._set_status(f"{label} failed: {exc}")

    async def _refresh_locked(self) -> None:
        assert self.device is not None
        await self.device.refresh_state()

    async def _set_power(self, gear: int) -> None:
        assert self.device is not None
        await self.device.set_power(gear)

    async def _set_speed(self) -> None:
        assert self.device is not None
        await self.device.set_speed(self._read_int("#speed-input"))

    async def _toggle_nature_wind(self) -> None:
        assert self.device is not None
        await self.device.set_nature_wind(not self.device.state.nature_wind)

    async def _toggle_turbo(self) -> None:
        assert self.device is not None
        await self.device.set_turbo(not self.device.state.turbo_mode)

    async def _toggle_light(self) -> None:
        assert self.device is not None
        await self.device.set_light(not self.device.state.light)

    async def _set_timer(self) -> None:
        assert self.device is not None
        await self.device.set_timer_minutes(self._read_int("#timer-input"))

    async def _cancel_timer(self) -> None:
        assert self.device is not None
        await self.device.cancel_timer()

    async def _set_turbo_time(self) -> None:
        assert self.device is not None
        await self.device.set_turbo_time(self._read_int("#turbo-time-input"))

    async def _set_shutdown_delay(self) -> None:
        assert self.device is not None
        await self.device.set_shutdown_delay(self._read_int("#shutdown-input"))

    async def _set_gear_down_mode(self, drop_to_zero: bool) -> None:
        assert self.device is not None
        await self.device.set_gear_down_mode(drop_to_zero)

    def _read_int(self, selector: str) -> int:
        value = self.query_one(selector, Input).value.strip()
        if not value:
            raise FanCtrlError("value is required")
        return int(value)

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Static).update(message)

    def _render_snapshot(self, snapshot: StatusSnapshot) -> None:
        lines = [
            f"Device: {self.address or 'auto-scan'}",
            f"Power: {snapshot.power}    Speed: {snapshot.fan_speed}%    Timer: {snapshot.timer_seconds}s",
            f"Nature wind: {snapshot.nature_wind}    Turbo: {snapshot.turbo_mode}    Turbo remaining: {snapshot.turbo_remaining}s",
            f"Light: {snapshot.light}    Gear-down: {snapshot.gear_down_mode}    Shutdown delay: {snapshot.shutdown_delay_seconds}s",
            f"Speed calibration: {list(snapshot.speed_calibration or ())}",
        ]
        if snapshot.battery is not None:
            lines.append(
                f"Battery: {snapshot.battery.voltage_mv}mV  {snapshot.battery.current_ma}mA  {snapshot.battery.capacity_mwh}mWh"
            )
        if snapshot.power_status is not None:
            lines.append(
                f"Power input: {snapshot.power_status.vbus_mv}mV  {snapshot.power_status.vbus_ma}mA  charge={snapshot.power_status.charge_status}"
            )
        if snapshot.motor_info is not None:
            lines.append(
                f"Motor: {snapshot.motor_info.raw_current_ma}mA  blocked={snapshot.motor_info.blocked}  {snapshot.motor_info.voltage_mv}mV"
            )
        self.query_one("#snapshot", Static).update("\n".join(lines))


def run_tui(address: str | None = None, timeout: float = 10.0) -> None:
    FanControlApp(address=address, timeout=timeout).run()
