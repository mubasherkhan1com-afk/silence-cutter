# Changelog

## 0.1.0

- First public release.
- Silence detection via FFmpeg `silencedetect` with configurable threshold and minimum pause length.
- Keep-segment padding and merging to avoid clipped words and micro-cuts.
- `--dry-run` preview with keep segments and time saved.
- `--json` machine-readable report.
- Python API: `detect_silences()`, `keep_segments()`, `cut_video()`.
