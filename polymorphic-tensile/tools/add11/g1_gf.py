#!/usr/bin/env python3
"""Usage: bash tools/add11/g1-cpu.sh gf GF_REGISTRATION PACKET_BINDING [--write] (masked CPU)."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from add11 import admission, forecast, g1, g1_pilot, g1_price, g1_wire, l3, replay
from graph_origami import gsu
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.panel import uid_string
from perfwave9 import schedule
from perfwave9.panel import compact
from splitx.forecast import runtime


PILOT = '16ac9587cf11d30e91bb9ed76bd3800e2504babd'
SEAL = '3ec4a2a3f0dbc29fbba79157281e6c3b0fd9a3e2'
SEED = 11007
AXES = ('index', 'uid', 'symbol', 'body', 'code', 'problem')
PRICES = g1.OUT / 'gf-prices.json'
COMPONENTS = g1.OUT / 'gf-components.jsonl'
RECORD = ROOT / 'graph/edits/codex-add11-gf-forecast.json'
BLIND = ('plan.json', 'kernels.json', 'screen.json', 'disjoint.json', 'packets.tsv')
PRIMARY = dict(GA2=['F0', 'zero'], draws=10000, seed=SEED, pass_rule='upper < 0')


def inventory():
    git('merge-base', '--is-ancestor', PILOT, 'origin/pt/codex-add11')
    gate = parse(verified(ROOT / 'graph/edits/codex-add11-g1.json', PILOT))
    proposal = verified(g1_pilot.PILOT, SEAL)
    pilot = parse(proposal)
    support = verified(g1_price.PROOF, g1_pilot.WIRE)
    proof = parse(support)
    raw = verified(g1_price.SUPPLY, g1_pilot.WIRE)
    require(gate['gates']['passed'] == gate['gates']['planned'] == len(pilot['samples']) == 12 and
            gate['evidence']['pilot_sha256'] == sha(proposal) and pilot['support_sha256'] == sha(support) and
            pilot['signatures'] == g1_pilot.signatures() and proof['supply_sha256'] == sha(raw) and
            proof['pack_sha256'] == sha(g1_wire.PACK.read_bytes()) and proof['build'] == runtime(gsu.PRODUCT) and
            proof['graph_sha256'] == sha(verified(GRAPH, g1.BASE)) and proof['method'] == g1_price.METHODS,
            'different G1 evidence, model or release')
    for name in ('g1.py', 'g1_price.py', 'g1_wire.py', 'forecast.py', 'g1-cpu.sh'):
        verified(g1_pilot.TOOLS / name, g1_pilot.WIRE)
    supply = unique(((item['file'], item['index'], tuple(item['shape'])), item) for item in map(parse, raw.splitlines()))
    require(len(supply) == proof['total'] == proof['supported'] == 2775, 'different supply')
    return supply, proof, pilot['samples'], sha(encode(pilot['signatures']))


def aliases(pilot):
    indices, shapes, history_sha = g1_pilot.history()
    directory, _, _ = g1.panel.release()
    require(sha(encode(directory)) == g1_wire.census()['release_sha256'], 'different release identities')
    blocked = defaultdict(set, index=indices)
    blocked['problem'].update(f'gfx1201|{height}|{width}|{depth}|1' for height, width, depth in shapes)
    for item in pilot:
        height, width, batch, depth = item['shape']
        blocked['index'].add(item['index'])
        blocked['problem'].add(f'gfx1201|{height}|{width}|{depth}|{batch}')
    g1.panel.expand(blocked, directory)
    return directory, blocked, history_sha


def identify(rows, supply, directory, blocked):
    """Invert only the independent GF identifiers. Never select or rank by price."""
    samples, seen = [], defaultdict(set)
    for row in rows:
        shape = tuple(row['shape'])
        key = row['file'], row['index'], shape
        require(key in supply, 'not an A20 candidate')
        item = supply[key]
        height, width, batch, depth = shape
        uid = uid_string(int(item['uid']))
        problem = f'gfx1201|{height}|{width}|{depth}|{batch}'
        case = 'gf11-' + sha(compact([SEED, uid, problem]))[:16]
        identity = dict(directory[item['index']], problem=problem)
        require(all(item[field] == identity[field] for field in AXES[:-1]) and
                all(row.get(field) == value for field, value in dict(item, id=case, uid=uid, problem=problem).items()),
                'GF identity or assignment changed')
        for field in AXES:
            value = identity[field]
            require(value not in blocked[field] and value not in seen[field], 'exposed or repeated ' + field)
            seen[field].add(value)
        samples.append(dict(item, id=case))
    return samples


def binding(frame, bound, jobs):
    require(jobs['jobs'].keys() == bound.keys(), 'different job roster')
    digests = {}
    for row in frame['rows']:
        case = row['id']
        ends = bound[case]
        command = schedule.command(row, dict(ends, U=ends['S']), ['ST', 'SU'])
        require(jobs['jobs'][case]['command'] == command, 'different serialized dispatch')
        digests[case] = sha(compact(ends))
        require(digests[case] == jobs['jobs'][case]['packets_sha256'], 'different job packets')
    require(digests == jobs['bound_arms_sha256'] and sha(compact(digests)) == jobs['bound_map_sha256'],
            'different ST map')
    return digests


def material(pin, peer):
    git('merge-base', '--is-ancestor', pin, peer)
    git('merge-base', '--is-ancestor', peer, admission.PEER)
    files = {name: replay.blob(pin, 'GF', name) for name in BLIND}
    require(all(data == replay.blob(peer, 'GF', name) for name, data in files.items()), 'registration drift')
    files['jobs.json'] = replay.blob(peer, 'GF', 'jobs.json')
    hashes = {name: sha(data) for name, data in files.items()}
    plan, jobs = [parse(files[name]) for name in ('plan.json', 'jobs.json')]
    ids = [row['id'] for row in plan['rows']]
    require(plan['cohort'] == 'GF' and plan['seed'] == SEED and 96 <= len(ids) <= 240 and
            plan['primary'] == PRIMARY and plan['forecasts'] == {'codex-add11': 'all'} and
            plan['replicate'] == jobs['replicate'] == sorted(set(ids)) == ids and
            (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48) and
            all(plan[name.split('.')[0] + '_sha256'] == hashes[name] for name in BLIND[1:]) and
            jobs['registration'] == pin and jobs['plan_sha256'] == hashes['plan.json'] and
            jobs['build']['packets_sha256'] == hashes['packets.tsv'], 'unbound GF')
    supply, proof, pilot, signature = inventory()
    directory, blocked, history = aliases(pilot)
    scans, screen = [parse(files[name]) for name in ('disjoint.json', 'screen.json')]
    counts = {key: len(blocked[key]) for key in AXES}
    hits = dict.fromkeys(AXES, 0)
    require(scans['hits'] == scans['pilot_hits'] == screen['hits'] == hits and screen['matched'] == len(ids) and
            scans['closure']['counts'] == counts and scans['closure']['sha256'] ==
            sha(compact({key: sorted(blocked[key]) for key in AXES})) and
            plan['history']['history_sha256'] == history and plan['history']['gates'] == PILOT and
            plan['history']['signatures_sha256'] == jobs['build']['signatures_sha256'] == signature,
            'different pilot, blocked identities or binary')
    samples = identify(plan['rows'], supply, directory, blocked)
    frame = g1_wire.plan(samples)
    require(compact(frame['kernels']) == compact(parse(files['kernels.json'])) and
            all(all(entry.get(key) == value for key, value in row.items())
                for row, entry in zip(frame['rows'], plan['rows'], strict=True)), 'changed typed recipe')
    text = g1_wire.pack(frame)
    require(text.encode() == files['packets.tsv'] and len(text.splitlines()) == len(samples) * 3, 'packet mismatch')
    bound = g1_wire.bind(frame, text)
    digests = binding(frame, bound, jobs)
    exposure = dict(history_sha256=history, pilot=PILOT, counts=counts,
                    directions=Counter(row['band'] for row in samples), hits=hits)
    return frame, bound, digests, proof, hashes, exposure


def graph_record(document):
    return dict(schema='add11/gf/1', cohort='GF', regime=document['regime'], deployment=False,
                ops=['protect both arms with USO1', 'replace automatic GSU by 1 if S splits, otherwise 2'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'POSTGSU', 'TIME'], structural_changes=[],
                edges=['perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME'],
                path=g1_price.PATH, primary=document['primary'], measured_delta=None,
                predicted_delta=dict(file=str(PRICES.relative_to(ROOT)), sha256=sha(compact(document)),
                                     count=len(document['rows']), field='rows[case].delta_pct.gsu_strict.edit[0]',
                                     units='percent latency T vs S'),
                evidence=dict(hashes=document['hashes'], components=document['components_sha256'],
                              contract='notes/codex-add11.md:A17,A19,A20,A22', method='tools/add11/g1_price.py:endpoint',
                              wire=g1_pilot.WIRE, pilot=PILOT, exclusion=document['exclusion']))


def freeze(pin, peer, write):
    frame, bound, digests, proof, hashes, exposure = material(pin, peer)
    rows, bills, refusals = g1_price.price(frame, bound)
    require(not refusals and list(rows) == list(bound) and
            all(row['packets_sha256'] == digests[case] for case, row in rows.items()), 'incomplete GF')
    components = b''.join(compact(dict(case=case, arms=bills[case])) for case in rows)
    deadline = l3.committed(pin) + timedelta(minutes=45)
    if write:
        require(datetime.now().astimezone() < deadline, 'past the GF deadline')
    document = dict(schema='add11/held/1', cohort='GF', tranche='GF', scope='all', plan=pin, peer=peer,
                    plan_sha256=hashes['plan.json'], packets_sha256=hashes['packets.tsv'], hashes=hashes,
                    components_sha256=sha(components), methods=g1_price.METHODS, deadline=deadline.isoformat(),
                    primary=PRIMARY, bound_map_sha256=sha(compact(digests)),
                    regime='gfx1201 automatic static GA2 strict USO1 ST, batch 1, 32 host units, 64 analytical CUs',
                    units='cycles except zero; delta 100 * (T/S - 1) percent latency, positive slower',
                    graph_paths=dict(F0=g1_price.PATH, zero='no change'), graph_sha256=proof['graph_sha256'],
                    build=proof['build'], wire=g1_pilot.WIRE, exclusion=exposure, rows=rows)
    forecast.validate(document)
    publish(COMPONENTS, components, write)
    publish(PRICES, compact(document), write)
    publish(RECORD, encode(graph_record(document)), write)
    print(len(rows), exposure, 'deadline', deadline.isoformat())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registration')
    parser.add_argument('binding')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    freeze(git('rev-parse', args.registration + '^{commit}'), git('rev-parse', args.binding + '^{commit}'), args.write)
