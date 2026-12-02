# SmartPark AI — Complete Codebase & Runtime Explainer

This document explains **how the entire system runs end-to-end** and **what every file in the repository does and contributes**.

---

## Part 1: How the Code Runs (Runtime Execution Walkthrough)

### 1. System Startup Sequence
1. **PostgreSQL 16 (`:5432`)**: Hosts the `smart_parking` database with 11 application tables plus `alembic_version`.
2. **Backend API (`backend/app/main.py` on `:8000`)**:
   - Loads environment settings from `.env` via `backend/app/core/config.py`.
   - On startup (`lifespan`), ensures `backend/uploads` and `backend/evidence` exist, creates any missing tables, and runs `seed_initial_data()` (`backend/app/database/seed.py`) to idempotently populate 3 demo users (`admin`, `security`, `user`), 10 configurable parking bays (`A-01`..`A-05`, `B-01`..`B-04`, `R-01`), 6 violation rules, and a simulated test camera.
   - Mounts `/api/v1/*` REST routes, `/ws/live` WebSocket endpoint, and `/media/evidence` static evidence snapshots.
3. **AI Vision Service (`ai-service/app/main.py` on `:8001`)**:
   - Loads `ai-service/app/config.py` and initializes `YOLODetector` (`yolov8n.pt`).
   - Waits for start/stop commands from the Backend (`POST /api/v1/sessions/start` and `/stop`) and serves live annotated frames on `/api/v1/streams/{id}/annotated.jpg` and `/annotated.mjpeg`.
4. **Frontend SPA (`frontend/` on `:5173` dev or `:3000` Docker Nginx)**:
   - Vite dev server (`frontend/vite.config.ts`) or Nginx (`frontend/nginx.conf`) serves the React bundle and proxies `/api/*`, `/ws/*`, and `/media/*` to the Backend (`:8000`).

---

### 2. Authentication & Role-Based Access Control Flow
1. A user registers (`POST /api/v1/auth/register`) or logs in (`POST /api/v1/auth/login`).
2. `auth_service.py` hashes/verifies passwords using `bcrypt` (`security.py`) and signs an HS256 JWT containing `sub` (user ID) and `role` (`user`, `security`, or `admin`).
3. `AuthContext.tsx` stores the token in `localStorage` and Axios (`api.ts`) attaches `Authorization: Bearer <token>` to every request.
4. Backend `deps.py` (`get_current_user`, `require_roles`) enforces role boundaries on every protected endpoint, while `ProtectedRoute.tsx` enforces route access in the browser.

---

### 3. Concurrency-Safe Reservation Flow
1. On `ReservationsPage.tsx` or `LiveMapPage.tsx`, a user selects a bay, vehicle/plate, start time, and duration.
2. `POST /api/v1/reservations` calls `create_reservation()` in `backend/app/services/reservation_service.py`.
3. Inside a database transaction:
   - Acquires a row-level lock on the target `ParkingSlot` (`SELECT ... FOR UPDATE` on PostgreSQL).
   - Rejects restricted (`R-01`) or inactive/maintenance slots.
   - Checks for overlapping active reservations (`pending`, `confirmed`, `active`).
   - Inserts the `Reservation` row; PostgreSQL also enforces `uq_reservations_no_overlap` (`EXCLUDE USING gist`) as a database-level guarantee against simultaneous booking races.
4. Backend records a notification + audit log and broadcasts `reservation_created` over `/ws/live`.
5. Physical occupancy (`parking_slots.occupancy_status`) remains completely separate from reservation windows; `compute_display_state()` combines them dynamically into `available` (green), `occupied` (red), `reserved` (blue), `violation` (orange), or `uncertain` (grey).

---

### 4. Real-Time AI Computer Vision & WebSocket Pipeline
1. An Admin clicks **Start AI** in `AdminDashboardPage.tsx` (`POST /api/v1/video-sources/{id}/start`).
2. Backend creates an `AIProcessingSession` row and calls `POST http://127.0.0.1:8001/api/v1/sessions/start` with `X-AI-Service-Key`.
3. `ParkingPipelineWorker` (`ai-service/app/pipeline.py`) spawns a background thread executing:
   - **Context Sync**: Fetches active slot polygons, rules, and current reservation status from `GET /api/v1/internal/ai/context/{video_source_id}`.
   - **Frame Read**: `VideoSourceReader` (`source_manager.py`) reads frames from an uploaded `.mp4/.avi/.mov` file, local webcam, or `SimulatedVideoSource` (`simulator.py`, explicitly tagged `is_simulated=True`).
   - **Detection**: For real video/webcams, `YOLODetector` (`yolo_detector.py`) runs `yolov8n.pt` filtering COCO classes `car`, `motorcycle`, `bus`, and `truck`.
   - **Tracking**: `VehicleTracker` (`vehicle_tracker.py`) runs Ultralytics `BYTETracker` to assign persistent `track_id`s and measure centroid speed (`px/s`) so moving aisle traffic is distinguished from stationary parked vehicles (`is_stationary`).
   - **Occupancy Analysis**: `OccupancyAnalyzer` (`occupancy_analyzer.py`) clips each slot polygon against vehicle bounding boxes (Sutherland-Hodgman IoU) and applies temporal confirmation hysteresis (`OCCUPANCY_CONFIRM_FRAMES`, `DEPARTURE_CONFIRM_FRAMES`, plus `uncertain` confidence band).
   - **Violation Evaluation**: `ViolationEngine` (`violation_engine.py`) evaluates 6 rules (`restricted_zone_parking`, `unauthorized_parking`, `reservation_conflict`, `wrong_slot_parking`, `double_parking`, `outside_designated_space`) with temporal thresholds and deduplication cooldowns.
   - **Annotation & Push**: `annotator.py` renders polygons, boxes, track IDs, and alerts into JPEG bytes for live preview. State transitions and deduplicated violations (with base64 JPEG evidence) are sent to Backend `/api/v1/internal/ai/occupancy-event` and `/violation-event`.
4. Backend persists events to PostgreSQL, saves evidence JPEGs under `backend/evidence/violations/`, and broadcasts `slot_occupancy_updated`, `vehicle_detected`, and `violation_generated` over `/ws/live`.
5. `useWebSocket.ts` in the browser receives the events and refreshes the Live Map, Dashboard, Security Center, Admin feed, and Analytics charts in real time.

---

## Part 2: File-by-File Reference

### Root Configuration & Tracking Files
| File | Purpose & Contribution |
|---|---|
| `.env.example` | Template of all environment variables for PostgreSQL, JWT/API secrets, service URLs, AI thresholds, and Vite frontend URLs. |
| `.gitignore` | Excludes `.venv`, `node_modules`, `.env`, runtime uploads/evidence media, `.pt` model binaries, SQLite test DBs, and build caches. |
| `package.json` | Root npm convenience wrapper exposing `dev`, `dev:stack`, `build`, `test`, and `test:all`. |
| `docker-compose.yml` | Multi-container orchestration defining `postgres` (16-alpine), `backend` (:8000), `ai-service` (:8001), and `frontend` (:3000) with shared volumes and healthchecks. |
| `README.md` | Complete project overview, architecture summary, setup, startup, Docker, test commands, and troubleshooting guide. |
| `PROGRESS.md` | Permanent milestone tracker documenting phase completion, test results, known limitations, and file inventory. |
| `CHANGELOG.md` | Versioned release history of features and fixes across Phases 1–7. |
| `explainer.md` | This file — runtime walkthrough and complete file-by-file reference. |

---

### Backend (`backend/`)

#### Core, Config & Entrypoint
| File | Purpose & Contribution |
|---|---|
| `backend/Dockerfile` | Container image for FastAPI backend; runs `alembic upgrade head` and `uvicorn app.main:app` on port `8000`. |
| `backend/requirements.txt` | Python dependencies for FastAPI, SQLAlchemy, Alembic, PostgreSQL (`psycopg2-binary`), PyJWT, bcrypt, httpx, websockets, and pytest. |
| `backend/alembic.ini` | Alembic CLI configuration pointing to `backend/migrations/`. |
| `backend/app/__init__.py` | Marks `backend/app` as a Python package. |
| `backend/app/main.py` | FastAPI app factory (`create_app`), CORS + security/timing middleware registration, `/media/evidence` static mount, and startup DB seeding (`lifespan`). |
| `backend/app/core/__init__.py` | Core package marker. |
| `backend/app/core/config.py` | `Settings` (`pydantic-settings`) loading DB URL, JWT secret, AI shared key, CORS origins, and upload/evidence paths. |
| `backend/app/core/security.py` | Password hashing/verification (`bcrypt`), HS256 JWT creation/decoding, and `mask_sensitive_uri()` to strip RTSP/HTTP credentials from API responses. |
| `backend/app/core/rate_limit.py` | Thread-safe in-memory sliding-window rate limiter protecting `/auth/register` and `/auth/login` from brute-force bursts. |
| `backend/app/core/websocket_manager.py` | `WebSocketManager` managing connected `/ws/live` clients and role-filtered real-time JSON event broadcasts. |
| `backend/app/middleware/__init__.py` | Exports `SecurityAndTimingMiddleware`. |
| `backend/app/middleware/audit.py` | Adds `X-Process-Time-Ms` and `X-Content-Type-Options: nosniff` headers to every HTTP response. |

#### Database, Migrations & Future Hardware Boundary
| File | Purpose & Contribution |
|---|---|
| `backend/app/database/__init__.py` | Database package marker. |
| `backend/app/database/base.py` | SQLAlchemy `DeclarativeBase`, UTC `utc_now()`, and `TimestampMixin` (`created_at`, `updated_at`). |
| `backend/app/database/session.py` | `build_engine()` supporting PostgreSQL connection pooling and SQLite foreign-key pragmas for fallback unit tests, plus `SessionLocal` and `get_db()`. |
| `backend/app/database/seed.py` | `seed_initial_data()` creating default `admin`, `security`, `user` accounts, driver vehicle, 10 parking bays, 6 parking rules, and simulated camera source. |
| `backend/app/hardware/__init__.py` | Exports hardware abstraction types. |
| `backend/app/hardware/interfaces.py` | Abstract contracts (`VideoStreamProvider`, `ParkingSensorAdapter`, `IndicatorActuator`, `DeviceHealthStatus`) isolating future ESP32/sensor/LED/RTSP hardware from business logic. |
| `backend/migrations/env.py` | Alembic environment binding `DATABASE_URL` and all ORM metadata. |
| `backend/migrations/script.py.mako` | Alembic migration file template. |
| `backend/migrations/versions/0001_initial_schema.py` | Initial migration creating all 11 tables, indexes, check constraints, PostgreSQL `btree_gist` extension, and `uq_reservations_no_overlap`. |

#### ORM Models (`backend/app/models/`)
| File | Purpose & Contribution |
|---|---|
| `backend/app/models/__init__.py` | Imports and exports all 11 ORM models for SQLAlchemy/Alembic discovery. |
| `backend/app/models/user.py` | `User` table (`email`, `full_name`, `hashed_password`, `role`, `phone`, `is_active`). |
| `backend/app/models/vehicle.py` | `Vehicle` table (`user_id`, unique `license_plate`, `make`, `model`, `color`, `vehicle_type`, `is_primary`). |
| `backend/app/models/parking_slot.py` | `ParkingSlot` table (`slot_code`, `zone`, `slot_type`, `occupancy_status`, `violation_active`, `polygon_coords`, `map_rect`, `camera_id`, last detection fields). |
| `backend/app/models/reservation.py` | `Reservation` table (`user_id`, `slot_id`, `vehicle_id`, `vehicle_plate`, `start_time`, `end_time`, `status`, `notes`). |
| `backend/app/models/video_source.py` | `VideoSource` table (`name`, `source_type`, `source_uri`, `status`, `fps_target`, resolution, `is_simulated`, `config_json`). |
| `backend/app/models/ai_session.py` | `AIProcessingSession` table tracking model name, device, frame counts, detections, events emitted, latency, FPS, and heartbeats. |
| `backend/app/models/occupancy_event.py` | `OccupancyEvent` table logging every occupancy state transition, confidence, tracker ID, and `is_simulated` flag. |
| `backend/app/models/security_event.py` | `SecurityEvent` table storing violations, severity, workflow status, evidence URL, `dedup_key`, and acknowledgement/resolution details. |
| `backend/app/models/parking_rule.py` | `ParkingRule` table configuring per-rule enablement, confidence threshold, temporal seconds, grace period, and severity. |
| `backend/app/models/notification.py` | `Notification` table storing user-specific and role-broadcast alerts with read status. |
| `backend/app/models/audit_log.py` | `AuditLog` table recording security-relevant user, reservation, rule, slot, and incident actions. |

#### Pydantic Schemas (`backend/app/schemas/`)
| File | Purpose & Contribution |
|---|---|
| `backend/app/schemas/__init__.py` | Schemas package marker. |
| `backend/app/schemas/auth.py` | `UserRegisterRequest`, `UserLoginRequest`, `UserSummary`, and `TokenResponse`. |
| `backend/app/schemas/user.py` | `UserOut`, `UserAdminCreate`, and `UserAdminUpdate`. |
| `backend/app/schemas/vehicle.py` | `VehicleCreate` (auto-normalizes plate uppercase), `VehicleUpdate`, and `VehicleOut`. |
| `backend/app/schemas/parking_slot.py` | `ParkingSlotCreate`, `ParkingSlotUpdate`, `ParkingSlotOut` (with `display_state` & `ActiveReservationBadge`). |
| `backend/app/schemas/reservation.py` | `ReservationCreate` (validates vehicle or plate) and `ReservationOut`. |
| `backend/app/schemas/video_source.py` | `VideoSourceCreate`, `VideoSourceUpdate`, and `VideoSourceOut` (`source_uri_masked`). |
| `backend/app/schemas/occupancy_event.py` | `OccupancyEventOut`. |
| `backend/app/schemas/security_event.py` | `SecurityEventOut`, `SecurityActionRequest`, and `SecurityResolveRequest`. |
| `backend/app/schemas/parking_rule.py` | `ParkingRuleCreate`, `ParkingRuleUpdate`, and `ParkingRuleOut`. |
| `backend/app/schemas/notification.py` | `NotificationOut`. |
| `backend/app/schemas/analytics.py` | `AnalyticsOverview`, `HourlyUtilizationPoint`, `ViolationBreakdownPoint`, `OccupancyTrendPoint`, and `AISessionOut`. |
| `backend/app/schemas/ai.py` | Internal AI ingestion payloads: `AIOccupancyEventIn`, `AIViolationEventIn`, `AISessionHeartbeatIn`, and `AIContextResponse`. |

#### Domain Services (`backend/app/services/`)
| File | Purpose & Contribution |
|---|---|
| `backend/app/services/__init__.py` | Services package marker. |
| `backend/app/services/auth_service.py` | `register_user()` and `authenticate_user()` with duplicate checks, active status checks, and audit logging. |
| `backend/app/services/audit_service.py` | `record_audit_log()` helper writing structured `AuditLog` records. |
| `backend/app/services/notification_service.py` | `create_notification()` and `list_user_notifications()` filtering by `user_id` and `target_role`. |
| `backend/app/services/reservation_service.py` | `create_reservation()`, `cancel_reservation()`, `list_reservations()`, `sync_reservation_statuses()`, and `get_active_reservation_for_slot()`. |
| `backend/app/services/occupancy_service.py` | `compute_display_state()`, `serialize_slot()` (enforcing privacy of other drivers' plates), `list_slots_with_state()`, and `record_occupancy_event()`. |
| `backend/app/services/security_service.py` | `ingest_violation_event()` (2-min dedup + evidence JPEG saving), `acknowledge_security_event()`, `investigate_security_event()`, and `resolve_security_event()` (clears `slot.violation_active` when resolved). |
| `backend/app/services/video_source_service.py` | `create_video_source()`, `serialize_video_source()`, `start_video_source_processing()`, and `stop_video_source_processing()`. |
| `backend/app/services/analytics_service.py` | `build_analytics_overview()` aggregating capacity, occupancy %, reservations, duration, peak hour, hourly/7-day trends, and violation breakdown. |

#### API Dependencies & Routes (`backend/app/api/`)
| File | Purpose & Contribution |
|---|---|
| `backend/app/api/__init__.py` | API package marker. |
| `backend/app/api/deps.py` | `get_current_user()`, `require_roles()`, and `verify_ai_service_key()` FastAPI dependencies. |
| `backend/app/api/router.py` | Aggregates all 13 REST sub-routers under `/api/v1`. |
| `backend/app/api/routes/__init__.py` | Routes package marker. |
| `backend/app/api/routes/auth.py` | `/auth/register`, `/auth/login`, `/auth/me`. |
| `backend/app/api/routes/users.py` | Admin `/users` list, create, and update endpoints. |
| `backend/app/api/routes/vehicles.py` | User `/vehicles` CRUD endpoints. |
| `backend/app/api/routes/slots.py` | `/slots` list/detail and Admin create/update/delete endpoints (broadcasting map updates). |
| `backend/app/api/routes/reservations.py` | `/reservations` list, atomic create, and cancel endpoints (broadcasting reservation events). |
| `backend/app/api/routes/occupancy.py` | `/occupancy/events` historical transition queries (redacted for non-staff). |
| `backend/app/api/routes/security_events.py` | Security/Admin `/security-events` list, detail, acknowledge, investigate, and resolve endpoints. |
| `backend/app/api/routes/video_sources.py` | `/video-sources` CRUD, `.mp4/.avi/.mov/.mkv/.webm` upload, AI start/stop, sessions list, and authenticated `/annotated-frame` proxy. |
| `backend/app/api/routes/rules.py` | `/rules` list, create, and toggle/update endpoints. |
| `backend/app/api/routes/notifications.py` | `/notifications` list, mark-read, and mark-all-read endpoints. |
| `backend/app/api/routes/analytics.py` | `/analytics/overview`, `/analytics/ai-sessions`, and `/analytics/audit-logs`. |
| `backend/app/api/routes/health.py` | `/health` reporting PostgreSQL status, AI service status, active sessions, and WebSocket clients. |
| `backend/app/api/routes/ai_internal.py` | `X-AI-Service-Key` protected `/internal/ai/*` routes for context sync, occupancy/violation ingestion, and heartbeats. |
| `backend/app/api/routes/ws.py` | `/ws/live?token=<jwt>` authenticated WebSocket endpoint. |

#### Backend Tests & Runtime Media (`backend/tests/`, `backend/uploads/`, `backend/evidence/`)
| File | Purpose & Contribution |
|---|---|
| `backend/tests/conftest.py` | Pytest fixtures supporting PostgreSQL (`TEST_DATABASE_URL`) or SQLite fallback, seeding DB per test. |
| `backend/tests/test_auth_and_rbac.py` | Verifies registration, duplicate email `409`, login, `/me`, and `user`/`security`/`admin` RBAC guards. |
| `backend/tests/test_reservations_concurrency.py` | Verifies restricted bay rejection, overlap `409`, cancellation, and 4-thread concurrent booking race safety. |
| `backend/tests/test_occupancy_security_analytics.py` | Verifies AI ingestion, violation deduplication, security resolution lifecycle, RTSP credential masking, analytics, and `/ws/live` broadcasts. |
| `backend/uploads/*`, `backend/evidence/violations/*` | Runtime directories storing uploaded videos and captured violation JPEG evidence snapshots. |

---

### AI Computer Vision Service (`ai-service/`)
| File | Purpose & Contribution |
|---|---|
| `ai-service/Dockerfile` | Container image with OpenCV system libs (`libgl1`, `libglib2.0-0`), Python dependencies, and `uvicorn app.main:app` on `:8001`. |
| `ai-service/requirements.txt` | Python dependencies (`torch`, `torchvision`, `ultralytics`, `opencv-python`, `scipy`, `lap`, `fastapi`, `httpx`, `pytest`). |
| `ai-service/models/yolov8n.pt` | Pretrained Ultralytics YOLOv8-nano COCO weights (6.2 MB). |
| `ai-service/configs/default_slots.json` | Reference 1280x720 slot polygon layout used by sample generator and benchmark tests. |
| `ai-service/configs/rules.json` | Reference violation rule thresholds for standalone AI benchmarks. |
| `ai-service/app/__init__.py` | Package marker. |
| `ai-service/app/config.py` | `AISettings` loading backend URL, shared API key, YOLO path/thresholds, IoU/frame hysteresis, and GPU preference. |
| `ai-service/app/detection/__init__.py` | Exports `YOLODetector`, `Detection`, and `VEHICLE_CLASS_MAP`. |
| `ai-service/app/detection/yolo_detector.py` | `YOLODetector` loading `yolov8n.pt` on CUDA/CPU and returning filtered vehicle `Detection` objects (`car`, `motorcycle`, `bus`, `truck`). |
| `ai-service/app/tracking/__init__.py` | Exports `VehicleTracker` and `TrackState`. |
| `ai-service/app/tracking/vehicle_tracker.py` | `VehicleTracker` wrapping Ultralytics `BYTETracker` with a `_DetectionBatch` adapter and rolling centroid velocity (`is_stationary`). |
| `ai-service/app/occupancy/__init__.py` | Exports `OccupancyAnalyzer`, `SlotDefinition`, `SlotOccupancyDecision`, `bbox_polygon_iou`, and `point_in_polygon`. |
| `ai-service/app/occupancy/occupancy_analyzer.py` | Sutherland-Hodgman polygon-to-bbox IoU calculation and multi-frame hysteresis (`occupied`, `available`, `uncertain`). |
| `ai-service/app/violations/__init__.py` | Exports `ViolationEngine` and `ViolationCandidate`. |
| `ai-service/app/violations/violation_engine.py` | Evaluates all 6 violation types against slot types, spatial overlaps, stationary state, and backend reservations with temporal & cooldown dedup. |
| `ai-service/app/video/__init__.py` | Exports video reader, simulator, and annotation helpers. |
| `ai-service/app/video/simulator.py` | `SimulatedVideoSource` rendering 1280x720 animated lot scenes (moving transit car, parked car, restricted intruder, double-parked truck) with `SIMULATED` watermark. |
| `ai-service/app/video/source_manager.py` | `VideoSourceReader` opening `uploaded_file`, `webcam`, or `simulated` streams and raising `VideoSourceError` on failure/disconnect. |
| `ai-service/app/video/annotator.py` | `render_annotated_frame()` drawing polygons, ByteTrack IDs, parked/moving labels, violation banners, and JPEG/base64 encoders. |
| `ai-service/app/events/__init__.py` | Exports `BackendEventClient` and `EventLifecycleTracker`. |
| `ai-service/app/events/backend_client.py` | `BackendEventClient` sending authenticated context pulls, occupancy events, violation events, and heartbeats to Backend `:8000`. |
| `ai-service/app/events/lifecycle.py` | `EventLifecycleTracker` suppressing redundant unchanged occupancy events. |
| `ai-service/app/pipeline.py` | `ParkingPipelineWorker` running the threaded frame-by-frame CV pipeline and storing the latest annotated JPEG frame. |
| `ai-service/app/main.py` | AI service FastAPI app exposing `/health`, `/api/v1/sessions/start`, `/stop`, `/status`, `/annotated.jpg`, and `/annotated.mjpeg`. |
| `ai-service/tests/test_yolo_detection.py` | Verifies real `yolov8n.pt` detection on `bus.jpg` and zero false positives on empty pavement. |
| `ai-service/tests/test_tracking_and_occupancy.py` | Verifies ByteTrack stationary vs transit separation, temporal confirmation, departure, and `uncertain` classification. |
| `ai-service/tests/test_violation_engine_and_video.py` | Verifies all violation rules, alert deduplication, JPEG annotation rendering, and missing-file/bad-webcam errors. |
| `ai-service/tests/test_ai_benchmark.py` | Measures YOLO precision/recall/latency and full pipeline occupancy accuracy and false alert rate. |

---

### Frontend (`frontend/`)
| File | Purpose & Contribution |
|---|---|
| `frontend/Dockerfile` | Multi-stage Node 22 build + Nginx 1.27 static/proxy image. |
| `frontend/nginx.conf` | Serves SPA routes (`try_files`) and proxies `/api/`, `/media/`, and `/ws/` (WebSocket upgrade) to `backend:8000`. |
| `frontend/package.json`, `package-lock.json` | React 18, TypeScript, Vite, Tailwind, React Router, Axios, Lucide, Recharts, and Vitest dependencies/scripts. |
| `frontend/index.html` | Root HTML document mounting `#root`. |
| `frontend/vite.config.ts` | Vite dev server (`:5173`), IPv4 `127.0.0.1:8000` API/WS proxy, and Vitest jsdom config. |
| `frontend/tsconfig.json`, `tsconfig.tsbuildinfo` | Strict TypeScript compiler configuration and incremental build cache. |
| `frontend/tailwind.config.js`, `postcss.config.js` | Tailwind theme (`navy`, `brand` palette) and PostCSS plugins. |
| `frontend/src/vite-env.d.ts` | Vite `ImportMeta.env` TypeScript declarations. |
| `frontend/src/index.css` | Tailwind directives and `.card-surface` / `.status-pill` utility classes. |
| `frontend/src/main.tsx` | React root mount rendering `<App />`. |
| `frontend/src/App.tsx` | `AuthProvider`, `BrowserRouter`, and public/protected/role-guarded route table. |
| `frontend/src/types/index.ts` | TypeScript interfaces matching all backend REST and WebSocket schemas. |
| `frontend/src/services/api.ts` | Axios instance with automatic JWT bearer interceptor and `extractErrorMessage()`. |
| `frontend/src/context/AuthContext.tsx` | React context managing `user`, `token`, `login`, `register`, `logout`, and profile refresh. |
| `frontend/src/hooks/useWebSocket.ts` | Auto-reconnecting authenticated WebSocket hook with keepalive pings. |
| `frontend/src/utils/statusStyles.ts` | Canonical color/label mappings for `available`, `occupied`, `reserved`, `violation`, `uncertain`, and event formatting. |
| `frontend/src/components/common/ProtectedRoute.tsx` | Auth & role guard redirecting unauthenticated or unauthorized users. |
| `frontend/src/components/common/StatCard.tsx` | Reusable KPI summary card component. |
| `frontend/src/components/parking/ParkingMapCanvas.tsx` | Dynamic 2D SVG parking lot renderer driven by DB `map_rect` coordinates with interactive slot selection. |
| `frontend/src/layouts/DashboardLayout.tsx` | Responsive dark navy sidebar, mobile drawer, live WebSocket badge, role nav, and logout button. |
| `frontend/src/pages/LandingPage.tsx` | Public product landing page with capabilities, workflow steps, state legend, and auth links. |
| `frontend/src/pages/LoginPage.tsx` | Sign-in form with validation, API error handling, role redirect, and demo credential fillers. |
| `frontend/src/pages/RegisterPage.tsx` | Driver registration form with password confirmation validation. |
| `frontend/src/pages/DashboardPage.tsx` | Driver overview: availability KPIs, current reservation + cancel, vehicle CRUD, notifications, and history. |
| `frontend/src/pages/LiveMapPage.tsx` | Interactive 2D parking map with zone/state filters, slot inspector panel, and quick reserve button. |
| `frontend/src/pages/ReservationsPage.tsx` | Slot booking form, overlap error handling, and active/historical reservations table. |
| `frontend/src/pages/SecurityDashboardPage.tsx` | Security incident queue with status filters, evidence image preview, and Acknowledge/Investigate/Resolve actions. |
| `frontend/src/pages/AdminDashboardPage.tsx` | Tabbed admin console: Video/AI feed + annotated stream viewer, Slot/Polygon editor, Rules, Users, and Health/Audit logs. |
| `frontend/src/pages/AnalyticsPage.tsx` | Recharts visualizations (hourly utilization, 7-day trends, violation breakdown) and KPI cards. |
| `frontend/src/tests/setup.ts` | Vitest setup polyfilling `ResizeObserver`, `WebSocket`, and Node 26 `localStorage`. |
| `frontend/src/tests/App.test.tsx` | 5 Vitest tests covering 2D map selection, login errors, registration validation, dashboard stats, and reservation conflicts. |

---

### Shared Schemas, Docs, Scripts & Integration Tests
| File | Purpose & Contribution |
|---|---|
| `shared/schemas/parking_slot.json` | JSON Schema contract for `ParkingSlot` coordinates and states. |
| `shared/schemas/events.json` | JSON Schema contract for `occupancy_event` and `violation_event` payloads. |
| `shared/schemas/websocket_events.json` | JSON Schema contract for `/ws/live` event envelopes. |
| `docs/architecture.md` | High-level system architecture and data-flow boundaries. |
| `docs/database-schema.md` | Overview of all 11 PostgreSQL tables and concurrency constraints. |
| `docs/api-documentation.md` | REST, internal AI, and WebSocket endpoint reference. |
| `docs/ai-model.md` | Computer vision pipeline design, rules, and observed benchmark metrics. |
| `docs/setup-guide.md` | Step-by-step local setup, DB migration, seeding, and sample video instructions. |
| `docs/future-hardware-integration.md` | Specification for future IP/RTSP cameras, ESP32/ultrasonic sensors, LEDs, and barrier gates. |
| `scripts/seed_db.py` | Standalone CLI script to create tables and seed initial data. |
| `scripts/generate_sample_video.py` | Generates `scripts/sample_parking_lot.mp4` for video upload testing. |
| `scripts/sample_parking_lot.mp4` | Generated 15-second 1280x720 sample parking lot video clip. |
| `scripts/start_local.ps1` | Runs migrations/seeding and launches Backend (`:8000`), AI Service (`:8001`), and Frontend (`:5173`). |
| `scripts/run_all_tests.ps1` | Executes all 4 test suites (Backend, AI, Frontend Build + Vitest, Full-Stack E2E Integration). |
| `tests/integration/test_end_to_end.py` | Launches live Backend + AI Service against PostgreSQL 16 and verifies auth, reservations, AI processing, WebSockets, annotated frames, evidence images, incident resolution, video upload, and analytics. |
