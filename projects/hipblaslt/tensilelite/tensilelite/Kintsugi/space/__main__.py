# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Print the catalog, the witnesses of a logic file or a tuning config, or what one lights.

A logic file is read in the ``logic-load`` profile: ``--logic F``, and ``--slot N`` for one
stored kernel. A tuning config is read in the ``benchmark-config`` profile: ``--config F
--arch A --problem N --group N``, with ``--permutation N`` for one permutation. Without a
permutation a config lights a region: counts per value, never a line.
"""

import argparse
import sys
from contextlib import redirect_stdout
from pathlib import Path

from ..schema import canonical_json
from .schema import light, region


def config_arguments(command: argparse.ArgumentParser, *, required: bool = False) -> None:
    """The options that choose one size group of a tuning config."""
    command.add_argument(
        "--config", type=Path, required=required, help="TensileLite tuning config to read"
    )
    command.add_argument("--arch", help="architecture the config is read for, such as gfx942")
    command.add_argument(
        "--problem", type=int, metavar="N", help="index into BenchmarkProblems (default 0)"
    )
    command.add_argument(
        "--group", type=int, metavar="N", help="size group of that problem (default 0)"
    )


def config_document(args, permutations: list[int]) -> dict:
    from .config import activate_config

    return activate_config(
        args.config,
        arch=args.arch,
        problem=0 if args.problem is None else args.problem,
        group=0 if args.group is None else args.group,
        permutations=permutations,
    )


def check_source(parser: argparse.ArgumentParser, args) -> None:
    """Exactly one of ``--logic`` and ``--config``, with the options each needs."""
    logic, config = getattr(args, "logic", None), getattr(args, "config", None)
    if (logic is None) == (config is None):
        parser.error("give either --logic or --config")
    if config is not None and not args.arch:
        parser.error("--config needs --arch: a tuning config is read for one architecture")
    if config is not None and getattr(args, "slot", None) is not None:
        parser.error("--slot selects a stored kernel; a config selects --permutation")
    if logic is not None:
        # A selector is present when given at all, whatever its value: 0 is a selector.
        for name in ("permutation", "arch", "problem", "group"):
            if getattr(args, name, None) not in (None, []):
                parser.error(f"--{name} reads a --config, not a --logic file")
    for name in ("logic", "config"):
        source = getattr(args, name, None)
        if args.output and source and args.output.resolve() == source.resolve():
            parser.error(f"cannot overwrite --{name} input {source}")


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
        "witnesses", help="the catalog and every witness of a logic file or a tuning config"
    )
    lit = commands.add_parser(
        "light", help="every value one stored kernel or one config permutation binds"
    )
    area = commands.add_parser(
        "region", help="the values an unexpanded tuning config requests, with counts"
    )
    for command in (witnesses, lit):
        command.add_argument("--logic", type=Path, help="logic YAML to load")
        config_arguments(command)
    config_arguments(area, required=True)
    lit.add_argument("--slot", type=int, metavar="N", help="solution slot in the logic file")
    lit.add_argument("--row", type=int, metavar="R", help="exact row ordinal that selects the slot")
    lit.add_argument(
        "--permutation", type=int, action="append", metavar="N", help="permutation of the config"
    )
    witnesses.add_argument(
        "--permutation",
        type=int,
        action="append",
        default=[],
        metavar="N",
        help="permutation of the config to derive as a witness (repeatable)",
    )
    for command in (catalog, witnesses, lit, area):
        command.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    if args.command in ("witnesses", "light", "region"):
        check_source(parser, args)
    if args.command == "light":
        if args.logic is not None and args.slot is None:
            parser.error("light --logic needs --slot")
        if args.config is not None and len(args.permutation or []) != 1:
            parser.error("light --config needs exactly one --permutation")
        if args.config is not None and args.row is not None:
            parser.error("a config permutation has no exact rows")
    try:
        with redirect_stdout(sys.stderr):
            if args.command == "catalog":
                from .catalog import build_catalog

                document = build_catalog(args.arch)
            elif args.command == "region":
                document = region(config_document(args, []))
            elif args.config is not None:
                document = config_document(args, args.permutation)
                if args.command == "light":
                    document = light(document, 0)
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
