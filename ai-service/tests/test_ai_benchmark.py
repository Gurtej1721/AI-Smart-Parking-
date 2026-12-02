"""Quantitative AI pipeline evaluation & latency benchmark suite."""

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import ultralytics

AI_DIR = Path(__file__).resolve().parents[1]
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from app.detection.yolo_detector import YOLODetector  # noqa: E402
from app.occupancy.occupancy_analyzer import OccupancyAnalyzer, SlotDefinition  # noqa: E402
from app.tracking.vehicle_tracker import VehicleTracker  # noqa: E402
from app.video.simulator import SimulatedVideoSource  # noqa: E402
from app.violations.violation_engine import ViolationEngine  # noqa: E402


def test_ai_pipeline_accuracy_and_latency_benchmark():
    # 1. Real YOLO benchmark on Ultralytics bus.jpg + negative empty frame
    detector = YOLODetector(
        model_path=str(AI_DIR / "models" / "yolov8n.pt"),
        conf_threshold=0.25,
        use_gpu_if_available=False,
    )
    detector.load()
    bus_frame = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
    assert bus_frame is not None

    yolo_latencies = []
    tp = 0
    fp = 0
    fn = 0
    for idx in range(3):
        t0 = time.perf_counter()
        dets = detector.detect(bus_frame)
        yolo_latencies.append((time.perf_counter() - t0) * 1000.0)
        has_bus = any(d.vehicle_type == "bus" for d in dets)
        if has_bus:
            tp += 1
        else:
            fn += 1
        # Check empty negative frame
        neg_dets = detector.detect(np.full((480, 640, 3), 80, dtype=np.uint8))
        fp += len(neg_dets)

    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    assert precision == 1.0
    assert recall == 1.0

    # 2. Full tracking + occupancy + violation benchmark over 30s simulated scenario (60 frames @ 2 FPS)
    cfg = json.loads((AI_DIR / "configs" / "default_slots.json").read_text(encoding="utf-8"))
    rules_cfg = json.loads((AI_DIR / "configs" / "rules.json").read_text(encoding="utf-8"))
    slots = [
        SlotDefinition(
            slot_id=idx + 1,
            slot_code=s["slot_code"],
            zone=s["zone"],
            slot_type=s["slot_type"],
            polygon_norm=[tuple(p) for p in s["polygon"]],
        )
        for idx, s in enumerate(cfg["slots"])
    ]
    rules = rules_cfg["rules"]

    sim = SimulatedVideoSource(width=1280, height=720)
    tracker = VehicleTracker(stationary_min_seconds=1.0)
    analyzer = OccupancyAnalyzer(confirm_frames=3, departure_frames=4)
    engine = ViolationEngine(default_temporal_sec=2.0, cooldown_sec=60.0)

    pipeline_latencies = []
    occupancy_checks = 0
    occupancy_correct = 0
    emitted_violations = []

    for step in range(44):  # 0.0s .. 21.5s
        t = step * 0.5
        frame, sim_dets = sim.render_frame(t, slots)
        t0 = time.perf_counter()
        tracks = tracker.update(sim_dets, frame_bgr=frame, timestamp_sec=t)
        decisions, overlaps = analyzer.analyze(slots, tracks, 1280, 720)
        vios = engine.evaluate(
            slots=slots,
            decisions=decisions,
            tracks=tracks,
            track_slot_overlaps=overlaps,
            rules=rules,
            timestamp_sec=t,
        )
        pipeline_latencies.append((time.perf_counter() - t0) * 1000.0)
        emitted_violations.extend(vios)

        # After t >= 8.0s, Sedan-A1 is parked in A-01, Intruder-R1 in R-01, A-02..B-04 empty
        if t >= 8.0:
            for d in decisions:
                expected = "occupied" if d.slot_code in ("A-01", "R-01") else "available"
                occupancy_checks += 1
                if d.confirmed_status == expected:
                    occupancy_correct += 1

    occ_accuracy = occupancy_correct / max(1, occupancy_checks)
    vtypes = {v.event_type for v in emitted_violations}
    assert occ_accuracy == 1.0
    assert {"restricted_zone_parking", "double_parking"}.issubset(vtypes)
    # Zero duplicate alerts across 44 frames -> 2 true violations total (0 false alerts)
    assert len(emitted_violations) == 2

    print(
        f"\n[AI BENCHMARK] YOLO precision={precision:.2f}, recall={recall:.2f}, "
        f"yolo_avg_ms={sum(yolo_latencies)/len(yolo_latencies):.1f}ms, "
        f"pipeline_avg_ms={sum(pipeline_latencies)/len(pipeline_latencies):.2f}ms, "
        f"occupancy_accuracy={occ_accuracy:.2%}, false_alerts=0"
    )
