# REST & WebSocket API Documentation

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/docs`).

## Authentication
- `POST /api/v1/auth/register` — Register a `user` account and receive a JWT bearer token.
- `POST /api/v1/auth/login` — Authenticate and receive a JWT bearer token.
- `GET /api/v1/auth/me` — Return the authenticated user profile.

## Vehicles & Parking Slots
- `GET /api/v1/vehicles`, `POST /api/v1/vehicles`, `PATCH /api/v1/vehicles/{id}`, `DELETE /api/v1/vehicles/{id}` — Manage user's vehicles.
- `GET /api/v1/slots` — List all slots with live `display_state` (`available`, `occupied`, `reserved`, `violation`, `uncertain`) and authorized reservation visibility.
- `POST /api/v1/slots`, `PATCH /api/v1/slots/{id}`, `DELETE /api/v1/slots/{id}` — Admin slot and polygon/map coordinate management.

## Reservations
- `GET /api/v1/reservations` — List user's reservations (or `all_users=true` for `security`/`admin`).
- `POST /api/v1/reservations` — Atomically reserve a slot for a time window (`409 Conflict` on overlap).
- `POST /api/v1/reservations/{id}/cancel` — Cancel an active/confirmed reservation.

## Security Incidents & Rules
- `GET /api/v1/security-events`, `GET /api/v1/security-events/{id}` — Security/Admin incident inspection.
- `POST /api/v1/security-events/{id}/acknowledge` — Acknowledge alert.
- `POST /api/v1/security-events/{id}/investigate` — Mark alert under investigation.
- `POST /api/v1/security-events/{id}/resolve` — Resolve or dismiss incident with notes.
- `GET /api/v1/rules`, `POST /api/v1/rules`, `PATCH /api/v1/rules/{id}` — Configurable violation rules.

## Video Sources & AI Control
- `GET /api/v1/video-sources` — List video sources (credentials masked).
- `POST /api/v1/video-sources` — Add webcam, simulated, or future source.
- `POST /api/v1/video-sources/upload` — Upload `.mp4/.avi/.mov/.mkv/.webm` video file.
- `POST /api/v1/video-sources/{id}/start` — Start AI processing session.
- `POST /api/v1/video-sources/{id}/stop` — Stop AI processing session.
- `GET /api/v1/video-sources/{id}/annotated-frame` — Fetch latest annotated JPEG frame (Admin/Security).

## Analytics, Notifications & Health
- `GET /api/v1/analytics/overview` — Real-time capacity, hourly utilization, violation breakdown, and 7-day trends.
- `GET /api/v1/analytics/ai-sessions`, `GET /api/v1/analytics/audit-logs` — AI telemetry & audit log queries.
- `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`
- `GET /api/v1/health` — Database, AI service, and WebSocket health status.

## Internal AI Service Ingestion (`X-AI-Service-Key`)
- `GET /api/v1/internal/ai/context/{video_source_id}` — Fetch active polygons, rules, and reservation status.
- `POST /api/v1/internal/ai/occupancy-event` — Persist occupancy state transition and broadcast via WebSocket.
- `POST /api/v1/internal/ai/violation-event` — Deduplicate & persist security alert, capture evidence, and broadcast.
- `POST /api/v1/internal/ai/heartbeat` — Update session metrics (`frames_processed`, `avg_latency_ms`, `fps_actual`).

## WebSocket (`/ws/live?token=<jwt>`)
Broadcasts structured envelopes `{ "event": "...", "timestamp": "...", "payload": { ... } }` for:
`slot_occupancy_updated`, `reservation_created`, `reservation_cancelled`, `reservation_expired`, `vehicle_detected`, `violation_generated`, `security_alert_acknowledged`, `security_alert_resolved`, `ai_service_status_changed`, `video_source_disconnected`.
