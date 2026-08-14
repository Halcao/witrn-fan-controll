class FanCtrlError(Exception):
    """Base exception for fan-ctrl errors."""


class ValidationError(FanCtrlError, ValueError):
    """Raised when a command argument is outside the fan protocol range."""


class DeviceCommError(FanCtrlError):
    """Raised when BLE communication fails."""


class DeviceTimeoutError(DeviceCommError):
    """Raised when BLE communication times out."""
