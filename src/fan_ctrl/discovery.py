from __future__ import annotations

from dataclasses import dataclass

from bleak import BleakScanner


@dataclass(frozen=True)
class DiscoveredDevice:
    name: str
    address: str
    rssi: int | None


async def scan_w96d(timeout: float = 5.0, *, name_prefix: str = "W96D") -> list[DiscoveredDevice]:
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    found: list[DiscoveredDevice] = []
    for device, advertisement in devices.values():
        name = device.name or advertisement.local_name or ""
        if name.startswith(name_prefix):
            found.append(DiscoveredDevice(name=name, address=device.address, rssi=advertisement.rssi))
    return found
