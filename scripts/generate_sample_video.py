"""Generate a sample MP4 parking lot video for manual upload & AI pipeline testing."""

import sys
from pathlib import Path

import cv2

ROOT_DIR = Path(__file__).resolve().parents[1]
AI_DIR = ROOT_DIR / "ai-service"
if str(AI_DIR) not in sys.path:
    sys.path.insert(0, str(AI_DIR))

from app.occupancy.occupancy_analyzer import SlotDefinition  # noqa: E402
from app.video.simulator import SimulatedVideoSource  # noqa: E402
import json  # noqa: E402


def main(output_path: Path | None = None) -> Path:
    dest = output_path or (ROOT_DIR / "scripts" / "sample_parking_lot.mp4")
    dest.parent.mkdir(parents=True, exist_ok=True)

    cfg = json.loads((AI_DIR / "configs" / "default_slots.json").read_text(encoding="utf-8"))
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

    fps = 10
    duration_sec = 15
    sim = SimulatedVideoSource(width=1280, height=720)
    writer = cv2.VideoWriter(str(dest), cv2.VideoWriter_fourcc(*"mp4v"), fps, (1280, 720))

    try:
        for i in range(fps * duration_sec):
            frame, _ = sim.render_frame(i / float(fps), slots)
            writer.write(frame)
    finally:
        writer.release()

    print(f"Sample video created at: {dest}")
    return dest


if __name__ == "__main__":
    main()
