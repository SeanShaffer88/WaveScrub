"""Remove internal silences longer than a minimum length."""

from __future__ import annotations

import numpy as np

from ..core import check_paths, frame_levels, from_db, load, save

PAD_SECONDS = 0.05  # audio kept on each side of a cut so speech never clips


def run(
    input_path: str,
    output_path: str,
    threshold_db: float = -45.0,
    min_silence: float = 0.5,
) -> None:
    """Cut the middle out of long internal silent runs, keeping a small pad."""
    check_paths(input_path, output_path)
    data, samplerate = load(input_path)
    total = data.shape[0]
    if total == 0:
        save(output_path, data, samplerate, source=input_path)
        return

    silent = frame_levels(data) <= from_db(threshold_db)
    min_len = int(round(min_silence * samplerate))
    pad = int(round(PAD_SECONDS * samplerate))

    keep = np.ones(total, dtype=bool)
    changes = np.flatnonzero(np.diff(silent.astype(np.int8))) + 1
    bounds = np.concatenate([[0], changes, [total]])
    for run_start, run_end in zip(bounds[:-1], bounds[1:]):
        is_internal = run_start != 0 and run_end != total
        if silent[run_start] and is_internal and (run_end - run_start) >= min_len:
            cut_start = run_start + pad
            cut_end = run_end - pad
            if cut_end > cut_start:
                keep[cut_start:cut_end] = False

    save(output_path, data[keep], samplerate, source=input_path)
