"""Rule-based violation evaluation with temporal confirmation and event deduplication."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from app.occupancy.occupancy_analyzer import SlotDefinition, SlotOccupancyDecision
from app.tracking.vehicle_tracker import TrackState


@dataclass(frozen=True)
class ViolationCandidate:
    event_type: str
    severity: str
    slot_id: Optional[int]
    reservation_id: Optional[int]
    tracker_id: int
    vehicle_type: str
    ai_confidence: float
    description: str
    dedup_key: str
    bbox: tuple[float, float, float, float]


@dataclass
class _RuleTimer:
    first_seen_sec: float
    last_emitted_sec: Optional[float] = None


class ViolationEngine:
    """Evaluates parking violations using tracked motion, slot types, polygons, and backend reservations."""

    def __init__(self, default_temporal_sec: float = 3.0, cooldown_sec: float = 60.0) -> None:
        self.default_temporal_sec = default_temporal_sec
        self.cooldown_sec = cooldown_sec
        self._timers: Dict[str, _RuleTimer] = {}

    def evaluate(
        self,
        *,
        slots: Sequence[SlotDefinition],
        decisions: Sequence[SlotOccupancyDecision],
        tracks: Sequence[TrackState],
        track_slot_overlaps: Dict[int, List[tuple[int, float]]],
        rules: Sequence[dict],
        timestamp_sec: float,
    ) -> List[ViolationCandidate]:
        rules_by_type = {r["rule_type"]: r for r in rules if r.get("is_enabled", True)}
        slot_by_id = {s.slot_id: s for s in slots}
        occupied_slot_ids = {
            d.slot_id for d in decisions if d.confirmed_status == "occupied"
        }

        raw_candidates: List[ViolationCandidate] = []

        # 1. Evaluate slot-level violations from confirmed occupancy decisions
        for dec in decisions:
            if dec.confirmed_status != "occupied" or dec.matched_track is None:
                continue
            slot = slot_by_id[dec.slot_id]
            tr = dec.matched_track

            # Restricted zone parking
            if slot.slot_type == "restricted" and "restricted_zone_parking" in rules_by_type:
                rule = rules_by_type["restricted_zone_parking"]
                if tr.confidence >= rule.get("min_confidence", 0.40):
                    raw_candidates.append(
                        ViolationCandidate(
                            event_type="restricted_zone_parking",
                            severity=rule.get("severity", "critical"),
                            slot_id=slot.slot_id,
                            reservation_id=None,
                            tracker_id=tr.track_id,
                            vehicle_type=tr.vehicle_type,
                            ai_confidence=tr.confidence,
                            description=(
                                f"Stationary {tr.vehicle_type} (Track #{tr.track_id}) "
                                f"detected in restricted bay {slot.slot_code}."
                            ),
                            dedup_key=f"restricted:{slot.slot_id}:t{tr.track_id}",
                            bbox=tr.bbox,
                        )
                    )
                continue

            # Permit / EV / VIP / Disabled unauthorized parking when unreserved
            if (
                slot.slot_type in ("vip", "disabled", "ev")
                and not slot.has_active_reservation
                and "unauthorized_parking" in rules_by_type
            ):
                rule = rules_by_type["unauthorized_parking"]
                if tr.confidence >= rule.get("min_confidence", 0.45):
                    raw_candidates.append(
                        ViolationCandidate(
                            event_type="unauthorized_parking",
                            severity=rule.get("severity", "high"),
                            slot_id=slot.slot_id,
                            reservation_id=None,
                            tracker_id=tr.track_id,
                            vehicle_type=tr.vehicle_type,
                            ai_confidence=tr.confidence,
                            description=(
                                f"Unreserved {tr.vehicle_type} (Track #{tr.track_id}) occupied "
                                f"{slot.slot_type.upper()} slot {slot.slot_code} without active reservation."
                            ),
                            dedup_key=f"unauthorized:{slot.slot_id}:t{tr.track_id}",
                            bbox=tr.bbox,
                        )
                    )

            # Reservation conflict check when active reservation specifies a different vehicle type
            if (
                slot.has_active_reservation
                and slot.expected_vehicle_type
                and tr.vehicle_type != slot.expected_vehicle_type
                and "reservation_conflict" in rules_by_type
            ):
                rule = rules_by_type["reservation_conflict"]
                if tr.confidence >= rule.get("min_confidence", 0.45):
                    raw_candidates.append(
                        ViolationCandidate(
                            event_type="reservation_conflict",
                            severity=rule.get("severity", "high"),
                            slot_id=slot.slot_id,
                            reservation_id=slot.active_reservation_id,
                            tracker_id=tr.track_id,
                            vehicle_type=tr.vehicle_type,
                            ai_confidence=tr.confidence,
                            description=(
                                f"Reserved slot {slot.slot_code} expected {slot.expected_vehicle_type} "
                                f"but detected {tr.vehicle_type} (Track #{tr.track_id})."
                            ),
                            dedup_key=f"res_conflict:{slot.slot_id}:t{tr.track_id}",
                            bbox=tr.bbox,
                        )
                    )

        # 2. Evaluate track-level spatial violations (straddling, double parking, outside space)
        for tr in tracks:
            if not tr.is_stationary:
                continue
            overlaps = sorted(
                track_slot_overlaps.get(tr.track_id, []),
                key=lambda item: item[1],
                reverse=True,
            )

            # Wrong-slot / straddling two bays
            if len(overlaps) >= 2 and overlaps[1][1] >= 0.18 and "wrong_slot_parking" in rules_by_type:
                rule = rules_by_type["wrong_slot_parking"]
                primary_slot = slot_by_id[overlaps[0][0]]
                secondary_slot = slot_by_id[overlaps[1][0]]
                if tr.confidence >= rule.get("min_confidence", 0.45):
                    raw_candidates.append(
                        ViolationCandidate(
                            event_type="wrong_slot_parking",
                            severity=rule.get("severity", "medium"),
                            slot_id=primary_slot.slot_id,
                            reservation_id=primary_slot.active_reservation_id,
                            tracker_id=tr.track_id,
                            vehicle_type=tr.vehicle_type,
                            ai_confidence=tr.confidence,
                            description=(
                                f"Vehicle (Track #{tr.track_id}) is straddling bay boundary "
                                f"between {primary_slot.slot_code} and {secondary_slot.slot_code}."
                            ),
                            dedup_key=f"wrong_slot:{primary_slot.slot_id}:t{tr.track_id}",
                            bbox=tr.bbox,
                        )
                    )
                continue

            # Stationary vehicle outside designated parking bays
            max_iou = overlaps[0][1] if overlaps else 0.0
            if max_iou < 0.15:
                if occupied_slot_ids and "double_parking" in rules_by_type:
                    rule = rules_by_type["double_parking"]
                    if tr.confidence >= rule.get("min_confidence", 0.45):
                        raw_candidates.append(
                            ViolationCandidate(
                                event_type="double_parking",
                                severity=rule.get("severity", "high"),
                                slot_id=None,
                                reservation_id=None,
                                tracker_id=tr.track_id,
                                vehicle_type=tr.vehicle_type,
                                ai_confidence=tr.confidence,
                                description=(
                                    f"Stationary {tr.vehicle_type} (Track #{tr.track_id}) is "
                                    f"double-parked / blocking driving aisle adjacent to occupied bays."
                                ),
                                dedup_key=f"double_park:t{tr.track_id}",
                                bbox=tr.bbox,
                            )
                        )
                elif "outside_designated_space" in rules_by_type:
                    rule = rules_by_type["outside_designated_space"]
                    if tr.confidence >= rule.get("min_confidence", 0.45):
                        raw_candidates.append(
                            ViolationCandidate(
                                event_type="outside_designated_space",
                                severity=rule.get("severity", "medium"),
                                slot_id=None,
                                reservation_id=None,
                                tracker_id=tr.track_id,
                                vehicle_type=tr.vehicle_type,
                                ai_confidence=tr.confidence,
                                description=(
                                    f"Stationary {tr.vehicle_type} (Track #{tr.track_id}) "
                                    f"stopped outside designated parking polygons."
                                ),
                                dedup_key=f"outside_space:t{tr.track_id}",
                                bbox=tr.bbox,
                            )
                        )

        # 3. Apply temporal verification + deduplication cooldown
        active_keys = {c.dedup_key for c in raw_candidates}
        for stale_key in [k for k in self._timers if k not in active_keys]:
            timer = self._timers[stale_key]
            if timer.last_emitted_sec is None or (timestamp_sec - timer.last_emitted_sec) > self.cooldown_sec:
                del self._timers[stale_key]

        verified: List[ViolationCandidate] = []
        for cand in raw_candidates:
            rule_cfg = rules_by_type.get(cand.event_type, {})
            req_sec = float(rule_cfg.get("temporal_threshold_seconds", self.default_temporal_sec))
            timer = self._timers.get(cand.dedup_key)
            if timer is None:
                self._timers[cand.dedup_key] = _RuleTimer(first_seen_sec=timestamp_sec)
                continue

            elapsed = timestamp_sec - timer.first_seen_sec
            if elapsed < req_sec:
                continue

            if (
                timer.last_emitted_sec is not None
                and (timestamp_sec - timer.last_emitted_sec) < self.cooldown_sec
            ):
                continue

            timer.last_emitted_sec = timestamp_sec
            verified.append(cand)

        return verified
