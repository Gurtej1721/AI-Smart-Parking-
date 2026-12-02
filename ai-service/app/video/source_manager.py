"""Unified video source reader for uploaded videos, local webcams, and simulation."""

from pathlib import Path
from typing import List, Optional, Sequence

import cv2
import numpy as np

from app.detection.yolo_detector import Detection
from app.occupancy.occupancy_analyzer import SlotDefinition
from app.video.simulator import SimulatedVideoSource


class VideoSourceError(RuntimeError):
    """Raised when a video source fails to open or disconnects unexpectedly."""


class VideoSourceReader:
    def __init__(
        self,
        source_type: str,
        source_uri: str,
        width: int = 1280,
        height: int = 720,
        loop_video: bool = True,
    ) -> None:
        self.source_type = source_type
        self.source_uri = source_uri
        self.width = width
        self.height = height
        self.loop_video = loop_video

        self._cap: Optional[cv2.VideoCapture] = None
        self._simulator: Optional[SimulatedVideoSource] = None
        self._is_open = False

    def open(self) -> None:
        if self.source_type == "simulated":
            self._simulator = SimulatedVideoSource(width=self.width, height=self.height)
            self._is_open = True
            return

        if self.source_type == "uploaded_file":
            file_path = Path(self.source_uri)
            if not file_path.exists():
                raise VideoSourceError(f"Uploaded video file not found: {self.source_uri}")
            cap = cv2.VideoCapture(str(file_path))
            if not cap.isOpened():
                raise VideoSourceError(f"OpenCV failed to open video file: {self.source_uri}")
            self._cap = cap
            self._is_open = True
            return

        if self.source_type == "webcam":
            try:
                cam_index = int(self.source_uri)
            except ValueError as exc:
                raise VideoSourceError(
                    f"Webcam source_uri must be an integer device index (got '{self.source_uri}')."
                ) from exc
            cap = cv2.VideoCapture(cam_index)
            if not cap.isOpened():
                raise VideoSourceError(f"Local webcam index {cam_index} disconnected or unavailable.")
            self._cap = cap
            self._is_open = True
            return

        raise VideoSourceError(f"Unsupported video source_type '{self.source_type}'.")

    def read(
        self,
        elapsed_sec: float,
        slots: Sequence[SlotDefinition],
    ) -> tuple[np.ndarray, Optional[List[Detection]]]:
        """Return `(frame_bgr, simulated_detections_or_None)`."""
        if not self._is_open:
            raise VideoSourceError("VideoSourceReader is not open.")

        if self.source_type == "simulated":
            assert self._simulator is not None
            frame, sim_dets = self._simulator.render_frame(elapsed_sec, slots)
            return frame, sim_dets

        assert self._cap is not None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            if self.source_type == "uploaded_file" and self.loop_video:
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self._cap.read()
            if not ok or frame is None:
                raise VideoSourceError("Video source stream disconnected or reached end of stream.")
        return frame, None

    def close(self) -> None:
        self._is_open = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None
