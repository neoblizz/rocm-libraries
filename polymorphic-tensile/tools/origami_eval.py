#!/usr/bin/env python3
"""Usage: tools/origami_eval.py COMMAND [--write]. CPU only except device gate/measure."""

import argparse
from pathlib import Path

from graph_origami.evidence import OUT, encode, publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    panel = commands.add_parser('panel', help='bind physical kernels to the pre-existing held-out frames')
    panel.add_argument('--release', type=Path)
    panel.add_argument('--write', action='store_true', help='create a new file instead of checking it')
    stock = commands.add_parser('freeze', help='replay the stock prediction archive without scoring')
    stock.add_argument('--write', action='store_true', help='freeze using the committed model at HEAD')
    score = commands.add_parser('score', help='verify and score only the published stock freeze')
    score.add_argument('--write', action='store_true', help='create the first stock score report')
    mapping = commands.add_parser('mapping', help='audit direct input coverage of both graph layers')
    mapping.add_argument('--write', action='store_true', help='create the stock field inventory')
    support = commands.add_parser('support', help='separate launch mismatches and ties from movers')
    support.add_argument('--write', action='store_true', help='publish the S1 support audit')
    fresh = commands.add_parser('fresh', help='construct the CPU-only disjoint Equality frame F')
    fresh.add_argument('--write', action='store_true', help='publish the preregistration frame')
    fresh.add_argument('--release', type=Path)
    device = commands.add_parser('device', help='build F or run its frozen probe under the local GPU lock')
    device.add_argument('stage', choices=['build', 'gate', 'measure'])
    device.add_argument('--freeze', help='published forecast commit (full SHA)')
    device.add_argument('--gate', help='published gate commit (full SHA; mandatory for measure)')
    controls = commands.add_parser('fresh-controls', help='replay stock and unanchored P3 on F before timing')
    controls.add_argument('--write', action='store_true', help='publish F controls with current model SHA')
    switched = commands.add_parser('switched', help='check switched forecasts against stock; no outcomes')
    switched.add_argument('--write', action='store_true', help='freeze native switches on all four frames')
    extended = commands.add_parser('extended-score', help='check and score published switches and F receipts')
    extended.add_argument('--write', action='store_true', help='publish paired scores and the F graph result')
    args = parser.parse_args()
    if args.command == 'panel':
        from graph_origami.panel import build, DEFAULT_RELEASE
        document = build(args.release or DEFAULT_RELEASE)
        publish(OUT / 'panel.json', encode(document), args.write)
        print(len(document['rows']), 'records, UID counts', document['unique_uids'],
              'pre-price refusals', dict(document['refusals']))
    elif args.command == 'freeze':
        from graph_origami.freeze import freeze
        freeze(args.write)
    elif args.command == 'score':
        from graph_origami import score
        score.stock(args.write)
    elif args.command == 'mapping':
        from graph_origami.mapping import mapping
        mapping(args.write)
    elif args.command == 'support':
        from graph_origami.support import support
        support(args.write)
    elif args.command == 'fresh':
        from graph_origami.fresh import fresh
        fresh(args.release, args.write)
    elif args.command == 'device':
        from graph_origami.device import run
        run(args.stage, args.freeze, args.gate)
    elif args.command == 'fresh-controls':
        from graph_origami.switched import controls
        controls(args.write)
    elif args.command == 'switched':
        from graph_origami.switched import switched
        switched(args.write)
    elif args.command == 'extended-score':
        from graph_origami.extended_score import run
        run(args.write)


if __name__ == '__main__':
    main()
