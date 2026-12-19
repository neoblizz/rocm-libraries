#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e5.py [--previews DIR] (read-only)."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from review13_e2 import E1C, E2, PREREG, SESSION, blob, full_key, git, parse, pinned, require, sha
from review13_e3 import commands, observation
from review13_e4 import PRIOR, PRODUCT, read


def panel():
    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    anchors = json.loads(pinned(E2 / 'e1b-freeze.json', freeze['freeze_sha256']))['rows']
    results = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    e2 = json.loads(git('show', PREREG + ':' + SESSION + 'e2-freeze.json'))
    refused = json.loads(pinned(E2 / 'inputs/selection.json', e2['selection']))['refused']
    require(len(set(roster['order'])) == len(roster['order']) == len(anchors) == results['rows'] == 272,
            'different original population')
    decisions = Counter()
    wins = {}
    for index, identifier in enumerate(roster['order']):
        key = f'{index:03}'
        case = roster['cases'][identifier]
        pins = results['per_row'][key]
        record = json.loads(pinned(E1C / 'run/records' / (key + '.json'), pins['record_sha256']))
        require(index == case['index'] == record['index'] and record['edit_id'] == identifier and
                case['argv'] == record['argv'] and case['stage_digests'] == record['stage_digests'], 'case drift')
        times = []
        for slot, arm in enumerate('ST' * 5):
            raw = pinned(E1C / 'run/slots' / key / f'{slot}-{arm}.log', pins['logs_sha256'][slot])
            times.append(parse(raw, case['argv'][slot], case['solution_uid'], case['stage_digests'][arm]))
        stats = observation(times)
        require(record['noise_floor_pct'] == 0 and record['s_median_us'] == stats['s_median_us'] and
                record['t_median_us'] == stats['t_median_us'] and
                record['decision'] == ('win' if stats['ln_ratio'] < 0 else 'loss'), 'E1c sign or median drift')
        decisions[stats['decision']] += 1
        command = case['argv'][1]
        if stats['decision'] != 'win' or not command[command.index('--d_type') + 1].endswith('_fnuz_r'):
            continue
        witness = anchors[index]['witness']
        shapes = {}
        for arm in 'ST':
            stages = witness[arm]['stages']
            require([stage['symbol'] for stage in stages] == case['stage_digests'][arm], 'wrong stages')
            shapes[arm] = [list(map(int, stage['launch'].split())) for stage in stages]
        target = int(command[command.index('--splitk') + 1])
        require((len(shapes['S']), len(shapes['T']), target) == ((1, 2, 2) if index == 87 else (2, 1, 1)),
                'unexpected addition or stage count')
        wins[index] = case, shapes, stats
    require(decisions['win'] == 113 and len(wins) == len(refused) == 81 and wins.keys() == set(refused),
            'E2 refused differs from FNUZ win set')
    del wins[87]
    order = sorted(wins, key=lambda index: sha(f'E5:13005:{index}'.encode('ascii')))
    require(order[:4] == [252, 138, 141, 146] and len(order) == 80, 'changed hash order')
    print('E1c', dict(decisions), 'FNUZ wins', len(refused), 'over 112', sum(index > 112 for index in refused),
          'removals', len(order), 'order sha256', sha(str(order).encode('ascii')))
    return {index: wins[index] for index in order[:4]}


def binding(case, shapes, report):
    command = case['argv'][0]
    columns = next(iter(read(PRIOR / 'bench.json')['cases'].values()))['key']
    key = full_key(command, columns)
    loaded = int(command[command.index('--solution_index') + 1])
    require(commands(key, loaded) == case['argv'] and key['batch_count'] == 1 and
            key['a_type'] == key['b_type'] and key['c_type'] == key['d_type'] and
            key['d_type'] in ('bf8_fnuz_r', 'f8_fnuz_r') and key['bias_vector'] == 1 and
            all(key['scale' + name] == 1 for name in 'ABCD'), 'wrong FNUZ key')
    elements = key['m'] * key['n']
    require(elements > 2048 and key['m'] % 4 == 0 and
            shapes['S'][1] == [256 * ((elements + 1023) // 1024), 1, 1, 256, 1, 1, 0, 0], 'PostGSU geometry')
    helper_type = 'B8N' if key['d_type'] == 'bf8_fnuz_r' else 'F8N'
    helper = f'Cijk_S{helper_type}_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4'
    listing = (E1C / 'run/slots' / str(case['index']) / '0-S.log').read_text()
    names = dict(re.findall(r'^\s*--(Solution name|kernel name):\s*(.+?)\s*$', listing, re.M))
    main, other = [name.strip() for name in names['kernel name'].split(';')]
    require(other == helper and case['stage_digests'] ==
            dict(S=[sha(main.encode()), sha(helper.encode())], T=[sha(main.encode())]), 'stage order')
    edit, = [item['edit'] for item in report['candidates'] if item['edit']['id'] == report['ranking'][0]]
    require(report['source']['tensilelite_git'] == PRODUCT and not report['source']['tensilelite_dirty'] and
            report['source']['edit_id_scheme'] == 'logic-row-v1' and edit['solution_id'] == case['solution_uid'] and
            edit['param'] == 'GlobalSplitU' and (edit['from'], edit['to']) == (2, 1) and
            edit['derived_changes'] == {'AutoGSU': [-1, 2], 'WorkspaceCheck': [[4, 0, 2], [4, 0, 1]]} and
            edit['problem'] == dict(m=key['m'], n=key['n'], k=key['k'], batch=1), 'rank-1 removal')
    return dict(case, key=key, solution_name=names['Solution name'], kernel_name=main, solution_index=loaded,
                edit=edit, source=report['source'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', type=Path)
    args = parser.parse_args()
    for index, (case, shapes, stats) in panel().items():
        command = case['argv'][1]
        require(shapes['S'][0][0] == 2 * shapes['T'][0][0] and shapes['S'][0][1:] == shapes['T'][0][1:]
                and case['stage_digests']['T'] == case['stage_digests']['S'][:1], 'main mismatch')
        print(index, 'installed', command[command.index('--solution_index') + 1],
              'S/main S/helper T/main global X', *(grid[0] for grid in shapes['S'] + shapes['T']),
              'prior S/T us', stats['s_median_us'], stats['t_median_us'])
        if args.previews:
            raw = (args.previews / f'{index}.13.json').read_bytes()
            report = json.loads(raw)
            require(raw == (args.previews / f'{index}.37.json').read_bytes() and len(report['previews']) == 1 and
                    not report['emitted'] and not report['verification'], 'dry run drift')
            row = binding(case, shapes, report)
            print('logic', row['source']['logic_sha256'][:12], 'first', row['edit']['id'][:12])
