from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from bleak import BleakClient

from .exceptions import DeviceCommError

NotifyCallback = Callable[[int, bytearray], None]


class BLETransport(Protocol):
    async def connect(self) -> None: ...

    async def disconnect(self) -> None: ...

    async def read_gatt_char(self, uuid: str) -> bytes: ...

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool = True) -> None: ...

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None: ...

    async def stop_notify(self, uuid: str) -> None: ...


class BleakTransport:
    def __init__(self, address: str, *, timeout: float = 10.0) -> None:
        self.address = address
        self.timeout = timeout
        self._client = BleakClient(address, timeout=timeout)

    async def connect(self) -> None:
        try:
            await self._client.connect()
        except Exception as exc:  # bleak raises backend-specific exceptions.
            raise DeviceCommError(f"failed to connect to {self.address}: {exc}") from exc

    async def disconnect(self) -> None:
        try:
            await self._client.disconnect()
        except Exception as exc:
            raise DeviceCommError(f"failed to disconnect from {self.address}: {exc}") from exc

    async def read_gatt_char(self, uuid: str) -> bytes:
        try:
            return bytes(await self._client.read_gatt_char(uuid))
        except Exception as exc:
            raise DeviceCommError(f"failed to read {uuid}: {exc}") from exc

    async def write_gatt_char(self, uuid: str, data: bytes, response: bool = True) -> None:
        try:
            await self._client.write_gatt_char(uuid, data, response=response)
        except Exception as exc:
            raise DeviceCommError(f"failed to write {uuid}: {exc}") from exc

    async def start_notify(self, uuid: str, callback: NotifyCallback) -> None:
        try:
            await self._client.start_notify(uuid, callback)  # type: ignore[arg-type]
        except Exception as exc:
            raise DeviceCommError(f"failed to start notify {uuid}: {exc}") from exc

    async def stop_notify(self, uuid: str) -> None:
        try:
            await self._client.stop_notify(uuid)
        except Exception as exc:
            raise DeviceCommError(f"failed to stop notify {uuid}: {exc}") from exc

    async def __aenter__(self) -> "BleakTransport":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.disconnect()
