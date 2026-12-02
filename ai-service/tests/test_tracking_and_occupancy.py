"""ByteTrack tracking and polygon occupancy hysteresis tests."""

import sys
from pathlib import Path

import numpy as np

AI_DIR = Path(__file__).resolve().parents[1]
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from app.detection.yolo_detector import Detection  # noqa: E402
from app.occupancy.occupancy_analyzer import OccupancyAnalyzer, SlotDefinition  # noqa: E402
from app.tracking.vehicle_tracker import VehicleTracker  # noqa: E402


def _make_slots() -> list[SlotDefinition]:
    return [
        SlotDefinition(
            slot_id=1,
            slot_code="A-01",
            zone="Zone A",
            slot_type="standard",
            polygon_norm=[(0.05, 0.12), (0.21, 0.12), (0.21, 0.36), (0.05, 0.36)],
        ),
        SlotDefinition(
            slot_id=2,
            slot_code="A-02",
            zone="Zone A",
            slot_type="ev",
            polygon_norm=[(0.23, 0.12), (0.39, 0.12), (0.39, 0.36), (0.23, 0.36)],
        ),
    ]


def test_bytetrack_distinguishes_parked_vs_moving_and_temporal_occupancy():
    slots = _make_slots()
    tracker = VehicleTracker(stationary_speed_threshold_px=15.0, stationary_min_seconds=1.0)
    analyzer = OccupancyAnalyzer(confirm_frames=3, departure_frames=4, high_confidence=0.40)
    blank = np.zeros((720, 1280, 3), dtype=np.uint8)

    # 8 frames at 2 FPS (0.5s apart)
    parked_ids = set()
    transit_stationary_flags = []
    final_decisions = []

    for i in range(8):
        t = i * 0.5
        # Stationary car inside A-01 (norm [0.06..0.20, 0.14..0.34] -> px [77..256, 100..245])
        dets = [Detection(bbox=(77.0, 100.0, 256.0, 245.0), confidence=0.90, class_id=2, vehicle_type="car")]

        # Fast transit car sweeping through aisle & clipping edge of A-02
        tx1 = 200.0 + i * 90.0
        dets.append(
            Detection(bbox=(tx1, 250.0, tx1 + 110.0, 330.0), confidence=0.88, class_id=2, vehicle_type="car")
        )

        tracks = tracker.update(dets, frame_bgr=blank, timestamp_sec=t)
        for tr in tracks:
            if tr.centroid[1] < 220:
                parked_ids.add(tr.track_id)
            else:
                transit_stationary_flags.append(tr.is_stationary)

        final_decisions, _ = analyzer.analyze(slots, tracks, 1280, 720)

    # Persistent single track ID for parked car
    assert len(parked_ids) == 1
    assert all(not flag for flag in transit_stationary_flags)

    a1 = next(d for d in final_decisions if d.slot_code == "A-01")
    a2 = next(d for d in final_decisions if d.slot_code == "A-02")
    assert a1.confirmed_status == "occupied"
    assert a2.confirmed_status == "available"

    # Departure confirmation after 4 empty frames
    for i in range(4):
        tracks = tracker.update([], frame_bgr=blank, timestamp_sec=5.0 + i * 0.5)
        final_decisions, _ = analyzer.analyze(slots, tracks, 1280, 720)

    a1_after = next(d for d in final_decisions if d.slot_code == "A-01")
    assert a1_after.confirmed_status == "available"


def test_uncertain_confidence_classification():
    slots = _make_slots()
    tracker = VehicleTracker(high_thresh=0.22, new_track_thresh=0.22, low_thresh=0.10, stationary_min_seconds=0.4)
    analyzer = OccupancyAnalyzer(
        confirm_frames=3, high_confidence=0.40, uncertain_low_confidence=0.20
    )
    blank = np.zeros((720, 1280, 3), dtype=np.uint8)

    decisions = []
    for i in range(5):
        dets = [Detection(bbox=(80.0, 105.0, 250.0, 240.0), confidence=0.31, class_id=2, vehicle_type="car")]
        tracks = tracker.update(dets, frame_bgr=blank, timestamp_sec=i * 0.5)
        decisions, _ = analyzer.analyze(slots, tracks, 1280, 720)

    a1 = next(d for d in decisions if d.slot_code == "A-01")
    assert a1.confirmed_status == "uncertain"
