# Future Hardware Integration Guide

> **Scope Notice**: Physical hardware integration (ESP32 firmware, GPIO controls, physical LED drivers, gate relays, and ultrasonic/ToF parking sensors) is **intentionally excluded** from the current software release. This document specifies the clean hardware abstraction boundaries implemented in [`backend/app/hardware/interfaces.py`](../backend/app/hardware/interfaces.py) so physical devices can be integrated later without altering reservation or parking business logic.

---

## 1. Architectural Separation Principle

Core business logic (`ReservationService`, `OccupancyService`, `SecurityService`) never communicates directly with hardware protocols, serial ports, GPIO pins, or vendor SDKs. Instead:

```
Physical Hardware / Drivers (Future)
   │
   ├── IP / RTSP / USB Cameras  ──► VideoSourceProvider interface ──► AI Service Frame Pipeline
   ├── Ultrasonic / LoRa / ESP32 ──► SensorReadingIngest schema  ──► POST /api/v1/hardware/sensor-reading (Future)
   └── LED Signboards / Gates    ──► IndicatorController interface ◄── Domain Events (Slot/Reservation Updates)
```

All current sources (`uploaded_file`, `webcam`, `simulated`) and future sources (`rtsp_camera`, `ip_camera`, `esp32_sensor`) map into normalized domain events.

---

## 2. Required Software Interfaces

Defined in [`backend/app/hardware/interfaces.py`](../backend/app/hardware/interfaces.py):

1. **`VideoStreamProvider` (Abstract Base Class)**
   - `connect(source_config: VideoSourceConfig) -> bool`
   - `read_frame() -> Optional[FramePacket]`
   - `health_check() -> DeviceHealthStatus`
   - `disconnect() -> None`
   - *Where cameras connect*: `ai-service/app/video/source_manager.py` resolves `source_type` via a factory. Future `RTSPStreamProvider`, `ONVIFCameraProvider`, or `GStreamerProvider` classes drop into that factory without modifying detection, tracking, occupancy, or violation modules.

2. **`ParkingSensorAdapter` (Abstract Base Class)**
   - `parse_payload(raw_payload: dict) -> NormalizedSensorReading`
   - `health_check() -> DeviceHealthStatus`
   - *How sensor readings enter the backend*: An MQTT broker or HTTPS webhook bridge validates device API keys/mTLS certificates, converts hardware telemetry (`distance_cm`, `magnetometer_delta`, `battery_mv`) into a `NormalizedSensorReading(slot_id, is_occupied, confidence, source="hardware_sensor")`, and submits it to `OccupancyService` alongside AI camera observations for multi-sensor fusion.

3. **`IndicatorActuator` (Abstract Base Class)**
   - `set_slot_indicator(slot_code: str, color: IndicatorColor, blink: bool = False) -> CommandResult`
   - `trigger_gate(gate_id: str, action: Literal["open", "close"], reason: str) -> CommandResult`
   - `health_check() -> DeviceHealthStatus`
   - *How indicator commands are issued*: Domain events (`slot_occupancy_updated`, `reservation_created`, `violation_generated`) publish to an async event dispatcher. Future hardware workers subscribe to those events and translate display states (`available -> GREEN`, `occupied -> RED`, `reserved -> BLUE`, `violation -> AMBER_BLINK`) into MQTT/CoAP commands to ESP32 controllers.

4. **`DeviceHealthReporter`**
   - Standardized telemetry schema (`device_id`, `device_type`, `online`, `firmware_version`, `rssi_dbm`, `last_heartbeat_at`, `error_code`) stored independently of core slot/reservation state.

---

## 3. Expected Communication Protocols

| Subsystem | Recommended Protocol | Transport & Auth | Notes |
|---|---|---|---|
| **IP / PoE Cameras** | RTSP over TCP / ONVIF | H.264/H.265, Digest Auth + TLS VPN | Credentials stored encrypted/env-referenced; **never** exposed in frontend responses |
| **USB Cameras** | V4L2 (Linux) / DirectShow (Windows) | Local bus | Mapped into `VideoSource` with `source_type="webcam"` |
| **ESP32 Slot Nodes** | MQTT v5 over TLS (port 8883) or HTTPS REST | Per-device JWT / mTLS client cert | Low-power deep-sleep wake on ultrasonic/ToF delta |
| **Overhead RGB LEDs** | MQTT command topic (`parking/{zone}/{slot}/led/set`) | QoS 1 retained state | Reconciled periodically against backend slot display state |
| **Entry/Exit Barrier Gates** | Modbus TCP / MQTT / Dry-contact relay via isolated PLC | Local isolated VLAN | Requires fail-safe manual override and safety loop interlock |

---

## 4. Security & Isolation Requirements for Future Hardware

- **No raw RTSP credentials in API responses**: `VideoSourceOut` returns masked URIs (`rtsp://***@10.0.1.25:554/stream1`) to all frontend clients.
- **Network Segmentation**: Cameras and ESP32 nodes must sit on an isolated IoT VLAN unable to reach the PostgreSQL database directly; all telemetry passes through authenticated gateway endpoints.
- **Multi-Source Reconciliation**: Camera AI observations and physical sensor readings carry `source_kind` and `confidence`. Reservation authorization **always** remains authoritative in the backend database (`ReservationService`), never on edge hardware.

---

## 5. Hardware Specifications Needed for Deployment

- **Edge Cameras**: 1080p–4K @ 15–30 FPS, PoE (802.3af), wide dynamic range (WDR ≥ 120 dB) for garage lighting transitions, IR night vision, static mount with fixed field-of-view (required for static polygon slot mapping).
- **AI Inference Node**: NVIDIA GPU (≥ 8 GB VRAM, CUDA-capable) or Jetson Orin NX/AGX for simultaneous multi-stream YOLO + ByteTrack inference at ≥ 5–10 FPS per camera stream.
- **ESP32 Nodes (Optional Sensor/LED Layer)**: ESP32-S3 or ESP32-C6 with PoE or 12V/5V regulated power rail, VL53L1X Time-of-Flight or JSN-SR04T waterproof ultrasonic sensor, WS2812B/industrial RGB indicator bar, hardware watchdog timer.
