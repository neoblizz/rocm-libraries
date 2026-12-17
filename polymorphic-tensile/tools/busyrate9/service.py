#!/usr/bin/env python3
"""Usage: PYTHONPATH=FROZEN_PEER_TOOLS:tools:EXT/py python3 -B -m busyrate9.acquire service freeze MANIFEST."""

from collections import Counter, defaultdict
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from busyrate9 import evaluate, peer, traffic
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast, protocol, schedule, trace
from splitcost import model
from splitx.forecast import runtime


PROFILE = '8a96059568b2e2498a275b811543dea0b05dd7e0756caaa1b17421ea88a1c30f'
CONTRASTS = {'AG': 'gsu', 'ST': 'gsu_strict'}
BLOCKS = 16
PRECISION_US = 5.


def panel():
    peer.roster()
    require(Path(trace.__file__).read_bytes() == evaluate.blob(evaluate.RESULTS, 'tools/perfwave9/trace.py'),
            'different decoder')
    frame, prices, jobs = [parse(peer.blob(f'graph/perfwave9/{name}.json')) for name in ('plan', 'prices', 'jobs')]
    packets = (forecast.DATA / 'packed.tsv').read_bytes()
    require(packets and sha(packets) == prices['packets_sha256'], 'different launch serialization')
    images = peer.bind(frame, prices, jobs, packets)
    rows = [row for row in frame['rows'] if row['ga'] == 2]
    require(Counter(row['natural'] == 1 for row in rows) == {True: 83, False: 68}
            and len({row['body'] for row in rows}) == len(rows), 'not all exposed GA2 bodies')
    return rows, images, frame['kernels'], prices, jobs['build']


def verify(files, build):
    expected = {f'inputs/{name}/{path}': value for name, release in build['releases'].items()
                for path, value in release.items()}
    expected.update({'../host/build-gfx942/' + path: value for path, value in build['libraries'].items()})
    expected['/opt/rocm/lib/libamdhip64.so'] = build['hip']
    with TemporaryDirectory() as scratch:
        root = Path(scratch) / 'src'
        subprocess.run([ROOT / 'tools/busyrate9/service.sh', 'prepare', root], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
        expected['probe.cpp'] = sha((root / 'probe.cpp').read_bytes())
    require({key: value for key, value in files.items() if key != 'probe'} == expected and 'probe' in files,
            'GA2 toolchain or image mismatch')


def price(row, recipe, item, graph, prior):
    api = backend.binding(peer.EXT)
    cell, _ = forecast.graph_input(row, recipe, item, graph, peer.EXT)
    inputs = backend.native(backend.arguments(recipe, cell), revision=peer.EXT)
    launch, _ = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    launch['stagger']['staggerU'] = item['effective']
    options = extensions.options(api, launch, 'all')
    result = api.estimate_with_mechanisms(*inputs, options)
    cycles = model.native().native_post(*inputs, options)
    main, *post = item['launches']
    require([result.stock_cycles, result.cycles] == prior and result.grid == main['groups']
            and launch['parts'] == main['raw'][1] & 0x3fff == item['gsu']
            and (cycles > 0) == bool(post) == (item['gsu'] > 1) and cycles < result.cycles,
            'component pricing differs from original')
    if post:
        elements = cell['M'] * cell['N']
        require(post[0]['groups'] == (elements + 1023) // 1024 and post[0]['width'] == 256,
                'helper geometry not VW4')
    return dict(ext=result.cycles, main=result.cycles - cycles, post=cycles,
                ops=item['ops'], packets=[entry['sha'] for entry in item['launches']])


def proxies(profile, row):
    count = row['cell']['M'] * row['cell']['N']
    size = 4 * count * max(row['parts'], row['natural'])
    output = count * (4 if row['out'] == 'f32' else 2)
    normalized = (size + output) / 1.25
    samples = profile['stream_us']
    incremental = traffic.interpolate(samples, 'consecutive', normalized) - traffic.interpolate(samples, 'write', normalized)
    write = max(0., traffic.interpolate(samples, 'write', size) - traffic.interpolate(samples, 'control', size))
    return dict(partial_bytes=size, output_bytes=output, write_us=write, incremental_us=incremental,
                hot_reduce_us=traffic.interpolate(samples, 'reduce', normalized))


def registration(files):
    rows, images, kernels, prices, build = panel()
    verify(files, build)
    raw = (ROOT / GRAPH).read_bytes()
    graph = parse(raw)
    require(sha(raw) == prices['graph_sha256'] and extensions.constants()[1] == prices['constants_sha256']
            and runtime(peer.EXT) == prices['native'], 'native or graph drift')
    profile = parse(traffic.TRAFFIC.read_bytes())
    require(sha(traffic.TRAFFIC.read_bytes()) == PROFILE, 'wrong stream probe')
    batches, costs = defaultdict(list), Counter()
    panel_rows = {}
    for row in sorted(rows, key=lambda item: -max(prices['rows'][item['id']]['cycles'][arm][1] for arm in 'AGST')):
        case = row['id']
        terms = {arm: images[case][arm] for arm in 'AGST'}
        command = schedule.command(row, terms, CONTRASTS)
        require(trace.decode(command)[0] == case and set(trace.decode(command)[2]) == set(CONTRASTS), 'command')
        prior = prices['rows'][case]
        arms = {arm: price(row, kernels[row['uid']]['recipe'], item, graph, prior['cycles'][arm])
                for arm, item in terms.items()}
        gpu = min(range(8), key=lambda device: costs[device])
        costs[gpu] += sum(arm['ext'] for arm in arms.values())
        batches[str(gpu), row['release']].append(command)
        panel_rows[case] = dict(uid=row['uid'], body=row['body'], natural=row['natural'], parts=row['parts'],
                                out=row['out'], gpu=str(gpu), cycles=arms, proxy=proxies(profile, row),
                                delta_pct={pair: prior['delta_pct'][key]['edit'][1] for pair, key in CONTRASTS.items()})
    shards = defaultdict(list)
    for (gpu, release), commands in sorted(batches.items()):
        for offset in range(0, len(commands), 3):
            shards[gpu].append(dict(id=f'{release}-{offset}', argv=['measure'], release=release,
                                    commands=commands[offset:offset + 3]))
    design = dict(program='probe', panel=peer.PEER, packets_sha256=prices['packets_sha256'],
                  native=prices['native'], graph_sha256=prices['graph_sha256'], constants_sha256=prices['constants_sha256'],
                  profile_sha256=PROFILE, rows=panel_rows, full_blocks=protocol.BLOCKS, blocks=BLOCKS,
                  warm=protocol.WARM, hot=protocol.HOT, resolution_us=PRECISION_US,
                  primary='AG; ST control; express all timing in split minus unsplit orientation',
                  decomposition='median of block mirrored means. Unspl us / unspl cycles scales main, post. '
                                'Gap = measured split - predicted split. Attribute measured post - scaled post '
                                'and measured main - scaled main separately; report unassigned residual.',
                  precision='central nonparametric >=95% order-stat interval for median, both sides <=5 us',
                  path=['same GA2 incumbent -> GSU -> FP32 partials -> main store + parallel PostGSU -> TIME',
                        'independent byte proxy: incremental=consecutive-write at (partial+D)/1.25; '
                        'write screen=max(0,write-control) at partial; never add on top of original full cost'])
    return design, dict(shards)
