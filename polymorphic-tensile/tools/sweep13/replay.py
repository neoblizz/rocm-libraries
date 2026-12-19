#!/usr/bin/env python3
"""Usage: tools/sweep12p/mask.sh python3 -B -m sweep13.replay gate|forecast|seal|reveal [P17 ...] [--write]."""

import argparse

from sweep12s import replay
from sweep13 import register, slurm


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['gate', 'forecast', 'seal', 'reveal'])
    parser.add_argument('groups', nargs='*')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for group in args.groups or slurm.WIRES:
        replay.run(group, args.step, args.write, include_fabric=False, campaign=register)
