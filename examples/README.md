# Examples

## 1. Tighten a raw take

```bash
python -m silence_cutter raw.mp4 -o tight.mp4
```

## 2. Preview before cutting

Always worth it on a new mic or room — check the segments look sane:

```bash
python -m silence_cutter raw.mp4 --dry-run
```

```text
Input:          raw.mp4 (12.00s)
Silences found: 3
Segments kept:  3
  keep    0.00s ->    2.08s
  keep    3.92s ->    6.58s
  keep    7.92s ->   10.08s
Time saved:     5.10s
```

## 3. Noisy room

Raise the threshold so room tone does not count as speech, and only cut
pauses longer than half a second:

```bash
python -m silence_cutter raw.mp4 -o tight.mp4 --threshold -28dB --min-silence 0.5
```

## 4. Quiet, careful speaker

Lower the threshold so soft words survive, keep more breathing room:

```bash
python -m silence_cutter raw.mp4 -o tight.mp4 --threshold -45dB --pad 0.15
```

## 5. In a pipeline

```bash
python -m silence_cutter raw.mp4 -o tight.mp4 --json > report.json
```

The JSON report includes input/output durations, `time_saved`, and every
keep segment, so the next step (captions, resizing, upload) can use them.
