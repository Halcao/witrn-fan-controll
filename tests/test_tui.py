import pytest

from fan_ctrl.tui import FanControlApp


@pytest.mark.asyncio
async def test_tui_composes_snapshot_and_controls(monkeypatch) -> None:
    async def skip_connection(self) -> None:
        return

    monkeypatch.setattr(FanControlApp, "on_mount", skip_connection)
    app = FanControlApp(address=None)

    async with app.run_test():
        assert app.query_one("#snapshot") is not None
        assert app.query_one("#speed-input") is not None
        assert app.query_one("#timer-input") is not None
        assert app.query_one("#power-4") is not None
        assert app.query_one("#toggle-nature") is not None
        assert app.query_one("#gear-drop") is not None
