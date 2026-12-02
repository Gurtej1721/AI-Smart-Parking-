"""Video input, simulator, and annotation exports."""

from .annotator import encode_frame_base64, encode_frame_jpeg, render_annotated_frame
from .simulator import SimulatedVideoSource
from .source_manager import VideoSourceError, VideoSourceReader

__all__ = [
    "SimulatedVideoSource",
    "VideoSourceError",
    "VideoSourceReader",
    "encode_frame_base64",
    "encode_frame_jpeg",
    "render_annotated_frame",
]
