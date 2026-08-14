from __future__ import annotations

from .config import load_last_address, save_last_address
from .discovery import scan_w96d
from .device import FanDevice
from .exceptions import FanCtrlError
from .transport import BleakTransport


async def connect_device(address: str, timeout: float) -> tuple[FanDevice, str]:
    transport = BleakTransport(address, timeout=timeout)
    device = FanDevice(transport)
    await device.connect()
    save_last_address(address)
    return device, address


async def connect_with_fallback(address: str | None, timeout: float) -> tuple[FanDevice, str]:
    if address is not None:
        return await connect_device(address, timeout)

    saved_address = load_last_address()
    if saved_address:
        try:
            return await connect_device(saved_address, timeout)
        except Exception:
            pass

    devices = await scan_w96d(timeout=timeout)
    if not devices:
        raise FanCtrlError("no W96D device found")
    return await connect_device(devices[0].address, timeout)
