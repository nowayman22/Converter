# Video Converter — Design Spec

Date: 2026-07-16
Status: Approved by user (conversation review)

## Purpose

A Linux desktop GUI for converting video files with ffmpeg. Primary workflow:
camera footage in H.265 10-bit 4:2:2 converted to ProRes 422 for editing.
Also supports DNxHR, H.264, and H.265 outputs.

## Requirements

- Batch queue: add multiple files or folders, convert sequentially.
- Selectable output codec with codec-appropriate variant/quality control.
- Selectable resolution, frame rate, audio handling.
- Source and destination selection (destination folder picker).
- Per-file and overall progress, speed multiplier, ETA.
- Drag & drop, source info panel, collapsible ffmpeg log view.
- Uses system `ffmpeg`/`ffprobe` (verified present: ffmpeg n8.1.2).

## Technology

Python 3 + PySide6. No other runtime dependencies. ffmpeg is executed via
QProcess with `-progress pipe:1` for machine-readable progress; stderr is
captured for the log panel.

Rejected alternatives: hand-rolled subprocess + QThread (more plumbing, no
benefit over QProcess); ffmpeg-python library (extra dependency that only
builds argument strings).

## Structure

```
converter/
  main.py             entry point; checks ffmpeg/ffprobe availability
  ui/main_window.py   window layout, drag & drop, settings widgets
  ui/queue_model.py   Qt table model for the file queue
  core/probe.py       ffprobe wrapper -> MediaInfo (codec, resolution, fps,
                      bit depth, chroma subsampling, duration)
  core/presets.py     codec definitions and variants
  core/command.py     builds ffmpeg argument list from settings
  core/job_runner.py  QProcess manager: sequential queue execution,
                      progress parsing, Qt signals
tests/
  test_command.py     argument building per codec/variant/options
  test_progress.py    -progress output parsing
```

## UI Layout (single window)

- **Queue table** (top): file name, source summary (codec/resolution/fps),
  status, per-file progress column. Buttons: Add Files, Add Folder, Remove,
  Clear. Drag & drop of files or folders (folders scanned recursively for
  video files).
- **Source info panel**: ffprobe details for the selected row — codec,
  resolution, fps, bit depth, chroma subsampling, duration, audio streams.
- **Settings panel**:
  - Codec: ProRes / DNxHR / H.264 / H.265.
  - Variant control adapts to codec:
    - ProRes (`prores_ks -profile:v`): Proxy, LT, 422 (default), HQ,
      4444, 4444 XQ. Pixel format yuv422p10le for Proxy–HQ,
      yuv444p10le for 4444/XQ. Container .mov.
    - DNxHR (`dnxhd -profile`): dnxhr_lb, dnxhr_sq, dnxhr_hq,
      dnxhr_hqx, dnxhr_444. Container .mov.
    - H.264 (`libx264`): CRF slider (0-51, default 18), preset medium.
      Container .mp4.
    - H.265 (`libx265`): CRF slider (0-51, default 20), preset medium.
      Container .mp4.
  - Resolution: keep original / 3840x2160 / 1920x1080 / custom WxH
    (scale filter, Lanczos).
  - Frame rate: keep original / 23.976 / 24 / 25 / 29.97 / 30 / 50 /
    59.94 / 60.
  - Audio: copy / re-encode / none. Re-encode target: PCM s16le for
    ProRes and DNxHR; AAC (selectable bitrate 128-320k, default 256k)
    for H.264/H.265. "Copy" falls back to re-encode automatically if the
    source audio codec is invalid for the target container.
- **Destination**: folder picker showing current path; conflict policy
  toggle: auto-rename (`name_1.mov`) or overwrite.
- **Bottom**: Start / Cancel buttons; current-file progress bar with
  percent, speed (e.g. 1.4x), ETA; overall queue progress bar; status bar.
- **Log panel**: collapsible, shows raw ffmpeg stderr for the running job.

## Behavior

- Files probed on add; non-video/unreadable files rejected with a message.
- Progress percent = parsed `out_time` / probed duration. ETA derived from
  remaining time and reported speed.
- Queue runs one ffmpeg process at a time (encoders are internally
  multi-threaded). Output filename = source stem + target extension, in the
  destination folder.
- Cancel: kills the current process, deletes the partial output file, halts
  the queue. Remaining items stay Pending.
- Per-file failure: row marked Failed with stderr tail in tooltip and log;
  queue continues with the next file.
- Settings (codec, variant, destination, conflict policy, audio, etc.)
  persist via QSettings.

## Error Handling

- Missing ffmpeg/ffprobe at startup: error dialog, app exits.
- ffprobe failure on add: file rejected, reason in status bar.
- ffmpeg non-zero exit: Failed status, stderr tail surfaced.
- Destination not writable: checked at Start; error dialog before running.

## Testing

- Unit tests (pytest): `core/command.py` argument construction for every
  codec/variant and option combination; progress-line parser.
- Manual verification of the UI by running the app; a generated test clip
  (ffmpeg synthetic source) can be used for end-to-end conversion checks.
