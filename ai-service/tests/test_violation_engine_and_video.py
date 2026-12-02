"""Violation rules, event deduplication, annotation, and video failure tests."""

import sys
from pathlib import Path

import numpy as np
import pytest

AI_DIR = Path(__file__).resolve().parents[1]
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from app.detection.yolo_detector import Detection  # noqa: E402
from app.occupancy.occupancy_analyzer import OccupancyAnalyzer, SlotDefinition  # noqa: E402
from app.tracking.vehicle_tracker import VehicleTracker  # noqa: E402
from app.video.annotator import encode_frame_jpeg, render_annotated_frame  # noqa: E402
from app.video.source_manager import VideoSourceError, VideoSourceReader  # noqa: E402
from app.violations.violation_engine import ViolationEngine  # noqa: E402


def test_violation_engine_rules_and_deduplication():
    slots = [
        SlotDefinition(
            slot_id=1,
            slot_code="A-01",
            zone="Zone A",
            slot_type="standard",
            polygon_norm=[(0.05, 0.12), (0.21, 0.12), (0.21, 0.36), (0.05, 0.36)],
            has_active_reservation=True,
            active_reservation_id=42,
            expected_vehicle_type="car",
        ),
        SlotDefinition(
            slot_id=2,
            slot_code="A-03",
            zone="Zone A",
            slot_type="ev",
            polygon_norm=[(0.41, 0.12), (0.57, 0.12), (0.57, 0.36), (0.41, 0.36)],
            has_active_reservation=False,
        ),
        SlotDefinition(
            slot_id=3,
            slot_code="R-01",
            zone="Restricted",
            slot_type="restricted",
            polygon_norm=[(0.77, 0.62), (0.93, 0.62), (0.93, 0.88), (0.77, 0.88)],
        ),
    ]
    rules = [
        {"rule_type": "restricted_zone_parking", "is_enabled": True, "min_confidence": 0.4, "temporal_threshold_seconds": 1.0, "severity": "critical"},
        {"rule_type": "unauthorized_parking", "is_enabled": True, "min_confidence": 0.4, "temporal_threshold_seconds": 1.0, "severity": "high"},
        {"rule_type": "reservation_conflict", "is_enabled": True, "min_confidence": 0.4, "temporal_threshold_seconds": 1.0, "severity": "high"},
        {"rule_type": "double_parking", "is_enabled": True, "min_confidence": 0.4, "temporal_threshold_seconds": 1.0, "severity": "high"},
    ]

    tracker = VehicleTracker(stationary_min_seconds=0.5)
    analyzer = OccupancyAnalyzer(confirm_frames=2)
    engine = ViolationEngine(default_temporal_sec=1.0, cooldown_sec=60.0)
    blank = np.zeros((720, 1280, 3), dtype=np.uint8)

    emitted_all = []
    for i in range(10):
        t = i * 0.5
        dets = [
            # Truck in slot reserved for car -> reservation_conflict
            Detection(bbox=(75.0, 100.0, 255.0, 245.0), confidence=0.91, class_id=7, vehicle_type="truck"),
            # Unreserved car in EV slot -> unauthorized_parking
            Detection(bbox=(535.0, 100.0, 715.0, 245.0), confidence=0.89, class_id=2, vehicle_type="car"),
            # Car inside restricted zone -> restricted_zone_parking
            Detection(bbox=(995.0, 460.0, 1175.0, 610.0), confidence=0.93, class_id=2, vehicle_type="car"),
            # Car stopped in driving aisle -> double_parking
            Detection(bbox=(420.0, 310.0, 560.0, 405.0), confidence=0.87, class_id=2, vehicle_type="car"),
        ]
        tracks = tracker.update(dets, frame_bgr=blank, timestamp_sec=t)
        decisions, overlaps = analyzer.analyze(slots, tracks, 1280, 720)
        vios = engine.evaluate(
            slots=slots,
            decisions=decisions,
            tracks=tracks,
            track_slot_overlaps=overlaps,
            rules=rules,
            timestamp_sec=t,
        )
        emitted_all.extend(vios)

    types_emitted = [v.event_type for v in emitted_all]
    assert "reservation_conflict" in types_emitted
    assert "unauthorized_parking" in types_emitted
    assert "restricted_zone_parking" in types_emitted
    assert "double_parking" in types_emitted
    # Deduplication ensures each violation fires once per cooldown, NOT on all 10 frames!
    assert len(emitted_all) == 4

    # Annotated frame output produces valid JPEG
    annotated = render_annotated_frame(
        blank,
        slots=slots,
        decisions=decisions,
        tracks=tracks,
        violations=emitted_all,
        is_simulated=True,
    )
    jpg = encode_frame_jpeg(annotated)
    assert jpg[:2] == b"\xff\xd8"


def test_video_source_error_handling():
    missing = VideoSourceReader(source_type="uploaded_file", source_uri="nonexistent_video.mp4")
    with pytest.raises(VideoSourceError):
        missing.open()

    bad_cam = VideoSourceReader(source_type="webcam", source_uri="not_an_int")
    with pytest.raises(VideoSourceError):
        bad_cam.open()
