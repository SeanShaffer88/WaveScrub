"""Trim audio by time bounds, or trim leading/trailing silence."""

from __future__ import annotations

import numpy as np

from ..core import WaveScrubError, check_paths, frame_levels, from_db, load, save


def run(
    input_path: str,
    output_path: str,
    start: float | None = None,
    end: float | None = None,
    silence: bool = False,
    threshold_db: float = -45.0,
) -> None:
    """Write input trimmed to [start, end] seconds, or to its non-silent span."""
    check_paths(input_path, output_path)
    data, samplerate = load(input_path)
    frames = data.shape[0]

    if silence:
        levels = frame_levels(data)
        above = np.flatnonzero(levels > from_db(threshold_db))
        if above.size == 0:
            raise WaveScrubError("no audio above the silence threshold")
        data = data[above[0] : above[-1] + 1]
    else:
        if start is not None and start < 0:
            raise WaveScrubError("--start must be >= 0")
        if end is not None and end < 0:
            raise WaveScrubError("--end must be >= 0")
        first = 0 if start is None else int(round(start * samplerate))
        last = frames if end is None else int(round(end * samplerate))
        first = min(first, frames)
        last = min(last, frames)
        if first >= last:
            raise WaveScrubError("empty trim range: start is not before end")
        data = data[first:last]

    save(output_path, data, samplerate, source=input_path)
