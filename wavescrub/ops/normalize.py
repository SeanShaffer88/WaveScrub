"""Normalize loudness to a peak or RMS target with one linked gain."""

from __future__ import annotations

from ..core import WaveScrubError, check_paths, from_db, load, peak, rms, save, to_db


def run(
    input_path: str,
    output_path: str,
    peak_target: float | None = None,
    rms_target: float | None = None,
) -> None:
    """Apply a single gain (same for all channels) to reach the target level."""
    check_paths(input_path, output_path)
    if (peak_target is None) == (rms_target is None):
        raise WaveScrubError("give exactly one of --peak or --rms")

    data, samplerate = load(input_path)
    if peak_target is not None:
        current = peak(data)
        target_db = peak_target
    else:
        current = rms(data)
        target_db = rms_target  # type: ignore[assignment]
    if current <= 0.0:
        raise WaveScrubError("audio is silent; nothing to normalize")

    gain = from_db(target_db - to_db(current))
    save(output_path, data * gain, samplerate, source=input_path)
