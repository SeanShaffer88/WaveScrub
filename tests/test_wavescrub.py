"""WaveScrub tests. All audio is synthesized with numpy; no fixtures."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

from wavescrub import core
from wavescrub.cli import main

SR = 8000


def tone(seconds: float, amp: float = 0.5, freq: float = 440.0,
         sr: int = SR) -> np.ndarray:
    """A mono sine tone as a (frames, 1) array."""
    t = np.arange(int(round(seconds * sr))) / sr
    return (amp * np.sin(2 * np.pi * freq * t)).reshape(-1, 1)


def silence(seconds: float, sr: int = SR) -> np.ndarray:
    """Mono digital silence as a (frames, 1) array."""
    return np.zeros((int(round(seconds * sr)), 1))


def write(path, data: np.ndarray, sr: int = SR) -> str:
    """Write test audio losslessly (FLOAT subtype) and return the path."""
    sf.write(str(path), np.asarray(data, dtype=np.float64), sr, subtype="FLOAT")
    return str(path)


def read(path) -> tuple[np.ndarray, int]:
    """Read audio back as (frames, channels)."""
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return data, sr


def duration(path) -> float:
    """Duration of a file in seconds."""
    info = sf.info(str(path))
    return info.frames / info.samplerate


# ---------------------------------------------------------------- trim


def test_trim_by_time(tmp_path):
    src = write(tmp_path / "in.wav", tone(2.0))
    out = str(tmp_path / "out.wav")
    assert main(["trim", src, out, "--start", "0.5", "--end", "1.5"]) == 0
    assert duration(out) == pytest.approx(1.0, abs=0.01)


def test_trim_open_bounds(tmp_path):
    src = write(tmp_path / "in.wav", tone(2.0))
    out = str(tmp_path / "out.wav")
    assert main(["trim", src, out, "--end", "0.25"]) == 0
    assert duration(out) == pytest.approx(0.25, abs=0.01)


def test_trim_silence(tmp_path):
    data = np.concatenate([silence(0.5), tone(1.0), silence(0.5)])
    src = write(tmp_path / "in.wav", data)
    out = str(tmp_path / "out.wav")
    assert main(["trim", src, out, "--silence"]) == 0
    assert duration(out) == pytest.approx(1.0, abs=0.02)


def test_trim_silence_all_quiet_fails(tmp_path):
    src = write(tmp_path / "in.wav", silence(0.5))
    out = str(tmp_path / "out.wav")
    assert main(["trim", src, out, "--silence"]) == 1


def test_trim_refuses_in_place(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    assert main(["trim", src, src, "--start", "0.1"]) == 1


# ------------------------------------------------------------ normalize


def test_normalize_peak(tmp_path):
    src = write(tmp_path / "in.wav", tone(1.0, amp=0.25))
    out = str(tmp_path / "out.wav")
    assert main(["normalize", src, out, "--peak", "-1"]) == 0
    data, _ = read(out)
    assert core.peak_db(data) == pytest.approx(-1.0, abs=0.2)


def test_normalize_rms(tmp_path):
    rng = np.random.default_rng(42)
    noise = (0.1 * rng.standard_normal((SR, 1))).clip(-0.9, 0.9)
    src = write(tmp_path / "in.wav", noise)
    out = str(tmp_path / "out.wav")
    assert main(["normalize", src, out, "--rms", "-20"]) == 0
    data, _ = read(out)
    assert core.rms_db(data) == pytest.approx(-20.0, abs=0.3)


def test_normalize_stereo_linked_gain(tmp_path):
    left = 0.4 * np.sin(2 * np.pi * 440 * np.arange(SR) / SR)
    right = 0.1 * np.sin(2 * np.pi * 220 * np.arange(SR) / SR)
    stereo = np.column_stack([left, right])
    src = write(tmp_path / "in.wav", stereo)
    out = str(tmp_path / "out.wav")
    assert main(["normalize", src, out, "--peak", "-3"]) == 0
    data, _ = read(out)
    assert core.peak_db(data) == pytest.approx(-3.0, abs=0.2)
    # Channel balance is preserved: right stays 12 dB below left.
    left_peak = core.to_db(float(np.max(np.abs(data[:, 0]))))
    right_peak = core.to_db(float(np.max(np.abs(data[:, 1]))))
    assert left_peak - right_peak == pytest.approx(12.04, abs=0.3)


def test_normalize_needs_exactly_one_target(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    out = str(tmp_path / "out.wav")
    assert main(["normalize", src, out]) == 1
    assert main(["normalize", src, out, "--peak", "-1", "--rms", "-20"]) == 1


# ---------------------------------------------------------------- fade


def test_fade_in_and_out(tmp_path):
    src = write(tmp_path / "in.wav", np.full((SR, 1), 0.5))  # DC "signal"
    out = str(tmp_path / "out.wav")
    assert main(["fade", src, out, "--in", "0.5", "--out", "0.5"]) == 0
    data, _ = read(out)
    assert data[0, 0] == pytest.approx(0.0, abs=0.01)
    assert data[SR // 4, 0] == pytest.approx(0.25, abs=0.02)   # mid fade-in
    assert data[SR // 2, 0] == pytest.approx(0.5, abs=0.01)    # untouched middle
    assert data[3 * SR // 4, 0] == pytest.approx(0.25, abs=0.02)  # mid fade-out
    assert data[-1, 0] == pytest.approx(0.0, abs=0.01)


# ---------------------------------------------------------------- gate


def test_gate_closes_on_quiet_parts(tmp_path):
    loud = tone(0.4, amp=0.5)
    quiet = tone(0.6, amp=0.0005)  # about -66 dB, below the -45 dB gate
    data = np.concatenate([loud, quiet, loud])
    src = write(tmp_path / "in.wav", data)
    out = str(tmp_path / "out.wav")
    assert main(["gate", src, out, "--threshold-db", "-45",
                 "--hold-ms", "100"]) == 0
    result, _ = read(out)
    # Loud head is preserved.
    head = result[int(0.1 * SR):int(0.3 * SR)]
    assert core.peak(head) == pytest.approx(0.5, abs=0.05)
    # Middle of the quiet stretch (past hold + ramp) is fully muted.
    middle = result[int(0.65 * SR):int(0.85 * SR)]
    assert core.peak(middle) < 1e-4
    # Loud tail is preserved.
    tail = result[int(1.15 * SR):int(1.35 * SR)]
    assert core.peak(tail) == pytest.approx(0.5, abs=0.05)


# ------------------------------------------------------------ desilence


def test_desilence_removes_long_gaps(tmp_path):
    data = np.concatenate([tone(0.3), silence(1.0), tone(0.3)])
    src = write(tmp_path / "in.wav", data)
    out = str(tmp_path / "out.wav")
    assert main(["desilence", src, out, "--min-silence", "0.5"]) == 0
    # 0.3 + 0.3 of tone plus 0.05 s pad kept on each side of the cut.
    assert duration(out) == pytest.approx(0.7, abs=0.03)


def test_desilence_keeps_short_gaps(tmp_path):
    data = np.concatenate([tone(0.3), silence(0.2), tone(0.3)])
    src = write(tmp_path / "in.wav", data)
    out = str(tmp_path / "out.wav")
    assert main(["desilence", src, out, "--min-silence", "0.5"]) == 0
    assert duration(out) == pytest.approx(0.8, abs=0.02)


def test_desilence_keeps_edge_silence(tmp_path):
    data = np.concatenate([silence(0.8), tone(0.3), silence(0.8)])
    src = write(tmp_path / "in.wav", data)
    out = str(tmp_path / "out.wav")
    assert main(["desilence", src, out, "--min-silence", "0.5"]) == 0
    # Leading/trailing silence is trim's job; desilence leaves it alone.
    assert duration(out) == pytest.approx(1.9, abs=0.02)


# -------------------------------------------------------------- convert


def test_convert_format_flac(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    out = str(tmp_path / "out.flac")
    assert main(["convert", src, out]) == 0
    assert sf.info(out).format == "FLAC"
    assert duration(out) == pytest.approx(0.5, abs=0.01)


def test_convert_format_ogg(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    out = str(tmp_path / "out.ogg")
    assert main(["convert", src, out, "--format", "ogg"]) == 0
    assert sf.info(out).format == "OGG"


def test_convert_resample(tmp_path):
    src = write(tmp_path / "in.wav", tone(1.0))
    out = str(tmp_path / "out.wav")
    assert main(["convert", src, out, "--samplerate", "16000"]) == 0
    info = sf.info(out)
    assert info.samplerate == 16000
    assert info.frames == pytest.approx(16000, abs=4)
    assert duration(out) == pytest.approx(1.0, abs=0.01)


# ----------------------------------------------------------------- info


def test_info_json(tmp_path, capsys):
    stereo = np.column_stack([tone(1.0, amp=0.5).ravel(),
                              tone(1.0, amp=0.25).ravel()])
    src = write(tmp_path / "in.wav", stereo)
    assert main(["info", src]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["samplerate"] == SR
    assert report["channels"] == 2
    assert report["frames"] == SR
    assert report["duration_seconds"] == pytest.approx(1.0)
    assert report["peak_db"] == pytest.approx(-6.02, abs=0.1)
    assert report["rms_db"] is not None


# ---------------------------------------------------------------- batch


def test_batch_runs_steps(tmp_path, capsys):
    src = write(tmp_path / "in.wav",
                np.concatenate([silence(0.3), tone(1.0, amp=0.25)]))
    trimmed = str(tmp_path / "trimmed.wav")
    final = str(tmp_path / "final.wav")
    job = [
        {"op": "trim", "input": src, "output": trimmed,
         "params": {"silence": True}},
        {"op": "normalize", "input": trimmed, "output": final,
         "params": {"peak": -2}},
    ]
    job_path = tmp_path / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    assert main(["batch", str(job_path)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines == [trimmed, final]  # one line per finished file
    data, _ = read(final)
    assert core.peak_db(data) == pytest.approx(-2.0, abs=0.2)
    assert duration(final) == pytest.approx(1.0, abs=0.02)


def test_batch_failing_step_stops(tmp_path):
    good = write(tmp_path / "in.wav", tone(0.5))
    made = str(tmp_path / "made.wav")
    job = [
        {"op": "trim", "input": str(tmp_path / "missing.wav"),
         "output": made, "params": {}},
        {"op": "trim", "input": good, "output": str(tmp_path / "later.wav"),
         "params": {}},
    ]
    job_path = tmp_path / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    assert main(["batch", str(job_path)]) == 1


def test_batch_unknown_op_fails(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    job = [{"op": "explode", "input": src,
            "output": str(tmp_path / "x.wav"), "params": {}}]
    job_path = tmp_path / "job.json"
    job_path.write_text(json.dumps(job), encoding="utf-8")
    assert main(["batch", str(job_path)]) == 1


# ------------------------------------------------------------------ cli


def test_quiet_suppresses_output(tmp_path, capsys):
    src = write(tmp_path / "in.wav", tone(0.5))
    out = str(tmp_path / "out.wav")
    assert main(["--quiet", "trim", src, out, "--start", "0.1"]) == 0
    assert capsys.readouterr().out == ""


def test_missing_input_fails(tmp_path):
    out = str(tmp_path / "out.wav")
    assert main(["trim", str(tmp_path / "nope.wav"), out]) == 1


def test_module_entry_point(tmp_path):
    src = write(tmp_path / "in.wav", tone(0.5))
    result = subprocess.run(
        [sys.executable, "-m", "wavescrub", "info", src],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["frames"] == int(0.5 * SR)


def test_convert_refuses_same_file_alias(tmp_path, capsys):
    src = tmp_path / "source.wav"
    alias = tmp_path / "second-name.wav"
    write(src, tone(0.5))
    try:
        os.link(src, alias)
    except OSError as exc:
        pytest.skip(f"hard links not available: {exc}")
    before = src.read_bytes()
    assert main(["convert", str(src), str(alias), "--format", "flac"]) == 1
    assert "output path must differ" in capsys.readouterr().err
    assert src.read_bytes() == alias.read_bytes() == before


@pytest.mark.skipif(sys.platform != "win32", reason="Windows path comparison")
def test_trim_refuses_input_with_different_case(tmp_path, capsys):
    src = tmp_path / "Take.wav"
    write(src, tone(0.5))
    alias = src.with_name("take.wav")
    if not alias.exists():
        pytest.skip("directory uses case-sensitive paths")
    before = src.read_bytes()
    assert main(["trim", str(src), str(alias), "--start", "0.1"]) == 1
    assert "output path must differ" in capsys.readouterr().err
    assert src.read_bytes() == before


def test_encoder_failure_keeps_existing_output(tmp_path, capsys, monkeypatch):
    src = tmp_path / "source.wav"
    out = tmp_path / "output.wav"
    write(src, tone(0.5))
    write(out, tone(0.2))
    before = out.read_bytes()

    def fail_after_write(path, *_args, **_kwargs):
        with open(path, "wb") as stream:
            stream.write(b"incomplete")
        raise OSError("simulated encoder failure")

    with monkeypatch.context() as patch:
        patch.setattr(sf, "write", fail_after_write)
        assert main(["trim", str(src), str(out), "--start", "0.1"]) == 1
    assert "cannot write" in capsys.readouterr().err
    assert out.read_bytes() == before
    assert not list(tmp_path.glob(".wavescrub-*"))
    assert main(["trim", str(src), str(out), "--start", "0.1"]) == 0
    assert duration(out) == pytest.approx(0.4)
