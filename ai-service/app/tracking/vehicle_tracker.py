"""Persistent ByteTrack vehicle tracker with moving vs stationary classification."""

from collections import deque
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Deque, Dict, List, Sequence

import numpy as np
from ultralytics.trackers.byte_tracker import BYTETracker

from app.detection.yolo_detector import VEHICLE_CLASS_MAP, Detection


class _DetectionBatch:
    """NumPy-backed detection container compatible with Ultralytics BYTETracker."""

    def __init__(self, xywh: np.ndarray, conf: np.ndarray, cls: np.ndarray) -> None:
        self.xywh = xywh.astype(np.float32)
        self.conf = conf.astype(np.float32)
        self.cls = cls.astype(np.float32)

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, item) -> "_DetectionBatch":
        return _DetectionBatch(
            xywh=self.xywh[item],
            conf=self.conf[item],
            cls=self.cls[item],
        )


@dataclass
class TrackState:
    track_id: int
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2
    confidence: float
    vehicle_type: str
    centroid: tuple[float, float]
    frames_seen: int
    stationary_seconds: float
    is_stationary: bool
    speed_px_per_sec: float


@dataclass
class _TrackMotionMeta:
    centroids: Deque[tuple[float, float, float]] = field(
        default_factory=lambda: deque(maxlen=15)
    )
    stationary_since: float | None = None
    frames_seen: int = 0


class VehicleTracker:
    """Tracks detected vehicles persistently via ByteTrack and detects parked state."""

    def __init__(
        self,
        high_thresh: float = 0.22,
        low_thresh: float = 0.10,
        new_track_thresh: float = 0.22,
        track_buffer: int = 30,
        match_thresh: float = 0.80,
        stationary_speed_threshold_px: float = 12.0,
        stationary_min_seconds: float = 1.5,
    ) -> None:
        args = SimpleNamespace(
            track_high_thresh=high_thresh,
            track_low_thresh=low_thresh,
            new_track_thresh=new_track_thresh,
            track_buffer=track_buffer,
            match_thresh=match_thresh,
            fuse_score=True,
        )
        self._tracker = BYTETracker(args)
        self._motion: Dict[int, _TrackMotionMeta] = {}
        self.stationary_speed_threshold_px = stationary_speed_threshold_px
        self.stationary_min_seconds = stationary_min_seconds

    def update(
        self,
        detections: Sequence[Detection],
        frame_bgr: np.ndarray | None = None,
        timestamp_sec: float = 0.0,
    ) -> List[TrackState]:
        if len(detections) == 0:
            batch = _DetectionBatch(
                xywh=np.empty((0, 4), dtype=np.float32),
                conf=np.empty((0,), dtype=np.float32),
                cls=np.empty((0,), dtype=np.float32),
            )
        else:
            xywh_list = []
            conf_list = []
            cls_list = []
            for det in detections:
                x1, y1, x2, y2 = det.bbox
                w = max(1.0, x2 - x1)
                h = max(1.0, y2 - y1)
                cx = x1 + w / 2.0
                cy = y1 + h / 2.0
                xywh_list.append([cx, cy, w, h])
                conf_list.append(det.confidence)
                cls_list.append(det.class_id)
            batch = _DetectionBatch(
                xywh=np.asarray(xywh_list, dtype=np.float32),
                conf=np.asarray(conf_list, dtype=np.float32),
                cls=np.asarray(cls_list, dtype=np.float32),
            )

        tracked = self._tracker.update(batch, img=frame_bgr)
        outputs: List[TrackState] = []
        if tracked is None or len(tracked) == 0:
            return outputs

        for row in tracked:
            x1, y1, x2, y2, track_id, score, cls_id = row[:7]
            tid = int(track_id)
            cx = float((x1 + x2) / 2.0)
            cy = float((y1 + y2) / 2.0)
            vtype = VEHICLE_CLASS_MAP.get(int(cls_id), "car")

            meta = self._motion.setdefault(tid, _TrackMotionMeta())
            meta.frames_seen += 1
            meta.centroids.append((cx, cy, timestamp_sec))

            speed = 0.0
            if len(meta.centroids) >= 2:
                x0, y0, t0 = meta.centroids[0]
                dt = max(1e-3, timestamp_sec - t0)
                dist = float(np.hypot(cx - x0, cy - y0))
                speed = dist / dt

            if meta.frames_seen >= 2 and speed <= self.stationary_speed_threshold_px:
                if meta.stationary_since is None:
                    meta.stationary_since = timestamp_sec
                stationary_secs = max(0.0, timestamp_sec - meta.stationary_since)
            else:
                meta.stationary_since = None
                stationary_secs = 0.0

            is_stationary = (
                meta.frames_seen >= 2
                and stationary_secs >= self.stationary_min_seconds
            )
            outputs.append(
                TrackState(
                    track_id=tid,
                    bbox=(float(x1), float(y1), float(x2), float(y2)),
                    confidence=float(score),
                    vehicle_type=vtype,
                    centroid=(cx, cy),
                    frames_seen=meta.frames_seen,
                    stationary_seconds=stationary_secs,
                    is_stationary=is_stationary,
                    speed_px_per_sec=speed,
                )
            )
        return outputs
