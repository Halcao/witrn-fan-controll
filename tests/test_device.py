from __future__ import annotations

import pytest

from fan_ctrl.device import FanDevice
from fan_ctrl.exceptions import DeviceCommError
from fan_ctrl.protocol import (
    CHAR_FAN_SPEED,
    CHAR_GEAR_DOWN_MODE,
    CHAR_LIGHT_CONTROL,
    CHAR_NATURE_WIND,
    CHAR_POWER,
    CHAR_SHUTDOWN_DELAY,
    CHAR_SPEED_CALIB,
    CHAR_TIMER,
    CHAR_TURBO_MODE,
    CHAR_TURBO_REMAINING,
)
from conftest import FakeTransport, default_store


@pytest.mark.asyncio
async def test_set_speed_powers_on_and_disables_mutex_modes() -> None:
    transport = FakeTransport(store=default_store())
    device = FanDevice(transport)
    device.state.nature_wind = True
    device.state.turbo_mode = True

    await device.set_speed(55)

    assert transport.write_history[0] == (CHAR_POWER, b"\x01", True)
    assert (CHAR_TURBO_MODE, b"\x00", True) in transport.write_history
    assert (CHAR_NATURE_WIND, b"\x00", True) in transport.write_history
    assert transport.store[CHAR_FAN_SPEED] == b"7"


@pytest.mark.asyncio
async def test_turbo_and_nature_wind_are_mutually_exclusive() -> None:
    transport = FakeTransport(store=default_store())
    device = FanDevice(transport)

    device.state.nature_wind = True
    await device.set_turbo(True)
    assert transport.write_history[0] == (CHAR_NATURE_WIND, b"\x00", True)
    assert transport.write_history[-1] == (CHAR_TURBO_MODE, b"\x01", True)

    transport.write_history.clear()
    device.state.turbo_mode = True
    device.state.nature_wind = False
    await device.set_nature_wind(True)
    assert transport.write_history[0] == (CHAR_TURBO_MODE, b"\x00", True)
    assert transport.write_history[-1] == (CHAR_NATURE_WIND, b"\x01", True)


@pytest.mark.asyncio
async def test_shutdown_delay_verifies_readback() -> None:
    transport = FakeTransport(store=default_store())
    device = FanDevice(transport)

    await device.set_shutdown_delay(30)

    assert transport.store[CHAR_SHUTDOWN_DELAY] == b"\x00\x1e"
    assert device.state.shutdown_delay_seconds == 30


@pytest.mark.asyncio
async def test_light_retries_on_failure() -> None:
    transport = FakeTransport(store=default_store(), fail_writes={(CHAR_LIGHT_CONTROL, True): 1})
    device = FanDevice(transport)

    await device.set_light(False)

    assert transport.store[CHAR_LIGHT_CONTROL] == b"\x00"



@pytest.mark.asyncio
async def test_speed_falls_back_to_write_with_response() -> None:
    transport = FakeTransport(store=default_store(), fail_writes={(CHAR_FAN_SPEED, False): 1})
    device = FanDevice(transport)

    await device.set_speed(40)

    assert (CHAR_FAN_SPEED, b"(", True) in transport.write_history


@pytest.mark.asyncio
async def test_refresh_state_reads_control_characteristics() -> None:
    store = default_store()
    store[CHAR_POWER] = b"\x03"
    store[CHAR_FAN_SPEED] = b"P"
    store[CHAR_NATURE_WIND] = b"\x01"
    store[CHAR_TURBO_MODE] = b"\x00"
    store[CHAR_LIGHT_CONTROL] = b"\x00"
    store[CHAR_GEAR_DOWN_MODE] = b"\x01"
    store[CHAR_SHUTDOWN_DELAY] = b"\x00\x1e"
    store[CHAR_SPEED_CALIB] = bytes([12, 34, 56, 78])
    store[CHAR_TIMER] = b"\x00<"
    store[CHAR_TURBO_REMAINING] = b"\x00\n"
    device = FanDevice(FakeTransport(store=store))

    await device.refresh_state()

    assert device.state.power == 3
    assert device.state.fan_speed == 80
    assert device.state.nature_wind is True
    assert device.state.turbo_mode is False
    assert device.state.light is False
    assert device.state.gear_down_mode == 1
    assert device.state.shutdown_delay_seconds == 30
    assert device.state.speed_calibration == (12, 34, 56, 78)
    assert device.state.timer_seconds == 60
    assert device.state.turbo_remaining_seconds == 10


@pytest.mark.asyncio
async def test_light_failure_raises_device_comm_error() -> None:
    transport = FakeTransport(store=default_store(), fail_writes={(CHAR_LIGHT_CONTROL, True): 9})
    device = FanDevice(transport)

    with pytest.raises(DeviceCommError):
        await device.set_light(False)
