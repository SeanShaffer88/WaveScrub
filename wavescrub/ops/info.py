"""Report basic facts about an audio file as a JSON-ready dict."""

from __future__ import annotations

import math

from ..core import load, peak_db, rms_db


def _clean_db(value: float) -> float | None:
    """Round a dB value; silence (-inf) becomes None so JSON stays valid."""
    return None if not math.isfinite(value) else round(value, 3)


def run(input_path: str) -> dict:
    """Return samplerate, channels, frames, duration, peak dB, and RMS dB."""
    data, samplerate = load(input_path)
    frames, channels = data.shape
    return {
        "samplerate": samplerate,
        "channels": int(channels),
        "frames": int(frames),
        "duration_seconds": round(frames / samplerate, 3) if samplerate else 0.0,
        "peak_db": _clean_db(peak_db(data)),
        "rms_db": _clean_db(rms_db(data)),
    }
