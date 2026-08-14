from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fan_ctrl.protocol import (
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
)


@dataclass
class FakeTransport:
    store: dict[str, bytes] = field(default_factory=dict)
    write_history: list[tuple[str, bytes, bool]] = field(default_factory=list)
    fail_reads: dict[str, int] = field(default_factory=dict)
    fail_writes: dict[tuple[str, bool], int] = field(default_factory=dict)

    async def connect(self) -> None:
        return None

    async def disconnect(self) -> None:
        return None

    async def read_gatt_char(self, uuid: str) -> bytes:
        remaining = self.fail_reads.get(uuid, 0)
        if remaining > 0:
            self.fail_reads[uuid] = remaining - 1
            raise RuntimeError(f"read failed for {uuid}")
        return self.store[uuid]

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool = True) -> None:
        remaining = self.fail_writes.get((uuid, response), 0)
        if remaining > 0:
            self.fail_writes[(uuid, response)] = remaining - 1
            raise RuntimeError(f"write failed for {uuid}")
        self.store[uuid] = bytes(data)
        self.write_history.append((uuid, bytes(data), response))

    async def start_notify(self, uuid: str, callback: Any) -> None:
        return None

    async def stop_notify(self, uuid: str) -> None:
        return None


def default_store() -> dict[str, bytes]:
    return {
        CHAR_TIMER: b"\x00\x00",
        CHAR_SHUTDOWN_DELAY: b"\x00\x00",
        CHAR_TURBO_REMAINING: b"\x00\x00",
        CHAR_BATTERY_INFO: (1234).to_bytes(2, "big") + (-12).to_bytes(2, "big", signed=True) + (45678).to_bytes(4, "big"),
        CHAR_POWER_STATUS: (22000).to_bytes(4, "big") + (1500).to_bytes(2, "big", signed=True) + b"\x00\x00",
        CHAR_MOTOR_INFO: (333).to_bytes(2, "big") + b"\x01" + b"\x00" + (2100).to_bytes(2, "big"),
        CHAR_BLE_SN_CONTROL: b"BLE_SN=1,",
        CHAR_NATURE_WIND_CURVE: bytes([10] * 128),
        CHAR_SPEED_CALIB: bytes([10, 35, 70, 100]),
        CHAR_GEAR_DOWN_MODE: b"\x00",
        CHAR_LIGHT_CONTROL: b"\x01",
        CHAR_TURBO_MODE: b"\x00",
        CHAR_NATURE_WIND: b"\x00",
        CHAR_POWER: b"\x00",
        CHAR_FAN_SPEED: b"\x00",
        CHAR_TURBO_TIME: b"\x00\x00",
    }
