"""Real YOLOv8n vehicle detection tests (positive and negative frames)."""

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


def test_yolo_detects_real_vehicle_and_rejects_empty_asphalt():
    model_path = AI_DIR / "models" / "yolov8n.pt"
    detector = YOLODetector(model_path=str(model_path), conf_threshold=0.25, use_gpu_if_available=False)

    # Real vehicle photograph bundled with Ultralytics
    bus_img_path = Path(ultralytics.__file__).parent / "assets" / "bus.jpg"
    frame = cv2.imread(str(bus_img_path))
    assert frame is not None

    t0 = time.perf_counter()
    detections = detector.detect(frame)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert len(detections) >= 1
    assert any(d.vehicle_type == "bus" and d.confidence >= 0.70 for d in detections)
    assert latency_ms < 2000.0

    # Empty pavement frame should produce zero vehicle false positives
    empty_frame = np.full((720, 1280, 3), (70, 75, 82), dtype=np.uint8)
    empty_dets = detector.detect(empty_frame)
    assert len(empty_dets) == 0
