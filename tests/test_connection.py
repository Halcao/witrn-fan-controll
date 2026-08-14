import pytest

import fan_ctrl.connection as connection
from conftest import FakeTransport, default_store


class FakeBleakTransport(FakeTransport):
    connected_addresses: list[str] = []
    fail_addresses: set[str] = set()

    def __init__(self, address: str, timeout: float = 10.0) -> None:
        super().__init__(store=default_store())
        self.address = address
        self.timeout = timeout

    async def connect(self) -> None:
        if self.address in self.fail_addresses:
            raise RuntimeError("connect failed")
        self.connected = True
        self.connected_addresses.append(self.address)


@pytest.fixture(autouse=True)
def fake_bleak(monkeypatch, tmp_path):
    FakeBleakTransport.connected_addresses = []
    FakeBleakTransport.fail_addresses = set()
    monkeypatch.setattr(connection, "BleakTransport", FakeBleakTransport)
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))


@pytest.mark.asyncio
async def test_explicit_address_connects_and_saves() -> None:
    device, address = await connection.connect_with_fallback("AA:BB", 1.0)

    assert address == "AA:BB"
    assert device.transport.address == "AA:BB"
    assert connection.load_last_address() == "AA:BB"


@pytest.mark.asyncio
async def test_saved_address_is_used_before_scan(monkeypatch) -> None:
    connection.save_last_address("AA:BB")

    async def fail_scan(timeout):
        raise AssertionError("scan should not run")

    monkeypatch.setattr(connection, "scan_w96d", fail_scan)

    _device, address = await connection.connect_with_fallback(None, 1.0)

    assert address == "AA:BB"
    assert FakeBleakTransport.connected_addresses == ["AA:BB"]


@pytest.mark.asyncio
async def test_saved_address_failure_falls_back_to_scan(monkeypatch) -> None:
    connection.save_last_address("AA:BB")
    FakeBleakTransport.fail_addresses = {"AA:BB"}

    class Device:
        address = "CC:DD"

    async def fake_scan(timeout):
        return [Device()]

    monkeypatch.setattr(connection, "scan_w96d", fake_scan)

    _device, address = await connection.connect_with_fallback(None, 1.0)

    assert address == "CC:DD"
    assert FakeBleakTransport.connected_addresses == ["CC:DD"]
    assert connection.load_last_address() == "CC:DD"


@pytest.mark.asyncio
async def test_no_saved_address_falls_back_to_scan(monkeypatch) -> None:
    class Device:
        address = "CC:DD"

    async def fake_scan(timeout):
        return [Device()]

    monkeypatch.setattr(connection, "scan_w96d", fake_scan)

    _device, address = await connection.connect_with_fallback(None, 1.0)

    assert address == "CC:DD"
    assert connection.load_last_address() == "CC:DD"
