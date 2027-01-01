"""Tests for segment math and silencedetect parsing (no ffmpeg needed)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from silence_cutter.core import Segment, build_filter_complex, keep_segments, parse_silencedetect

SAMPLE_STDERR = """
[silencedetect @ 0x55] silence_start: 2.001
[silencedetect @ 0x55] silence_end: 4.000 | silence_duration: 1.999
[silencedetect @ 0x55] silence_start: 6.500
[silencedetect @ 0x55] silence_end: 7.250 | silence_duration: 0.750
"""


def test_parse_silencedetect():
    silences = parse_silencedetect(SAMPLE_STDERR, total_duration=10.0)
    assert silences == [Segment(2.001, 4.0), Segment(6.5, 7.25)]


def test_parse_trailing_silence_closed_at_duration():
    stderr = "[silencedetect @ 0x1] silence_start: 8.0\n"
    assert parse_silencedetect(stderr, 10.0) == [Segment(8.0, 10.0)]


def test_parse_no_silence():
    assert parse_silencedetect("frame= 100 fps=30", 10.0) == []


def test_keep_segments_basic_with_pad():
    keeps = keep_segments([Segment(2.0, 4.0)], total_duration=6.0, pad=0.1)
    assert keeps == [Segment(0.0, 2.1), Segment(3.9, 6.0)]


def test_keep_segments_no_silence_keeps_everything():
    assert keep_segments([], total_duration=12.5) == [Segment(0.0, 12.5)]


def test_keep_segments_all_silence_keeps_nothing():
    assert keep_segments([Segment(0.0, 10.0)], total_duration=10.0) == []


def test_keep_segments_leading_and_trailing_silence_trimmed():
    keeps = keep_segments(
        [Segment(0.0, 1.5), Segment(8.0, 10.0)], total_duration=10.0, pad=0.1
    )
    assert keeps == [Segment(1.4, 8.1)]


def test_keep_segments_merges_close_segments():
    # A 0.2s pause with 0.08 pad each side leaves a 0.04s gap -> merged.
    keeps = keep_segments([Segment(2.0, 2.2)], total_duration=5.0, pad=0.08)
    assert keeps == [Segment(0.0, 5.0)]


def test_build_filter_complex():
    graph = build_filter_complex([Segment(0.0, 2.1), Segment(3.9, 6.0)])
    assert "trim=start=0.000:end=2.100" in graph
    assert "atrim=start=3.900:end=6.000" in graph
    assert "concat=n=2:v=1:a=1[outv][outa]" in graph
