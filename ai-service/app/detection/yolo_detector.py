"""Pretrained Ultralytics YOLO vehicle detector."""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np
import torch
from ultralytics import YOLO

VEHICLE_CLASS_MAP: dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


@dataclass(frozen=True)
class Detection:
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    confidence: float
    class_id: int
    vehicle_type: str


class YOLODetector:
    """Wraps pretrained Ultralytics YOLO weights for multi-class vehicle detection."""

    def __init__(
        self,
        model_path: str,
        conf_threshold: float = 0.20,
        use_gpu_if_available: bool = True,
    ) -> None:
        self.model_path = Path(model_path)
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        self.conf_threshold = conf_threshold
        self.device = "cuda" if (use_gpu_if_available and torch.cuda.is_available()) else "cpu"
        self._model: Optional[YOLO] = None

    def load(self) -> YOLO:
        if self._model is None:
            self._model = YOLO(str(self.model_path))
        return self._model

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def detect(self, frame_bgr: np.ndarray) -> List[Detection]:
        """Run YOLO inference on a BGR image and return vehicle-class detections."""
        model = self.load()
        results = model.predict(
            source=frame_bgr,
            conf=self.conf_threshold,
            classes=list(VEHICLE_CLASS_MAP.keys()),
            device=self.device,
            verbose=False,
        )
        detections: List[Detection] = []
        if not results:
            return detections

        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return detections

        xyxy_arr = boxes.xyxy.cpu().numpy()
        conf_arr = boxes.conf.cpu().numpy()
        cls_arr = boxes.cls.cpu().numpy().astype(int)

        for xyxy, conf, cls_id in zip(xyxy_arr, conf_arr, cls_arr):
            vtype = VEHICLE_CLASS_MAP.get(int(cls_id))
            if not vtype:
                continue
            detections.append(
                Detection(
                    bbox=(float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3])),
                    confidence=float(conf),
                    class_id=int(cls_id),
                    vehicle_type=vtype,
                )
            )
        return detections
