"""Clean abstraction boundaries for future camera, sensor, and LED/gate hardware.

Physical hardware drivers (ESP32, GPIO, physical LEDs, ultrasonic sensors, RTSP cameras)
are intentionally NOT implemented in this phase. Future adapters should implement these
abstract interfaces and submit normalized readings into backend domain services.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional


class IndicatorColor(str, Enum):
    GREEN = "green"
    RED = "red"
    BLUE = "blue"
    AMBER = "amber"
    OFF = "off"


@dataclass(frozen=True)
class DeviceHealthStatus:
    device_id: str
    device_type: Literal["ip_camera", "rtsp_camera", "usb_camera", "esp32_node", "sensor", "led_controller"]
    online: bool
    last_heartbeat_at: datetime
    firmware_version: Optional[str] = None
    error_code: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedSensorReading:
    device_id: str
    slot_code: str
    is_occupied: bool
    confidence: float
    measured_at: datetime
    raw_distance_cm: Optional[float] = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class HardwareCommandResult:
    accepted: bool
    device_id: str
    message: str
    issued_at: datetime


class VideoStreamProvider(ABC):
    """Contract for future IP, RTSP, and USB camera providers."""

    @abstractmethod
    def connect(self, uri_or_device: str, options: Optional[dict[str, Any]] = None) -> bool:
        """Open connection to the video stream without leaking credentials."""

    @abstractmethod
    def read_frame(self) -> Optional[Any]:
        """Return next decoded frame or None if stream ended/unavailable."""

    @abstractmethod
    def health_check(self) -> DeviceHealthStatus:
        """Report current stream connectivity and diagnostics."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release underlying capture resources cleanly."""


class ParkingSensorAdapter(ABC):
    """Contract for future ESP32 / ultrasonic / ToF / geomagnetic parking sensors."""

    @abstractmethod
    def parse_telemetry(self, raw_payload: dict[str, Any]) -> NormalizedSensorReading:
        """Convert vendor/device telemetry payload into a normalized slot occupancy reading."""

    @abstractmethod
    def health_check(self) -> DeviceHealthStatus:
        """Report sensor battery, RSSI, and operational status."""


class IndicatorActuator(ABC):
    """Contract for future overhead LED status lights and barrier gate controllers."""

    @abstractmethod
    def set_slot_indicator(
        self, slot_code: str, color: IndicatorColor, blink: bool = False
    ) -> HardwareCommandResult:
        """Update physical slot indicator state based on domain slot display state."""

    @abstractmethod
    def trigger_gate(
        self, gate_id: str, action: Literal["open", "close"], reason: str
    ) -> HardwareCommandResult:
        """Issue an authorized barrier gate actuation command."""

    @abstractmethod
    def health_check(self) -> DeviceHealthStatus:
        """Report actuator connectivity and relay status."""
