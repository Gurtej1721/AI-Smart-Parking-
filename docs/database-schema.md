# Database Schema Documentation

SmartPark AI uses **PostgreSQL 16** with SQLAlchemy ORM models (`backend/app/models/`) and Alembic migrations (`backend/migrations/`).

## Tables Overview (11 Core Tables)

1. **`users`**: Account credentials (`bcrypt` hash), role (`user`, `security`, `admin`), phone, activation status, and timestamps.
2. **`vehicles`**: Registered user vehicles with normalized unique `license_plate` and `vehicle_type` (`car`, `motorcycle`, `bus`, `truck`).
3. **`parking_slots`**: Configurable bays (`slot_code`, `zone`, `slot_type`), physical occupancy (`occupancy_status`: `available`, `occupied`, `uncertain`, `maintenance`), `violation_active`, normalized camera `polygon_coords` (`[[x, y], ...]`), 2D UI `map_rect` (`{x, y, width, height}`), and last AI detection metadata.
4. **`reservations`**: Time-windowed slot bookings (`start_time`, `end_time`, `status`: `pending`, `confirmed`, `active`, `completed`, `cancelled`, `expired`) kept cleanly separate from physical occupancy. Protected by row-level `SELECT ... FOR UPDATE` locking and a PostgreSQL `EXCLUDE USING gist (slot_id WITH =, tstzrange(start_time, end_time, '[)') WITH &&)` constraint (`uq_reservations_no_overlap`).
5. **`video_sources`**: Registered camera/video inputs (`uploaded_file`, `webcam`, `simulated`, `rtsp_future`) with explicit `is_simulated` flag and credential-masked serialization.
6. **`ai_processing_sessions`**: Per-run AI worker telemetry (`model_name`, `device`, `is_simulated`, `frames_processed`, `vehicles_detected_total`, `events_emitted`, `avg_latency_ms`, `fps_actual`, `last_heartbeat_at`).
7. **`occupancy_events`**: Immutable log of slot occupancy transitions (`previous_status`, `new_status`, `tracker_id`, `confidence`, `is_simulated`, `snapshot_path`, `occurred_at`).
8. **`security_events`**: Deduplicated violation and conflict incidents (`event_type`, `severity`, `status`: `open`, `acknowledged`, `investigating`, `resolved`, `dismissed`), AI confidence, evidence image URL, `dedup_key`, acknowledgement/resolution actor timestamps, and resolution notes.
9. **`parking_rules`**: Configurable rule thresholds (`rule_type`, `min_confidence`, `temporal_threshold_seconds`, `grace_period_minutes`, `severity`, `is_enabled`).
10. **`notifications`**: User-targeted and role-targeted alerts (`reservation`, `occupancy`, `violation`, `system`) with read tracking.
11. **`audit_logs`**: Immutable accountability trail for auth events, reservations, slot/rule configuration changes, user management, and security incident transitions.
