# Changelog

All notable changes to the SmartPark AI Smart Parking Management System will be documented in this file.

## [1.0.0] - 2026-12-02
### Added
- **Phase 4 — AI Computer Vision Service (`ai-service/`)**:
  - Implemented `YOLODetector` using pretrained `yolov8n.pt` (`car`, `motorcycle`, `bus`, `truck`).
  - Implemented `VehicleTracker` wrapping Ultralytics `BYTETracker` with moving vs stationary classification.
  - Implemented `OccupancyAnalyzer` with Sutherland-Hodgman polygon-to-bbox IoU, temporal hysteresis, departure confirmation, and uncertain state handling.
  - Implemented `ViolationEngine` covering all 6 violation types with temporal verification and deduplication.
  - Implemented `VideoSourceReader` (`uploaded_file`, `webcam`, `simulated`), `SimulatedVideoSource`, and `render_annotated_frame` JPEG/MJPEG streaming.
- **Phase 5 & 6 — Integration & Testing**:
  - Verified full live workflow across PostgreSQL 16, Backend `:8000`, AI Service `:8001`, WebSockets, and Vite Frontend `:5173`.
  - Fixed Windows IPv6 `localhost` vs `127.0.0.1` proxy latency in `frontend/vite.config.ts` and service configs.
- **Phase 7 — Deployment & Documentation**:
  - Added `backend/Dockerfile`, `ai-service/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, and `docker-compose.yml`.
  - Added startup/test scripts (`scripts/start_local.ps1`, `scripts/run_all_tests.ps1`, `scripts/generate_sample_video.py`, `scripts/seed_db.py`).
  - Completed `README.md`, `docs/ai-model.md`, and `docs/setup-guide.md`.

## [0.3.0] - 2026-12-02
### Added
- Built complete React + TypeScript + Vite + Tailwind CSS frontend (`frontend/src/`) and passed Vitest suite.

## [0.2.0] - 2026-12-02
### Added
- Implemented FastAPI backend (`backend/app/`) with 11 PostgreSQL ORM models, Alembic migration, JWT/RBAC, atomic reservations, security lifecycle, analytics, and WebSockets.

## [0.1.0] - 2026-12-02
### Added
- Initialized monorepo structure and shared JSON contracts.
