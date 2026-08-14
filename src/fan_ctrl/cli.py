from __future__ import annotations

import asyncio
from pathlib import Path

import typer
from typer import Typer

from .device import FanDevice
from .discovery import scan_w96d
from .exceptions import FanCtrlError
from .protocol import StatusSnapshot
from .transport import BleakTransport
from .tui import run_tui

app = Typer(help="Control a WITRN W96D fan over BLE.")
battery_app = Typer(help="Read or configure battery information.")
app.add_typer(battery_app, name="battery")


def _run(coro):
    return asyncio.run(coro)


def _print_error(exc: Exception) -> None:
    typer.echo(str(exc), err=True)


def _parse_on_off(value: str) -> bool:
    if value == "on":
        return True
    if value == "off":
        return False
    raise FanCtrlError("value must be on or off")


async def _connect_device(address: str, timeout: float) -> FanDevice:
    transport = BleakTransport(address, timeout=timeout)
    device = FanDevice(transport)
    await device.connect()
    return device


async def _with_device(address: str | None, timeout: float, handler):
    if address is None:
        devices = await scan_w96d(timeout=timeout)
        if not devices:
            raise FanCtrlError("no W96D device found")
        address = devices[0].address
    device = await _connect_device(address, timeout)
    try:
        return await handler(device)
    finally:
        await device.disconnect()


@app.command()
def scan(timeout: float = 5.0) -> None:
    devices = _run(scan_w96d(timeout=timeout))
    if not devices:
        typer.echo("no W96D devices found")
        raise typer.Exit(code=1)
    for device in devices:
        suffix = f" rssi={device.rssi}" if device.rssi is not None else ""
        typer.echo(f"{device.name}\t{device.address}{suffix}")


@app.command()
def tui(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    run_tui(address=address, timeout=timeout)


@app.command()
def status(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    async def _handler(device: FanDevice):
        snapshot = await device.get_status()
        _render_status(snapshot)

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


def _render_status(snapshot: StatusSnapshot) -> None:
    typer.echo(f"power={snapshot.power} speed={snapshot.fan_speed} timer={snapshot.timer_seconds}s")
    typer.echo(f"nature_wind={snapshot.nature_wind} turbo={snapshot.turbo_mode} turbo_remaining={snapshot.turbo_remaining}s")
    typer.echo(f"light={snapshot.light} gear_down_mode={snapshot.gear_down_mode} shutdown_delay={snapshot.shutdown_delay_seconds}s")
    typer.echo(f"speed_calibration={list(snapshot.speed_calibration or ())}")
    if snapshot.battery is not None:
        typer.echo(f"battery voltage={snapshot.battery.voltage_mv}mV current={snapshot.battery.current_ma}mA capacity={snapshot.battery.capacity_mwh}mWh")
    if snapshot.power_status is not None:
        typer.echo(f"power_status vbus={snapshot.power_status.vbus_mv}mV current={snapshot.power_status.vbus_ma}mA charge_status={snapshot.power_status.charge_status}")
    if snapshot.motor_info is not None:
        typer.echo(f"motor current={snapshot.motor_info.raw_current_ma}mA blocked={snapshot.motor_info.blocked} voltage={snapshot.motor_info.voltage_mv}mV")


@app.command()
def power(
    gear: int = typer.Argument(..., min=0, max=4),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_power(gear)
        typer.echo(f"power set to {gear}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command()
def speed(
    percent: int = typer.Argument(..., min=0, max=100),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_speed(percent)
        typer.echo(f"speed set to {percent}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command()
def timer(
    action: str = typer.Argument(..., help="get, set, or cancel"),
    value: int | None = typer.Argument(None),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        if action == "get":
            typer.echo(f"{await device.get_timer_seconds() // 60}")
        elif action == "set":
            if value is None:
                raise FanCtrlError("timer set requires a minute value")
            await device.set_timer_minutes(value)
            typer.echo(f"timer set to {value} minutes")
        elif action == "cancel":
            await device.cancel_timer()
            typer.echo("timer canceled")
        else:
            raise FanCtrlError("timer action must be get, set, or cancel")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("nature-wind")
def nature_wind(
    state: str = typer.Argument(..., help="on or off"),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_nature_wind(_parse_on_off(state))
        typer.echo(f"nature wind {state}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command()
def turbo(
    state: str = typer.Argument(..., help="on or off"),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_turbo(_parse_on_off(state))
        typer.echo(f"turbo {state}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("turbo-time")
def turbo_time(
    seconds: int = typer.Argument(..., min=0, max=600),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_turbo_time(seconds)
        typer.echo(f"turbo time set to {seconds}s")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("turbo-remaining")
def turbo_remaining(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    async def _handler(device: FanDevice):
        snapshot = await device.get_status()
        typer.echo(f"{snapshot.turbo_remaining}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command()
def light(
    state: str = typer.Argument(..., help="on or off"),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_light(_parse_on_off(state))
        typer.echo(f"light {state}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("gear-down-mode")
def gear_down_mode(
    mode: str = typer.Argument(..., help="step or drop"),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        if mode not in {"step", "drop"}:
            raise FanCtrlError("gear-down-mode must be step or drop")
        await device.set_gear_down_mode(mode == "drop")
        typer.echo(f"gear down mode {mode}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("shutdown-delay")
def shutdown_delay(
    seconds: int = typer.Argument(..., min=0, max=65535),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_shutdown_delay(seconds)
        typer.echo(f"shutdown delay set to {seconds}s")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command()
def calibrate(
    g1: int = typer.Argument(..., min=0, max=100),
    g2: int = typer.Argument(..., min=0, max=100),
    g3: int = typer.Argument(..., min=0, max=100),
    g4: int = typer.Argument(..., min=0, max=100),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_speed_calibration((g1, g2, g3, g4))
        typer.echo(f"speed calibration set to {[g1, g2, g3, g4]}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@battery_app.callback(invoke_without_command=True)
def battery(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    async def _handler(device: FanDevice):
        info = await device.get_battery_info()
        typer.echo(f"voltage={info.voltage_mv}mV current={info.current_ma}mA capacity={info.capacity_mwh}mWh")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@battery_app.command("set-capacity")
def battery_set_capacity(
    mwh: int = typer.Argument(..., min=0),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        await device.set_battery_capacity(mwh)
        typer.echo(f"battery capacity set to {mwh}mWh")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("power-status")
def power_status(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    async def _handler(device: FanDevice):
        info = await device.get_power_status()
        typer.echo(f"vbus={info.vbus_mv}mV current={info.vbus_ma}mA charge_status={info.charge_status}")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("motor-info")
def motor_info(address: str | None = typer.Option(None, "--address", "-a"), timeout: float = 10.0) -> None:
    async def _handler(device: FanDevice):
        info = await device.get_motor_info()
        typer.echo(f"current={info.raw_current_ma}mA blocked={info.blocked} voltage={info.voltage_mv}mV")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("ble-sn")
def ble_sn(
    state: str = typer.Argument(..., help="status, on, or off"),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        if state == "status":
            typer.echo("on" if await device.get_ble_sn() else "off")
        elif state in {"on", "off"}:
            await device.set_ble_sn(state == "on")
            typer.echo(f"ble sn {state}")
        else:
            raise FanCtrlError("ble-sn state must be status, on, or off")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)


@app.command("wind-curve")
def wind_curve(
    action: str = typer.Argument(..., help="get or set"),
    path: Path | None = typer.Argument(None),
    address: str | None = typer.Option(None, "--address", "-a"),
    timeout: float = 10.0,
) -> None:
    async def _handler(device: FanDevice):
        if action == "get":
            data = await device.get_nature_wind_curve()
            typer.echo(" ".join(str(b) for b in data))
        elif action == "set":
            if path is None:
                raise FanCtrlError("wind-curve set requires a file path")
            values = [int(x) for x in path.read_text().split()]
            await device.set_nature_wind_curve(values)
            typer.echo(f"wind curve loaded from {path}")
        else:
            raise FanCtrlError("wind-curve action must be get or set")

    try:
        _run(_with_device(address, timeout, _handler))
    except FanCtrlError as exc:
        _print_error(exc)
        raise typer.Exit(code=1)
