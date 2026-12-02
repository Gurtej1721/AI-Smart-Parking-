"""Annotated video frame renderer and evidence snapshot encoder."""

import base64
from typing import Sequence

import cv2
import numpy as np

from app.occupancy.occupancy_analyzer import SlotDefinition, SlotOccupancyDecision
from app.tracking.vehicle_tracker import TrackState
from app.violations.violation_engine import ViolationCandidate


def render_annotated_frame(
    frame_bgr: np.ndarray,
    *,
    slots: Sequence[SlotDefinition],
    decisions: Sequence[SlotOccupancyDecision],
    tracks: Sequence[TrackState],
    violations: Sequence[ViolationCandidate],
    is_simulated: bool,
) -> np.ndarray:
    canvas = frame_bgr.copy()
    h, w = canvas.shape[:2]
    decision_by_slot = {d.slot_id: d for d in decisions}
    violated_slot_ids = {v.slot_id for v in violations if v.slot_id is not None}

    # 1. Draw slot polygons & occupancy labels
    for slot in slots:
        if len(slot.polygon_norm) < 3:
            continue
        pts = np.array(
            [[int(px * w), int(py * h)] for px, py in slot.polygon_norm],
            dtype=np.int32,
        )
        dec = decision_by_slot.get(slot.slot_id)
        status = dec.confirmed_status if dec else "available"

        if slot.slot_id in violated_slot_ids:
            color = (0, 140, 255)  # Orange (BGR)
            label = f"{slot.slot_code} VIOLATION"
        elif status == "occupied":
            color = (48, 48, 235)  # Red
            label = f"{slot.slot_code} OCCUPIED"
        elif status == "uncertain":
            color = (128, 128, 128)  # Grey
            label = f"{slot.slot_code} UNCERTAIN"
        elif slot.has_active_reservation:
            color = (235, 130, 48)  # Blue
            label = f"{slot.slot_code} RESERVED"
        else:
            color = (100, 195, 45)  # Green
            label = f"{slot.slot_code} FREE"

        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=3)
        x_lbl, y_lbl = int(pts[0][0]) + 4, max(20, int(pts[0][1]) + 20)
        cv2.putText(
            canvas,
            label,
            (x_lbl, y_lbl),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.50,
            color,
            2,
            cv2.LINE_AA,
        )

    # 2. Draw tracked vehicle bounding boxes & ByteTrack IDs
    for tr in tracks:
        x1, y1, x2, y2 = [int(v) for v in tr.bbox]
        box_color = (0, 220, 255) if tr.is_stationary else (255, 200, 0)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), box_color, 2)
        state_tag = "PARKED" if tr.is_stationary else "MOVING"
        caption = f"ID #{tr.track_id} | {tr.vehicle_type} {tr.confidence:.2f} [{state_tag}]"
        cv2.rectangle(canvas, (x1, max(0, y1 - 22)), (x1 + len(caption) * 7 + 8, y1), box_color, -1)
        cv2.putText(
            canvas,
            caption,
            (x1 + 4, max(14, y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (15, 23, 42),
            1,
            cv2.LINE_AA,
        )

    # 3. Violation banner overlay
    if violations:
        banner_text = " | ".join(
            f"ALERT: {v.event_type.upper()}" for v in violations[:3]
        )
        cv2.rectangle(canvas, (0, h - 38), (w, h), (0, 90, 220), -1)
        cv2.putText(
            canvas,
            banner_text,
            (16, h - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.60,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

    if is_simulated:
        cv2.putText(
            canvas,
            "SIMULATED",
            (w - 140, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.60,
            (255, 200, 255),
            2,
            cv2.LINE_AA,
        )

    return canvas


def encode_frame_jpeg(frame_bgr: np.ndarray, quality: int = 80) -> bytes:
    ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError("Failed to encode frame as JPEG.")
    return buf.tobytes()


def encode_frame_base64(frame_bgr: np.ndarray, quality: int = 75) -> str:
    return base64.b64encode(encode_frame_jpeg(frame_bgr, quality=quality)).decode("ascii")
