"""Apply linear fade-in and/or fade-out."""

from __future__ import annotations

import numpy as np

from ..core import WaveScrubError, check_paths, load, save


def run(
    input_path: str,
    output_path: str,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> None:
    """Multiply the head by a 0->1 ramp and/or the tail by a 1->0 ramp."""
    check_paths(input_path, output_path)
    if fade_in < 0 or fade_out < 0:
        raise WaveScrubError("fade lengths must be >= 0")

    data, samplerate = load(input_path)
    frames = data.shape[0]

    n_in = min(int(round(fade_in * samplerate)), frames)
    if n_in > 0:
        data[:n_in] *= np.linspace(0.0, 1.0, n_in)[:, None]

    n_out = min(int(round(fade_out * samplerate)), frames)
    if n_out > 0:
        data[frames - n_out :] *= np.linspace(1.0, 0.0, n_out)[:, None]

    save(output_path, data, samplerate, source=input_path)
