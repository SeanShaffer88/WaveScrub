# WaveScrub

A small, fast, CLI-first audio cleanup and editing engine. WaveScrub does the
handful of jobs people open a full audio editor for — trimming silence,
normalizing levels, fading, gating, cutting dead air, converting formats —
as single scriptable commands, aimed at podcast/dialogue work and recording
cleanup.

Runtime dependencies are only [numpy](https://numpy.org/) and
[soundfile](https://python-soundfile.readthedocs.io/) (libsndfile).
No GUI, no network.

## Install

```sh
pip install .
```

This provides the `wavescrub` command (also runnable as `python -m wavescrub`).

## Commands

Every command takes `INPUT OUTPUT`, and the output is always a separate
path: WaveScrub never edits a file in place. Add `--quiet` before the
subcommand to suppress the success line. Alternate paths to the same
file are refused. A distinct existing output is replaced only after
encoding succeeds.

### trim — cut by time, or trim silence

```sh
wavescrub trim raw.wav cut.wav --start 2.5 --end 48.0
wavescrub trim raw.wav cut.wav --silence --threshold-db -45
```

`--start` and `--end` are in seconds; either may be omitted. With
`--silence`, leading and trailing audio below `--threshold-db` (default
-45 dB) is removed instead.

### normalize — hit a peak or RMS target

```sh
wavescrub normalize cut.wav loud.wav --peak -1
wavescrub normalize cut.wav loud.wav --rms -20
```

Give exactly one of `--peak` or `--rms` (dB). One gain is applied to all
channels, so stereo balance is preserved.

### fade — linear fades

```sh
wavescrub fade loud.wav faded.wav --in 0.25 --out 1.5
```

Either fade may be 0.

### gate — basic noise gate

```sh
wavescrub gate faded.wav gated.wav --threshold-db -45 --hold-ms 200
```

Audio below the threshold is muted. Once the signal rises above the
threshold the gate stays open for `--hold-ms` after it drops again, and
5 ms ramps on every switch keep the result click-free.

### desilence — remove dead air

```sh
wavescrub desilence gated.wav tight.wav --min-silence 0.8
```

Internal silences (below `--threshold-db`, default -45 dB) longer than
`--min-silence` seconds are cut down to a 0.05 s pad on each side, so
speech never clips. Leading and trailing silence is left alone — that is
what `trim --silence` is for.

### convert — format and sample rate

```sh
wavescrub convert tight.wav tight.flac
wavescrub convert tight.wav small.ogg --samplerate 22050
```

Formats: `wav`, `flac`, `ogg`. `--format` wins over the output file
extension. Resampling uses simple linear interpolation per channel (see
Known limits).

### info — facts as JSON

```sh
wavescrub info tight.wav
```

```json
{"samplerate": 44100, "channels": 2, "frames": 2116800, "duration_seconds": 48.0, "peak_db": -1.0, "rms_db": -18.32}
```

### batch — run a job file

```sh
wavescrub batch job.json
```

A job file is a JSON list of steps. Each step has `op`, `input`, `output`,
and `params` (the subcommand's options, spelled with underscores:
`threshold_db`, `min_silence`, `hold_ms`, `samplerate`; fade takes
`in`/`out`, normalize takes `peak`/`rms`). One line is printed per
finished file, and the run stops at the first error with a non-zero
exit code.

```json
[
  {"op": "trim",      "input": "raw.wav",   "output": "cut.wav",
   "params": {"silence": true, "threshold_db": -45}},
  {"op": "desilence", "input": "cut.wav",   "output": "tight.wav",
   "params": {"min_silence": 0.8}},
  {"op": "gate",      "input": "tight.wav", "output": "gated.wav",
   "params": {"threshold_db": -45, "hold_ms": 200}},
  {"op": "fade",      "input": "gated.wav", "output": "faded.wav",
   "params": {"in": 0.25, "out": 1.5}},
  {"op": "normalize", "input": "faded.wav", "output": "final.wav",
   "params": {"peak": -1}},
  {"op": "convert",   "input": "final.wav", "output": "final.flac",
   "params": {"format": "flac"}},
  {"op": "info",      "input": "final.flac"}
]
```

## Known limits

- Readable/writable formats are whatever libsndfile supports; the
  `convert` targets are WAV, FLAC, and OGG (Vorbis).
- Resampling is simple linear interpolation per channel — fine for
  speech and quick conversions, not a high-fidelity sample-rate
  converter.
- The gate is a basic cleanup gate, not a studio denoiser: it mutes
  below-threshold audio but does not remove noise that overlaps speech.
- Levels are measured per file (global peak / global RMS); there is no
  loudness (LUFS) metering and no limiting — normalizing by RMS can
  push peaks past 0 dBFS, and output is clipped to [-1, 1] on write.

## Design rules

- **Small**: one job per subcommand, one module per operation.
- **Fast**: whole-file numpy processing; no editor, no project files.
- **Scriptable**: stable CLI, JSON in (`batch`) and out (`info`), plain
  error messages on stderr, non-zero exit codes on failure.
- **Non-destructive**: output is always a separate path; inputs are
  never modified.

## License

MIT. See [LICENSE](LICENSE).
