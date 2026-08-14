from fan_ctrl.config import clear_last_address, load_last_address, save_last_address


def test_missing_config_returns_none(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))

    assert load_last_address() is None


def test_save_and_load_last_address(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))

    save_last_address("AA:BB")

    assert load_last_address() == "AA:BB"


def test_save_overwrites_last_address(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))

    save_last_address("AA:BB")
    save_last_address("CC:DD")

    assert load_last_address() == "CC:DD"


def test_invalid_json_returns_none(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))
    (tmp_path / "config.json").write_text("not json", encoding="utf-8")

    assert load_last_address() is None


def test_clear_last_address(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("FAN_CTRL_CONFIG_DIR", str(tmp_path))
    save_last_address("AA:BB")

    clear_last_address()

    assert load_last_address() is None
