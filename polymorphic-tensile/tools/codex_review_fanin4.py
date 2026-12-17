#!/usr/bin/env python3
"""Usage: codex_review_fanin4.py MECH_REV [--faults] — independent static fan-in and scope checks."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
import sys

from codex_review_cross4 import FORECAST, REPORT, RESULTS, read
from codex_review_graphrows import ROOT
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_mag_guard import reader
from codex_review_mech4 import EDITS
from codex_review_model4 import edited, percent, stream
from codex_review_pub4 import PREFIX, git, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap
from codex_review_transfer4 import FROZEN


PIN = '2f05030be2e'
OUTPUT = 'graph/edits/codex-mech-static-fanin.json'
FILES = (EDITS, FROZEN, FORECAST, REPORT, 'bench/remote/fe2_run.py')


@contextmanager
def modules(snapshot, name, files=FILES):
    paths = git('ls-tree', '-r', '--name-only', snapshot.rev, '--', PREFIX + 'tools').decode().splitlines()
    tools = tuple(Path(path).stem for path in paths if path.endswith('.py') and
                  Path(path).stem.startswith(('codex_mech', 'graph_core')) and Path(path).stem != name)
    require('fe2_run' not in sys.modules, 'use isolated parser')
    try:
        with reader(snapshot, (*tools, name), files) as (tool, root):
            sys.modules['codex_mech_graph'].ROOT = ROOT / 'polymorphic-tensile'
            yield tool, root
    finally:
        sys.modules.pop('fe2_run', None)


def fragments(row, params):
    tile, rule = row['tile'], row['regime']
    shape = [tile[key] for key in ('rows', 'cols', 'depth', 'height', 'width', 'step')]
    widths = tile['left'], tile['right']
    near(rule, dict(arch='gfx942', batch=1, WA='static', GSU_inc=1, granularity=1, SKFTR=0, USO=0,
                    stratum='transfer' if row['mid'].startswith('p3/') else 'S'))
    before = rule['anchor_us']
    count = stream(shape, widths, rule['grid'], rule['packed'], rule['reduction'])
    tiles = count['segments'] - count['cuts']
    factor, remainder = divmod(rule['grid'], tiles)
    require(not remainder and 1 < factor <= count['longest_dp'] and
            rule['workspace_bytes'] == 4 * shape[3] * shape[4] * rule['grid'], 'fan-in scope')
    binding = row['identity']
    near(binding, dict(sk3_final=str(rule['grid']), sk3_tiles=str(tiles), sk3_reduction=rule['reduction'],
                       sk3_skTiles=str(rule['packed']), sk3_skSplit=str(rule['factor'])))
    schedule = {name: count[name] for name in ('cuts', 'transfers', 'fix_bytes', 'parallel', 'rounds', 'segments',
                                               'peak_segments', 'raw')}
    after = edited(count, before, params)
    handoff = count['rounds'] * params['peer_us'] + count['parallel'] * params['dispatch_us']
    terms = dict(EXPOSED_SPAN=after - before - params['setup_us'] - handoff,
                 SERIAL_HANDOFF=handoff, SK_SETUP_COST=params['setup_us'])
    near(row, dict(schedule=schedule | dict(factor=factor), pred_anchored_pct=percent(before, after), terms_us=terms))


def challenges(target, report):
    rows = report['edits'][0]['predictions']
    with modules(target, 'codex_mech_fanin') as (tool, _):
        require(tool.proposal() == report, 'proposal differs')
        view, params = tool.graph(), tool.Services(**report['constants'])
        rejected = 0
        for reduction in ('tree', 'parallel(DP)'):
            row = next(item for item in rows if item['regime']['reduction'] == reduction)
            tile = tool.Tile(**row['tile'])
            rule = row['regime']
            _, _, estimate = tool.price(view, tile, rule, params)
            near(estimate, row['pred_anchored_pct'])
            faults = [dict(arch='gfx950'), dict(batch=2), dict(GSU_inc=True), dict(WA='queue'), dict(USO=1),
                      dict(SKFTR=1), dict(granularity=2), dict(grid=1), dict(grid=305), dict(grid=float(rule['grid'])),
                      dict(packed=0), dict(packed=rule['packed'] + 1), dict(factor=rule['factor'] + 1),
                      dict(workspace_bytes=rule['workspace_bytes'] - 1), dict(reduction='inactive'),
                      dict(anchor_us=0), dict(anchor_us=params.dispatch_us), dict(anchor_us=float('nan'))]
            for field in ('arch', 'grid', 'factor', 'WA', 'workspace_bytes', 'reduction', 'anchor_us'):
                faults.append({field: None})
            for fault in faults:
                edited_rule = {key: value for key, value in (rule | fault).items() if value is not None}
                try:
                    tool.price(view, tile, edited_rule, params)
                except (ValueError, KeyError):
                    rejected += 1
                    continue
                raise ValueError(('admitted out of domain', reduction, fault))
            if reduction == 'tree':
                uneven = tool.Tile(**(row['tile'] | dict(depth=tile.step * (tile.iters + 1))))
                try:
                    tool.price(view, uneven, rule, params)
                except ValueError:
                    rejected += 1
                else:
                    raise ValueError('uneven tree priced')
        print('positive controls, complete overlay reproduction; malformed helper inputs refused', rejected)


def audit(target, faults):
    timeline(target, ((PIN, (OUTPUT,)),), start=RESULTS)
    source = published('codex-mech', PIN)
    report = read(target, OUTPUT)
    pin = report['peer_report']
    require(digest(published('graph-mag-2', pin['commit']), pin['path']) == pin['sha256'], 'unpublished peer input')
    require(report['constants'] == read(target, FROZEN)['constants'], 'changed model')
    history = [row for group in read(target, EDITS)['edits'] for row in group['predictions'] if row['route'] == 'stream']
    recent = read(target, REPORT)['edits'][0]['predictions']
    expected = {row['mid']: row for row in history + recent
                if int(row['identity']['sk3_final']) > int(row['identity']['sk3_tiles'])}
    rows = report['edits'][0]['predictions']
    require(len(expected) == 14 and list(expected) == [row['mid'] for row in rows], 'specialization roster')
    groups = defaultdict(list)
    for row in rows:
        original = expected[row['mid']]
        near(row, {name: original[name] for name in ('mid', 'kernel', 'tile', 'identity', 'meas_pct',
                                                     'pred_anchored_pct', 'pred_structure_pct')})
        fragments(row, report['constants'])
        groups[row['mid'].split('/')[0]].append(row)
    for cohort, group in groups.items():
        for key in ('shape', 'kernel'):
            result = bootstrap([Contrast(row['mid'], row[key], row['pred_anchored_pct'], row['meas_pct']) for row in group])
            print(cohort, key, result['problems'], 'model/zero/CI',
                  *(round(float(value), 6) for value in (*result['points'][1], *result['intervals'][1])))
    if faults:
        challenges(source, report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--faults', action='store_true', help='run pinned CPU helpers on temporary copies')
    options = parser.parse_args()
    audit(published('codex-mech', options.revision), options.faults)
