import pytest

from fan_ctrl.exceptions import ValidationError
from fan_ctrl.protocol import (
    BatteryInfo,
    MotorInfo,
    PowerStatus,
    decode_battery_info,
    decode_motor_info,
    decode_power_status,
    pack_u16be,
    pack_u32be,
    unpack_i16be,
    unpack_u16be,
    validate_nature_wind_curve,
    validate_percent,
    validate_shutdown_delay_seconds,
    validate_speed_calibration,
    validate_timer_minutes,
    validate_turbo_seconds,
)


def test_pack_and_unpack_round_trip() -> None:
    assert pack_u16be(513) == b"\x02\x01"
    assert pack_u32be(0x01020304) == b"\x01\x02\x03\x04"
    assert unpack_u16be(b"\x02\x01") == 513
    assert unpack_i16be(b"\xff\xf6") == -10


def test_validate_ranges() -> None:
    assert validate_percent(0) == 0
    assert validate_percent(100) == 100
    assert validate_timer_minutes(1) == 1
    assert validate_timer_minutes(480) == 480
    assert validate_turbo_seconds(600) == 600
    assert validate_shutdown_delay_seconds(0) == 0
    assert validate_shutdown_delay_seconds(10) == 10
    assert validate_speed_calibration((10, 35, 70, 100)) == (10, 35, 70, 100)
    assert len(validate_nature_wind_curve([10] * 128)) == 128


@pytest.mark.parametrize("func,value", [(validate_percent, 101), (validate_timer_minutes, 481), (validate_turbo_seconds, 601), (validate_shutdown_delay_seconds, 9)])
def test_rejects_out_of_range_values(func, value: int) -> None:
    with pytest.raises(ValidationError):
        func(value)


def test_decode_telemetry() -> None:
    battery = decode_battery_info((1234).to_bytes(2, "big") + (-12).to_bytes(2, "big", signed=True) + (45678).to_bytes(4, "big"))
    assert battery == BatteryInfo(voltage_mv=1234, current_ma=-12, capacity_mwh=45678)

    power = decode_power_status((22000).to_bytes(4, "big") + (1500).to_bytes(2, "big", signed=True) + b"\x00\x00")
    assert power == PowerStatus(vbus_mv=22000, vbus_ma=1500, charge_status=0)

    invalid_power = decode_power_status((22000).to_bytes(4, "big") + b"\x7f\xff" + b"\x00\x01")
    assert invalid_power.vbus_ma is None

    motor = decode_motor_info((333).to_bytes(2, "big") + b"\x01" + b"\x00" + (2100).to_bytes(2, "big"))
    assert motor == MotorInfo(raw_current_ma=333, blocked=True, voltage_mv=2100)
