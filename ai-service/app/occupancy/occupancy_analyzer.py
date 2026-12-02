"""Configurable polygon vehicle-to-slot association and temporal occupancy analyzer."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from app.tracking.vehicle_tracker import TrackState


@dataclass(frozen=True)
class SlotDefinition:
    slot_id: int
    slot_code: str
    zone: str
    slot_type: str
    polygon_norm: list[tuple[float, float]]  # normalized [0..1] vertices
    has_active_reservation: bool = False
    active_reservation_id: Optional[int] = None
    expected_vehicle_type: Optional[str] = None
    expected_plate: Optional[str] = None


@dataclass
class SlotOccupancyDecision:
    slot_id: int
    slot_code: str
    confirmed_status: str  # "available" | "occupied" | "uncertain"
    changed: bool
    previous_status: str
    matched_track: Optional[TrackState]
    overlap_iou: float
    confidence: float


def _polygon_area(pts: Sequence[Tuple[float, float]]) -> float:
    if len(pts) < 3:
        return 0.0
    area = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return abs(area) * 0.5


def _clip_polygon_to_bbox(
    poly: Sequence[Tuple[float, float]], bbox_norm: tuple[float, float, float, float]
) -> list[tuple[float, float]]:
    """Sutherland-Hodgman polygon clipping against axis-aligned rectangle."""
    x_min, y_min, x_max, y_max = bbox_norm
    output = list(poly)

    edges = [
        ("left", lambda p: p[0] >= x_min, lambda p1, p2: _intersect_x(p1, p2, x_min)),
        ("right", lambda p: p[0] <= x_max, lambda p1, p2: _intersect_x(p1, p2, x_max)),
        ("top", lambda p: p[1] >= y_min, lambda p1, p2: _intersect_y(p1, p2, y_min)),
        ("bottom", lambda p: p[1] <= y_max, lambda p1, p2: _intersect_y(p1, p2, y_max)),
    ]

    for _, inside, intersect in edges:
        input_list = output
        output = []
        if not input_list:
            break
        s = input_list[-1]
        for e in input_list:
            if inside(e):
                if not inside(s):
                    output.append(intersect(s, e))
                output.append(e)
            elif inside(s):
                output.append(intersect(s, e))
            s = e
    return output


def _intersect_x(p1: tuple[float, float], p2: tuple[float, float], x: float) -> tuple[float, float]:
    dx = p2[0] - p1[0]
    if abs(dx) < 1e-9:
        return (x, p1[1])
    t = (x - p1[0]) / dx
    return (x, p1[1] + t * (p2[1] - p1[1]))


def _intersect_y(p1: tuple[float, float], p2: tuple[float, float], y: float) -> tuple[float, float]:
    dy = p2[1] - p1[1]
    if abs(dy) < 1e-9:
        return (p1[0], y)
    t = (y - p1[1]) / dy
    return (p1[0] + t * (p2[0] - p1[0]), y)


def bbox_polygon_iou(
    bbox_px: tuple[float, float, float, float],
    polygon_norm: Sequence[Tuple[float, float]],
    frame_width: int,
    frame_height: int,
) -> float:
    """Compute intersection-over-union between pixel bbox and normalized polygon."""
    if len(polygon_norm) < 3 or frame_width <= 0 or frame_height <= 0:
        return 0.0
    x1, y1, x2, y2 = bbox_px
    bx1 = max(0.0, min(1.0, x1 / frame_width))
    by1 = max(0.0, min(1.0, y1 / frame_height))
    bx2 = max(0.0, min(1.0, x2 / frame_width))
    by2 = max(0.0, min(1.0, y2 / frame_height))
    if bx2 <= bx1 or by2 <= by1:
        return 0.0

    clipped = _clip_polygon_to_bbox(polygon_norm, (bx1, by1, bx2, by2))
    inter_area = _polygon_area(clipped)
    if inter_area <= 0.0:
        return 0.0

    poly_area = _polygon_area(polygon_norm)
    box_area = (bx2 - bx1) * (by2 - by1)
    union = poly_area + box_area - inter_area
    return inter_area / union if union > 1e-9 else 0.0


def point_in_polygon(pt: tuple[float, float], polygon: Sequence[Tuple[float, float]]) -> bool:
    x, y = pt
    inside = False
    n = len(polygon)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi):
            inside = not inside
        j = i
    return inside


@dataclass
class _SlotHysteresisState:
    current_status: str = "available"
    occupied_streak: int = 0
    empty_streak: int = 0
    uncertain_streak: int = 0
    last_track_id: Optional[int] = None


class OccupancyAnalyzer:
    """Associates tracked vehicles with configurable slot polygons using temporal smoothing."""

    def __init__(
        self,
        iou_threshold: float = 0.25,
        high_confidence: float = 0.40,
        uncertain_low_confidence: float = 0.20,
        confirm_frames: int = 3,
        departure_frames: int = 4,
    ) -> None:
        self.iou_threshold = iou_threshold
        self.high_confidence = high_confidence
        self.uncertain_low_confidence = uncertain_low_confidence
        self.confirm_frames = confirm_frames
        self.departure_frames = departure_frames
        self._states: Dict[int, _SlotHysteresisState] = {}

    def analyze(
        self,
        slots: Sequence[SlotDefinition],
        tracks: Sequence[TrackState],
        frame_width: int,
        frame_height: int,
    ) -> tuple[List[SlotOccupancyDecision], Dict[int, List[tuple[int, float]]]]:
        """Evaluate every configured slot and return track->slot IoU overlaps for violation rules."""
        track_slot_overlaps: Dict[int, List[tuple[int, float]]] = {t.track_id: [] for t in tracks}
        decisions: List[SlotOccupancyDecision] = []

        for slot in slots:
            best_track: Optional[TrackState] = None
            best_iou = 0.0

            for tr in tracks:
                iou = bbox_polygon_iou(tr.bbox, slot.polygon_norm, frame_width, frame_height)
                cx_norm = tr.centroid[0] / max(1, frame_width)
                cy_norm = tr.centroid[1] / max(1, frame_height)
                centroid_inside = point_in_polygon((cx_norm, cy_norm), slot.polygon_norm)
                effective_score = max(iou, 0.30 if centroid_inside else 0.0)

                if effective_score >= 0.12:
                    track_slot_overlaps[tr.track_id].append((slot.slot_id, effective_score))

                # Moving cars passing through edge of bay should not immediately occupy it unless stationary or strong IoU
                if effective_score >= self.iou_threshold and effective_score > best_iou:
                    if tr.is_stationary or iou >= 0.35:
                        best_iou = effective_score
                        best_track = tr

            st = self._states.setdefault(slot.slot_id, _SlotHysteresisState())
            prev_status = st.current_status

            if best_track is not None:
                if best_track.confidence >= self.high_confidence:
                    st.occupied_streak += 1
                    st.empty_streak = 0
                    st.uncertain_streak = 0
                    st.last_track_id = best_track.track_id
                    if st.occupied_streak >= self.confirm_frames:
                        st.current_status = "occupied"
                elif best_track.confidence >= self.uncertain_low_confidence:
                    st.uncertain_streak += 1
                    st.empty_streak = 0
                    if st.uncertain_streak >= self.confirm_frames and st.current_status != "occupied":
                        st.current_status = "uncertain"
                else:
                    st.empty_streak += 1
            else:
                st.occupied_streak = 0
                st.uncertain_streak = 0
                st.empty_streak += 1
                if st.empty_streak >= self.departure_frames:
                    st.current_status = "available"
                    st.last_track_id = None

            decisions.append(
                SlotOccupancyDecision(
                    slot_id=slot.slot_id,
                    slot_code=slot.slot_code,
                    confirmed_status=st.current_status,
                    changed=(st.current_status != prev_status),
                    previous_status=prev_status,
                    matched_track=best_track,
                    overlap_iou=best_iou,
                    confidence=best_track.confidence if best_track else 1.0,
                )
            )

        return decisions, track_slot_overlaps
