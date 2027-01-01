"""silence-cutter: auto-cut silence from talking-head videos.

Example:
    >>> from silence_cutter import cut_video
    >>> report = cut_video("raw.mp4", "tight.mp4")
    >>> report["time_saved"]
"""

from .core import (
    Segment,
    SilenceCutterError,
    cut_video,
    detect_silences,
    keep_segments,
)

__version__ = "0.1.0"
__all__ = [
    "Segment",
    "SilenceCutterError",
    "cut_video",
    "detect_silences",
    "keep_segments",
    "__version__",
]
