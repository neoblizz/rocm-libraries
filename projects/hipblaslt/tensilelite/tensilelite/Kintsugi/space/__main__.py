# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Print the catalog, the witnesses of a logic file or what one kernel lights, as JSON."""

import argparse
import sys
from contextlib import redirect_stdout
from pathlib import Path

from ..schema import canonical_json
from .schema import light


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
    lit.add_argument("--row", type=int, metavar="R", help="exact row ordinal that selects the slot")
    for command in (catalog, witnesses, lit):
        command.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    logic = getattr(args, "logic", None)
    if args.output and logic and args.output.resolve() == logic.resolve():
        parser.error(f"cannot overwrite --logic input {logic}")
    try:
        with redirect_stdout(sys.stderr):
            if args.command == "catalog":
                from .catalog import build_catalog

                document = build_catalog(args.arch)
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


if __name__ == "__main__":
    main()
