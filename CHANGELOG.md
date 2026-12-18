# Changelog

## [Unreleased]

## [1.0.1] - 2026-12-18

### Added
-

### Changed
-

### Deprecated
-

### Removed
-

### Fixed
- Refuse to save over the source through a different name for the same file.
- Keep an existing destination unchanged if the audio encoder fails.

### Security
-

## [1.0.0] - 2026-12-17

### Added
- `trim` subcommand: cut by `--start`/`--end` seconds, or trim leading/trailing silence with `--silence` and `--threshold-db`.
- `normalize` subcommand: reach a `--peak` or `--rms` target in dB with one linked gain across all channels.
- `fade` subcommand: linear `--in` and `--out` fades in seconds.
- `gate` subcommand: basic noise gate with `--threshold-db`, `--hold-ms`, and 5 ms click-free edge ramps.
- `desilence` subcommand: remove internal silences longer than `--min-silence`, keeping a 0.05 s pad at each cut.
- `convert` subcommand: convert between WAV, FLAC, and OGG, with optional `--samplerate` resampling.
- `info` subcommand: print samplerate, channels, frames, duration, peak dB, and RMS dB as JSON.
- `batch` subcommand: run a JSON job file of steps in order, one line per finished file, stop on first error.
- Global `--quiet` flag; plain stderr errors with non-zero exit codes; output is always a separate path (never edits in place).

### Changed
-

### Deprecated
-

### Removed
-

### Fixed
-

### Security
-
