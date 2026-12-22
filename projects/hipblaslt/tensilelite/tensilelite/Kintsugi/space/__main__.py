# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Print the catalog, the witnesses of a logic file or what one kernel lights, as JSON."""

import argparse
import sys
from contextlib import redirect_stdout
from pathlib import Path

from ..schema import canonical_json
from .schema import light


def _saved(path: Path) -> list[dict]:
    """The records of one saved evidence file: a list of records, or ``{"evidence": [...]}``."""
    import json

    try:
        loaded = json.loads(path.read_bytes())
    except ValueError as error:
        raise ValueError(f"--evidence {path} is not JSON: {error}") from error
    if isinstance(loaded, dict):
        loaded = loaded.get("evidence")
        if not isinstance(loaded, list):
            raise ValueError(f"--evidence {path} has no evidence list")
    if not isinstance(loaded, list):
        raise ValueError(f"--evidence {path} is neither a list of records nor a document")
    for place, item in enumerate(loaded):
        if not isinstance(item, dict):
            raise ValueError(f"--evidence {path}: record {place} is not a mapping")
    return loaded


def _evidence(document: dict, args, saved: list[dict]) -> dict:
    """The document with the requested evidence attached; its other sections are untouched."""
    from .evidence import attach

    found = []
    if args.reads:
        from .copies import consumed_records

        found += consumed_records(document, args.logic)
    found += saved
    return attach(document, found) if found else document


def _publish(path: Path, payload: bytes) -> None:
    """Write the whole output or nothing: a temporary file beside it, then one rename."""
    import os
    import tempfile

    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.resolve().parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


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
    for command in (witnesses, lit):
        command.add_argument("--logic", type=Path, required=True, help="logic YAML to load")
    lit.add_argument(
        "--slot", type=int, required=True, metavar="N", help="solution slot in the file"
    )
    witnesses.add_argument(
        "--reads",
        action="store_true",
        help="attach what each kernel's returned state copy read, as evidence",
    )
    witnesses.add_argument(
        "--evidence",
        type=Path,
        action="append",
        default=[],
        help="attach evidence records from this JSON list (repeatable)",
    )
    lit.add_argument("--row", type=int, metavar="R", help="exact row ordinal that selects the slot")
    for command in (catalog, witnesses, lit):
        command.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    inputs = [("logic", getattr(args, "logic", None))]
    inputs += [("evidence", path) for path in getattr(args, "evidence", [])]
    for name, path in inputs:
        if args.output and path and args.output.resolve() == path.resolve():
            parser.error(f"cannot overwrite --{name} input {path}")
    try:
        saved = [item for path in getattr(args, "evidence", []) for item in _saved(path)]
        with redirect_stdout(sys.stderr):
            if args.command == "catalog":
                from .catalog import build_catalog

                document = build_catalog(args.arch)
            else:
                from .activate import activate

                document = activate(args.logic)
                if args.command == "witnesses":
                    document = _evidence(document, args, saved)
                if args.command == "light":
                    document = light(document, args.slot, args.row)
        payload = canonical_json(document).encode("utf-8")
        if args.output:
            _publish(args.output, payload)
        else:
            sys.stdout.buffer.write(payload)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
