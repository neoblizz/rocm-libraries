#!/usr/bin/env python3
"""Usage: PYTHONPATH=C_PEER_TOOLS:tools python3 -B -m busyrate9.acquire inline freeze MANIFEST."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from busyrate9.acquire import HIP, OUT
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified


VARIANTS = {'fixed2': (2, True), 'elect2': (2, False), 'elect4': (4, False), 'elect8': (8, False)}
TYPES = ('f32', 'f16', 'bf16')
FIRST = '6c87faa00667f661b38d0f03d7cf4f142cf38c30'
REFUSAL = ROOT / 'orchestration/ledger/busyrate9-inline-refusal.jsonl'
DUAL = '7ec64290514afa1b9e59820b03e51685d2c271c2'
SECOND = ROOT / 'orchestration/ledger/busyrate9-inlinecycle-refusal.jsonl'


def price(shape, parts, fixed):
    require((parts, fixed) in VARIANTS.values(), 'unsupported inline variant')
    tiles = shape['tiles']
    rounds = (tiles + 303) // 304
    turns = (shape['mt0'] * shape['mt1'] + shape['width'] - 1) // shape['width']
    elements = shape['rows'] * shape['cols']
    bandwidth = 1.21875121875121875122 * 6.e6 * min(1., .015 * tiles)
    sync = rounds * 2135 / 2100
    read = elements * 4 * (parts - int(fixed)) / bandwidth
    add = rounds * turns * (parts - 1) * 4 / 2100
    store = elements * (4 if shape['out'] == 'f32' else 2) / bandwidth
    tail = max(read, add) + store
    return dict(sync=sync, read=read, add=add, store=store, full_minus_elect=tail,
                full_minus_writers=sync + max(read, add) + (0 if fixed else store))


def population():
    from busyrate9 import cohort, evaluate, peer
    from perfwave9 import forecast, protocol

    code = Path(protocol.__file__).read_bytes()
    require(code == evaluate.blob(cohort.SNAPSHOT, 'tools/perfwave9/protocol.py'), 'C launch decoder')
    groups = defaultdict(list)
    shapes, sources = [], {}
    for pin, prefix, packets in ((peer.PEER, '', forecast.DATA / 'packed.tsv'),
                                 (cohort.SNAPSHOT, 'c-', cohort.PACKETS)):
        raw = {name: evaluate.blob(pin, 'graph/perfwave9/' + prefix + name + '.json')
               for name in ('plan', 'prices', 'jobs')}
        plan, prices, jobs = map(parse, raw.values())
        packed = packets.read_bytes()
        require(sha(raw['plan']) == prices['plan_sha256'] == jobs['plan_sha256'] and
                sha(raw['prices']) == jobs['price_sha256'] and
                sha(packed) == prices['packets_sha256'] == jobs['build']['packets_sha256'], 'unbound cohort')
        images = protocol.bind(plan, packed.decode('ascii'))
        sources[pin] = dict(packets=sha(packed), **{name: sha(data) for name, data in raw.items()})
        for row in plan['rows']:
            if row['ga'] != 3:
                continue
            case, uid, cell = row['id'], row['uid'], row['cell']
            kernel = plan['kernels'][uid]
            digest = plan['releases'][row['release']]['tables'][kernel['table']]['source']
            groups[kernel['filename'], digest].append((case, kernel['logic_index'], uid, row['ga']))
            arms = [images[case][arm]['launches'] for arm in ('S', 'T')]
            require(all(len(arm) == 1 for arm in arms), 'unexpected helper')
            first, second = (arm[0] for arm in arms)
            words = [first['raw'][1], second['raw'][1]]
            parts = max(words) & 0x3fff
            require(words == [0xc000 | row['natural'], 0xc000 | row['parts']] and min(words) == 0xc001
                    and first['width'] == second['width'] == kernel['threads'] and cell['batch'] == 1,
                    'different strict packet')
            shape = dict(index=len(shapes), case=case, panel=jobs['jobs'][case]['tranche'], uid=uid,
                         rows=cell['M'], cols=cell['N'], mt0=cell['MT0'], mt1=cell['MT1'], out=row['out'],
                         width=first['width'], tiles=row['tiles'], split=parts, split_arm='S' if words[0] > words[1] else 'T')
            require(shape['width'] in (128, 256) and shape['rows'] * shape['cols'] <= 1 << 24 and
                    shape['tiles'] == ((shape['rows'] - 1) // shape['mt0'] + 1) *
                    ((shape['cols'] - 1) // shape['mt1'] + 1) <= 1024, 'invalid geometry')
            shapes.append(shape)
    with ProcessPoolExecutor(max_workers=3) as pool:
        methods = unique(pair for records in pool.map(cohort.verify_logic, groups.items()) for pair in records)
    require(len({shape['uid'] for shape in shapes}) == len(methods) == len(shapes) == 883 and
            all(methods[shape['case']] == 0 for shape in shapes) and
            Counter(shape['panel'] for shape in shapes) == {'A': 477, 'B': 150, 'C': 256}, 'GA3 coverage')
    return shapes, sources


def argument(shape):
    return ':'.join(str(shape[key]) for key in ('index', 'rows', 'cols', 'mt0', 'mt1', 'width')) + \
        ':' + str(TYPES.index(shape['out']))


def registration(files):
    require(set(files) == {HIP, 'inline.cpp', 'probe'} and
            files['inline.cpp'] == sha((ROOT / 'tools/busyrate9/inline.cpp').read_bytes()), 'probe drift')
    shapes, sources = population()
    buckets = defaultdict(list)
    for shape in shapes:
        shape['predicted_us'] = {name: price(shape, *args) for name, args in VARIANTS.items()}
        buckets[str((shape['index'] // 4) % 8)].append(argument(shape))
    shards = {device: [dict(id=f'inline-{device}-{start}', argv=items[start:start + 32])
                       for start in range(0, len(items), 32)] for device, items in buckets.items()}
    design = dict(program='probe', calibration='exposed A/B/C GA3 method 0; synthetic only',
                  sources=sources, shapes=shapes, variants=VARIANTS, blocks=7, warm=4, hot=12,
                  slots=['WEFFEW', 'FEWWEF'], baseline='W all g plane writers; E producer handoff; F full',
                  path='F1 inline -> output rounds, parts -> sync + max(read, add) + (elect ? store : 0)',
                  estimand='median of within-block mirrored F-W, E-W, F-E in us; max median arm gap floor',
                  stamps='3 coarse and 3 serialized launches: lower p50,p90 per WG; wall ticks except polls',
                  controls='elect2 counterfactual; fixed2 E-W removes final partial store; no fitted prices')
    return design, shards


def retry(files, audited=False):
    raw = verified(OUT / 'inline.json', FIRST)
    original = parse(raw)
    require(set(files) == set(original['files']) and files[HIP] == original['files'][HIP] and
            files['inline.cpp'] == sha((ROOT / 'tools/busyrate9/inline.cpp').read_bytes()), 'unbound build')
    require(sha(REFUSAL.read_bytes()) == '83b1d904e3384b200d1c1fcca5d4e33bbdb916f3e75192a1a147d397841dce7b',
            'first attempt missing')
    design = dict(program='probe', original=FIRST, prior_sha256=sha(raw), refusal=sha(REFUSAL.read_bytes()),
                  protocol='identical original design, prices, GPU shards and event ISA; no borrowed measurements',
                  stamps='replace wall with strict-positive cycle intervals; shadow wall zero counts per fine field',
                  change='diagnostic instrumentation only; no formula or geometry changes, no GEMM calibration')
    if audited:
        cycle = parse(verified(OUT / 'inlinecycle.json', DUAL))
        require(cycle['design'] == design and cycle['shards'] == original['shards'] and sha(SECOND.read_bytes()) ==
                '2ddc495799ec44d20b553a17fbe40a70df1445b7d6d37123e624630fa6c3d6b3', 'changed dual attempt')
        design.update(dual=DUAL, second_refusal=sha(SECOND.read_bytes()),
                      acquisition='reject whole invalid clock launch; at most two fresh stamped attempts per slot',
                      diagnostics='report clock rejections and unaffected subset; never repeat uninstrumented slots')
    return design, original['shards']
