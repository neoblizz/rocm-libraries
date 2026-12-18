"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.w2 stage|gate|events|counters DIR. CPU-only, exposed four."""

import argparse
from pathlib import Path
from statistics import median

from cpu11 import contrast, forecast, support, wire
from gfx1201_9.panel import LIB
from graph_origami.evidence import encode, parse, require, sha, verified


FREEZE = '3a1b9fb43ac20aa600acae1f5795a387a1822e12'
DEVICE = ('arch', 'gpu', 'wgp', 'driver', 'runtime', 'clock_khz')


def inputs():
    plan = parse(verified(forecast.PILOT, FREEZE))
    cases = {row['id']: row for row in plan['cases']}
    require(list(cases) == ['s000', 's001', 's002', 's003'], 'W2 is limited to four exposed bodies')
    proofs = {key: plan['proofs'][str(case['solution_index'])] for key, case in cases.items()}
    require([wire.job(case, proofs[key]) for key, case in cases.items()] == plan['jobs'], 'pilot command changed')
    return plan, cases, proofs


def stage(directory):
    plan, _, _ = inputs()
    local = plan['local']
    require(not directory.exists(), 'stage in a fresh directory')
    directory.mkdir(mode=0o700, parents=True)
    manifest = {}

    def copy(name, raw, expected=None):
        digest = sha(raw)
        require(not expected or digest == expected, 'changed source: ' + name)
        target = directory / name
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open('xb') as stream:
            stream.write(raw)
        manifest[name] = digest

    copy('events.cpp', (forecast.PROBE / 'events.cpp').read_bytes(), local['assembled'])
    copy('staging.hpp', (forecast.PROBE / 'staging.hpp').read_bytes(), local['staging'])
    copy('w-pilot.json', verified(forecast.PILOT, FREEZE))
    copy('w-pilot-forecast.jsonl', verified(forecast.PRICES, FREEZE))
    files = sorted(path for path in LIB.iterdir() if path.is_file())
    for path in files:
        copy('gfx1201/' + path.name, path.read_bytes())
    device = {path.name: manifest['gfx1201/' + path.name] for path in files}
    require(len(device) == local['device_files'] and sha(encode(device)) == local['device_manifest'],
            'different release manifest')
    for job in plan['jobs']:
        name = job['image'] + '.hsaco'
        copy(name, (support.MODULES / name).read_bytes(), job['image'])
        copy(job['id'] + '.argv', ('\n'.join(job['argv']) + '\n').encode())
        for phase, stream in job['stdin'].items():
            copy(job['id'] + '.' + phase, stream.encode())
    hashes = ''.join(f'{digest}  {name}\n' for name, digest in sorted(manifest.items())).encode()
    (directory / 'SHA256SUMS').write_bytes(hashes)
    return dict(files=len(manifest), sha256=sha(hashes))


def read_pass(directory, phase, cases, proofs, gate=None):
    results = {}
    for key, case in cases.items():
        path = directory / phase / key
        output = path.with_suffix('.stdout').read_bytes()
        diagnostic = path.with_suffix('.stderr').read_bytes()
        result = wire.receive(case, proofs[key], phase, output, diagnostic)
        wire.replay(case, proofs[key], result)
        if gate is not None:
            require(result['header'] == gate[key]['header'], 'device, dispatch, gate or image drift')
        results[key] = result
    require(len({tuple(row[field] for field in DEVICE) for row in results.values()}) == 1, 'mixed devices')
    return results


def selected(raw):
    """All 760 dispatches, in dispatch order. Exactly one unaggregated-event sum per requested name."""
    records = list(map(parse, raw.splitlines()))
    require([row['ordinal'] for row in records] == list(range(1, 761)), 'missing or duplicated dispatch')
    names = sorted(records[0]['counters'])
    for row in records:
        require(names and sorted(row['counters']) == names and all(
            isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in row['counters'].values()
        ), 'counter dimensions')
    return {name: [row['counters'][name] for row in records[44::5]] for name in names}


def shifts(case, runs):
    require(len(runs) == 2 and runs[0].keys() == runs[1].keys(), 'unpaired counter runs')
    result = {}
    for name in runs[0]:
        measurements = []
        for phase, run in zip(wire.COUNTERS, runs, strict=True):
            centers, _, changes = contrast.mirrors(case, phase, run[name])
            measurements.append(dict(arms={tag: median(values) for tag, values in centers.items()},
                                     delta={pair: median(values) for pair, values in changes.items()}))
        evidence = {}
        for pair in ('H/G', 'J/H', 'J/G', 'B/N'):
            values = [item['delta'][pair] for item in measurements]
            clears = all(abs(item['delta'][pair]) > max(abs(item['delta'][control])
                         for control in (*contrast.CONTROLS, 'U/N')) for item in measurements)
            evidence[pair] = int(values[0] > 0) - int(values[0] < 0) if clears and values[0] * values[1] > 0 else None
        result[name] = dict(passes=measurements, stable_sign=evidence)
    return result


def read(directory, action):
    _, cases, proofs = inputs()
    gate = read_pass(directory, 'gate', cases, proofs)
    result = dict(freeze=FREEZE, device={key: gate['s000'][key] for key in DEVICE}, transcripts={})
    phases = {'gate': (), 'events': wire.EVENTS, 'counters': wire.COUNTERS}[action]
    receipts = {'gate': gate}
    for phase in phases:
        receipts[phase] = read_pass(directory, phase, cases, proofs, gate)
    for phase, admission in receipts.items():
        result['transcripts'][phase] = {key: row['transcript'] for key, row in admission.items()}
    if action == 'events':
        samples = [{key: contrast.measure(cases[key], row) for key, row in receipts[phase].items()} for phase in phases]
        result.update(contrast.panel(*samples), passes=samples)
    elif action == 'counters':
        result['counters'] = {}
        for key, case in cases.items():
            files = [(directory / phase / (key + '.jsonl')).read_bytes() for phase in phases]
            result['counters'][key] = dict(hashes=list(map(sha, files)), metrics=shifts(case, list(map(selected, files))))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'gate', 'events', 'counters'))
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    output = stage(args.directory) if args.mode == 'stage' else read(args.directory, args.mode)
    print(encode(output).decode(), end='')
