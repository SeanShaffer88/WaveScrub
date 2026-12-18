"""A simple noise gate for cleanup: mute audio below a threshold."""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from ..core import check_paths, frame_levels, from_db, load, save

RAMP_SECONDS = 0.005  # 5 ms edge ramps keep gate switches click-free


def _open_mask(above: np.ndarray, hold_frames: int) -> np.ndarray:
    """Gate-open mask: open where signal is above threshold, plus hold time."""
    if hold_frames <= 0 or not above.any():
        return above.copy()
    padded = np.concatenate([np.zeros(hold_frames, dtype=bool), above])
    windows = sliding_window_view(padded, hold_frames + 1)
    return windows.max(axis=1)[: above.shape[0]]


def _apply_ramps(gain: np.ndarray, ramp_frames: int) -> np.ndarray:
    """Soften each 0->1 and 1->0 transition in the gain curve with a ramp."""
    edges = np.flatnonzero(np.diff(gain))
    total = gain.shape[0]
    for edge in edges:
        if gain[edge] == 0.0 and gain[edge + 1] == 1.0:
            start = edge + 1
            n = min(ramp_frames, total - start)
            if n > 0:
                gain[start : start + n] = np.linspace(0.0, 1.0, n + 1)[1:]
        elif gain[edge] == 1.0 and gain[edge + 1] == 0.0:
            n = min(ramp_frames, edge + 1)
            if n > 0:
                gain[edge - n + 1 : edge + 1] = np.linspace(1.0, 0.0, n + 1)[:-1]
    return gain


def run(
    input_path: str,
    output_path: str,
    threshold_db: float = -45.0,
    hold_ms: float = 200.0,
) -> None:
    """Zero out frames below threshold; stay open for hold_ms after a drop."""
    check_paths(input_path, output_path)
    data, samplerate = load(input_path)

    levels = frame_levels(data)
    above = levels > from_db(threshold_db)
    hold_frames = int(round(hold_ms * samplerate / 1000.0))
    gain = _open_mask(above, hold_frames).astype(np.float64)
    ramp_frames = max(1, int(round(RAMP_SECONDS * samplerate)))
    gain = _apply_ramps(gain, ramp_frames)

    save(output_path, data * gain[:, None], samplerate, source=input_path)
