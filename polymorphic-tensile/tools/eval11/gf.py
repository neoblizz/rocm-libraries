#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.gf [preview|register|jobs] [--write]  # device hidden."""

import argparse
from collections import Counter, defaultdict
from math import prod

from eval10 import score
from eval10.timed import blob
from eval11 import additions, g1, local_history as history, registry
from gfx1201_axis import frame
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from graph_origami.panel import local_kernel, uid_string
from perfwave9 import schedule, trace
from perfwave9.panel import compact, save
from steer8.regime import auto_gsu


SEED = 11007
HOST_UNITS = 32
LIMIT = 240
MINIMUM = 96
PUBLISHER = 'origin/pt/codex-eval11'
PRIMARY = dict(GA2=['F0', 'zero'], draws=10000, seed=SEED, pass_rule='upper < 0')
SECONDARY = ['direction', 'dtype', 'layout', 'size_class']
NAMES = ('plan.json', 'kernels.json', 'packets.tsv', 'disjoint.json', 'screen.json')


def path(name):
    return registry.path('GF', name)


def historical_bindings(receipt):
    raw = verified(frame.OUT / 'receipts.jsonl', registry.BASE)
    words = [int(line.split()[5]) for row in map(parse, raw.splitlines())
             for line in row['stdout'].splitlines() if line.startswith('BIND ')]
    require(receipt['receipts_sha256'] == sha(raw) and len(words) == receipt['binds'] == 2594
            and set(words) == {receipt['traversal']} and receipt['host_units'] == HOST_UNITS
            and all(word >> 22 == HOST_UNITS for word in words), 'different historical device geometry')


def candidate(entry, item, state, problem, directory):
    size = item['sizeMapping']
    kernel = local_kernel(item)
    height, width, batch, depth = entry['shape']
    tile_m, tile_n, _ = size['macroTile']
    tiles = -(-height // tile_m) * -(-width // tile_n) * batch
    params = dict(mt0=tile_m, mt1=tile_n, du=size['depthU'], wg_threads=prod(size['workGroup']),
                  ga=size['globalAccumulation'], gsu=size['globalSplitU'])
    natural = auto_gsu(params, height, width, depth, batch, HOST_UNITS)
    require(batch == 1 and entry['ga'] == params['ga'] == 2 and entry['tiles'] == tiles
            and entry['stored'] == params['gsu'] == state['GlobalSplitU'] == -1
            and entry['natural'] == natural and entry['parts'] == (1 if natural > 1 else 2)
            and entry['band'] == 'GA2/auto/' + ('remove' if natural > 1 else 'add'), 'unexpected split or grid')
    uid = uid_string(int(entry['uid']))
    require(uid == kernel['uid'] == state['SolutionUID'] and entry['index'] == kernel['index']
            and entry['symbol'] == kernel['symbol_sha256'], 'wrong release key')
    row = dict(entry, uid=uid, M=height, N=width, K=depth, batch=batch, stratum=entry['band'],
               dtype=frame.TOKENS[problem['DataType']], dest=frame.TOKENS[problem['DestDataType']],
               layout=kernel['transA'] + kernel['transB'], size_class=frame.size_class(height, width, depth))
    row['problem'] = history.identity(row, directory)['problem']
    row['id'] = 'gf11-' + sha(compact([SEED, uid, row['problem']]))[:16]
    return row


def material():
    git('merge-base', '--is-ancestor', g1.WIRE, g1.BRANCH)
    census_raw = blob(g1.CENSUS, g1.PREFIX + 'g1-census.json')
    census = parse(census_raw)
    historical_bindings(census['host'])
    directory, blocked, history_sha = history.load()
    audit = census['exposure']
    shapes = sorted({tuple(map(int, key.split('|')[1:4])) for key in blocked['problem']})
    require(sha(compact(shapes)) == audit['shapes_sha256'] and sha(compact(sorted(blocked['index']))) ==
            audit['indices_sha256'] and sha(encode(directory)) == census['release_sha256'], 'different G1 universe')
    support = blob(g1.WIRE, g1.PREFIX + 'g1-support.json')
    audit = parse(support)
    raw = blob(g1.WIRE, g1.PREFIX + 'g1-supply.jsonl')
    require(sha(raw) == audit['supply_sha256'] and audit['census'] == g1.CENSUS and not audit['refusals']
            and audit['total'] == audit['supported'] == 2775, 'different published G1 candidate set')
    by_file = defaultdict(dict)
    for item in map(parse, raw.splitlines()):
        require(item['stored'] == -1, 'not an auto candidate')
        key = (tuple(item['shape']), item['index'])
        require(key not in by_file[item['file']], 'duplicate exact incumbent')
        by_file[item['file']][key] = item
    tables = parse(verified('graph/gfx1201-10/inventory.json', registry.BASE))['tables']
    require(census['tables'] == tables and len(tables) == 12 and by_file.keys() <= tables.keys(), 'changed release')
    rows = []
    for name, roster in by_file.items():
        problem, states, records, exact, meta = frame.read_table(frame.SOURCE / name)
        require(all(tables[name][key] == value for key, value in meta.items()), 'unbound table')
        for record in exact:
            index = record['index']
            key = (tuple(record['key']), index)
            if key in roster:
                item = records[index]
                row = candidate(roster.pop(key), item, states[item['libraryLogicIndex']], problem, directory)
                history.check([row], directory, blocked)
                rows.append(row)
        require(not roster, 'G1 row not in serialized table')
    require(len(rows) == len({row['id'] for row in rows}) == 2775 and
            len({row['code'] for row in rows}) == census['distinct_body_supply']['GA2']['auto_or_split'] == 341,
            'G1 candidate denominator')
    source = dict(revision=g1.CENSUS, census_sha256=sha(census_raw), supply_sha256=sha(raw),
                  support_sha256=sha(support), history_sha256=history_sha)
    return rows, directory, blocked, source


def match(pool, directory, blocked):
    """For G1 the body → unpadded text map is bijective; other identities must refine that partition."""
    available = [row for row in pool if not any(history.identity(row, directory)[key] in blocked[key]
                                              for key in history.AXES)]
    for field in ('code', 'symbol', 'index', 'uid'):
        mapping = {}
        for row in available:
            require(mapping.setdefault(row[field], row['body']) == row['body'], 'non-unique body per ' + field)
    chosen = additions.match(available)
    require(0 < len(chosen) <= LIMIT, 'changed matching capacity')
    counts = Counter(row['stratum'] for row in chosen)
    screen = dict(eligible=len(available), eligible_texts=len({row['code'] for row in available}),
                  eligible_problems=len({row['problem'] for row in available}), matched=len(chosen),
                  files=len({row['file'] for row in chosen}), directions=counts,
                  hits=history.check(chosen, directory, blocked))
    return sorted(chosen, key=lambda row: row['id']), screen


def register():
    controls, proof = g1.pilot()
    options, directory, blocked, source = material()
    before = history.summary(blocked)
    pilot = history.keys(controls, directory)
    history.include(blocked, pilot)
    history.prior.expand(blocked, directory)
    selected, screen = match(options, directory, blocked)
    require(MINIMUM <= len(selected) <= LIMIT, 'insufficient GF population')
    observed = history.keys(selected, directory)
    scans = dict(schema='eval11/gf-disjoint/1', through_cpu11=before, pilot_roster=history.summary(pilot),
                 closure=history.summary(blocked), selected=history.summary(observed), hits=screen['hits'],
                 pilot_hits=history.check(selected, directory, pilot), **source, **proof)
    wire = g1.api()
    samples = [dict(row, uid=str(history.prior.uid_number(row['uid'])), noise_cell=score.direction(row),
                    logic_file=row['file']) for row in selected]
    panel = wire.plan(samples)
    for row, original in zip(panel['rows'], selected, strict=True):
        require(all(row[key] == value for key, value in original.items()) and row['dtype'] == row['cell']['dtype']
                and row['out'] == row['dest'], 'typed row changed')
    packets = wire.pack(panel)
    bound = wire.bind(panel, packets)
    g1.geometry(panel, bound)
    screen.update(seed=SEED, input_keys=len(options), floor=MINIMUM, cap=LIMIT,
                  rule='Maximum body/shape matching; scarce direction first, SHA-256 tie-break. E24, E27.',
                  per_file=Counter(row['file'] for row in selected), natural=Counter(str(row['natural']) for row in selected))
    kernels = panel.pop('kernels')
    require(len(kernels) == len(observed['index']) == len(selected), 'missing GF incumbent')
    panel.update(schema='eval11/gf-plan/1', cohort='GF', seed=SEED, arch='gfx1201', abi='G1', forecasts={'codex-add11': 'all'},
                 primary=PRIMARY, secondary=SECONDARY, replicate=[row['id'] for row in selected],
                 kernels_sha256=sha(compact(kernels)), screen_sha256=sha(compact(screen)),
                 packets_sha256=sha(packets.encode()), disjoint_sha256=sha(compact(scans)), history={**source, **proof},
                 protocol='E27; ST, SU (U clones S); 8 mirrored blocks, 4 warm, 48 hot; 2 full independent passes')
    return {'kernels.json': compact(kernels), 'screen.json': compact(screen), 'packets.tsv': packets.encode(),
            'disjoint.json': compact(scans), 'plan.json': compact(panel)}


def plan(pin):
    raw = {name: verified(path(name), pin) for name in NAMES}
    panel = parse(raw['plan.json'])
    scans = parse(raw['disjoint.json'])
    require(panel['primary'] == PRIMARY and panel['seed'] == SEED and panel['secondary'] == SECONDARY and panel['cohort'] == 'GF'
            and panel['forecasts'] == {'codex-add11': 'all'} and panel['history']['gates'] == g1.PILOT
            and panel['history']['history_sha256'] == sha(verified(history.REGISTRY, pin)), 'GF rule changed')
    for filename in NAMES[1:]:
        require(sha(raw[filename]) == panel[filename.split('.')[0] + '_sha256'], 'GF input drift')
    require(set(scans['hits']) == set(scans['pilot_hits']) == set(history.AXES) and not any(scans['hits'].values())
            and not any(scans['pilot_hits'].values()), 'incomplete exclusion certificate')
    rows = panel['rows']
    require(MINIMUM <= len(rows) <= LIMIT and panel['replicate'] == sorted({row['id'] for row in rows})
            == [row['id'] for row in rows] and all(len({row[field] for row in rows}) == len(rows)
            for field in history.AXES), 'GF case or identity drift')
    panel['kernels'] = parse(raw['kernels.json'])
    return panel, sha(raw['plan.json']), raw['packets.tsv'].decode()


def task(row, ends):
    command = schedule.command(row, dict(ends, U=ends['S']), ['ST', 'SU'])
    case, arms, pairs = trace.decode(command)
    require(case == row['id'] and arms.keys() == set('STU') and set(pairs) == {'ST', 'SU'}
            and all(arm[3] == 3 and arm[0][1:] == arms['S'][0][1:] for arm in arms.values())
            and arms['S'][1] == arms['U'][1] and [line.replace('PACK S ', 'PACK U ') for line in arms['S'][2]] ==
            arms['U'][2], 'invalid clone, USO mask or identity')
    return dict(command=command, packets_sha256=sha(compact(ends)))


def jobs(pin):
    git('merge-base', '--is-ancestor', pin, PUBLISHER)
    panel, digest, text = plan(pin)
    bound = g1.api().bind(panel, text)
    g1.geometry(panel, bound)
    tasks = {row['id']: task(row, bound[row['id']]) for row in panel['rows']}
    digests = {case: job['packets_sha256'] for case, job in tasks.items()}
    return dict(schema='eval11/gf-jobs/1', registration=pin, plan_sha256=digest, jobs=tasks,
                replicate=panel['replicate'], blocks=8, warm=4, hot=48,
                build=dict(packets_sha256=sha(text.encode()), signatures_sha256=panel['history']['signatures_sha256']),
                bound_arms_sha256=digests, bound_map_sha256=sha(compact(digests)))


def ready():
    for group in ('A', 'L3', 'L4', 'L5', 'L6'):
        labels = verified(registry.path(group, 'labels.jsonl'), PUBLISHER)
        commitment = parse(verified(registry.path(group, 'commitment.json'), PUBLISHER))
        require(sha(labels) == commitment['labels_sha256'], 'wait for MI300X disclosure')
    require(not git('diff', '--name-only', history.CPU, 'origin/pt/codex-cpu11', '--', 'polymorphic-tensile/graph/cpu11')
            and not git('diff', '--name-only', g1.PILOT, g1.BRANCH, '--', g1.PREFIX + 'g1-*'), 'check later exposures')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=('preview', 'register', 'jobs'), default='preview')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'jobs':
        name = path('plan.json').relative_to(ROOT.parent).as_posix()
        pin, = git('log', '--format=%H', '--diff-filter=A', '--', name).splitlines()
        config = jobs(pin)
        print('GF ST binding', config['bound_map_sha256'])
        artifacts = {'jobs.json': compact(config)}
    else:
        require(args.action != 'preview' or not args.write, 'preview never writes')
        if args.write:
            ready()
        artifacts = register()
        print(parse(artifacts['screen.json']))
    for name, raw in artifacts.items():
        require(len(raw) < 5_000_000, 'oversized ' + name)
        if args.action != 'preview':
            save(path(name), raw, args.write)
        print(name, sha(raw), len(raw))
