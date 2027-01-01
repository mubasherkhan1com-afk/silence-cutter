"""Core logic: silence detection, keep-segment math, and cutting.

Pure standard library. All media work is delegated to the ``ffmpeg`` /
``ffprobe`` binaries, which must be on PATH.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    """A span of time in seconds."""

    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


class SilenceCutterError(RuntimeError):
    """Raised when ffmpeg is missing or a media operation fails."""


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise SilenceCutterError(
            "ffmpeg not found on PATH. Install it first: https://ffmpeg.org/download.html"
        )


_SILENCE_START = re.compile(r"silence_start:\s*([0-9.]+)")
_SILENCE_END = re.compile(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)")


def parse_silencedetect(stderr: str, total_duration: float) -> list[Segment]:
    """Parse ffmpeg ``silencedetect`` stderr into silence segments.

    A trailing silence that runs to the end of the file has a
    ``silence_start`` with no matching ``silence_end``; it is closed at
    ``total_duration``.
    """
    silences: list[Segment] = []
    pending_start: float | None = None
    for line in stderr.splitlines():
        start_match = _SILENCE_START.search(line)
        if start_match:
            pending_start = float(start_match.group(1))
            continue
        end_match = _SILENCE_END.search(line)
        if end_match and pending_start is not None:
            silences.append(Segment(pending_start, float(end_match.group(1))))
            pending_start = None
    if pending_start is not None:
        silences.append(Segment(pending_start, total_duration))
    return silences


def probe_duration(path: str) -> float:
    """Return media duration in seconds via ffprobe."""
    if shutil.which("ffprobe") is None:
        raise SilenceCutterError("ffprobe not found on PATH (it ships with ffmpeg).")
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SilenceCutterError(f"ffprobe failed for {path!r}: {result.stderr.strip()}")
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise SilenceCutterError(f"Could not read duration of {path!r}.") from exc


def detect_silences(
    path: str,
    threshold: str = "-35dB",
    min_silence: float = 0.35,
) -> tuple[list[Segment], float]:
    """Detect silent spans in ``path``.

    Returns ``(silences, total_duration)``. ``threshold`` is an ffmpeg
    volume value such as ``"-35dB"``; anything quieter counts as silence.
    ``min_silence`` is the shortest pause (seconds) worth reporting.
    """
    _require_ffmpeg()
    total = probe_duration(path)
    result = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", path,
            "-af", f"silencedetect=noise={threshold}:d={min_silence}",
            "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    # ffmpeg exits 0 here; a nonzero code means the input was unreadable.
    if result.returncode != 0 and "silence_start" not in result.stderr:
        raise SilenceCutterError(
            f"ffmpeg could not analyse {path!r}: {result.stderr.strip()[-500:]}"
        )
    return parse_silencedetect(result.stderr, total), total


def keep_segments(
    silences: list[Segment],
    total_duration: float,
    pad: float = 0.08,
    merge_gap: float = 0.15,
) -> list[Segment]:
    """Invert silences into the segments worth keeping.

    ``pad`` keeps a little breathing room on both sides of every cut so
    words are not clipped. Segments separated by less than ``merge_gap``
    seconds after padding are merged, which avoids micro-cuts.
    """
    if total_duration <= 0:
        return []
    keeps: list[Segment] = []
    cursor = 0.0
    for silence in sorted(silences, key=lambda s: s.start):
        keep_end = min(total_duration, silence.start + pad)
        keep_start = max(0.0, cursor - pad) if cursor > 0 else 0.0
        # Skip the pad-only blip when the file opens with silence.
        if keep_end > keep_start and not (cursor == 0.0 and silence.start <= pad):
            keeps.append(Segment(round(keep_start, 3), round(keep_end, 3)))
        cursor = silence.end
    tail_start = max(0.0, cursor - pad) if silences else 0.0
    # Skip the pad-only blip when the file ends with silence.
    ends_silent = bool(silences) and cursor >= total_duration - pad
    if total_duration > tail_start and not ends_silent:
        keeps.append(Segment(round(tail_start, 3), round(total_duration, 3)))

    merged: list[Segment] = []
    for seg in keeps:
        if merged and seg.start - merged[-1].end <= merge_gap:
            merged[-1] = Segment(merged[-1].start, max(merged[-1].end, seg.end))
        else:
            merged.append(seg)
    return [s for s in merged if s.duration > 0.01]


def build_filter_complex(segments: list[Segment]) -> str:
    """Build the trim/atrim + concat filtergraph for ``segments``."""
    parts: list[str] = []
    labels: list[str] = []
    for i, seg in enumerate(segments):
        parts.append(
            f"[0:v]trim=start={seg.start:.3f}:end={seg.end:.3f},setpts=PTS-STARTPTS[v{i}]"
        )
        parts.append(
            f"[0:a]atrim=start={seg.start:.3f}:end={seg.end:.3f},asetpts=PTS-STARTPTS[a{i}]"
        )
        labels.append(f"[v{i}][a{i}]")
    parts.append(
        "".join(labels) + f"concat=n={len(segments)}:v=1:a=1[outv][outa]"
    )
    return ";".join(parts)


def cut_video(
    input_path: str,
    output_path: str,
    threshold: str = "-35dB",
    min_silence: float = 0.35,
    pad: float = 0.08,
) -> dict:
    """Cut silences from ``input_path`` into ``output_path``.

    Returns a report dict with durations, segments kept and time saved.
    Raises :class:`SilenceCutterError` if the whole file is silent.
    """
    silences, total = detect_silences(input_path, threshold, min_silence)
    keeps = keep_segments(silences, total, pad=pad)
    if not keeps:
        raise SilenceCutterError(
            "The whole file looks silent at this threshold — nothing to keep. "
            "Try a lower threshold, e.g. --threshold -45dB."
        )
    kept = sum(s.duration for s in keeps)
    report = {
        "input": input_path,
        "output": output_path,
        "input_duration": round(total, 3),
        "output_duration": round(kept, 3),
        "time_saved": round(total - kept, 3),
        "silences_found": len(silences),
        "segments_kept": len(keeps),
        "segments": [{"start": s.start, "end": s.end} for s in keeps],
        "threshold": threshold,
        "min_silence": min_silence,
        "pad": pad,
    }
    if len(keeps) == 1 and keeps[0].start == 0.0 and abs(keeps[0].end - total) < 0.05:
        # Nothing to cut: stream-copy so the file is identical quality.
        cmd = ["ffmpeg", "-y", "-hide_banner", "-i", input_path,
               "-c", "copy", output_path]
    else:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-i", input_path,
            "-filter_complex", build_filter_complex(keeps),
            "-map", "[outv]", "-map", "[outa]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            output_path,
        ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SilenceCutterError(
            f"ffmpeg failed while cutting: {result.stderr.strip()[-500:]}"
        )
    return report
