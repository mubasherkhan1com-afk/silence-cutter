"""Command-line interface for silence-cutter."""

from __future__ import annotations

import argparse
import json
import sys

from .core import SilenceCutterError, cut_video, detect_silences, keep_segments


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="silence-cutter",
        description="Auto-cut silence and pauses from a talking-head video "
        "(jump-cut style) using FFmpeg silencedetect.",
    )
    parser.add_argument("input", help="input video file")
    parser.add_argument("-o", "--output", help="output video file (required unless --dry-run)")
    parser.add_argument(
        "--threshold", default="-35dB",
        help="volume below which audio counts as silence (default: -35dB)",
    )
    parser.add_argument(
        "--min-silence", type=float, default=0.35,
        help="shortest pause to cut, in seconds (default: 0.35)",
    )
    parser.add_argument(
        "--pad", type=float, default=0.08,
        help="breathing room kept around each cut, in seconds (default: 0.08)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="only analyse: print keep segments and time saved, write nothing",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="print the report as JSON",
    )
    return parser


def _print_report(report: dict) -> None:
    print(f"Input:          {report['input']} ({report['input_duration']:.2f}s)")
    if report.get("output"):
        print(f"Output:         {report['output']} ({report['output_duration']:.2f}s)")
    print(f"Silences found: {report['silences_found']}")
    print(f"Segments kept:  {report['segments_kept']}")
    for seg in report["segments"]:
        print(f"  keep {seg['start']:7.2f}s -> {seg['end']:7.2f}s")
    print(f"Time saved:     {report['time_saved']:.2f}s")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.dry_run:
            silences, total = detect_silences(args.input, args.threshold, args.min_silence)
            keeps = keep_segments(silences, total, pad=args.pad)
            kept = sum(s.duration for s in keeps)
            report = {
                "input": args.input,
                "output": None,
                "input_duration": round(total, 3),
                "output_duration": round(kept, 3),
                "time_saved": round(total - kept, 3),
                "silences_found": len(silences),
                "segments_kept": len(keeps),
                "segments": [{"start": s.start, "end": s.end} for s in keeps],
                "threshold": args.threshold,
                "min_silence": args.min_silence,
                "pad": args.pad,
                "dry_run": True,
            }
        else:
            if not args.output:
                print("error: -o/--output is required unless --dry-run", file=sys.stderr)
                return 2
            report = cut_video(
                args.input, args.output,
                threshold=args.threshold,
                min_silence=args.min_silence,
                pad=args.pad,
            )
    except SilenceCutterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_report(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
