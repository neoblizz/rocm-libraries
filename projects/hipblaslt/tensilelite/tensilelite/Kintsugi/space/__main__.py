# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Print the catalog, the witnesses of a logic file, what one kernel lights, or what the
oracle answers from it (its moves, a slice, why a request is absent), as JSON.

``parity`` replays sampled answers by reloading whole files. It exits 0 when the
measurement is complete and every check agrees, 1 on a disagreement, 3 when the
measurement is incomplete, and 2 on an invalid invocation, like every other command.
"""

import argparse
import sys
from contextlib import redirect_stdout
from pathlib import Path

from ..schema import canonical_json
from .schema import light

# Exit codes of ``parity`` beyond success and an invalid invocation (2).
DISAGREES, INCOMPLETE = 1, 3


def _names(text: str) -> list[str]:
    names = [name.strip() for name in text.split(",") if name.strip()]
    if not names:
        raise argparse.ArgumentTypeError("expected one or more comma-separated fields")
    if len(set(names)) != len(names):
        raise argparse.ArgumentTypeError(f"a field is named twice in {text!r}")
    return names


def positive(text: str) -> int:
    """A positive whole number, for counts and limits."""
    try:
        number = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a positive integer, not {text!r}") from None
    if number <= 0:
        raise argparse.ArgumentTypeError(f"expected a positive integer, not {text!r}")
    return number


def seconds(text: str) -> float:
    """A positive, finite number of seconds."""
    try:
        number = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a number of seconds, not {text!r}") from None
    if not 0 < number < float("inf"):
        raise argparse.ArgumentTypeError(f"expected a positive, finite time, not {text!r}")
    return number


def parity_code(report: dict) -> int:
    """0 for a complete measurement in which everything agreed, else why it did not pass."""
    if report["gate"]["disagreements"]:
        return DISAGREES
    return 0 if report["gate"]["complete"] else INCOMPLETE


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tensilelite.Kintsugi space", description=__doc__
    )
    commands = parser.add_subparsers(dest="command", required=True)
    catalog = commands.add_parser(
        "catalog", help="the fields, domains, lanes and rules of one architecture"
    )
    catalog.add_argument("--arch", required=True, help="architecture name, for example gfx942")
    witnesses = commands.add_parser(
        "witnesses", help="the catalog and every witness of a logic file"
    )
    lit = commands.add_parser("light", help="every value one stored kernel binds")
    moves = commands.add_parser("moves", help="the star of one kernel: moves and request states")
    cut = commands.add_parser("slice", help="an exact table over one to three fields")
    why = commands.add_parser("why", help="the state of one request, its message and rules")
    parity = commands.add_parser("parity", help="replay sampled answers by reloading whole files")
    for command in (witnesses, lit, moves, cut, why):
        command.add_argument("--logic", type=Path, required=True, help="logic YAML to load")
    for command in (lit, moves, cut, why):
        command.add_argument(
            "--slot", type=int, required=True, metavar="N", help="solution slot in the file"
        )
    lit.add_argument("--row", type=int, metavar="R", help="exact row ordinal that selects the slot")
    moves.add_argument("--field", metavar="P", help="ask only this field")
    moves.add_argument(
        "--complete",
        action="store_true",
        help="ask every registered value, not the default probe set",
    )
    cut.add_argument(
        "--fields", type=_names, required=True, metavar="P,Q", help="one to three axes"
    )
    cut.add_argument(
        "--values",
        action="append",
        default=[],
        metavar="P=V1,V2",
        help="an axis's values, as JSON (default: its registered domain)",
    )
    for command in (cut, why):
        command.add_argument(
            "--set",
            action="append",
            default=[],
            metavar="P=VALUE",
            help="pin a value, as JSON; repeatable",
        )
    parity.add_argument(
        "--logic", type=Path, action="append", required=True, help="logic YAML (repeatable)"
    )
    parity.add_argument("--per-stratum", type=positive, default=200, metavar="N")
    parity.add_argument("--per-type", type=positive, default=2000, metavar="N")
    parity.add_argument("--kernels", type=positive, metavar="N", help="at most N kernels per type")
    parity.add_argument("--budget", type=seconds, metavar="S", help="seconds per library type")
    parity.add_argument("--seed", type=int, default=0)
    for command in (moves, cut, why):
        command.add_argument(
            "--parity-report",
            type=Path,
            metavar="REPORT",
            help="a parity report: hide the answers of every stratum it found a disagreement in",
        )
    for command in (catalog, witnesses, lit, moves, cut, why, parity):
        command.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    logic = getattr(args, "logic", None)
    for path in logic if isinstance(logic, list) else [logic]:
        if args.output and path and args.output.resolve() == path.resolve():
            parser.error(f"cannot overwrite --logic input {path}")
    try:
        with redirect_stdout(sys.stderr):
            if args.command == "catalog":
                from .catalog import build_catalog

                document = build_catalog(args.arch)
            elif args.command in ("moves", "slice", "why"):
                from .query import run

                document = run(
                    args.command,
                    args.logic,
                    args.slot,
                    field=getattr(args, "field", None),
                    complete=getattr(args, "complete", False),
                    fields=getattr(args, "fields", None),
                    values=getattr(args, "values", None),
                    assignments=getattr(args, "set", None),
                    parity_report=args.parity_report,
                )
            elif args.command == "parity":
                from .parity import sweep

                document = sweep(
                    args.logic,
                    per_stratum=args.per_stratum,
                    per_type=args.per_type,
                    seed=args.seed,
                    kernels=args.kernels,
                    budget=args.budget,
                    progress=lambda text: print(text, file=sys.stderr, flush=True),
                )
            else:
                from .activate import activate

                document = activate(args.logic)
                if args.command == "light":
                    document = light(document, args.slot, args.row)
        payload = canonical_json(document).encode("utf-8")
        if args.output:
            args.output.write_bytes(payload)
        else:
            sys.stdout.buffer.write(payload)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    if args.command == "parity":
        code = parity_code(document)
        if code:
            gate = document["gate"]
            print(
                f"parity: {gate['disagreements']} disagreements, "
                f"{len(gate['shortfalls'])} shortfalls, complete: {gate['complete']}",
                file=sys.stderr,
            )
        sys.exit(code)


if __name__ == "__main__":
    main()
