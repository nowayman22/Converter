# Converter UI Redesign — Design Spec

Date: 2026-08-01
Status: Approved by user (visual mockup review, three iterations)

## Purpose

Redesign the Converter window from the default-Qt form layout to a dense
pro-tool UI: header bar, a compact top settings strip with popover sheets,
a dominant queue table, a full-height source pane, and a bottom action bar
whose columns align with the content above. All existing behavior (batch
queue, codec/variant settings, ffmpeg run, progress, cancel, persistence)
is preserved; this is a presentation-layer rework.

Approved direction (from mockup screens in
`.superpowers/brainstorm/1065618-1785584465/content/`):
`layout.html` option B (top settings strip), `strip.html` option B
(popover sheets), refined in `composite-v3.html` (aligned bottom bar,
matched Start/Cancel, full-height source pane).

## Motivation

User-selected drivers: looks dated, cluttered / hard to scan, poor workflow
fit. Typical session is batch: add files, set settings once, Start. The
queue must be the visual centerpiece; settings stay reachable but compact.

## Layout

```
┌────────────────────────────────────────────────────────────┐
│ ▦ Converter                         header (slim, ~32px)    │
├────────────────────────────────────────────────────────────┤
│ Codec ▾  CRF 18 ▾  Res ▾  FPS ▾  Audio ▾      dest ▾       │   settings strip
├───────────────────────────────┬────────────────────────────┤
│  File │ Source │ Status │ %   │ SOURCE                     │   queue (grow)
│  a009c022.mov  ProRes… Running│  a009c022.mov              │   + source pane
│  a009c023.mov  …       Queued │  H.264 · 4K                │   (fixed width,
│  …                            │  …         …               │    full height)
│  [+ Files][+ Folder][Remove]  │  ▓▓▓▓▓▓░░ 63% · 1.4x       │
│  [Clear] (toolbar, top-right) │                             │
├───────────────────────────────┴────────────────────────────┤
│ ▶ Start │ Cancel │ 2/12 ▓▓░░ (grow) │ 1.4x · 02:13 │ Log ▾ │   action bar
├────────────────────────────────────────────────────────────┤
│ ffmpeg log (collapsible drawer)                            │
└────────────────────────────────────────────────────────────┘
```

Key alignment rule: the action bar mirrors the columns above. The right
segment (`1.4x · 02:13` + `Log ▾`) is the same fixed width as the source
pane, so the overall-progress bar lines up directly under the queue table.

## Components

### Settings strip (`converter/ui/settings_strip.py`, new)

A single-row `QWidget` with five field chips and one destination chip.
A field chip is a `QToolButton` showing `Label ▾ CurrentValue` (e.g.
`Codec ▾ H.264`). Clicking a chip opens a popover anchored beneath it;
re-click or Escape closes it.

Popover (`FieldPopover`): a frameless `Qt.Popup` window positioned under
the chip (clamped to the window edge), containing a page chosen per field,
reused across fields via a `QStackedWidget`. Closes on Escape, on
focus-out, or when the strip loses activation. Content per field:

- **Codec**: ProRes / DNxHR / H.264 / H.265 (as today).
- **Quality** (label flips): variant list when the codec has variants
  (ProRes, DNxHR), else a CRF slider with live value (H.264, H.265).
  Defaults per codec unchanged (`presets.DEFAULT_VARIANT`, `DEFAULT_CRF`).
- **Resolution**: preset list (`presets.RESOLUTION_PRESETS`) + Custom,
  which reveals W×H spinboxes inside the same popover.
- **Frame rate**: preset list (`presets.FPS_PRESETS`).
- **Audio**: mode list (copy / encode / none); an AAC bitrate selector
  appears only when the codec is H.264/H.265 (ProRes/DNxHR encode is fixed
  PCM s16le, matching `converter/core/presets.py`).
- **Destination** (right end of strip): popover with read-only path field,
  Browse (folder picker), and `Overwrite existing files` toggle.

The strip owns the popover and produces a `ConversionSettings` (same
dataclass as today) whenever anything changes; it emits a
`settings_changed` signal. It replaces `_current_settings()` and the old
`QGroupBox` form in `main_window.py`.

### Queue table (existing `queue_model.py`, extended)

Columns stay `File | Source | Status | Progress`. Two additions:

- Status styling: the model returns the theme color for the Status column
  via Qt `ForegroundRole` (Running = accent, Done = muted accent, Failed /
  Cancelled = `selection_background` orange). Running and Failed are also
  bold. No background paints — colored text keeps rows scannable in the
  dense table.
- Progress column renders a mini bar through a `QStyledItemDelegate`
  (`converter/ui/progress_delegate.py`, new) painting a track + accent
  fill at the cell's `progress` value, instead of the literal "63%" text.

Queue toolbar above the table (right-aligned, dense chips): `Add Files`,
`Add Folder`, `Remove`, `Clear`. Drag & drop onto the table is unchanged.

### Source pane (`converter/ui/source_pane.py`, new)

A fixed-width (≈170px) vertical `QWidget`, full height of the queue row:
header `SOURCE`, probe details of the selected row (same fields as today),
and a bottom-pinned block with the running job's per-file progress bar,
speed, and ETA (`▓▓▓▓▓▓░░ 63% · 1.4x · 02:13`) — the per-file stats that
today live in the bottom bar. Empty state: `Select a file to see details.`

### Header bar

Slim (~32px) `QWidget` at the top: app icon mark + `Converter`, bottom
hairline border. No fake window controls (the WM provides those). Adds the
pro-tool structure without taking space.

### Action bar + log drawer (in `main_window.py`)

Bottom `QHBoxLayout`:
- `▶ Start` (primary, emphasized) and `Cancel` as a matched pair — same
  size, Start carries the accent. Start enabled when idle and queue has
  work; Cancel enabled while running (existing enable/disable logic).
- Overall progress: `n/total` label + bar, filling the queue column (grow).
- Right segment, fixed width = source pane width: running job speed/ETA
  (`1.4x · 02:13`) + `Log` toggle, as approved in the composite. The same
  running-job stats are bottom-pinned in the source pane; the two readouts
  mirror each other — the source pane ties them to the selected file, the
  action bar puts them beside the Log button.
- Log drawer: `QPlainTextEdit` toggled by the `Log` button, spanning the
  window width above the status bar (as today).

## Theming

The palette contract is unchanged: `load_colors()` reads
`~/.config/omarchy/current/theme/colors.toml`; missing/malformed file falls
back to `FALLBACK_COLORS`. `build_stylesheet()` in `theme.py` grows from two
rules to a full layer covering the new widgets: header bar, field chips,
popover frame, table headers/rows/selection, status text, progress-bar
chunk + track, scrollbars, log view, buttons. All colors still resolve from
the same tokens (accent, background, color0, foreground, color8,
selection_background), so `omarchy theme set` re-skins everything live via
the existing `ThemeWatcher`. Where QSS cannot express something, the Fusion
palette already supplies it (unchanged mapping in `build_palette`).

## Behavior (unchanged, preserved)

Queue execution, sequential ffmpeg runs, progress parsing, per-file
fail/skip, cancel (kill + delete partial), destination writability check at
Start, drag & drop, and QSettings persistence all keep their current logic
and keys (`codec`, `variant`, `crf`, `resolution`, `fps`, `audio`,
`audio_bitrate`, `destination`, `overwrite`). `_load_settings` /
`closeEvent` re-target the new strip widgets but write the same keys.

## Error handling

- Popover positioning clamps to window bounds; on narrow windows the
  destination popover may overflow and is clamped like the rest.
- Unstyled-widget fallback: any widget not covered by the new QSS still
  renders via the Fusion palette, so a stylesheet typo degrades to
  palette-colored, not broken, UI.
- No new ffmpeg/ffprobe/queue error paths. Existing startup dialog for
  missing tools stays.

## Testing

- `tests/test_queue_model.py` (extend): status role returns the expected
  theme colors per `Status`.
- `tests/test_settings_strip.py` (new, offscreen Qt): switching codec
  flips the quality popover between variant list and CRF slider; the strip
  yields the same `ConversionSettings` as the old form for a given set of
  choices; default values match `presets` defaults.
- `tests/test_theme.py` (extend): `build_stylesheet` emits rules for the
  new selectors (popover frame, table header, buttons); palette mapping
  assertions unchanged.
- Manual verification checklist: launch, add a folder, convert a small
  batch end to end; open every popover and confirm Escape / outside-click
  closes it; switch Omarchy theme mid-run and confirm the whole window
  re-skins; resize narrow and confirm alignment holds.

## Out of scope

- Changing conversion logic, codecs, presets, or output behavior.
- Custom-drawn animations or a fully hand-painted widget set.
- Reworking the launcher/installer or app icon.
