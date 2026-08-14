from typer.testing import CliRunner

import fan_ctrl.cli as cli
from fan_ctrl.device import FanDevice
from conftest import FakeTransport, default_store

runner = CliRunner()


def test_status_command_renders_snapshot(monkeypatch) -> None:
    device = FanDevice(FakeTransport(store=default_store()))

    async def fake_with_device(address, timeout, handler):
        return await handler(device)

    monkeypatch.setattr(cli, "_with_device", fake_with_device)
    result = runner.invoke(cli.app, ["status", "--address", "AA:BB"])
    assert result.exit_code == 0
    assert "power=" in result.stdout
    assert "battery voltage=" in result.stdout


def test_power_command_parses_arguments(monkeypatch) -> None:
    transport = FakeTransport(store=default_store())
    device = FanDevice(transport)

    async def fake_with_device(address, timeout, handler):
        return await handler(device)

    monkeypatch.setattr(cli, "_with_device", fake_with_device)
    result = runner.invoke(cli.app, ["power", "3", "--address", "AA:BB"])
    assert result.exit_code == 0
    assert "power set to 3" in result.stdout


def test_tui_command_launches_runner(monkeypatch) -> None:
    calls = []

    def fake_run_tui(*, address, timeout):
        calls.append((address, timeout))

    monkeypatch.setattr(cli, "run_tui", fake_run_tui)
    result = runner.invoke(cli.app, ["tui", "--address", "AA:BB", "--timeout", "3"])
    assert result.exit_code == 0
    assert calls == [("AA:BB", 3.0)]
