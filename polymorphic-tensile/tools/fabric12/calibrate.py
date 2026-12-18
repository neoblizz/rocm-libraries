"""Usage: tools/fabric12/cpu.sh calibrate [--raw] [--write] (CPU receipt replay)."""

import argparse
from datetime import datetime
from math import isfinite
from statistics import mean, median, stdev

from add11.reader import csv_rows
from busyrate9.meter import DEVICE, validate_order
from fabric12 import control, edge
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9.panel import compact


LEDGER = ROOT / 'orchestration/ledger/fabric12.jsonl'
OUT = ROOT / 'graph/fabric12'
PROFILE = OUT / 'calibration.json'
CAPTURES = OUT / 'captures.jsonl'


def events(lines):
    require(len(lines) == 48, 'wrong slot count')
    paired, before, after = [], [], []
    for block in range(12):
        slots = {'S': [], 'T': []}
        for slot, arm in enumerate('TSST' if block % 2 else 'STTS'):
            fields = lines[4 * block + slot].split()
            require(len(fields) == 5 and fields[:4] == ['EVENT', str(block), str(slot), arm], 'wrong event order')
            value = float(fields[-1])
            require(isfinite(value) and value > 0, 'invalid event')
            slots[arm].append(value)
        before.append(mean(slots['S']))
        after.append(mean(slots['T']))
        paired.append(after[-1] - before[-1])
    return dict(paired_us=paired, direct_us=median(before), chain_us=median(after),
                delta_us=median(paired), sd_us=stdev(paired))


def requests(lines, rows, elements):
    require(len(rows) == 90 and len(lines) == 12, 'wrong counter visit count')
    validate_order(rows)
    dispatches = iter(rows)
    result = []
    for block in range(6):
        visit = {}
        for slot, arm in enumerate('TS' if block % 2 else 'ST'):
            require(lines[block * 2 + slot] == f'COUNT {block} {slot} {arm} 5', 'wrong count order')
            for trial in range(5):
                for stage in (['S'] if arm == 'S' else ['T', 'Tp']):
                    sample = next(dispatches)
                    groups = elements // (512 if stage == 'T' else 1024)
                    require((sample['groups'], sample['width']) == (groups, 256), 'wrong dispatch geometry')
                    waves, reads, writes = sample['counts']
                    if trial == 4:
                        require(waves == 4 * groups and min(reads, writes) >= 0, 'invalid fifth call')
                        visit[stage] = [reads, writes]
        result.append(visit)
    return result


def capture(folder, exponent, hashes):
    target = folder / 'result' / exponent
    require(hashes == {name: control.digest(target / name) for name in ('gate', 'events', 'counters', 'pmc.gz')},
            'changed raw receipts')
    rows = sorted(csv_rows(target / 'pmc.gz', control.METRICS), key=lambda row: row['id'])
    return dict(exponent=exponent, hashes=hashes, rows=rows,
                **{key: (target / key).read_text().splitlines() for key in ('gate', 'events', 'counters')})


def check(record, exponent, hashes):
    elements = 1 << int(exponent)
    require(record['hashes'] == hashes and record['exponent'] == exponent, 'different capture')
    grid = f'GRID 256 {elements // 1024} {elements // 512} {elements // 1024}'
    for key in ('gate', 'events', 'counters'):
        lines = record[key]
        require(lines[:2] == [DEVICE, grid] and lines[-1] == 'END' and
                sha(('\n'.join(lines) + '\n').encode()) == hashes[key], 'wrong device, grid or transcript')
    require(record['gate'][2:-1] == [f'EXACT {4 * elements}'], 'missing exact gate')
    visits = requests(record['counters'][2:-1], record['rows'], elements)
    return dict(elements=elements, visits=visits, **events(record['events'][2:-1]))


def receipts(raw, pin, digest):
    entries = list(map(parse, raw.splitlines()))
    require(all(row['tranche'] in ('fabric12-24', 'fabric12-22') for row in entries), 'unknown tranche')
    result, lanes = {}, set()
    for exponent in ('24', '22'):
        rows = [row for row in entries if row['tranche'] == 'fabric12-' + exponent]
        require(rows[0]['kind'] == rows[-1]['kind'] == 'pool-sample', 'missing pool samples')
        start, capture_row, end = [row for row in rows if row['kind'] != 'pool-sample']
        require([start['kind'], capture_row['kind'], end['kind']] == ['timed-start', 'fabric12-capture', 'timed-exit']
                and start['gpu'] == capture_row['gpu'] == end['gpu'] and start['gpu'] in ('2', '3')
                and start['commit'] == capture_row['commit'] == end['commit'] == pin
                and start['started'] == end['started'] and start['sha256'] == end['sha256'] == digest
                and end['returncode'] == 0, 'not a complete frozen chunk')
        lanes.add(start['gpu'])
        for meta in (start['meta'], capture_row['after']):
            require(meta['skus'] == ['M3000100'] * 8 and meta['power_cap_w'] == [750] * 8 and meta['clocks'],
                    'different pool')
        duration = (datetime.fromisoformat(end['time']) - datetime.fromisoformat(start['started'])).total_seconds()
        require(0 < duration <= 600, 'outside pool budget')
        result[exponent] = dict(hashes=capture_row['hashes'], seconds=duration, lane=int(start['gpu']))
    require(len(lanes) == 1, 'different lanes')
    return result


def report(controls, forecast):
    profile = edge.identify(controls['24'])
    for sample in controls.values():
        elements = sample['elements']
        prior = forecast['predicted_delta']['sizes'][str(elements)]
        predicted, cycles = edge.floor_cycles(elements, profile)
        actual = [visit['T'][1] - visit['S'][1] + sum(visit['Tp']) for visit in sample['visits']]
        sample.update(nominal_requests=prior['outside_requests'], measured_requests=median(actual),
                      prior_delta_us=prior['delta_us'], calibrated_requests=predicted,
                      calibrated_delta_us=cycles / edge.CYCLES_PER_US)
    return dict(schema='fabric12/calibration/1', deployment=False, scope='Independent synthetic only',
                profile=profile, measured_delta=controls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--raw', action='store_true')
    args = parser.parse_args()
    pin = git('log', '-1', '--format=%H', '--', str(control.FROZEN)) if args.write else parse(
        PROFILE.read_bytes())['evidence']['pin']
    frozen = verified(control.FROZEN, pin)
    forecast = parse(frozen)
    for filename, expected in forecast['staged'].items():
        require(sha(verified(filename, pin)) == expected, 'changed frozen code: ' + filename)
    registry = parse(git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[str(control.FROZEN.relative_to(ROOT.parent))]['sha256'] == sha(frozen), 'unsealed probe')
    folder = control.DATA / ('probe-' + pin)
    raw = args.write or args.raw
    ledger = (folder / 'ledger.jsonl' if raw else LEDGER).read_bytes()
    proof = receipts(ledger, pin, sha(frozen))
    if raw:
        records = [capture(folder, key, item['hashes']) for key, item in proof.items()]
    else:
        records = list(map(parse, CAPTURES.read_bytes().splitlines()))
    controls = {key: check(record, key, proof[key]['hashes']) for key, record in zip(proof, records, strict=True)}
    result = report(controls, forecast)
    captures = b''.join(map(compact, records))
    result['evidence'] = dict(pin=pin, forecast=sha(frozen), capture_sha256=sha(captures),
                              ledger_sha256=sha(ledger), chunks=proof)
    for path, content in ((CAPTURES, captures), (LEDGER, ledger), (PROFILE, encode(result))):
        publish(path, content, args.write)
    print(result['profile'])


if __name__ == '__main__':
    main()
