#!/usr/bin/env python3
"""Usage: codex_review_transfer5.py [HANDOFF_REV] — Git-only review of the four historical evidence panels."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import io
import math
from pathlib import Path
import re
from statistics import fmean, geometric_mean, median
from tempfile import TemporaryDirectory

from codex_review_colhandoff import ALLOWED, HOST
from codex_review_colpins import PINS
from codex_review_e1raw import FREEZE, RECORD, pin_of, planned
from codex_review_graphrows import Snapshot, exact
from codex_review_inproc import LIBS, reduce_runs
from codex_review_library import encoded
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_ring import CASES, DEVICE, HALVES, SCOPED, SQUARE_BUILD, contrast, probe, sha, validations
from codex_review_series5 import BASE
from codex_review_transpose import CASES5, EDIT, FREEZE as TRANSPOSE_FREEZE
from codex_review_transpose_guard import HOT, export
from codex_review_transpose_log import BUILD, GATES, gate, load
from codex_review_transpose_time import SENSITIVITY, SUMMARY, acquire, event, summarize


SQUARE = 'data/codex_col_square_gfx1201.json'
CONTROL = SQUARE[:-5] + '_controls.json'
PROBES = 'data/codex_col_band_host_cap.json'
TRANSPOSE = 'data/codex_col_transpose_gfx1201.json'
CELL38 = 'data/feature_enable_p3_measured_gfx942.csv'
TABLES = ('inproc_runs', 'inproc_summary', 'inproc_intervals', 'ab_summary')
E1 = [f'data/uso_col_parity_{part}_gfx1201.csv' for part in TABLES]


def e1(source):
    expected = planned()
    amendment = '46c50f5723a'
    annotated = load(Snapshot(amendment).text(RECORD))['predicted']['cells']
    field = 'pred_e1_vs_col_pct_exact'
    require(ancestor(FREEZE, amendment) and ancestor(amendment, BASE)
            and load(source.text(RECORD))['predicted']['cells'] == annotated
            and sum(field in cell for cell in annotated) == 6
            and [{key: value for key, value in cell.items() if key != field} for cell in annotated]
            == list(expected.values()), 'E1 plan drift')
    runs, summary, intervals, gates = [source.csv(path) for path in E1]
    require(len(runs) == 180 and len(summary) == len(intervals) == len(gates) == 10, 'E1 sizes')
    keys = keyed(runs.values(), 'cell', 'lib', 'rep')
    checks = keyed(gates.values(), 'cell')
    ranges = keyed(intervals.values(), 'cell')
    changed = []
    counts = Counter()
    for row in summary.values():
        name = row['cell']
        entry = expected.pop(name)
        words = {field: entry[field] for field in ('word_e1', 'word_col', 'word_off')}
        exact(row, runs_e1=9, runs_col=9, solution=pin_of(entry), **words)
        gate_row = checks.pop((name,))
        exact(gate_row, cell=name, gate_col='1/1', gate_e1='1/1', **words)
        for arm in ('off', 'col', 'e1'):
            require(re.fullmatch('[0-9a-f]{16}', gate_row['digest_' + arm]), 'digest')
        active = row['word_col'] != row['word_e1']
        if not active:
            require(gate_row['digest_col'] == gate_row['digest_e1'], 'control bytes')
        groups = []
        for label in LIBS:
            group = []
            for rep in range(1, 10):
                sample = keys.pop((name, label, str(rep)))
                exact(sample, rounds=15)
                values = {key: float(value) for key, value in sample.items() if key not in ('cell', 'lib')}
                require(all(map(math.isfinite, values.values())) and values['off_us'] > 0
                        and 0 <= values['host_ratio'] < .8 and values['inproc_floor_pct'] >= 0
                        and min(values.values()) > -100, 'invalid process summary')
                group.append(values)
            groups.append(group)
        estimates, _ = reduce_runs(groups)
        for field, value in estimates.items():
            require(abs(float(row[field]) - value) < .0011, (name, field, 'rounded run summary'))
        bounds = ranges.pop((name,))
        exact(bounds, cell=name, n=9, ranks='2..8', nominal_coverage='0.9609')
        for label, group in zip(LIBS, groups, strict=True):
            ordered = sorted(sample['x_vs_off_pct'] for sample in group)
            for side, rank in [('lo', 1), ('hi', 7)]:
                require(ordered[rank] == float(bounds[label + '_vs_off_' + side]), 'rank interval')
        if active:
            low, high = (float(bounds['e1_vs_off_' + side]) for side in ('lo', 'hi'))
            price, floor = float(row['e1_vs_off_pct']), float(row['tol_pct'])
            changed.append(row)
            counts.update(dict(point_no_slower=price <= floor, interval_no_slower=high <= floor,
                               point_inside=abs(price) <= floor, interval_inside=-floor <= low and high <= floor,
                               faster=high < 0, slower=low > 0, registered_held=row['verdict_e1_vs_off'] == 'HELD'))
    require(not keys and not expected and not ranges and not checks and len(changed) == 7, 'E1 roster')
    print('E1 seven changed', dict(counts), 'COL/OFF and E1/OFF geometric percent',
          *(round(100 * (geometric_mean(1 + float(row[arm + '_vs_off_pct']) / 100 for row in changed) - 1), 4)
            for arm in ('col', 'e1')))


def identity(name, verify, lines, variant, tile):
    pin, kind, rows, columns, depth, _ = CASES[name]
    uid = int(verify[1].split()[-1])
    symbol = lines[10].removeprefix('Kernel ')
    require(verify[:2] == [DEVICE, f'START verify {name} {kind} {rows} {columns} {depth} {SCOPED[pin]} {uid}']
            and encoded(uid) == PINS[pin][2] and sha(symbol.encode()).startswith(PINS[pin][3]), 'kernel identity')
    bindings = {line.split()[1]: line.split() for line in verify if line.startswith('DISPATCH ')}
    images = [bindings[arm][6] for arm in ('A', variant)]
    require(len(set(images)) == 2 and all(re.fullmatch('[0-9a-f]{64}', value) for value in images), 'images')
    return dict(uid=uid, symbol=symbol, shape=tile, images=images, bundle=lines[9].split('/gfx1201/')[-1])


def cap(source):
    square, hosts = [load(source.text(path)) for path in (CONTROL, PROBES)]
    require(square['build'] == SQUARE_BUILD and hosts.keys() == ALLOWED
            and square['cells'].keys() == ALLOWED | {'q512'}, 'cap panel')
    for name, cell in square['cells'].items():
        pin, _, rows, columns, depth, launches = CASES[name]
        launches *= 2
        verify = cell['verify']
        sample = hosts[name] if name in hosts else hosts['gate512']
        item = identity(name, verify, sample['traces'][0].splitlines(), 'R', [128, 256, 1])
        require(pin == 10555 and len(cell['chunks']) == 3 and verify[-1] == 'COMPLETE verify ' + name, 'cap panel')
        bad, general = validations(verify[6:-1], name, item)
        bindings = {arm: cell['probes'][arm]['binding'] for arm in 'ACR'}
        bindings['N'] = 'N' + bindings['A'][1:]
        for arm in 'ACNR':
            word = 0x22200001 if arm in 'AN' else 0x02020001
            fields = bindings[arm].split()
            require(fields[:5] == [arm, '2' if arm in 'CR' else '0', '788', str(item['uid']), sha(item['symbol'].encode())]
                    and fields[5] == item['images'][int(arm == 'R')]
                    and fields[7:] == [str(word), str(rows * 2 // 128), '256'], 'cap dispatch')
            if arm != 'N':
                payload = bytes.fromhex(cell['probes'][arm]['packet'])
                require(sha(payload) == fields[6] and int.from_bytes(payload[4:8], 'little') == word, 'cap packet')
        require(verify[2:6] == ['DISPATCH ' + bindings[arm] for arm in 'ACNR'], 'cap order')
        if name in hosts:
            require(hosts[name]['host'] == HOST, 'cap alternate host')
            labels = [('A', 'general'), ('C', 'general'), ('C', 'columns')]
            for (arm, fill), text in zip(labels, hosts[name]['traces'], strict=True):
                reference, = (line for line in verify if line.startswith(f'VALID {arm} {fill} 0 '))
                template = dict(cell['probes'][arm], validation=reference.split()[-4:])
                require(text.count('$BUILD') == 2, 'cap host path')
                original = text.replace('$BUILD', str(Path.home() / 'pt-build/codex-col-parity'))
                probe(None, name, arm, item, template, verify[1].replace('verify', 'probe'), reference,
                      True, text=original)
        blocks = []
        for lines in cell['chunks']:
            require(len(lines) == 75 and lines[:10] == [DEVICE, verify[1].replace('verify', 'bench'),
                    *verify[2:6], *general.values()] and lines[-1] == 'COMPLETE bench ' + name, 'cap chunk')
            for offset, half in enumerate(HALVES):
                times = []
                for slot, arm in enumerate(half + half[::-1]):
                    fields = lines[10 + 8 * offset + slot].split(' ')
                    require(' '.join(fields[:-7]) == f'SLOT {len(blocks)} {slot} {bindings[arm]} {launches}',
                            'wrong cap event')
                    values = [event(value, launches) for value in fields[-7:]]
                    times.append((arm, median(values), fmean(values)))
                blocks.append(times)
        effect = contrast(blocks, 'CA')
        floor = contrast(blocks, 'NA')[5]
        print('cap', name, 'on unequal', bad, 'F/A [lo,hi] SD(null), medians by acquisition',
              *(round(value, 5) for value in (effect[0], *effect[2:4], floor, *effect[-3:])))


def transpose(source):
    panel, control, build = (load(source.text(path)) for path in (TRANSPOSE, SQUARE, BUILD))
    require(panel['build'] == build and panel['cells'].keys() == set(CASES5), 'transpose panel')
    gates = keyed(source.csv(GATES).values(), 'cell', 'arm')
    remaining = gates.copy()
    results = keyed(source.csv(SUMMARY).values(), 'cell', 'pair')
    sensitivity = keyed(source.csv(SENSITIVITY).values(), 'cell', 'pair')
    prediction = load(source.text('graph/' + EDIT + '.json'))
    require(ancestor(TRANSPOSE_FREEZE, BASE) and dict(prediction, measured=None) ==
            load(Snapshot(TRANSPOSE_FREEZE).text('graph/' + EDIT + '.json')), 'transpose plan drift')
    seen = set()
    with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
        reader, _ = export(source, Path(directory))
        reader.PLAN.write_text(source.text(BUILD))
        for name in CASES5:
            data = panel['cells'][name]
            verify = data['gate']['verify']['lines']
            prior = '\n'.join(control['cells'][name]['verify'])
            tile = [128, 128, 1] if name.startswith('kv') else [64, 64, 1]
            item = identity(name, verify, data['gate']['probes']['A']['lines'], 'T', tile)
            proof = gate(name, data['gate'], build, item, prior, reader, remaining)
            require(len(data['chunks']) == 32, 'missing locks')
            locks = [acquire(name, index, record, build['host'], item, proof, seen)
                     for index, record in enumerate(data['chunks'])]
            summarize(name, locks, gates, prediction['predicted'][name]['predicted_pct'], results, sensitivity)
    require(not remaining and not results and not sensitivity and len(seen) == 160, 'transpose coverage')
    print('transpose', len(gates), 'arms', len(seen), 'complete acquisitions')
    for line in output.getvalue().splitlines():
        if line.startswith((HOT + ' P/A ', HOT + ' P/E ')):
            print(line)


def cell38(source):
    rows = {number: row for number, row in source.csv(CELL38).items() if row['cell'] == '38'}
    require(list(rows) == [33, 34, 35] and len({row['edit_uid'] for row in rows.values()}) == 3, 'cell 38')
    for arm, row in zip(('sk3', 'sk4', 'sk4_ws'), rows.values(), strict=True):
        exact(row, arm=arm, inc_valid='pass', edit_valid='pass', inc_norm_error='0.00019338',
              edit_norm_error='0.00019338', guard='keep incumbent', cell_enable='inc', blocks=6)
        fraction = float(row['edit_mean_us']) / float(row['inc_mean_us']) - 1
        require(row['edit_uid'] and abs(fraction - float(row['meas_delta_mean'])) < .00006, 'cell 38 means')
        print('cell38', arm, 'mean %, guard floor %', round(fraction * 100, 4), round(100 * float(row['guard_floor']), 2))


def check(target):
    base = Snapshot(BASE)
    require(ancestor(BASE, target.rev) and ancestor(BASE, 'origin/polymorphic-tensile'), 'handoff publication')
    for path in (CELL38, SQUARE, CONTROL, PROBES, TRANSPOSE, BUILD, GATES, SUMMARY, SENSITIVITY, RECORD, *E1):
        require(target.text(path) == base.text(path), 'not the historical evidence: ' + path)
    cell38(base)
    e1(base)
    cap(base)
    transpose(base)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('handoff', nargs='?')
    check(published('codex-handoff', parser.parse_args().handoff))
