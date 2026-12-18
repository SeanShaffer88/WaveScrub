"""Convert between WAV, FLAC, and OGG, with optional resampling."""

from __future__ import annotations

import os

from ..core import check_paths, load, resample, save

FORMATS = {"wav": "WAV", "flac": "FLAC", "ogg": "OGG"}


def run(
    input_path: str,
    output_path: str,
    format: str | None = None,
    samplerate: int | None = None,
) -> None:
    """Write input in the target format (explicit --format wins over the
    output extension) and, if asked, at a new sample rate."""
    check_paths(input_path, output_path)
    data, rate = load(input_path)

    if samplerate is not None and samplerate != rate:
        data = resample(data, rate, samplerate)
        rate = samplerate

    fmt: str | None = None
    if format is not None:
        fmt = FORMATS[format]
    else:
        ext = os.path.splitext(output_path)[1].lstrip(".").lower()
        if ext in FORMATS:
            fmt = FORMATS[ext]

    save(output_path, data, rate, fmt=fmt, source=input_path)
