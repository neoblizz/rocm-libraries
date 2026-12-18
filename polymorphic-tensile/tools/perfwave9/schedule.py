#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.schedule [--cohort AB|C|D] [--write]"""

import argparse
from collections import Counter
import math
import re
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

from codex_review_library import LLVM
from detaxis.registry import HOST, LIBRARIES
from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9.forecast import PRICES
from perfwave9.inventory import DATA, OUT, RELEASES
from perfwave9.panel import compact, save
from perfwave9.protocol import BLOCKS, EDITS, HOT, PANELS, WARM, bind, inputs, plan, prefix, uid_number


JOBS = OUT / 'jobs.json'
TRANCHES = OUT / 'tranches.json'
HISTORICAL_FLOOR = 1.83
BENCH = ROOT / 'tools/perfwave9'


def tranche(uid):
    return 'B' if int(sha(('pw9-B:' + uid).encode())[:8], 16) % 4 == 0 else 'A'


def tranches(frame):
    return {group: [row['id'] for row in frame['rows'] if tranche(row['uid']) == group] for group in ('A', 'B')}


def repair(delta):
    if delta['edit'][1] <= HISTORICAL_FLOOR:
        return 'no_recovery_needed'
    return 'propose' if 'repaired' in delta else 'no_distinct_band'


def comparisons(ends, edits):
    signature, pairs, effects = {}, {}, {}
    for arm, item in ends.items():
        launches = [(launch['symbol'], launch['sha'], launch['groups'], launch['width']) for launch in item['launches']]
        signature[arm] = sha(compact(launches))

    def add(left, right):
        key = signature[left], signature[right]
        if key[0] == key[1]:
            return None
        return pairs.setdefault(key, left + right)

    for name, (left, right, compensation) in edits.items():
        if left not in ends or right not in ends:
            continue
        contrast = effects[name] = dict(edit=add(left, right))
        if compensation in ends:
            contrast.update(repaired=add(left, compensation), incremental=add(right, compensation))
    return effects, list(pairs.values())


def command(row, ends, pairs, *, strided=False):
    cell = row['cell']
    require(strided or cell['batch'] == 1, 'batch count required by probe')
    values = [row['id'], cell['M'], cell['N'], cell['K'], row['layout'], cell['dtype'], row['out'], len(ends)]
    if strided:
        values.insert(4, cell['batch'])
    for arm, item in ends.items():
        main = item['launches'][0]
        values.extend([arm, item['mode'], item['force'], item['wgm'], item['mask'], item.get('index', row['index']),
                       uid_number(item.get('uid', row['uid'])), main['space']])
        for launch in item['launches']:
            values.extend([launch['groups'], launch['width'], launch['symbol'], launch['sha']])
        if len(item['launches']) == 1:
            values.append(0)
    order = sorted(pairs, key=lambda pair: sha(compact([row['id'], pair])))
    return ' '.join(map(str, values + order))


def task(row, ends, prices, edits):
    effects, pairs = comparisons(ends, edits)
    require(effects.keys() == prices.keys(), 'missing logical price')
    for name, comparison in effects.items():
        require(prices[name].keys() == comparison.keys(), 'recovery mismatch')
    return dict(tranche=tranche(row['uid']), release=row['release'], novel_macro=row['novel_macro'],
                pairs=effects, action={name: repair(price) for name, price in prices.items()},
                command=command(row, ends, pairs), weight=math.prod(row['cell'][field] for field in 'MNK') * len(pairs))


def receipt(lane, packed, releases):
    checks = (DATA / (('' if lane == 'inline-' else lane) + 'pack-build.log')).read_text().splitlines()
    checks += (DATA / (lane + 'probe-build.log')).read_text().splitlines()
    require(len(checks) == 6 and all(re.fullmatch('[0-9a-f]{64}', value) for value in checks), 'toolchain manifest')
    with TemporaryDirectory() as scratch:
        root = Path(scratch) / 'src'
        subprocess.run([BENCH / 'build.sh', 'prepare', root, lane.rstrip('-') or 'dp'], check=True,
                       stdout=subprocess.DEVNULL)
        require(checks[0] == sha((root / 'pack.cpp').read_bytes()) and checks[3] == sha((root / 'probe.cpp').read_bytes())
                and checks[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'generator drift')
    return dict(host=HOST, libraries=LIBRARIES, hip=checks[5], pack=checks[1], pack_source=checks[0],
                probe=checks[4], probe_source=checks[3], packets_sha256=sha(packed.encode()), releases=releases)


def helpers(frame, text, *, releases=RELEASES):
    lookup = {row['id']: row['release'] for row in frame['rows']}
    expected = {release: set() for release in releases}
    for line in text.splitlines():
        fields = line.split()
        if fields[4] == '1':
            expected[lookup[fields[0]]].add(fields[8])
    for release, folder in releases.items():
        image = folder / 'Kernels.so-000-gfx942.hsaco'
        notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', image], text=True)
        symbols = Counter(line.split()[-1] for line in notes.splitlines() if line.strip().startswith('.name:'))
        require(all(symbols[name] == 1 for name in expected[release]), 'absent or repeated helper')
    return {key: sorted(values) for key, values in expected.items()}


def schedule(frame, cohort='AB'):
    panel_sha = PANELS[cohort]
    require(sha(compact(frame)) == panel_sha, 'schedule registration changed')
    text = (DATA / (prefix(cohort) + 'packed.tsv')).read_text()
    raw = PRICES.with_name(prefix(cohort) + 'prices.json').read_bytes()
    prices = parse(raw)
    require(prices['plan_sha256'] == panel_sha and prices['packets_sha256'] == sha(text.encode())
            and prices['rows'].keys() == {row['id'] for row in frame['rows']}, 'price inputs')
    images = {key: frame['releases'][key]['images'] for key in RELEASES}
    build = receipt('', text, images)
    build.update(helpers=helpers(frame, text), input_sha256=sha(('\n'.join(inputs(frame)) + '\n').encode()))
    packets = bind(frame, text)
    jobs = {row['id']: task(row, packets[row['id']], prices['rows'][row['id']]['delta_pct'], EDITS)
            for row in frame['rows']}
    if cohort != 'AB':
        for spec in jobs.values():
            spec['tranche'] = cohort
    return dict(schema='perfwave9/jobs/1', build=build, plan_sha256=panel_sha, price_sha256=sha(raw),
                blocks=BLOCKS, hot=HOT, warm=WARM, proposal_floor_pct=HISTORICAL_FLOOR, edits=EDITS, jobs=jobs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cohort', choices=PANELS, default='AB')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = plan(args.cohort)
    if args.cohort == 'AB':
        groups = tranches(frame)
        save(TRANCHES, compact(groups), args.write)
    else:
        groups = {args.cohort: [row['id'] for row in frame['rows']]}
    result = schedule(frame, args.cohort)
    raw = compact(result)
    print(sha(raw), len(raw), {key: len(value) for key, value in groups.items()})
    save(JOBS.with_name(prefix(args.cohort) + 'jobs.json'), raw, args.write)
