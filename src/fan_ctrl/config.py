from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

CONFIG_FILENAME = "config.json"
CONFIG_DIRNAME = "fan-ctrl"
CONFIG_ENV_VAR = "FAN_CTRL_CONFIG_DIR"


def _config_path() -> Path:
    override = os.environ.get(CONFIG_ENV_VAR)
    if override:
        return Path(override).expanduser() / CONFIG_FILENAME

    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config_home:
        return Path(xdg_config_home).expanduser() / CONFIG_DIRNAME / CONFIG_FILENAME

    return Path.home() / ".config" / CONFIG_DIRNAME / CONFIG_FILENAME


def load_last_address() -> str | None:
    path = _config_path()
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(data, dict):
        return None

    value = data.get("last_address")
    if not isinstance(value, str):
        return None

    value = value.strip()
    return value or None


def save_last_address(address: str) -> None:
    address = address.strip()
    if not address:
        return

    try:
        path = _config_path()
        path.parent.mkdir(parents=True, exist_ok=True)

        payload = json.dumps({"last_address": address}, indent=2, sort_keys=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
            tmp.write(payload)
            tmp.write("\n")
            tmp_path = Path(tmp.name)
        tmp_path.replace(path)
    except OSError:
        return


def clear_last_address() -> None:
    try:
        _config_path().unlink()
    except FileNotFoundError:
        pass
