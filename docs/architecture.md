# System Architecture

## Overview
SmartPark AI uses a modular three-service architecture backed by PostgreSQL:

1. **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS single-page application communicating with the backend via REST (`/api/v1/*`) and real-time WebSockets (`/ws/live`).
2. **Backend (`backend/`)**: FastAPI service owning PostgreSQL persistence, Alembic migrations, JWT authentication, role-based access control (`user`, `security`, `admin`), atomic slot reservation locking, analytics aggregation, audit logging, and WebSocket event fan-out.
3. **AI Service (`ai-service/`)**: Python computer vision service running OpenCV, PyTorch, Ultralytics YOLO, and ByteTrack tracking. Evaluates configurable slot polygons, temporal occupancy stability, and rule-based parking violations, then emits verified events to the backend internal API.

## Real-Time Data Flow

```
Video Input (Uploaded File / Webcam / Simulation)
  │
  ▼
AI Service: Frame Extraction ─► YOLO Vehicle Detection ─► ByteTrack Tracking
  │
  ▼
Slot Polygon Association ─► Temporal Occupancy Confirmation ─► Rule & Reservation Check
  │                                                               │
  │  POST /api/v1/internal/ai/occupancy-event                     │
  │  POST /api/v1/internal/ai/violation-event                     │
  ▼                                                               ▼
Backend FastAPI Service ──► PostgreSQL Transaction + Audit ──► WebSocket Broadcast (/ws/live)
                                                                  │
                                                                  ▼
                                                       Frontend Live Map / Security / Analytics
```

## Design Boundaries
- **Reservation State vs Physical Occupancy**: Stored independently in `reservations` and `parking_slots.occupancy_status`, combined dynamically into `display_state` (`available`, `occupied`, `reserved`, `violation`, `uncertain`).
- **Concurrency Safety**: Slot reservations lock the target `parking_slots` row (`SELECT ... FOR UPDATE`) and enforce a PostgreSQL `EXCLUDE USING gist` constraint over `[start_time, end_time)` for active reservation statuses.
- **Simulation Transparency**: Simulated video streams explicitly carry `is_simulated=true` end-to-end across AI events, database records, and UI badges so synthetic test runs are never mistaken for live physical cameras.
