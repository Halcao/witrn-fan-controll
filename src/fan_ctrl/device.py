from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Iterable

from .exceptions import DeviceCommError, ValidationError
from .protocol import (
    CHAR_BATTERY_INFO,
    CHAR_BLE_SN_CONTROL,
    CHAR_FAN_SPEED,
    CHAR_GEAR_DOWN_MODE,
    CHAR_LIGHT_CONTROL,
    CHAR_MOTOR_INFO,
    CHAR_NATURE_WIND,
    CHAR_NATURE_WIND_CURVE,
    CHAR_POWER,
    CHAR_POWER_STATUS,
    CHAR_SHUTDOWN_DELAY,
    CHAR_SPEED_CALIB,
    CHAR_TIMER,
    CHAR_TURBO_MODE,
    CHAR_TURBO_REMAINING,
    CHAR_TURBO_TIME,
    BatteryInfo,
    MotorInfo,
    PowerStatus,
    StatusSnapshot,
    decode_battery_info,
    decode_motor_info,
    decode_power_status,
    pack_u16be,
    unpack_u16be,
    validate_gear,
    validate_nature_wind_curve,
    validate_percent,
    validate_shutdown_delay_seconds,
    validate_speed_calibration,
    validate_timer_minutes,
    validate_turbo_seconds,
)
from .transport import BLETransport

MUTEX_SWITCH_DELAY = 0.1
READ_RETRIES = 3
WRITE_RETRIES = 3


@dataclass
class DeviceState:
    power: int = 0
    fan_speed: int = 0
    nature_wind: bool = False
    turbo_mode: bool = False
    light: bool = True
    gear_down_mode: int = 0
    shutdown_delay_seconds: int = 0
    speed_calibration: tuple[int, int, int, int] = (10, 35, 70, 100)
    timer_seconds: int = 0
    turbo_time_seconds: int = 199
    turbo_remaining_seconds: int = 0


class FanDevice:
    def __init__(self, transport: BLETransport) -> None:
        self.transport = transport
        self.state = DeviceState()

    async def connect(self) -> None:
        await self.transport.connect()

    async def disconnect(self) -> None:
        await self.transport.disconnect()

    async def _read(self, uuid: str) -> bytes:
        last_exc: Exception | None = None
        for _ in range(READ_RETRIES):
            try:
                return await self.transport.read_gatt_char(uuid)
            except Exception as exc:
                last_exc = exc
                await asyncio.sleep(0.1)
        assert last_exc is not None
        raise last_exc

    async def _write(self, uuid: str, data: bytes, *, response: bool = True) -> None:
        last_exc: Exception | None = None
        for _ in range(WRITE_RETRIES):
            try:
                await self.transport.write_gatt_char(uuid, data, response=response)
                return
            except Exception as exc:
                last_exc = exc
                await asyncio.sleep(0.1)
        assert last_exc is not None
        raise last_exc

    async def _disable_mutex_modes(self) -> None:
        if self.state.turbo_mode:
            await self._write(CHAR_TURBO_MODE, b"\x00")
            self.state.turbo_mode = False
            await asyncio.sleep(MUTEX_SWITCH_DELAY)
        if self.state.nature_wind:
            await self._write(CHAR_NATURE_WIND, b"\x00")
            self.state.nature_wind = False
            await asyncio.sleep(MUTEX_SWITCH_DELAY)

    async def set_power(self, gear: int) -> None:
        gear = validate_gear(gear)
        await self._disable_mutex_modes()
        await self._write(CHAR_POWER, bytes([gear]))
        self.state.power = gear
        if gear == 0:
            self.state.fan_speed = 0

    async def set_speed(self, percent: int) -> None:
        percent = validate_percent(percent)
        if self.state.power == 0 and percent > 0:
            await self._write(CHAR_POWER, b"\x01")
            self.state.power = 1
        await self._disable_mutex_modes()
        try:
            await self.transport.write_gatt_char(CHAR_FAN_SPEED, bytes([percent]), response=False)
        except Exception:
            await self._write(CHAR_FAN_SPEED, bytes([percent]), response=True)
        self.state.fan_speed = percent

    async def set_turbo(self, on: bool) -> None:
        if on:
            if self.state.nature_wind:
                await self._write(CHAR_NATURE_WIND, b"\x00")
                self.state.nature_wind = False
                await asyncio.sleep(MUTEX_SWITCH_DELAY)
            await self._write(CHAR_TURBO_MODE, b"\x01")
        else:
            await self._write(CHAR_TURBO_MODE, b"\x00")
        self.state.turbo_mode = on

    async def set_nature_wind(self, on: bool) -> None:
        if on:
            if self.state.turbo_mode:
                await self._write(CHAR_TURBO_MODE, b"\x00")
                self.state.turbo_mode = False
                await asyncio.sleep(MUTEX_SWITCH_DELAY)
            await self._write(CHAR_NATURE_WIND, b"\x01")
        else:
            await self._write(CHAR_NATURE_WIND, b"\x00")
        self.state.nature_wind = on

    async def set_timer_minutes(self, minutes: int) -> None:
        minutes = validate_timer_minutes(minutes)
        self.state.timer_seconds = minutes * 60
        await self._write(CHAR_TIMER, pack_u16be(self.state.timer_seconds))

    async def cancel_timer(self) -> None:
        self.state.timer_seconds = 0
        await self._write(CHAR_TIMER, b"\x00\x00")

    async def get_timer_seconds(self) -> int:
        return unpack_u16be(await self._read(CHAR_TIMER))

    async def set_turbo_time(self, seconds: int) -> None:
        seconds = validate_turbo_seconds(seconds)
        self.state.turbo_time_seconds = seconds
        await self._write(CHAR_TURBO_TIME, pack_u16be(seconds))

    async def set_light(self, on: bool) -> None:
        value = b"\x01" if on else b"\x00"
        last_exc: Exception | None = None
        for _ in range(3):
            try:
                await self._write(CHAR_LIGHT_CONTROL, value)
                self.state.light = on
                return
            except Exception as exc:
                last_exc = exc
                await asyncio.sleep(0.2)
        raise DeviceCommError("failed to set light after retries") from last_exc

    async def set_gear_down_mode(self, drop_to_zero: bool) -> None:
        mode = 1 if drop_to_zero else 0
        self.state.gear_down_mode = mode
        await self._write(CHAR_GEAR_DOWN_MODE, bytes([mode]))

    async def set_shutdown_delay(self, seconds: int) -> None:
        seconds = validate_shutdown_delay_seconds(seconds)
        payload = pack_u16be(seconds)
        for _ in range(3):
            await self._write(CHAR_SHUTDOWN_DELAY, payload)
            read_back = unpack_u16be(await self._read(CHAR_SHUTDOWN_DELAY))
            if read_back == seconds:
                self.state.shutdown_delay_seconds = seconds
                return
            await asyncio.sleep(0.2)
        raise ValidationError("shutdown delay did not stick after retries")

    async def set_speed_calibration(self, values: Iterable[int]) -> None:
        values = validate_speed_calibration(values)
        self.state.speed_calibration = values
        await self._write(CHAR_SPEED_CALIB, bytes(values))

    async def get_battery_info(self) -> BatteryInfo:
        return decode_battery_info(await self._read(CHAR_BATTERY_INFO))

    async def set_battery_capacity(self, capacity_mwh: int) -> None:
        await self._write(CHAR_BATTERY_INFO, f"BAT_CAP={capacity_mwh},".encode("ascii"))

    async def get_power_status(self) -> PowerStatus:
        return decode_power_status(await self._read(CHAR_POWER_STATUS))

    async def get_motor_info(self) -> MotorInfo:
        return decode_motor_info(await self._read(CHAR_MOTOR_INFO))

    async def set_ble_sn(self, on: bool) -> None:
        await self._write(CHAR_BLE_SN_CONTROL, (b"BLE_SN=1," if on else b"BLE_SN=0,"))

    async def get_ble_sn(self) -> bool:
        data = await self._read(CHAR_BLE_SN_CONTROL)
        return b"BLE_SN=1" in data

    async def set_nature_wind_curve(self, values: Iterable[int]) -> None:
        values = validate_nature_wind_curve(values)
        await self._write(CHAR_NATURE_WIND_CURVE, bytes(values), response=False)

    async def get_nature_wind_curve(self) -> bytes:
        return await self._read(CHAR_NATURE_WIND_CURVE)

    async def refresh_state(self) -> None:
        self.state.power = (await self._read(CHAR_POWER))[0]
        self.state.fan_speed = (await self._read(CHAR_FAN_SPEED))[0]
        self.state.nature_wind = bool((await self._read(CHAR_NATURE_WIND))[0])
        self.state.turbo_mode = bool((await self._read(CHAR_TURBO_MODE))[0])
        self.state.light = bool((await self._read(CHAR_LIGHT_CONTROL))[0])
        self.state.gear_down_mode = (await self._read(CHAR_GEAR_DOWN_MODE))[0]
        self.state.shutdown_delay_seconds = unpack_u16be(await self._read(CHAR_SHUTDOWN_DELAY))
        calibration = await self._read(CHAR_SPEED_CALIB)
        self.state.speed_calibration = validate_speed_calibration(calibration[:4])
        self.state.timer_seconds = await self.get_timer_seconds()
        self.state.turbo_remaining_seconds = unpack_u16be(await self._read(CHAR_TURBO_REMAINING))

    async def get_status(self) -> StatusSnapshot:
        battery = await self.get_battery_info()
        power_status = await self.get_power_status()
        motor_info = await self.get_motor_info()
        turbo_remaining = unpack_u16be(await self._read(CHAR_TURBO_REMAINING))
        timer_seconds = await self.get_timer_seconds()
        return StatusSnapshot(
            power=self.state.power,
            fan_speed=self.state.fan_speed,
            timer_seconds=timer_seconds,
            nature_wind=self.state.nature_wind,
            turbo_remaining=turbo_remaining,
            turbo_mode=self.state.turbo_mode,
            light=self.state.light,
            gear_down_mode=self.state.gear_down_mode,
            shutdown_delay_seconds=self.state.shutdown_delay_seconds,
            speed_calibration=self.state.speed_calibration,
            battery=battery,
            power_status=power_status,
            motor_info=motor_info,
        )
