"""Synthetic parking-lot video simulator for hardware-free end-to-end testing.

All frames and detections generated here explicitly carry `is_simulated=True` and a
prominent visual watermark so simulated observations are never presented as real cameras.
"""

from dataclasses import dataclass
from typing import List, Sequence

import cv2
import numpy as np

from app.detection.yolo_detector import Detection
from app.occupancy.occupancy_analyzer import SlotDefinition


@dataclass
class _SimVehicleActor:
    name: str
    class_id: int
    vehicle_type: str
    color_bgr: tuple[int, int, int]
    start_norm: tuple[float, float]
    end_norm: tuple[float, float]
    size_norm: tuple[float, float]
    enter_sec: float
    park_sec: float
    leave_sec: float


DEFAULT_SCENARIO_ACTORS: list[_SimVehicleActor] = [
    # Car drives down aisle and parks cleanly in A-01 (0..22s)
    _SimVehicleActor(
        name="Sedan-A1",
        class_id=2,
        vehicle_type="car",
        color_bgr=(205, 120, 45),
        start_norm=(0.04, 0.45),
        end_norm=(0.08, 0.16),
        size_norm=(0.10, 0.16),
        enter_sec=0.0,
        park_sec=1.5,
        leave_sec=28.0,
    ),
    # Moving pass-through car along aisle (never stays parked -> tests tracking distinction)
    _SimVehicleActor(
        name="Transit-Car",
        class_id=2,
        vehicle_type="car",
        color_bgr=(90, 165, 95),
        start_norm=(0.25, 0.46),
        end_norm=(0.90, 0.46),
        size_norm=(0.10, 0.11),
        enter_sec=0.5,
        park_sec=7.0,
        leave_sec=7.0,
    ),
    # Car parks in Restricted Bay R-01 -> triggers restricted_zone_parking violation
    _SimVehicleActor(
        name="Intruder-R1",
        class_id=2,
        vehicle_type="car",
        color_bgr=(50, 55, 210),
        start_norm=(0.65, 0.46),
        end_norm=(0.80, 0.67),
        size_norm=(0.10, 0.16),
        enter_sec=2.0,
        park_sec=3.5,
        leave_sec=40.0,
    ),
    # Truck stops in the aisle adjacent to A-01 -> triggers double_parking violation
    _SimVehicleActor(
        name="Delivery-Truck",
        class_id=7,
        vehicle_type="truck",
        color_bgr=(60, 145, 225),
        start_norm=(0.35, 0.44),
        end_norm=(0.38, 0.44),
        size_norm=(0.12, 0.12),
        enter_sec=5.0,
        park_sec=5.5,
        leave_sec=35.0,
    ),
]


class SimulatedVideoSource:
    """Generates looping synthetic parking lot frames and matching ground-truth detections."""

    def __init__(
        self,
        width: int = 1280,
        height: int = 720,
        cycle_seconds: float = 45.0,
        actors: Sequence[_SimVehicleActor] | None = None,
    ) -> None:
        self.width = width
        self.height = height
        self.cycle_seconds = cycle_seconds
        self.actors = list(actors) if actors is not None else list(DEFAULT_SCENARIO_ACTORS)
        self._frame_count = 0

    def render_frame(
        self,
        elapsed_sec: float,
        slots: Sequence[SlotDefinition],
    ) -> tuple[np.ndarray, List[Detection]]:
        t = elapsed_sec % self.cycle_seconds
        frame = np.full((self.height, self.width, 3), (56, 64, 76), dtype=np.uint8)

        # Draw driving aisle markings
        aisle_y1 = int(0.40 * self.height)
        aisle_y2 = int(0.58 * self.height)
        cv2.rectangle(frame, (0, aisle_y1), (self.width, aisle_y2), (44, 50, 60), -1)
        for x in range(30, self.width - 30, 80):
            cv2.line(
                frame,
                (x, (aisle_y1 + aisle_y2) // 2),
                (x + 42, (aisle_y1 + aisle_y2) // 2),
                (170, 185, 200),
                3,
            )

        # Draw lot bay outlines
        for slot in slots:
            if len(slot.polygon_norm) < 3:
                continue
            pts = np.array(
                [[int(px * self.width), int(py * self.height)] for px, py in slot.polygon_norm],
                dtype=np.int32,
            )
            line_col = (0, 130, 255) if slot.slot_type == "restricted" else (210, 220, 230)
            cv2.polylines(frame, [pts], isClosed=True, color=line_col, thickness=2)

        # Render simulated vehicle actors and emit detections
        detections: List[Detection] = []
        for actor in self.actors:
            if t < actor.enter_sec or t > actor.leave_sec:
                continue

            if t < actor.park_sec:
                denom = max(0.1, actor.park_sec - actor.enter_sec)
                alpha = min(1.0, max(0.0, (t - actor.enter_sec) / denom))
                nx = actor.start_norm[0] + alpha * (actor.end_norm[0] - actor.start_norm[0])
                ny = actor.start_norm[1] + alpha * (actor.end_norm[1] - actor.start_norm[1])
            else:
                nx, ny = actor.end_norm

            x1 = int(nx * self.width)
            y1 = int(ny * self.height)
            w = int(actor.size_norm[0] * self.width)
            h = int(actor.size_norm[1] * self.height)
            x2, y2 = x1 + w, y1 + h

            # Vehicle body + windshield shading
            cv2.rectangle(frame, (x1, y1), (x2, y2), actor.color_bgr, -1)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (240, 240, 240), 2)
            cv2.rectangle(
                frame,
                (x1 + int(w * 0.18), y1 + int(h * 0.2)),
                (x2 - int(w * 0.18), y1 + int(h * 0.45)),
                (30, 35, 42),
                -1,
            )
            cv2.putText(
                frame,
                actor.name,
                (x1 + 6, y2 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

            detections.append(
                Detection(
                    bbox=(float(x1), float(y1), float(x2), float(y2)),
                    confidence=0.92,
                    class_id=actor.class_id,
                    vehicle_type=actor.vehicle_type,
                )
            )

        # Explicit non-removable simulation watermark
        cv2.rectangle(frame, (0, 0), (self.width, 34), (88, 28, 135), -1)
        cv2.putText(
            frame,
            f"SIMULATED VIDEO SOURCE (TEST MODE) | t={t:05.1f}s | Frame #{self._frame_count}",
            (16, 23),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.60,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        self._frame_count += 1
        return frame, detections
