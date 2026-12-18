#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.clock_plan [--write] after clock-build.sh build."""

import argparse
from collections import Counter, defaultdict
import math

from busyrate9 import neighbors, reduction
from ga3_10 import confirm, released, roster
from ga3_10.clock_run import BUILD, DATA, FROZEN, JOBS, METRICS, PROGRAM, SCHEMA
from ga3_10.frame import OUT, TOOLS
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact


CONTRACT = '001c49662567d061be98bec027ed7a564761d1c2'
G_SCORE = '0aa4ac59026b587b4c32cc5ea04b7bbf3cc62b1c'
OBSERVATIONS = OUT / 'g-observed.jsonl'


def sample(observations, forecasts):
    cells = defaultdict(list)
    for row in observations:
        if min(row['median_us']) >= 150:
            key = row['cell'], forecasts[row['case']]['dtype']
            token = sha(('ga3-clock:' + row['uid']).encode('ascii'))
            cells[key].append((token, row['case']))
    require(len(cells) == 18, 'missing G intervention × dtype stratum')
    selected = {case for cell in cells.values() for _, case in sorted(cell)[:12]}
    return [row for row in observations if row['case'] in selected]


def frequency(rates, grid):
    if grid >= 304:
        return rates[-1]
    position = max(1., grid / 76.) - 1
    lower = math.floor(position)
    return rates[lower] + (position - lower) * (rates[lower + 1] - rates[lower])


def endpoint(row, arm, bill, curve, profiles, packets):
    groups, width = map(int, packets[arm][2][0].split()[5:])
    parts = row['natural'] if arm == 'S' else row['parts']
    require(groups == parts * row['tiles'] == bill['refill']['groups'] and width in (128, 256)
            and len(packets[arm][2]) == 1 and packets[arm][3] == 3
            and bill['packet_sha256'] == [packets[arm][2][0].split()[4]], 'not the strict packet')
    pressure = reduction.pressure(row, bill['misses'])
    rates = curve if pressure is None else neighbors.rates(profiles, pressure)
    require(pressure == bill['pressure'] and frequency(curve, groups) == bill['f1']['clock']
            and frequency(rates, groups) == bill['f2']['clock'], 'Fp GHz does not match G')
    return dict(groups=groups, width=width, parts=parts, pressure=pressure, F0=bill['f1']['clock'],
                Fp=bill['f2']['clock'], nominal=2.1, packet=bill['packet_sha256'][0])


def population():
    frame, held, bills = released.confirmation()
    raw = verified(OBSERVATIONS, G_SCORE)
    observations = list(map(parse, raw.splitlines()))
    selected = sample(observations, held['rows'])
    cases = {item['case'] for item in selected}
    curve, _, profiles, _ = reduction.profiles()
    jobs, gates = [parse(roster.blob('graph/eval10/g-' + name + '.json', held['peer'])) for name in ('jobs', 'gate')]
    require(held['reference_ghz'] == 2.1 and all(sha(roster.blob('graph/eval10/g-' + name, held['peer'])) == digest
            for name, digest in held['peer_sha256'].items()), 'G registration drift')
    predictions, commands = {}, {}
    for row, observed in zip(frame['rows'], observations, strict=True):
        case = row['id']
        require(case == observed['case'] and row['uid'] == observed['uid'] and row['body'] == observed['body']
                and confirm.category(row) == observed['cell'], 'different exposed body')
        if case not in cases:
            continue
        job = jobs['jobs'][case]
        identity, packets, pairs = trace.decode(job['command'])
        require(identity == case and pairs == ['ST'] and job['release'] == row['release'], 'different G contrast')
        arms = {arm: endpoint(row, arm, bills[case][arm], curve, profiles, packets) for arm in 'ST'}
        delta = {key: 100 * (arms['T'][key] / arms['S'][key] - 1) for key in ('nominal', 'F0', 'Fp')}
        predictions[case] = dict(arms=arms, delta_pct=delta, uid=row['uid'], body=row['body'],
                                 cell=observed['cell'], dtype=row['cell']['dtype'])
        commands[case] = dict(job, gates=gates['rows'][case]['gates'])
    require(len(predictions) == len(selected) and len(cases) == len(selected), 'missing exposed G pair')
    return dict(order=list(commands), jobs=commands, build=jobs['build']), predictions


def freeze(write):
    git('merge-base', '--is-ancestor', CONTRACT, 'origin/pt/codex-ga3-10')
    runs, predictions = population()
    built = unique((name, digest) for digest, name in
                   (line.split() for line in (DATA / ('build-' + BUILD + '.log')).read_text().splitlines()))
    require(all(built[name] == worker.digest(PROGRAM / name) for name in ('clock.cpp', 'probe.cpp'))
            and built['/opt/rocm/lib/libamdhip64.so'] == runs['build']['hip'] and len(built) == 8, 'build manifest')
    publish(JOBS, compact(runs), write)
    paths = [worker.PTQ, worker.POOL, ROOT / 'tools/perfwave9/worker.py', ROOT / 'tools/graph_origami/evidence.py',
             JOBS, *(TOOLS / name for name in ('clock_plan.py', 'clock.patch', 'clock-build.sh', 'clock_run.py',
                                               'clock-transfer.sh'))]
    counts = Counter(item['cell'] + '/' + item['dtype'] for item in predictions.values())
    record = dict(schema='ga3-10/clock-contract/1', regime='gfx942 750 W GA3; exposed G; both endpoints >=150 us',
                  status='prospective instrument and Fp test; no L; not an unprofiled latency test',
                  ops=['validate the frozen pressure-clock performance weight on the strict GSU edit'],
                  nodes=['GlobalSplitU', 'GRID_FILL', 'L2_MISS_BYTES', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:L2_MISS_BYTES->TIME'],
                  path='resolved grid + 512 * warm misses / padded FLOPs -> GHz -> arithmetic before overlap -> TIME',
                  predicted_delta=predictions, units='GHz per ST endpoint; delta_pct = 100*(T/S-1) for rates, not time',
                  measured_delta=None, strata=counts, contract=CONTRACT, arm_order=['ST', 'TS'] * 3, warm=32,
                  metrics=METRICS, definitions=sha(SCHEMA.encode()), groups=[76, 152, 228, 304],
                  control='7 per fill; median XCD surplus at 16/64 loops, check 1024 loops; §15 gates',
                  inference=dict(draws=10000, seed=10035, paired='both endpoints per body, G plan order',
                                 metric='median |ln(Fp/measured)| minus median |ln(2.1/measured)|',
                                 rule='percentile 95% upper < 0; require >=4 valid paired blocks; all-six sensitivity'),
                  evidence=dict(G=released.G_FREEZE, components=worker.digest(confirm.BILLS), exposed=G_SCORE,
                                observations=worker.digest(OBSERVATIONS), selector='§15, first 12 hashes per long cell'),
                  binaries=built, cutoff='2026-12-17T19:35:00-08:00',
                  staged={str(path.relative_to(ROOT)): worker.digest(path) for path in paths})
    publish(FROZEN, encode(record), write)
    print(len(predictions), dict(sorted(counts.items())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)
