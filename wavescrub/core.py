"""Shared audio load/save, path checks, resampling, and decibel helpers."""

from __future__ import annotations

import math
import os

import numpy as np
import soundfile as sf


class WaveScrubError(Exception):
    """User-facing error: printed plainly to stderr, exit code 1."""


def load(path: str) -> tuple[np.ndarray, int]:
    """Load an audio file as float64 samples shaped (frames, channels)."""
    try:
        data, samplerate = sf.read(path, always_2d=True, dtype="float64")
    except (RuntimeError, OSError) as exc:
        raise WaveScrubError(f"cannot read {path}: {exc}") from exc
    return data, int(samplerate)


def save(
    path: str,
    data: np.ndarray,
    samplerate: int,
    fmt: str | None = None,
) -> None:
    """Write samples to path, clipped to [-1, 1]. Format inferred if not given."""
    clipped = np.clip(np.asarray(data, dtype=np.float64), -1.0, 1.0)
    try:
        sf.write(path, clipped, samplerate, format=fmt)
    except (RuntimeError, OSError) as exc:
        raise WaveScrubError(f"cannot write {path}: {exc}") from exc


def check_paths(input_path: str, output_path: str) -> None:
    """Refuse in-place edits: the output path must differ from the input."""
    if os.path.abspath(input_path) == os.path.abspath(output_path):
        raise WaveScrubError(
            "output path must differ from input path (WaveScrub never edits in place)"
        )


def to_db(value: float) -> float:
    """Linear amplitude to decibels: 20 * log10(value). Zero maps to -inf."""
    if value <= 0.0:
        return -math.inf
    return 20.0 * math.log10(value)


def from_db(db: float) -> float:
    """Decibels to linear amplitude: 10 ** (db / 20)."""
    return 10.0 ** (db / 20.0)


def peak(data: np.ndarray) -> float:
    """Peak absolute sample value across all channels."""
    return float(np.max(np.abs(data))) if data.size else 0.0


def peak_db(data: np.ndarray) -> float:
    """Peak level in dBFS."""
    return to_db(peak(data))


def rms(data: np.ndarray) -> float:
    """Root-mean-square over all samples and channels (one linked value)."""
    return float(np.sqrt(np.mean(np.square(data)))) if data.size else 0.0


def rms_db(data: np.ndarray) -> float:
    """RMS level in dBFS."""
    return to_db(rms(data))


def frame_levels(data: np.ndarray) -> np.ndarray:
    """Per-frame peak across channels, shape (frames,)."""
    if data.shape[0] == 0:
        return np.zeros(0, dtype=np.float64)
    return np.max(np.abs(data), axis=1)


def resample(data: np.ndarray, old_sr: int, new_sr: int) -> np.ndarray:
    """Resample by linear interpolation per channel (simple, no filtering)."""
    if old_sr == new_sr:
        return data
    frames = data.shape[0]
    new_frames = int(round(frames * new_sr / old_sr))
    if frames == 0 or new_frames == 0:
        return np.zeros((0, data.shape[1]), dtype=np.float64)
    x_old = np.linspace(0.0, 1.0, frames)
    x_new = np.linspace(0.0, 1.0, new_frames)
    out = np.empty((new_frames, data.shape[1]), dtype=np.float64)
    for channel in range(data.shape[1]):
        out[:, channel] = np.interp(x_new, x_old, data[:, channel])
    return out
