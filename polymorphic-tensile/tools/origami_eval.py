#!/usr/bin/env python3
"""Usage: tools/origami_eval.py COMMAND [--write]. CPU only except device gate/measure."""

import argparse
from pathlib import Path

from graph_origami.evidence import OUT, encode, publish
from graph_origami.extensions import SWITCHES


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
    split = commands.add_parser('gsu', help='price a serialized protected GA3 split edit (default: native Fp)')
    split.add_argument('--plan', type=Path, required=True)
    split.add_argument('--kernels', type=Path, help='separate kernel directory for a split manifest')
    split.add_argument('--packets', type=Path, required=True)
    split.add_argument('--case', required=True)
    split.add_argument('--power-cap-w', type=int, required=True)
    extended.add_argument('--write', action='store_true', help='publish paired scores and the F graph result')
    for name in ('predict', 'propose'):
        command = commands.add_parser(name, help='one incumbent edit or structural recovery menu, no measurements')
        command.add_argument('--case', required=True, help='ID in panel.json or fresh.json')
        command.add_argument('--base-edit', help='reference operations, default from case')
        command.add_argument('--edit', help='edit or trigger, default from case')
        command.add_argument('--method', choices=SWITCHES, default='stock')
        command.add_argument('--as-graph', action='store_true', help='write an annotated graph-v2 to stdout')
        if name == 'propose':
            command.add_argument('--requirement', choices=('row', 'col', 'both', 'none'), default='both')
            command.add_argument('--available', action='append', choices=('WORKSPACE', 'PREPACKED_WEIGHTS'), default=[])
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
    elif args.command == 'gsu':
        from graph_origami import gsu
        try:
            result = gsu.from_files(args.plan, args.packets, args.case, args.power_cap_w, args.kernels)
            print(encode(result).decode(), end='')
        except (KeyError, ValueError) as error:
            parser.error(str(error))
    elif args.command in ('predict', 'propose'):
        from graph_origami import bridge, menu
        try:
            case, kernel = bridge.case_inputs(args.case)
            edit = args.edit if args.edit is not None else case['edit']
            base = args.base_edit if args.base_edit is not None else case['base']
            if args.command == 'predict':
                data = bridge.predict(edit, kernel, case['cell'], method=args.method, base_edit=base)
                prices = [data]
            else:
                data = menu.propose(edit, kernel, case['cell'], method=args.method, base_edit=base,
                                    requirement=args.requirement, available=args.available)
                prices = data['prices']
            print(encode(bridge.attach(prices) if args.as_graph else data).decode(), end='')
        except ValueError as error:
            parser.error(str(error))


if __name__ == '__main__':
    main()
