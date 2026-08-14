from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .exceptions import ValidationError

BASE_UUID = "0000{short:04x}-0000-1000-8000-00805f9b34fb"

SERVICE_MAIN = BASE_UUID.format(short=0xFFF0)
CHAR_POWER = BASE_UUID.format(short=0xFFF1)
CHAR_TIMER = BASE_UUID.format(short=0xFFF2)
CHAR_FAN_SPEED = BASE_UUID.format(short=0xFFF3)
CHAR_NATURE_WIND = BASE_UUID.format(short=0xFFF4)
CHAR_SHUTDOWN_DELAY = BASE_UUID.format(short=0xFFF5)
CHAR_GEAR_DOWN_MODE = BASE_UUID.format(short=0xFFF6)
CHAR_SPEED_CALIB = BASE_UUID.format(short=0xFFF7)
CHAR_TURBO_TIME = BASE_UUID.format(short=0xFFF8)
CHAR_LIGHT_CONTROL = BASE_UUID.format(short=0xFFFA)
CHAR_TURBO_REMAINING = BASE_UUID.format(short=0xFFFB)
CHAR_TURBO_MODE = BASE_UUID.format(short=0xFFFC)

SERVICE_BATTERY = BASE_UUID.format(short=0xFFD0)
CHAR_BATTERY_INFO = BASE_UUID.format(short=0xFFD1)
CHAR_POWER_STATUS = BASE_UUID.format(short=0xFFD2)
CHAR_MOTOR_INFO = BASE_UUID.format(short=0xFFD3)
CHAR_POWER_CONFIG = BASE_UUID.format(short=0xFFD4)

SERVICE_BLE_SN = BASE_UUID.format(short=0xFFC0)
CHAR_BLE_SN_CONTROL = BASE_UUID.format(short=0xFFC1)

SERVICE_NATURE_WIND = BASE_UUID.format(short=0xFFE0)
CHAR_NATURE_WIND_CURVE = BASE_UUID.format(short=0xFFE3)

SERVICE_DFU = BASE_UUID.format(short=0xFEE0)
CHAR_DFU_WRITE = BASE_UUID.format(short=0xFEE1)
CHAR_DFU_NOTIFY = BASE_UUID.format(short=0xFEE2)


@dataclass(frozen=True)
class BatteryInfo:
    voltage_mv: int
    current_ma: int
    capacity_mwh: int


@dataclass(frozen=True)
class PowerStatus:
    vbus_mv: int
    vbus_ma: int | None
    charge_status: int


@dataclass(frozen=True)
class MotorInfo:
    raw_current_ma: int
    blocked: bool
    voltage_mv: int


@dataclass(frozen=True)
class StatusSnapshot:
    power: int | None
    fan_speed: int | None
    timer_seconds: int | None
    nature_wind: bool | None
    turbo_remaining: int | None
    turbo_mode: bool | None
    light: bool | None
    gear_down_mode: int | None
    shutdown_delay_seconds: int | None
    speed_calibration: tuple[int, int, int, int] | None
    battery: BatteryInfo | None
    power_status: PowerStatus | None
    motor_info: MotorInfo | None


def uuid16(short: int) -> str:
    return BASE_UUID.format(short=short)


def _check_range(name: str, value: int, low: int, high: int) -> int:
    if not low <= value <= high:
        raise ValidationError(f"{name} must be between {low} and {high}")
    return value


def validate_percent(value: int) -> int:
    return _check_range("percent", value, 0, 100)


def validate_gear(value: int) -> int:
    return _check_range("gear", value, 0, 4)


def validate_timer_minutes(value: int) -> int:
    return _check_range("timer minutes", value, 1, 480)


def validate_turbo_seconds(value: int) -> int:
    return _check_range("turbo seconds", value, 0, 600)


def validate_shutdown_delay_seconds(value: int) -> int:
    if value != 0 and value < 10:
        raise ValidationError("shutdown delay must be 0 or at least 10 seconds")
    return _check_range("shutdown delay", value, 0, 65535)


def validate_speed_calibration(values: Iterable[int]) -> tuple[int, int, int, int]:
    values = tuple(values)
    if len(values) != 4:
        raise ValidationError("speed calibration needs exactly 4 values")
    return tuple(validate_percent(v) for v in values)  # type: ignore[return-value]


def validate_nature_wind_curve(values: Iterable[int]) -> tuple[int, ...]:
    values = tuple(values)
    if len(values) != 128:
        raise ValidationError("nature wind curve needs exactly 128 values")
    return tuple(validate_percent(v) for v in values)


def pack_u16be(value: int) -> bytes:
    return value.to_bytes(2, "big", signed=False)


def pack_u32be(value: int) -> bytes:
    return value.to_bytes(4, "big", signed=False)


def unpack_u16be(data: bytes) -> int:
    return int.from_bytes(data, "big", signed=False)


def unpack_i16be(data: bytes) -> int:
    return int.from_bytes(data, "big", signed=True)


def unpack_u32be(data: bytes) -> int:
    return int.from_bytes(data, "big", signed=False)


def decode_battery_info(data: bytes) -> BatteryInfo:
    return BatteryInfo(
        voltage_mv=unpack_u16be(data[0:2]),
        current_ma=unpack_i16be(data[2:4]),
        capacity_mwh=unpack_u32be(data[4:8]),
    )


def decode_power_status(data: bytes) -> PowerStatus:
    raw_vbus_ma = int.from_bytes(data[4:6], "big", signed=False)
    if raw_vbus_ma == 0x7FFF:
        vbus_ma_value: int | None = None
    else:
        vbus_ma_value = int.from_bytes(data[4:6], "big", signed=True)
    return PowerStatus(
        vbus_mv=unpack_u32be(data[0:4]),
        vbus_ma=vbus_ma_value,
        charge_status=data[7],
    )


def decode_motor_info(data: bytes) -> MotorInfo:
    return MotorInfo(
        raw_current_ma=unpack_u16be(data[0:2]),
        blocked=bool(data[2]),
        voltage_mv=unpack_u16be(data[-2:]),
    )
