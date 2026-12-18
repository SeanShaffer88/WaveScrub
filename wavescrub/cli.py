"""Command-line interface for WaveScrub."""

from __future__ import annotations

import argparse
import json
import sys

from .core import WaveScrubError
from .ops import batch, convert, desilence, fade, gate, info, normalize, trim


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subcommand per operation."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--quiet", action="store_true", help="print nothing on success")
    # Subparsers get a SUPPRESS default so a --quiet given before the
    # subcommand is not overwritten by the subparser's own default.
    common_sub = argparse.ArgumentParser(add_help=False)
    common_sub.add_argument("--quiet", action="store_true",
                            default=argparse.SUPPRESS,
                            help="print nothing on success")

    parser = argparse.ArgumentParser(
        prog="wavescrub",
        description="Small, fast audio cleanup and editing for recordings.",
        parents=[common],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("trim", parents=[common_sub], help="trim by time or silence")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--start", type=float, default=None, help="start time in seconds")
    p.add_argument("--end", type=float, default=None, help="end time in seconds")
    p.add_argument("--silence", action="store_true",
                   help="trim leading/trailing silence instead of using times")
    p.add_argument("--threshold-db", type=float, default=-45.0,
                   help="silence threshold in dB (default -45)")

    p = sub.add_parser("normalize", parents=[common_sub], help="normalize peak or RMS")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--peak", type=float, default=None, help="target peak in dB")
    p.add_argument("--rms", type=float, default=None, help="target RMS in dB")

    p = sub.add_parser("fade", parents=[common_sub], help="linear fade in/out")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--in", dest="fade_in", type=float, default=0.0,
                   help="fade-in length in seconds")
    p.add_argument("--out", dest="fade_out", type=float, default=0.0,
                   help="fade-out length in seconds")

    p = sub.add_parser("gate", parents=[common_sub], help="mute audio below a threshold")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--threshold-db", type=float, default=-45.0,
                   help="gate threshold in dB (default -45)")
    p.add_argument("--hold-ms", type=float, default=200.0,
                   help="keep the gate open this long after the signal drops (ms)")

    p = sub.add_parser("desilence", parents=[common_sub],
                       help="remove long internal silences")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--threshold-db", type=float, default=-45.0,
                   help="silence threshold in dB (default -45)")
    p.add_argument("--min-silence", type=float, default=0.5,
                   help="shortest silence to remove, in seconds (default 0.5)")

    p = sub.add_parser("convert", parents=[common_sub], help="convert format/sample rate")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--format", choices=["wav", "flac", "ogg"], default=None,
                   help="target format (default: from the output extension)")
    p.add_argument("--samplerate", type=int, default=None,
                   help="target sample rate in Hz (simple interpolation)")

    p = sub.add_parser("info", parents=[common_sub], help="print file facts as JSON")
    p.add_argument("input")

    p = sub.add_parser("batch", parents=[common_sub], help="run a JSON job file")
    p.add_argument("job")

    return parser


def _dispatch(args: argparse.Namespace) -> None:
    """Run the parsed subcommand; print the output path unless quiet."""
    quiet = getattr(args, "quiet", False)

    def report(path: str) -> None:
        if not quiet:
            print(path)

    if args.command == "trim":
        trim.run(args.input, args.output, start=args.start, end=args.end,
                 silence=args.silence, threshold_db=args.threshold_db)
        report(args.output)
    elif args.command == "normalize":
        normalize.run(args.input, args.output,
                      peak_target=args.peak, rms_target=args.rms)
        report(args.output)
    elif args.command == "fade":
        fade.run(args.input, args.output,
                 fade_in=args.fade_in, fade_out=args.fade_out)
        report(args.output)
    elif args.command == "gate":
        gate.run(args.input, args.output,
                 threshold_db=args.threshold_db, hold_ms=args.hold_ms)
        report(args.output)
    elif args.command == "desilence":
        desilence.run(args.input, args.output,
                      threshold_db=args.threshold_db, min_silence=args.min_silence)
        report(args.output)
    elif args.command == "convert":
        convert.run(args.input, args.output,
                    format=args.format, samplerate=args.samplerate)
        report(args.output)
    elif args.command == "info":
        print(json.dumps(info.run(args.input)))
    elif args.command == "batch":
        batch.run(args.job, quiet=quiet)


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run the command, return a process exit code."""
    args = build_parser().parse_args(argv)
    try:
        _dispatch(args)
    except WaveScrubError as exc:
        print(f"wavescrub: error: {exc}", file=sys.stderr)
        return 1
    return 0


def entry() -> None:
    """Console-script entry point."""
    sys.exit(main())
