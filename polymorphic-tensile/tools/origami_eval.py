#!/usr/bin/env python3
"""Usage: tools/origami_eval.py panel [--release DIR] [--write]. CPU-only, from polymorphic-tensile/."""

import argparse
from pathlib import Path

from graph_origami.evidence import OUT, encode, publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    panel = commands.add_parser('panel', help='bind physical kernels to the pre-existing held-out frames')
    panel.add_argument('--release', type=Path)
    panel.add_argument('--write', action='store_true', help='create a new file instead of checking it')
    args = parser.parse_args()
    if args.command == 'panel':
        from graph_origami.panel import build, DEFAULT_RELEASE
        document = build(args.release or DEFAULT_RELEASE)
        publish(OUT / 'panel.json', encode(document), args.write)
        print(len(document['rows']), 'records, UID counts', document['unique_uids'],
              'pre-price refusals', dict(document['refusals']))


if __name__ == '__main__':
    main()
