#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_panel.py PLAN.json [DATA_ROOT] (offline gfx942 review)."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_library import encoded, read, unbundle
from review_starts import resolve
from review_wave1 import require


ROOT = Path(__file__).resolve().parents[1]
LOGIC = ROOT.parent / 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full'
RELEASES = {'Equality': 'codex-detaxis/device/Equality', 'GridBF': 'codex-split8/GridBF',
            'GridBased-HHS': 'codex-detaxis/device/GridBased', 'GridBased2': 'claude-steer-8/device2',
            'GridF32': 'codex-perfwave9/f32'}


def digest(data):
    return sha256(data).hexdigest()


def problem(row):
    return 'gfx942|{}|{}|{}|{}'.format(row['M'], row['N'], row['K'], row.get('batch', 1))


def prior(plan, data, lane):
    blocked = set()
    extra = {}
    if lane in ('g', 'l', 'l2'):
        extra['graph/eval10/f-plan.json'] = '26faa6a8a63'
        if lane in ('l', 'l2'):
            extra['graph/eval10/g-plan.json'] = '6f3734fd332'
        if lane == 'l2':
            extra['graph/eval10/l-plan.json'] = 'bc6bb46321d'
        for name, pin in extra.items():
            raw = subprocess.check_output(['git', 'show', pin + ':polymorphic-tensile/' + name])
            require(digest(raw) == plan['history']['sha256'][name], name)
            for row in json.loads(raw)['rows']:
                blocked.update((row['uid'], row['body'], row['symbol'], row['problem']))
        lane = 'f'
    history_tip = '117f0c31d76' if lane == 'f' else 'ad88035f208'
    for previous in {'d': ['c'], 'e': ['c', 'd'], 'f': ['c', 'd', 'e']}.get(lane, []):
        frame = json.loads(subprocess.check_output(['git', 'show',
                           f'{history_tip}:polymorphic-tensile/graph/perfwave9/{previous}-plan.json']))
        for row in frame['rows']:
            blocked.update((row['uid'], row['body'], row['symbol'], row['problem']))
    if 'including_queue' in plan['history'] or lane in ('c', 'd', 'e', 'f'):
        def registered(name):
            return json.loads(subprocess.check_output(['git', 'show',
                              f'0169a6b6bc8:polymorphic-tensile/graph/perfwave9/{name}.json']))
        for row in registered('plan')['rows']:
            blocked.update((row['uid'], row['body'], row['symbol'], row['problem']))
        for item in registered('sk-registry')['rows'].values():
            for arm in item['arms'].values():
                blocked.update((arm['uid'], arm['body'], arm['symbol']))
    for name, expected in plan['history']['sha256'].items():
        if name in extra:
            continue
        if name.startswith('graph/perfwave9/'):
            raw = subprocess.check_output(['git', 'show', history_tip + ':polymorphic-tensile/' + name])
            require(digest(raw) == expected, name)
            continue
        path = (data / 'codex-perfwave9' if name.startswith('smoke') else ROOT) / name
        require(digest(path.read_bytes()) == expected, name)
        if name.startswith('smoke'):
            for row in map(json.loads, path.read_text().splitlines()):
                blocked.update((row['found_uid'], problem(row)))
    for phase in (5, 6, 7):
        ledger = json.loads((ROOT / f'graph/steer{phase}/exposure-ledger.json').read_bytes())
        for tier in ledger['keys'].values():
            blocked.update(encoded(int(uid)) for uid in tier['uid'] if int(uid) > 0)
            blocked.update(tier['body'] + tier['symbol'] + tier['problem'])
    for name in ('underfill/plan', 'detaxis/axis', 'detaxis/column', 'split8/plan'):
        panel = json.loads((ROOT / f'graph/{name}.json').read_bytes())
        for row in panel['rows']:
            if row['arch'] != 'gfx942':
                continue
            kernels = panel['kernels'] if 'kernels' in panel else panel['panels']['gfx942']['kernels']
            blocked.update((row['body'], row['problem'], row.get('source', row['problem'])))
            for alias in [row, *kernels[row['uid']]['aliases']]:
                blocked.update((alias['uid'], alias['symbol']))
    sources = {}
    for wave in (1, 2, 3):
        path = ROOT / f'orchestration/ledger/libsample_mi300x_wave{wave}.jsonl'
        for row in map(json.loads, path.read_text().splitlines()):
            blocked.add(problem(row))
            if wave != 1:
                blocked.update((encoded(row['uid']), row['found_uid']))
                continue
            if row.get('uid'):
                blocked.add(row['uid'])
            source = LOGIC / 'aquavanjaram/gfx942/GridBased' / row['file']
            if source not in sources:
                matches = re.findall(r'^- SolutionIndex: (\d+)\n.*?^  SolutionUID: (\w+)$',
                                     source.read_text(), re.M | re.S)
                sources[source] = {int(index): uid for index, uid in matches}
            blocked.add(sources[source][row['logic_index']])
    return blocked


def inspect_table(folder, table, rows, plan, links):
    raw = read(folder / (table + '.dat.zlib'))
    with TemporaryDirectory() as work:
        bodies = unbundle(folder / (table + '.co'), 942, Path(work))
    by_index = {item['index']: item for item in raw['solutions']}
    for item in raw['solutions']:
        symbol = item['kernelName']
        uid = encoded(item['solutionUid'])
        body = digest(bodies[symbol])
        for key in (uid, digest(symbol.encode())):
            links[key].add(body)
            links[body].add(key)
    if not rows:
        return
    wanted = {(row['cell']['M'], row['cell']['N'], row['cell'].get('batch', 1), row['cell']['K']): row['index']
              for row in rows}
    picks = raw['library']['rows'][0]['library']['table']
    require({tuple(pick['key']): pick['index'] for pick in picks if tuple(pick['key']) in wanted} == wanted, table)
    for row in rows:
        item = by_index[row['index']]
        size = item['sizeMapping']
        uid = encoded(item['solutionUid'])
        name = item['kernelName']
        require((uid, digest(name.encode()), digest(bodies[name])) ==
                (row['uid'], row['symbol'], row['body']), row['id'])
        binding = plan['kernels'][uid]
        require(digest((json.dumps(size, indent=2, sort_keys=True) + '\n').encode()) == binding['mapping_sha256']
                and all(size[key] == value for key, value in binding['recipe']['size'].items()), uid)
        structural = resolve(dict(row['cell'], id=row['id']), size)
        require((structural['gsu'], structural['starts']) == (row['natural'], row['starts']), (uid, structural))


def unpack_plan(raw, kernels=None):
    plan = json.loads(raw)
    if 'kernels_sha256' in plan:
        require('kernels' not in plan and kernels is not None and digest(kernels) == plan['kernels_sha256'],
                'kernel manifest')
        plan['kernels'] = json.loads(kernels)
        require(plan['kernels'].keys() == {row['uid'] for row in plan['rows']}, 'kernel coverage')
    return plan


def inspect_plan(raw, lane, data=Path.home() / 'pt-data', kernels=None):
    plan = unpack_plan(raw, kernels)
    rows = plan['rows']
    for field in ('id', 'uid', 'symbol', 'body', 'problem'):
        require(len({row[field] for row in rows}) == len(rows), field)
    blocked = prior(plan, data, lane)
    targets, links = defaultdict(list), defaultdict(set)
    for row in rows:
        require(row['problem'] == problem(row['cell']), row['id'])
        targets[row['release'], plan['kernels'][row['uid']]['table']].append(row)
    count = 0
    releases = dict(RELEASES)
    if lane in ('l', 'l2'):
        releases['EqBias'] = 'codex-eval10/eqbias'
    for release, directory in releases.items():
        folder = data / directory / 'Tensile/library/gfx942'
        for filename, expected in plan['releases'][release]['images'].items():
            require(digest((folder / filename).read_bytes()) == expected, filename)
            count += 1
        for table in read(folder / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib').values():
            inspect_table(folder, table, targets.pop((release, table), []), plan, links)
    require(not targets, 'unbound tables')
    pending = list(blocked)
    while pending:
        unseen = links.get(pending.pop(), set()) - blocked
        pending.extend(unseen)
        blocked.update(unseen)
    hits = [row['id'] for row in rows if blocked.intersection((row['uid'], row['body'], row['symbol'], row['problem']))]
    print('plan', digest(raw), 'files', count, 'rows', len(rows), 'overlap', hits)
    print('bands', len({row['band'] for row in rows}), 'splits', Counter(row['natural'] for row in rows),
          'multi-start', sum(row['starts'] > 1 for row in rows))
    print('GA, natural > 1', Counter((row['ga'], row['natural'] > 1) for row in rows))
    require(not hits, 'exposed kernels')
    return blocked


def main(path, data=Path.home() / 'pt-data'):
    lane = path.name.split('-')[0]
    kernels = path.with_name('l2-kernels.json').read_bytes() if lane == 'l2' else None
    inspect_plan(path.read_bytes(), lane, data, kernels)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
