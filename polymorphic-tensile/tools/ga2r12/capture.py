"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.capture [--raw] [--write]. Complete H1 only."""

import argparse
import csv
from datetime import datetime
import gzip
from io import StringIO
from math import isfinite, log
from pathlib import Path
from statistics import mean, median, stdev
from tempfile import TemporaryDirectory

from add11 import reader
from busyrate9 import meter
from ga2r12 import control
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


OUT = ROOT / 'graph/codex-ga2r12'
LEDGER = ROOT / 'orchestration/ledger/ga2r12.jsonl'
FILES = ('events', 'trace', 'counters', 'trace_kernel_trace.csv', 'counters_counter_collection.csv')


def receipts(raw, pin, seal):
    entries = list(map(parse, raw.splitlines()))
    require(entries[0]['kind'] == entries[-1]['kind'] == 'pool-sample'
            and all(entry['tranche'] == control.LABEL for entry in entries), 'missing samples or mixed tranche')
    start, capture, end = [row for row in entries if row['kind'] != 'pool-sample']
    require([row['kind'] for row in (start, capture, end)] == ['timed-start', 'ga2r12-capture', 'timed-exit']
            and start['gpu'] == capture['gpu'] == end['gpu'] and start['gpu'] in control.LANES
            and pin == start['commit'] == end['commit'] == capture['commit']
            and start['sha256'] == end['sha256'] == sha(seal) and start['started'] == end['started']
            and end['returncode'] == 0 and set(capture['hashes']) == set(FILES)
            and capture['schedule_sha256'] == parse(seal)['capture']['schedule_sha256'], 'bad ptq receipt')
    for meta in (start['meta'], capture['after']):
        require(meta['skus'] == ['M3000100'] * 8 and meta['power_cap_w'] == [750] * 8 and meta['clocks'],
                'different machine profile')
    stamps = [datetime.fromisoformat(row['time']) for row in entries]
    duration = (datetime.fromisoformat(end['time']) - datetime.fromisoformat(start['started'])).total_seconds()
    require(stamps == sorted(stamps) and 0 < duration <= 300, 'timing window')
    return capture['hashes'], dict(lane=int(start['gpu']), seconds=duration, first=start['meta'], last=capture['after'],
                                   idle_before=entries[0]['idle_gpus'], idle_after=entries[-1]['idle_gpus'])


def body(raw, shapes):
    lines = raw.decode('ascii').splitlines()
    prefix = [meter.DEVICE] + ['GRID {id} {out} {M} {N} {workspace} {groups[0]} {groups[1]} {width}'.format(**item)
                               for item in shapes]
    require(lines[:len(prefix)] == prefix and lines[-1] == 'END', 'device or geometry drift, incomplete receipt')
    return lines[len(prefix):-1]


def events(lines, shapes):
    cursor = iter(lines)
    samples = [[] for _ in shapes]

    def gates(phase):
        for item in shapes:
            count = item['M'] * item['N']
            require(next(cursor, None) == f"EXACT {phase} {item['id']} {3 * count} {item['workspace'] - 8 * count + 512}",
                    'missing exact plane, D or padding gate')

    gates(0)
    for block in range(12):
        for step in range(len(shapes)):
            index = (step + block) % len(shapes)
            slots = dict(W=[], P=[])
            for slot, mode in enumerate('PWWP' if block % 2 else 'WPPW'):
                fields = next(cursor, '').split()
                require(len(fields) == 6 and fields[:-1] == ['EVENT', str(block), str(index), str(slot), mode],
                        'missing or unordered event')
                value = float(fields[-1])
                require(isfinite(value) and value > 0, 'invalid timing')
                slots[mode].append(value)
            samples[index].append(mean(slots['P']) - mean(slots['W']))
    gates(1)
    require(next(cursor, None) is None and all(median(values) > 0 for values in samples), 'trailing data or nonpositive service')
    return samples


def trace_rows(raw):
    parsed = csv.DictReader(StringIO(raw.decode('ascii')), strict=True)
    require(len(set(parsed.fieldnames)) == len(parsed.fieldnames), 'ambiguous trace header')
    for row in parsed:
        require(None not in row and None not in row.values() and all(row[f'{name}_Size_{axis}'] == '1'
                for name in ('Grid', 'Workgroup') for axis in 'YZ'), 'invalid trace dimensions')
        width, grid = int(row['Workgroup_Size_X']), int(row['Grid_Size_X'])
        require(width == 256 and grid > 0 and grid % width == 0, 'invalid trace grid')
        yield dict(id=int(row['Dispatch_Id']), kernel=int(row['Kernel_Id']), agent=row['Agent_Id'],
                   queue=int(row['Queue_Id']), start=int(row['Start_Timestamp']), end=int(row['End_Timestamp']),
                   width=width, groups=grid // width)


def dispatches(lines, shapes, records, *, counters):
    visits = 2 if counters else 8
    rows = sorted(records, key=lambda item: item['id'])
    require(len(rows) == 2 * visits * len(shapes) and len(set(item['id'] for item in rows)) == len(rows)
            and lines == [f"PAIR {item['id']} {visits}" for item in shapes], 'incomplete or duplicate capture')
    meter.validate_order(rows)
    roles, trace = {}, []
    iterator = iter(rows)
    for shape in shapes:
        pairs = []
        for _ in range(visits):
            producer, post = next(iterator), next(iterator)
            for role, actual, groups in zip(('write', shape['out']), (producer, post), shape['groups'], strict=True):
                require((actual['width'], actual['groups']) == (256, groups) and 0 < actual['start'] < actual['end']
                        and roles.setdefault(role, actual['kernel']) == actual['kernel'], 'wrong geometry or local ID')
                if counters:
                    require(actual['counts'] == [4 * groups] and reader.valid_waves(actual), 'wrong SQ_WAVES')
            if not counters:
                pairs.append(((post['start'] - producer['end']) / 1000, (post['end'] - post['start']) / 1000))
        if not counters:
            trace.append(dict(gap_us=median(gap for gap, _ in pairs[1:]), post_us=median(cost for _, cost in pairs[1:]),
                              combined_us=median(gap + cost for gap, cost in pairs[1:])))
    require(len(set(roles.values())) == len(roles), 'aliased kernel IDs within capture')
    return dict(mapped=roles, dispatches=len(rows), waves=sum(row['counts'][0] for row in rows) if counters else None), trace


def validate(shapes, data):
    with TemporaryDirectory() as scratch:
        path = Path(scratch) / 'pmc.gz'
        path.write_bytes(gzip.compress(data['counters_counter_collection.csv'], mtime=0))
        counts = reader.csv_rows(path, control.METRICS)
        pmc, _ = dispatches(body(data['counters'], shapes), shapes, counts, counters=True)
    trace, breakdown = dispatches(body(data['trace'], shapes), shapes, trace_rows(data['trace_kernel_trace.csv']),
                                  counters=False)
    values = events(body(data['events'], shapes), shapes)
    return pmc, trace, values, breakdown


def compare(shapes, values, breakdown):
    rows = []
    for shape, samples, diagnostic in zip(shapes, values, breakdown, strict=True):
        cost = median(samples)
        errors = {key: log(shape[key + '_us'] / cost) for key in ('native', 'R17') if shape[key + '_us'] is not None}
        rows.append(dict(**shape, service_us=cost, removal_delta_us=-cost, sd_us=stdev(samples),
                         trace=diagnostic, signed_log=errors))
    groups = {}
    for name in ('matched', 'bf16', 'f16', 'f32', 'D8_small', 'D8_nominal'):
        def member(row):
            if name == 'matched':
                return 'R17' in row['signed_log']
            if name.startswith('D8_'):
                return 'R17' not in row['signed_log'] and row['band'] == name[3:]
            return row['out'] == name
        selected = [row for row in rows if member(row)]
        require(len(selected) == (9 if name == 'matched' else 6 if name.startswith('D8_') else 3), 'wrong stratum')
        stats = dict(n=len(selected), median_service_us=median(row['service_us'] for row in selected))
        for method in selected[0]['signed_log']:
            residuals = [row['signed_log'][method] for row in selected]
            stats[method] = dict(signed=median(residuals), absolute=median(map(abs, residuals)),
                                 overpriced=sum(value > 0 for value in residuals))
        if 'R17' in stats:
            stats['minus_native'] = stats['R17']['absolute'] - stats['native']['absolute']
        groups[name] = stats
    return dict(shapes=rows, groups=groups, transfer=all(groups[name]['minus_native'] < 0
                for name in ('matched', 'bf16', 'f16', 'f32')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--raw', action='store_true')
    args = parser.parse_args()
    pin = git('log', '-1', '--format=%H', '--', str(control.FREEZE))
    seal = verified(control.FREEZE, pin)
    plan = parse(seal)
    registry = parse(git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[str(control.FREEZE.relative_to(ROOT.parent))]['sha256'] == sha(seal)
            and plan['staged'] == {name: sha(verified(name, pin)) for name in control.STAGED}, 'unbound probe')
    folder = control.DATA / ('probe-' + pin)
    raw = args.write or args.raw
    ledger = (folder / 'ledger.jsonl' if raw else LEDGER).read_bytes()
    hashes, metadata = receipts(ledger, pin, seal)
    target = OUT / 'capture'
    source = folder / 'result' if raw else target
    data = {name: (source / name).read_bytes() for name in FILES}
    require(hashes == {name: sha(content) for name, content in data.items()}, 'changed capture')
    shapes = plan['predicted_delta']['shapes']
    pmc, trace, values, breakdown = validate(shapes, data)
    result = dict(schema='ga2r12/post-result/1', evidence=dict(pin=pin, freeze_sha256=sha(seal),
                  ledger_sha256=sha(ledger), pmc=pmc, trace=trace, **metadata),
                  measured_delta=compare(shapes, values, breakdown))
    if args.write:
        target.mkdir()
    for name, content in data.items():
        publish(target / name, content, args.write)
    publish(LEDGER, ledger, args.write)
    publish(OUT / 'h1.json', encode(result), args.write)
    print('transfer', result['measured_delta']['transfer'], 'dispatches', pmc['dispatches'], trace['dispatches'])


if __name__ == '__main__':
    main()
