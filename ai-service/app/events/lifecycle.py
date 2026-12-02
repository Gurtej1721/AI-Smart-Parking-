"""Event emission deduplication and lifecycle tracking."""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class SlotEventState:
    last_sent_status: str
    last_sent_ts: float


class EventLifecycleTracker:
    """Prevents redundant backend occupancy event spam for unchanging slot state."""

    def __init__(self, resend_interval_sec: float = 30.0) -> None:
        self.resend_interval_sec = resend_interval_sec
        self._slot_states: Dict[int, SlotEventState] = {}

    def should_emit_occupancy(
        self, slot_id: int, status: str, timestamp_sec: float, changed: bool
    ) -> bool:
        prev = self._slot_states.get(slot_id)
        if prev is None:
            self._slot_states[slot_id] = SlotEventState(
                last_sent_status=status, last_sent_ts=timestamp_sec
            )
            return status != "available"
        if changed or prev.last_sent_status != status:
            self._slot_states[slot_id] = SlotEventState(
                last_sent_status=status, last_sent_ts=timestamp_sec
            )
            return True
        if (timestamp_sec - prev.last_sent_ts) >= self.resend_interval_sec and status != "available":
            prev.last_sent_ts = timestamp_sec
            return True
        return False
