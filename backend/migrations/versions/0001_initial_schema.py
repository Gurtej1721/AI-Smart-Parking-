"""Initial SmartPark AI PostgreSQL schema (all 11 core tables and overlap exclusion).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-02 18:55:00
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")

    # 1. users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="user"),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('user', 'security', 'admin')", name="ck_users_role"),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    # 2. video_sources
    op.create_table(
        "video_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_uri", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="idle"),
        sa.Column("fps_target", sa.Float(), nullable=False, server_default="5.0"),
        sa.Column("resolution_width", sa.Integer(), nullable=False, server_default="1280"),
        sa.Column("resolution_height", sa.Integer(), nullable=False, server_default="720"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("last_frame_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_type IN ('uploaded_file', 'webcam', 'simulated', 'rtsp_future')",
            name="ck_video_sources_type",
        ),
        sa.CheckConstraint(
            "status IN ('idle', 'running', 'stopped', 'error', 'disconnected')",
            name="ck_video_sources_status",
        ),
    )
    op.create_index("ix_video_sources_id", "video_sources", ["id"])
    op.create_index("ix_video_sources_source_type", "video_sources", ["source_type"])
    op.create_index("ix_video_sources_status", "video_sources", ["status"])

    # 3. parking_slots
    op.create_table(
        "parking_slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slot_code", sa.String(length=32), nullable=False),
        sa.Column("zone", sa.String(length=64), nullable=False, server_default="Zone A"),
        sa.Column("slot_type", sa.String(length=24), nullable=False, server_default="standard"),
        sa.Column(
            "occupancy_status", sa.String(length=24), nullable=False, server_default="available"
        ),
        sa.Column("violation_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("polygon_coords", sa.JSON(), nullable=False),
        sa.Column("map_rect", sa.JSON(), nullable=False),
        sa.Column(
            "camera_id",
            sa.Integer(),
            sa.ForeignKey("video_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_vehicle_type", sa.String(length=24), nullable=True),
        sa.Column("last_tracker_id", sa.Integer(), nullable=True),
        sa.Column("last_confidence", sa.Float(), nullable=True),
        sa.Column(
            "last_is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "slot_type IN ('standard', 'ev', 'disabled', 'vip', 'restricted')",
            name="ck_parking_slots_type",
        ),
        sa.CheckConstraint(
            "occupancy_status IN ('available', 'occupied', 'uncertain', 'maintenance')",
            name="ck_parking_slots_occupancy_status",
        ),
    )
    op.create_index("ix_parking_slots_id", "parking_slots", ["id"])
    op.create_index("ix_parking_slots_slot_code", "parking_slots", ["slot_code"], unique=True)
    op.create_index("ix_parking_slots_zone", "parking_slots", ["zone"])
    op.create_index("ix_parking_slots_occupancy_status", "parking_slots", ["occupancy_status"])
    op.create_index("ix_parking_slots_camera_id", "parking_slots", ["camera_id"])

    # 4. vehicles
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("license_plate", sa.String(length=32), nullable=False),
        sa.Column("make", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=64), nullable=True),
        sa.Column("color", sa.String(length=32), nullable=True),
        sa.Column("vehicle_type", sa.String(length=24), nullable=False, server_default="car"),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "vehicle_type IN ('car', 'motorcycle', 'bus', 'truck')", name="ck_vehicles_type"
        ),
    )
    op.create_index("ix_vehicles_id", "vehicles", ["id"])
    op.create_index("ix_vehicles_user_id", "vehicles", ["user_id"])
    op.create_index("ix_vehicles_license_plate", "vehicles", ["license_plate"], unique=True)

    # 5. reservations
    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "slot_id",
            sa.Integer(),
            sa.ForeignKey("parking_slots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "vehicle_id",
            sa.Integer(),
            sa.ForeignKey("vehicles.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("vehicle_plate", sa.String(length=32), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="confirmed"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'active', 'completed', 'cancelled', 'expired')",
            name="ck_reservations_status",
        ),
        sa.CheckConstraint("end_time > start_time", name="ck_reservations_time_order"),
    )
    op.create_index("ix_reservations_id", "reservations", ["id"])
    op.create_index("ix_reservations_user_id", "reservations", ["user_id"])
    op.create_index("ix_reservations_slot_id", "reservations", ["slot_id"])
    op.create_index("ix_reservations_vehicle_id", "reservations", ["vehicle_id"])
    op.create_index("ix_reservations_vehicle_plate", "reservations", ["vehicle_plate"])
    op.create_index("ix_reservations_start_time", "reservations", ["start_time"])
    op.create_index("ix_reservations_end_time", "reservations", ["end_time"])
    op.create_index("ix_reservations_status", "reservations", ["status"])
    op.create_index(
        "ix_reservations_slot_time_window",
        "reservations",
        ["slot_id", "start_time", "end_time"],
    )

    if is_postgres:
        op.execute(
            """
            ALTER TABLE reservations
            ADD CONSTRAINT uq_reservations_no_overlap
            EXCLUDE USING gist (
                slot_id WITH =,
                tstzrange(start_time, end_time, '[)') WITH &&
            )
            WHERE (status IN ('pending', 'confirmed', 'active'));
            """
        )

    # 6. ai_processing_sessions
    op.create_table(
        "ai_processing_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "video_source_id",
            sa.Integer(),
            sa.ForeignKey("video_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="starting"),
        sa.Column("model_name", sa.String(length=64), nullable=False, server_default="yolov8n.pt"),
        sa.Column("device", sa.String(length=24), nullable=False, server_default="cpu"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("frames_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vehicles_detected_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("events_emitted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fps_actual", sa.Float(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('starting', 'running', 'stopping', 'completed', 'failed')",
            name="ck_ai_sessions_status",
        ),
    )
    op.create_index("ix_ai_processing_sessions_id", "ai_processing_sessions", ["id"])
    op.create_index(
        "ix_ai_processing_sessions_video_source_id",
        "ai_processing_sessions",
        ["video_source_id"],
    )
    op.create_index("ix_ai_processing_sessions_status", "ai_processing_sessions", ["status"])

    # 7. occupancy_events
    op.create_table(
        "occupancy_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "slot_id",
            sa.Integer(),
            sa.ForeignKey("parking_slots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "video_source_id",
            sa.Integer(),
            sa.ForeignKey("video_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "ai_session_id",
            sa.Integer(),
            sa.ForeignKey("ai_processing_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("previous_status", sa.String(length=24), nullable=True),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("vehicle_type", sa.String(length=24), nullable=True),
        sa.Column("tracker_id", sa.Integer(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("snapshot_path", sa.String(length=512), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "new_status IN ('available', 'occupied', 'uncertain', 'maintenance')",
            name="ck_occupancy_events_new_status",
        ),
    )
    op.create_index("ix_occupancy_events_id", "occupancy_events", ["id"])
    op.create_index("ix_occupancy_events_slot_id", "occupancy_events", ["slot_id"])
    op.create_index(
        "ix_occupancy_events_video_source_id", "occupancy_events", ["video_source_id"]
    )
    op.create_index("ix_occupancy_events_ai_session_id", "occupancy_events", ["ai_session_id"])
    op.create_index("ix_occupancy_events_new_status", "occupancy_events", ["new_status"])
    op.create_index("ix_occupancy_events_occurred_at", "occupancy_events", ["occurred_at"])

    # 8. security_events
    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column(
            "slot_id",
            sa.Integer(),
            sa.ForeignKey("parking_slots.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reservation_id",
            sa.Integer(),
            sa.ForeignKey("reservations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "video_source_id",
            sa.Integer(),
            sa.ForeignKey("video_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "ai_session_id",
            sa.Integer(),
            sa.ForeignKey("ai_processing_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("tracker_id", sa.Integer(), nullable=True),
        sa.Column("vehicle_type", sa.String(length=24), nullable=True),
        sa.Column("ai_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("evidence_image_url", sa.String(length=512), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("dedup_key", sa.String(length=128), nullable=False),
        sa.Column(
            "acknowledged_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "resolved_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "event_type IN ('unauthorized_parking', 'wrong_slot_parking', 'double_parking', "
            "'restricted_zone_parking', 'outside_designated_space', 'reservation_conflict')",
            name="ck_security_events_type",
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_security_events_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'acknowledged', 'investigating', 'resolved', 'dismissed')",
            name="ck_security_events_status",
        ),
    )
    op.create_index("ix_security_events_id", "security_events", ["id"])
    op.create_index("ix_security_events_event_type", "security_events", ["event_type"])
    op.create_index("ix_security_events_severity", "security_events", ["severity"])
    op.create_index("ix_security_events_status", "security_events", ["status"])
    op.create_index("ix_security_events_slot_id", "security_events", ["slot_id"])
    op.create_index("ix_security_events_dedup_key", "security_events", ["dedup_key"])
    op.create_index("ix_security_events_occurred_at", "security_events", ["occurred_at"])

    # 9. parking_rules
    op.create_table(
        "parking_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("rule_type", sa.String(length=48), nullable=False),
        sa.Column(
            "slot_id",
            sa.Integer(),
            sa.ForeignKey("parking_slots.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("zone", sa.String(length=64), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("min_confidence", sa.Float(), nullable=False, server_default="0.45"),
        sa.Column("temporal_threshold_seconds", sa.Float(), nullable=False, server_default="3.0"),
        sa.Column("grace_period_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="high"),
        sa.Column("params_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "rule_type IN ('unauthorized_parking', 'wrong_slot_parking', 'double_parking', "
            "'restricted_zone_parking', 'outside_designated_space', 'reservation_conflict', 'grace_period')",
            name="ck_parking_rules_type",
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_parking_rules_severity",
        ),
    )
    op.create_index("ix_parking_rules_id", "parking_rules", ["id"])
    op.create_index("ix_parking_rules_rule_type", "parking_rules", ["rule_type"])
    op.create_index("ix_parking_rules_slot_id", "parking_rules", ["slot_id"])

    # 10. notifications
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column("target_role", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("notification_type", sa.String(length=24), nullable=False, server_default="system"),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("related_entity_type", sa.String(length=48), nullable=True),
        sa.Column("related_entity_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "notification_type IN ('reservation', 'occupancy', 'violation', 'system')",
            name="ck_notifications_type",
        ),
    )
    op.create_index("ix_notifications_id", "notifications", ["id"])
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_target_role", "notifications", ["target_role"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])

    # 11. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=256), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_id", "audit_logs", ["id"])
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    for table in (
        "audit_logs",
        "notifications",
        "parking_rules",
        "security_events",
        "occupancy_events",
        "ai_processing_sessions",
        "reservations",
        "vehicles",
        "parking_slots",
        "video_sources",
        "users",
    ):
        op.drop_table(table)
