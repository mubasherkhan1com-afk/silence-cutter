# silence-cutter

![silence-cutter](docs/social-preview.png)

**Auto-cut silence and pauses from talking-head videos — jump-cut style, one command.**

You record a 90-second take, but 25 of those seconds are you pausing, breathing
and thinking. silence-cutter finds those pauses with FFmpeg's `silencedetect`
filter and cuts them out, so the result is tight, fast and ready to caption.
Pure Python standard library plus the `ffmpeg` binary — no pip dependencies,
no API keys, works offline.

## Features

- Detects pauses with FFmpeg `silencedetect` (threshold and minimum length are yours to tune)
- Keeps a small pad of breathing room around every cut so words are never clipped
- Merges segments that end up too close together, avoiding micro-cuts
- `--dry-run` shows exactly what would be kept and how much time you'd save, before writing anything
- `--json` report for scripts and pipelines
- No-silence files are stream-copied untouched; all-silence files fail with a clear message
- Importable API: `detect_silences()`, `keep_segments()`, `cut_video()`

## Install

You need Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html) on your PATH.

```bash
git clone https://github.com/mubasherkhan1com-afk/silence-cutter.git
cd silence-cutter
python -m silence_cutter --help
```

## Usage

Cut the pauses out of a raw take:

```bash
python -m silence_cutter raw.mp4 -o tight.mp4
```

Preview first — see the keep segments and time saved without writing a file:

```bash
python -m silence_cutter raw.mp4 --dry-run
```

Real output from a 12-second test clip with three pauses:

```text
Input:          raw.mp4 (12.00s)
Silences found: 3
Segments kept:  3
  keep    0.00s ->    2.08s
  keep    3.92s ->    6.58s
  keep    7.92s ->   10.08s
Time saved:     5.10s
```

The cut file came out at 6.93s — 12.00s in, 5.10s of silence removed.

Tune it for your recording:

```bash
# Noisy room: only cut really quiet parts, and only pauses over half a second
python -m silence_cutter raw.mp4 -o tight.mp4 --threshold -28dB --min-silence 0.5

# Very tight edit: less breathing room around cuts
python -m silence_cutter raw.mp4 -o tight.mp4 --pad 0.03

# Machine-readable report
python -m silence_cutter raw.mp4 -o tight.mp4 --json
```

## Options

| Option | Default | What it does |
| --- | --- | --- |
| `-o, --output` | — | Output file (required unless `--dry-run`) |
| `--threshold` | `-35dB` | Volume below which audio counts as silence |
| `--min-silence` | `0.35` | Shortest pause to cut, in seconds |
| `--pad` | `0.08` | Breathing room kept around each cut, in seconds |
| `--dry-run` | off | Analyse only; print keep segments and time saved |
| `--json` | off | Print the report as JSON |

## How it works

1. `ffprobe` reads the duration.
2. `ffmpeg -af silencedetect=noise=<threshold>:d=<min-silence>` reports every silent span.
3. The silences are inverted into keep segments, padded on both sides and merged when too close.
4. One `filter_complex` graph (`trim`/`atrim` + `concat`) cuts and rejoins the pieces, re-encoding to H.264/AAC with faststart.

## Use it from Python

```python
from silence_cutter import cut_video, detect_silences, keep_segments

report = cut_video("raw.mp4", "tight.mp4", threshold="-32dB")
print(report["time_saved"], "seconds of silence removed")

silences, total = detect_silences("raw.mp4")
keeps = keep_segments(silences, total, pad=0.1)
```

## History

This started as a personal production script — I edit short-form talking-head
videos every day and was cutting pauses by hand. It worked well enough in my
own pipeline that I cleaned it up and open-sourced it for other creators.

## Limitations

- It cuts on volume, not meaning: a quiet-but-important word below the threshold can be cut. Use `--dry-run` and adjust `--threshold` for your mic and room.
- Background music under speech defeats silence detection — cut first, add music after.
- Output is re-encoded (H.264 CRF 18 / AAC 192k), so it is not a lossless trim.
- One audio stream is assumed; multi-track recordings should be mixed down first.

## Roadmap

- [ ] Loudness-normalised detection for uneven recordings
- [ ] Optional crossfade at cut points
- [ ] Batch mode for a folder of takes
- [ ] EDL/XML export for finishing in a desktop editor

## Contributing

Issues and pull requests are welcome — especially threshold presets that work
well for common mics and rooms. Run the tests with `python -m pytest tests`
(they cover the segment math and `silencedetect` parsing, no media files needed).

## License

MIT — see [LICENSE](LICENSE).
