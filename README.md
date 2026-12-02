# SmartPark AI — Intelligent Smart Parking Management Platform

An end-to-end AI-powered Smart Parking Management System combining **Ultralytics YOLOv8 + ByteTrack computer vision**, a **FastAPI + PostgreSQL** backend with concurrency-safe slot reservations and real-time **WebSockets**, and a responsive **React + TypeScript + Tailwind CSS** operations dashboard.

> **Hardware Scope Note**: Physical hardware drivers (ESP32 firmware, GPIO controls, physical LED relays, gate barriers, and ultrasonic sensors) are intentionally deferred in this phase. Clean hardware-abstraction interfaces are implemented in [`backend/app/hardware/interfaces.py`](backend/app/hardware/interfaces.py) and documented in [`docs/future-hardware-integration.md`](docs/future-hardware-integration.md). Current video modes support **uploaded video files**, **local webcams**, and an explicitly labeled **simulation mode**.

---

## Main Features

- **AI Vehicle Detection & Tracking**: Pretrained Ultralytics `yolov8n.pt` detecting cars, motorcycles, buses, and trucks coupled with persistent **ByteTrack** IDs distinguishing pass-through traffic from stationary parked vehicles.
- **Configurable Slot Polygons & Temporal Occupancy**: Admin-configurable normalized camera polygons and 2D map coordinates with multi-frame confirmation hysteresis, departure confirmation, and `uncertain` state classification.
- **Rule-Based Violation Detection**: Detects `unauthorized_parking`, `wrong_slot_parking`, `double_parking`, `restricted_zone_parking`, `outside_designated_space`, and `reservation_conflict` using live backend reservation checks, temporal thresholds, event deduplication, and annotated evidence snapshots.
- **Concurrency-Safe Reservation System**: Separates physical occupancy from reservation state and protects against simultaneous booking races via PostgreSQL `SELECT ... FOR UPDATE` row locking and `EXCLUDE USING gist` temporal overlap constraints.
- **Role-Based Web Platform**:
  - **Driver (`user`)**: Dashboard, Live Interactive 2D Parking Map (Green/Red/Blue/Orange/Grey), Vehicle Registry, Atomic Reservations, Notifications, and History.
  - **Security (`security`)**: Security Operations Center with AI confidence, evidence image viewer, Acknowledge / Investigate / Resolve workflow with resolution notes.
  - **Administrator (`admin`)**: Video Source & Upload Manager, Live Annotated AI Stream Viewer, Slot & Polygon Editor, Parking Rule Configuration, User Management, System Health Monitor, Audit Logs, and Recharts Analytics.
- **Real-Time WebSocket Synchronization**: Broadcasts `slot_occupancy_updated`, `reservation_created`, `reservation_cancelled`, `reservation_expired`, `vehicle_detected`, `violation_generated`, `security_alert_acknowledged`, `security_alert_resolved`, `ai_service_status_changed`, and `video_source_disconnected`.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Lucide React, Recharts, WebSockets |
| **Backend** | Python, FastAPI, SQLAlchemy 2, Pydantic v2, PostgreSQL 16, Alembic, PyJWT, bcrypt |
| **AI / Vision** | Python, OpenCV, PyTorch, Ultralytics YOLOv8, Ultralytics ByteTrack |
| **Testing & Infra** | Pytest, Vitest, Testing Library, Docker, Docker Compose, Nginx |

---

## Architecture

```
Video Input (Uploaded MP4 / Webcam / Labeled Simulation)
   │
   ▼
AI Service (:8001) ─► YOLOv8n ─► ByteTrack ─► Polygon Occupancy ─► Violation Rules
   │                                                                     │
   └────────────── POST /api/v1/internal/ai/* (X-AI-Service-Key) ────────┘
                                  │
                                  ▼
Backend API (:8000) ◄───► PostgreSQL 16 (11 Tables + Alembic + GIST Lock)
   │
   ├── REST (/api/v1/*) & Auth (/ws/live) ──► Frontend SPA (:5173 / :3000)
```

For detailed diagrams and contracts, see [`docs/architecture.md`](docs/architecture.md), [`docs/database-schema.md`](docs/database-schema.md), [`docs/api-documentation.md`](docs/api-documentation.md), and [`docs/ai-model.md`](docs/ai-model.md).

---

## Repository Structure

```
.
├── frontend/                   # React + TypeScript + Vite SPA & Vitest suite
│   ├── src/
│   │   ├── components/         # Reusable UI, ProtectedRoute, ParkingMapCanvas
│   │   ├── context/            # AuthContext (JWT session & RBAC)
│   │   ├── hooks/              # Real-time WebSocket hook
│   │   ├── layouts/            # Responsive navy sidebar + workspace shell
│   │   ├── pages/              # Landing, Auth, Dashboard, Map, Reservations, Security, Admin, Analytics
│   │   ├── services/           # Axios client & API helpers
│   │   ├── types/              # Shared TypeScript interfaces
│   │   ├── utils/              # Canonical state colors & formatters
│   │   └── tests/              # Vitest component & integration tests
│   ├── Dockerfile
│   └── nginx.conf
├── backend/                    # FastAPI REST & WebSocket server
│   ├── app/
│   │   ├── api/routes/         # Auth, Users, Vehicles, Slots, Reservations, Security, Video, Analytics, WS
│   │   ├── core/               # Config, bcrypt/JWT security, rate limiter, WS manager
│   │   ├── database/           # SQLAlchemy base, engine/session, idempotent seed
│   │   ├── hardware/           # Abstract interfaces reserved for future hardware
│   │   ├── middleware/         # Request timing & security headers
│   │   ├── models/             # 11 PostgreSQL ORM models
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   └── services/           # Domain business logic
│   ├── migrations/             # Alembic migrations (0001_initial_schema)
│   ├── tests/                  # Pytest backend & concurrency test suite
│   └── Dockerfile
├── ai-service/                 # Computer Vision & Violation Engine service
│   ├── app/
│   │   ├── detection/          # YOLOv8 vehicle detector
│   │   ├── tracking/           # ByteTrack + moving vs stationary classifier
│   │   ├── occupancy/          # Sutherland-Hodgman polygon IoU & temporal hysteresis
│   │   ├── violations/         # Rule engine & deduplication timers
│   │   ├── video/              # File/webcam reader, simulator, annotated renderer
│   │   ├── events/             # Backend HTTP ingestion client
│   │   ├── pipeline.py         # Threaded AI pipeline session worker
│   │   └── main.py             # FastAPI AI control & MJPEG/JPEG stream API
│   ├── configs/                # Default slot polygons & rules JSON
│   ├── models/                 # Pretrained yolov8n.pt weights location
│   ├── tests/                  # Pytest AI unit & benchmark tests
│   └── Dockerfile
├── shared/schemas/             # JSON schemas for slots, events, and WebSocket payloads
├── docs/                       # Architecture, DB, API, AI, Setup, Future Hardware docs
├── scripts/                    # DB seed, sample video generator, local & test runners
├── tests/integration/          # Full-stack live E2E integration tests
├── docker-compose.yml
├── .env.example
├── PROGRESS.md
└── CHANGELOG.md
```

---

## Prerequisites & Installation

1. **Prerequisites**: Python 3.12+, Node.js 20+, PostgreSQL 16 (or Docker + Docker Compose).
2. **Environment Configuration**:
   ```bash
   cp .env.example .env
   ```
3. **Python Virtual Environment** (Backend + AI Service):
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   pip install -r backend/requirements.txt -r ai-service/requirements.txt
   ```
4. **Frontend Dependencies**:
   ```bash
   cd frontend
   npm install
   cd ..
   ```

---

## Database Setup

Ensure PostgreSQL 16 is running and database `smart_parking` exists for user `smartpark`:
```bash
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
cd ..
.\.venv\Scripts\python.exe scripts/seed_db.py
```

---

## Starting the Application (Local Development)

Run each service in a separate terminal (or execute `.\scripts\start_local.ps1`):

1. **Backend Startup (`http://localhost:8000`)**:
   ```bash
   cd backend
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. **AI Service Startup (`http://localhost:8001`)**:
   ```bash
   cd ai-service
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8001
   ```
   *(Pretrained `yolov8n.pt` downloads automatically into `ai-service/models/` on first startup if missing.)*
3. **Frontend Startup (`http://localhost:5173`)**:
   ```bash
   cd frontend
   npm run dev
   ```
   *(You can also run `npm run dev` from the repository root for the frontend, or `npm run dev:stack` / `.\scripts\start_local.ps1` to launch Backend, AI Service, and Frontend together.)*

---

## Docker Startup

Build and run PostgreSQL, Backend (auto-runs Alembic migrations + seeding), AI Service, and Frontend Nginx together:
```bash
cp .env.example .env
docker compose up --build -d
```
Access the web platform at `http://localhost:3000` (API docs at `http://localhost:8000/docs`).

---

## Test Commands

Run the full test suite (`scripts/run_all_tests.ps1`), or execute each layer individually:

- **Backend Unit, Concurrency & WebSocket Tests**:
  ```bash
  # Optional PostgreSQL test DB (defaults to SQLite if omitted):
  $env:TEST_DATABASE_URL="postgresql+psycopg2://smartpark:smartpark_dev_password@localhost:5432/smart_parking_test"
  .\.venv\Scripts\python.exe -m pytest backend/tests -v
  ```
- **AI Detection, Tracking, Violation & Benchmark Tests**:
  ```bash
  .\.venv\Scripts\python.exe -m pytest ai-service/tests -v -s
  ```
- **Frontend Build & Vitest Suite**:
  ```bash
  cd frontend
  npm run build
  npm test
  ```
- **Full-Stack End-to-End Integration Test (Live Backend + AI + PostgreSQL + WebSocket)**:
  ```bash
  .\.venv\Scripts\python.exe -m pytest tests/integration/test_end_to_end.py -v -s
  ```

---

## Troubleshooting

- **PostgreSQL Connection Refused**: Ensure PostgreSQL is listening on `POSTGRES_PORT` (`5432`) and `DATABASE_URL` in `.env` matches your database user/password.
- **`alembic` `btree_gist` Error**: Ensure your PostgreSQL user has extension creation privileges or run `CREATE EXTENSION IF NOT EXISTS btree_gist;` as a superuser on the target database.
- **YOLO Weights Download Failure (Offline Environment)**: Manually place `yolov8n.pt` inside `ai-service/models/yolov8n.pt` and set `YOLO_MODEL_PATH=./ai-service/models/yolov8n.pt`.
- **Annotated Frame Shows Not Available**: Start the video source in **Admin Console -> Video & AI Feeds** first; frames populate within ~1 second of session startup.
- **Simulated vs Real Detections**: Sources created with `source_type="simulated"` always set `is_simulated=true` and display `[SIMULATED]` badges in the UI and evidence logs.
#   A I - S m a r t - P a r k i n g -  
 