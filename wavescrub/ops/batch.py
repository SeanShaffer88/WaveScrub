"""Run a JSON job file: a list of steps applied in order."""

from __future__ import annotations

import json

from ..core import WaveScrubError
from . import convert, desilence, fade, gate, info, normalize, trim

_FILE_OPS = {
    "trim": trim.run,
    "normalize": normalize.run,
    "fade": fade.run,
    "gate": gate.run,
    "desilence": desilence.run,
    "convert": convert.run,
}

# Friendlier JSON spellings mapped onto run() keyword names.
_PARAM_ALIASES = {
    "peak": "peak_target",
    "rms": "rms_target",
    "in": "fade_in",
    "out": "fade_out",
}


def _translate(params: dict) -> dict:
    """Map batch JSON param names to run() keyword arguments."""
    return {_PARAM_ALIASES.get(key, key): value for key, value in params.items()}


def _run_step(step: dict) -> str:
    """Run one job step; return the path (or info JSON) to report."""
    if not isinstance(step, dict) or "op" not in step or "input" not in step:
        raise WaveScrubError("each step needs at least 'op' and 'input'")
    op = step["op"]
    params = _translate(step.get("params", {}))

    if op == "info":
        return json.dumps(info.run(step["input"]))
    if op not in _FILE_OPS:
        raise WaveScrubError(f"unknown op: {op}")
    if "output" not in step:
        raise WaveScrubError(f"step '{op}' needs an 'output' path")
    try:
        _FILE_OPS[op](step["input"], step["output"], **params)
    except TypeError as exc:
        raise WaveScrubError(f"bad params for op '{op}': {exc}") from exc
    return step["output"]


def run(job_path: str, quiet: bool = False) -> None:
    """Run every step in the job file; stop at the first error."""
    try:
        with open(job_path, encoding="utf-8") as handle:
            steps = json.load(handle)
    except OSError as exc:
        raise WaveScrubError(f"cannot read job file {job_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise WaveScrubError(f"job file {job_path} is not valid JSON: {exc}") from exc
    if not isinstance(steps, list):
        raise WaveScrubError("job file must be a JSON list of steps")

    for index, step in enumerate(steps, start=1):
        try:
            done = _run_step(step)
        except WaveScrubError as exc:
            op = step.get("op", "?") if isinstance(step, dict) else "?"
            raise WaveScrubError(f"step {index} ({op}) failed: {exc}") from exc
        if not quiet:
            print(done)
