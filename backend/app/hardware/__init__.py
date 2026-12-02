"""Hardware abstraction interfaces reserved for future physical hardware integration."""

from .interfaces import (
    DeviceHealthStatus,
    HardwareCommandResult,
    IndicatorActuator,
    IndicatorColor,
    NormalizedSensorReading,
    ParkingSensorAdapter,
    VideoStreamProvider,
)

__all__ = [
    "DeviceHealthStatus",
    "HardwareCommandResult",
    "IndicatorActuator",
    "IndicatorColor",
    "NormalizedSensorReading",
    "ParkingSensorAdapter",
    "VideoStreamProvider",
]
