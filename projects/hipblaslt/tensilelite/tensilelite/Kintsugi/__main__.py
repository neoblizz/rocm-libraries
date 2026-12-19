# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Usage: python -m tensilelite.Kintsugi LOGIC.yaml [--wgm N] [-o PLAN.json]."""

import argparse
import sys
from contextlib import redirect_stdout
from pathlib import Path

from . import dumps, enumerate_edits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logic_file", type=Path)
    parser.add_argument("--wgm", type=int, help="One nonzero WGM target instead of the default")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    try:
        with redirect_stdout(sys.stderr):
            plan = enumerate_edits(args.logic_file, wgm=args.wgm)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    payload = dumps(plan).encode()
    if args.output:
        args.output.write_bytes(payload)
    else:
        sys.stdout.buffer.write(payload)


if __name__ == "__main__":
    main()
