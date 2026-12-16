#!/usr/bin/env python3
"""Usage: codex_review_panel3.py R22 [--fingerprints REMOTE942] (CPU-only archive or controls)."""

import argparse
from contextlib import redirect_stdout
import csv
from io import StringIO
from math import expm1, isclose, isfinite, log
from pathlib import Path
import re
from statistics import mean
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from codex_review_dynamic import DESIGNS, synthetic_us
from codex_review_forecast import FREEZE, table
from codex_review_guard import load, write_rows
from codex_review_library import digest
from codex_review_phase3 import ARMS, keyed
from codex_review_queue import require
from codex_review_records import IDS, PREFIX, call, inputs, problem, schedule, show
from codex_review_remote import ordered_times, paired


TIME_KEYS = 'cell arm block pos us iters index uid'.split()
REVISION = '468838684b5'
COMMON = '--rotating 512 --workspace 134217728'
CAPS = {14: '63f8912b5ac146d080a49c3f7110910b04b5d5bae49681409cdc1ef56809e3df',
        15: 'ece57b485ec4e8a9e1211df687485657b0f36dda122a5f2df9968870e954c458',
        16: '644996d9f569b2ce9d5c4ecddd5bfbcc8ba0fcd2f0dd4884d6b8debf4d2c119f'}
CAPS_V5 = 'ebaeabaf976a9693faef6ceae003f9b144bf3f9f29a7f0362c3a6a04f1ae20c0'


def read(path, columns=None):
    with path.open(newline='') as stream:
        header, *rows = csv.reader(stream, strict=True)
    require(header and len(header) == len(set(header)) and all(re.fullmatch(r'[A-Za-z0-9_]+', key) for key in header),
            'missing, duplicate or malformed column')
    require(columns is None or header == columns, 'wrong schema')
    require(all(all('\n' not in field and field.strip() == field for field in row) for row in rows), 'bad values')
    return [dict(zip(header, row, strict=True)) for row in rows]


def check_fields(row, expected, label):
    for key, value in expected.items():
        require(row.get(key) == str(value), (label, key, 'missing or mismatched'))


def slots(meta, times, arms, pins, repeats):
    cell = meta['cell']
    require(repeats >= 4 and 10 <= int(meta['iters']) <= 2000 and str(int(meta['iters'])) == meta['iters'],
            (cell, 'iterations'))
    expected = 2 * repeats * len(arms)
    check_fields(meta, dict(status='measured', arms=' '.join(arms), n_timings=expected, n_timings_expected=expected,
                            repeats=repeats), cell)
    require(len(times) == expected, (cell, 'slot count'))
    for row in times:
        require(row['arm'] in arms, 'unexpected arm')
        pin = pins[row['arm']]
        check_fields(row, dict(cell=cell, index=pin['index'], uid=pin['uid'], iters=meta['iters']), 'time')
        require(re.fullmatch(r'\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?', row['us']) and isfinite(float(row['us'])), 'us')
    return ordered_times(times, list(arms), repeats, meta['iters'])


def contrasts(samples):
    for reference, edit in [('inc', arm) for arm in samples if arm != 'inc'] + [('sk4', 'sk4_ws')]:
        stats, blocks = paired(samples[reference], samples[edit])
        reverse, _ = paired(samples[edit], samples[reference])
        limit = max(stats['floor_used'], reverse['floor_used'])
        deltas = [stats['meas_delta_mean'], stats['meas_delta_min']]
        stats.update(edit_noise=reverse['aa_noise_maxabs'], both_floor=limit,
                     direction='win' if max(deltas) < -limit else 'loss' if min(deltas) > limit else 'unclear',
                     faster=sum(ratio < 0 for ratio in blocks), block_mean=mean(blocks),
                     even_mean=mean(blocks[::2]), odd_mean=mean(blocks[1::2]))
        yield reference, edit, stats, blocks


def aligned(samples, multiplicative=True):
    arms = list(samples)
    require(tuple(arms) in (ARMS, ('inc', 'sk4', 'sk4_ws')), 'unsupported crossover')
    size, = {len(values) for values in samples.values()}
    require(size >= 8 and size % 4 == 0, 'unmatched block')
    require(all(0 < value and isfinite(value) for values in samples.values() for value in values), 'bad time')

    def center(arm, start):
        pair = samples[arm][start:start + 2]
        return mean(map(log, pair)) if multiplicative else mean(pair)

    effects = []
    for start in range(0, size, 4):
        differences = [center(odd, start + 2) - center(even, start)
                       for even, odd in zip(arms, arms[1:] + arms[:1], strict=True)]
        level = mean(differences)
        effects.append((differences[-2] - level, level - differences[-1]))
    return tuple(expm1(mean(values)) if multiplicative else mean(values) for values in zip(*effects, strict=True))


def order_checks():
    for case in DESIGNS:
        samples = {arm: [] for arm in ARMS}
        for index in range(32):
            block, slot = divmod(index, 8)
            rank = (min(slot, 7 - slot) + block % 2) % 4
            samples[ARMS[rank]].append(synthetic_us(case, index))
        raw = tuple(mean(samples['sk4_ws']) / mean(samples[arm]) - 1 for arm in ('sk4', 'inc'))
        adjusted, additive = aligned(samples), aligned(samples, False)
        if case != 'outlier':
            require(all(abs(value) < 1e-12 for value in additive), (case, 'additive cancellation'))
        if case not in ('outlier', 'shifted'):
            require(all(abs(value) < 1e-12 for value in adjusted), (case, 'multiplicative cancellation'))
        print(case, 'S/Q, S/A raw %, aligned %, aligned us',
              *(round(100 * value, 5) for value in raw + adjusted), *(round(value, 4) for value in additive))
    multipliers = dict(inc=1, sk3=.91, sk4=.75, sk4_ws=.77)
    for arms in (ARMS, ('inc', 'sk4', 'sk4_ws')):
        samples = {arm: [] for arm in arms}
        for block in range(4):
            forward = arms if block % 2 == 0 else arms[1:] + arms[:1]
            for slot, arm in enumerate(forward + forward[::-1]):
                samples[arm].append((100 + slot**2) * (1.05 if block % 2 else 1) * multipliers[arm])
        require(all(isclose(observed, expected, abs_tol=1e-12) for observed, expected in
                    zip(aligned(samples), (.77 / .75 - 1, -.23), strict=True)), 'known effects')
    print('3- and 4-arm separable controls recovered exact S/Q and S/A within 1e-12')


def discovery(block, meta, arch, request, incumbent, listed):
    require(incumbent in listed and len(listed) == len({pin['index'] for pin in listed}), 'wrong discovery scope')
    require(len({pin['uid'] for pin in listed}) == len(listed), 'discovery UID collision')
    expected = len(listed)
    actual, *winner = block.split('Winner: \n')
    require(len(winner) == int(expected > 1), 'winner framing')
    prefix, *entries = re.split(r'(?m)(?=^\[\d+\]:)', actual)
    require(prefix.count(f'Is supported {expected} / Total solutions: {expected}\n') == 1, 'discovery count')
    for number, (entry, pin) in enumerate(zip(entries, listed, strict=True)):
        require(entry.startswith(f'[{number}]:'), 'discovery ordinal')
        call(prefix + entry.replace(f'[{number}]:', '[0]:', 1), arch, pin, request)
    count = 1
    if winner:
        match, = [pin for entry, pin in zip(entries, listed, strict=True) if entry.rstrip('\n') == winner[0].rstrip('\n')]
        count += int(match == incumbent)
    check_fields(meta, dict(inc_listings=count, n_solutions_listed=expected + len(winner)), 'discovery')


def receipts(text, slots):
    prefix, marker, body = text.partition('## time ')
    expected = ''.join('## time {arm} b{block} p{pos} ok index={index} uid={uid} us={us}\n'.format(**row)
                       for row in slots)
    require(marker and marker + body == expected, 'timing receipts disagree')
    return prefix


def replay(meta, times, text, arch, cell, data, pins, repeats, *, cap=None, env='', common=COMMON, listed=None):
    emitted, frozen, commands = data
    source = str(11 if cap is not None else cell)
    arms = ARMS if cap is None else ('inc', 'sk4', 'sk4_ws')
    require(set(arms) == set(pins) and all(len({pins[arm][key] for arm in arms}) == len(arms)
                                          for key in ('index', 'uid', 'name', 'kernel')), 'arm coverage or collision')
    command = commands[int(source)]
    if cap is not None:
        require(cell == 111 and arch == 942 and env, 'missing cap protocol')
        command = command.replace('-m 2 -n 512 -k 25600 ', '-m 304 -n 1024 -k 16384 ')
    request = problem(command)
    check_fields(meta, dict(cell=cell, parser='paren-aware-v2', env=env, common=common), 'metadata')
    require(not any(value for key, value in meta.items() if key.endswith(('_why', '_missing'))), 'refusal')
    start, *sections = text.split('## ')
    actions = ['discover'] + [f'{action} {arm}' for action in ('summary', 'validate') for arm in arms]
    require(not start and len(sections) == len(actions), (cell, 'raw call count'))
    for action, section in zip(actions, sections, strict=True):
        header, block = section.split('\n', 1)
        require(header == action + ' rc=0', (cell, 'order or return code', header[:30]))
        if action == 'discover':
            discovery(block, meta, arch, request, pins['inc'], [pins['inc']] if listed is None else listed)
            continue
        arm = action.split()[1]
        pin = pins[arm]
        item = emitted[source, arm]
        require(pin['kernel'] == item['symbol'] and pin['name'].replace('_K1_', '_') == item['name'].replace('_K1_', '_'),
                (cell, arm, 'build vs CPU'))
        checked = {key.removeprefix(arm + '_'): value for key, value in meta.items() if key.startswith(arm + '_')}
        check_fields(checked, dict(index=pin['index'], uid=pin['uid'], kernel=item['name'], symbol=pin['kernel'],
                                   probe_ok=1, rc=0, valid='pass', n_summaries=int(arm != 'inc')), (cell, arm))
        fields = None
        if action.startswith('summary') and arm != 'inc':
            fields = schedule(frozen[source,], arch, arm, int(item['occupancy']), cap)
            policy = 'StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue'
            check_fields(checked, dict(summary_ok=1, sk_ran=1, launched=pin['kernel'], launched_ok=1,
                                       strategy='StreamK', requested=policy, effective=policy), (cell, arm))
            check_fields(checked, {key.split('(')[0]: val for key, val in fields.items()}, (cell, arm))
        validate = action.startswith('validate')
        values = call(block, arch, pin, request, validate, fields)
        if validate:
            require(checked['norm_error'] == values['norm_error'], (cell, arm, 'norm disagrees'))
    return slots(meta, times, arms, pins, repeats)


def mock(folder, root, data, revision=REVISION, hot_times=None):
    runner = load(folder, revision, 'bench/remote/fe2_run.py')
    fixture = show(REVISION, 'polymorphic-tensile/tools/fixtures/fe3_cell11_gfx942.log').decode()
    pins = {}
    for offset, (arm, code) in enumerate(zip(ARMS, IDS, strict=True)):
        item = data[0]['11', arm]
        pins[arm] = dict(index=str(24 + offset), uid=code, name=item['name'], kernel=item['symbol'])

    timed = 0

    def bench(command, env=None, timeout=0):
        nonlocal timed
        require(command[0] == 'mock', 'unmocked command')
        if 'all' in command:
            action = 'discover'
        else:
            arm = ARMS[int(command[command.index('--solution_index') + 1]) - 24]
            action = ('validate ' if '--verify_strict' in command else 'summary ') + arm
        block = fixture.split(f'## {action} rc=0\n')[1].split('## ')[0]
        output, token, err = block.partition(PREFIX)
        if hot_times and int(command[command.index('-i') + 1]) not in (1, 20):
            duration = hot_times(timed) if callable(hot_times) else hot_times[arm]
            timed += 1
            result = f'{52428.8 / duration},{13159424 * 1e6 / 2**30 / duration},{duration}'
            output, changes = re.subn(r'(?m)^(    N,T,.*),[^,\n]+,[^,\n]+,[^,\n]+$',
                                      rf'\g<1>,{result}', output)
            require(changes == 1, 'slot record')
        return 0, output.rstrip('\n') + '\n', token + err if env and 'TENSILE_DB' in env else '', 0

    output = folder / 'run'
    args = ['mock', '--bench', 'mock', '--only', '11', '--cells', str(root / 'panel/cells942.txt'),
            '--out-dir', str(output)]
    with (redirect_stdout(StringIO()), patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=bench),
          patch.object(runner.time, 'sleep')):
        require(runner.main() == 0, 'driver')
    return output, pins


def controls(root, folder):
    data = inputs(root, 942)
    output, pins = mock(folder, root, data)
    meta, = read(output / 'meta.csv')
    times = read(output / 'timing.csv', TIME_KEYS)
    raw = (output / 'logs/cell11.log').read_text()
    args = (942, 11, data, pins, 4)
    samples = replay(meta, times, raw, *args)
    values = keyed([dict(ref=ref, arm=arm, **stats) for ref, arm, stats, _ in contrasts(samples)], 'ref', 'arm')
    require([set(samples[arm]) for arm in ARMS] == [{8589}, {8732}, {8691}, {8806}] and
            values['sk4', 'sk4_ws']['meas_delta_mean'] == 8806 / 8691 - 1, 'synthetic arithmetic')
    challenges = [(meta, rows, raw) for rows in (times[:-1], times + [times[-1]], times[1:2] + times[:1] + times[2:],
                                                times[8:16] + times[:8] + times[16:])]
    for key, value in [('us', 'nan'), ('us', 'inf'), ('us', '0'), ('us', '3.'), ('iters', '0'), ('block', '3'),
                       ('cell', '12'), ('pos', '1'), ('arm', 'sk3'), ('index', '25'), ('uid', IDS[1])]:
        challenges.append((meta, [dict(times[0], **{key: value}), *times[1:]], raw))
    for key, value in [('sk4_ws_valid', 'FAIL'), ('inc_probe_ok', '0'), ('sk4_summary_ok', '0'), ('sk3_final', '12'),
                       ('sk4_ws_norm_error', '.001'), ('n_timings_expected', '16'), ('sk4_ws_uid', IDS[1]),
                       ('inc_symbol', ''), ('repeats', '2'), ('arms', 'inc sk4 sk4_ws')]:
        challenges.append((dict(meta, **{key: value}), times, raw))
    for before, after in [('validate sk3 rc=0', 'validate sk3 rc=2'), ('## validate sk4_ws', '## validate sk4'),
                          (',512,0,0,', ',512,0,1,'), ('summary inc', 'summary sk3'), (IDS[2], IDS[1])]:
        require(before in raw, before)
        challenges.append((meta, times, raw.replace(before, after, 1)))
    for index, trial in enumerate(challenges):
        try:
            replay(*trial, *args)
        except ValueError:
            continue
        raise ValueError(('accepted damaged record', index))
    broken = folder / 'fault.csv'
    write_rows(broken, times)
    text = broken.read_text()
    for change in [text.replace('pos,us,', 'pos,pos,', 1), text.replace('pos,us,', 'us,pos,', 1),
                   text.replace('pos,us,', 'pos,', 1), text + '\n', text.replace('8589.0,', '', 1)]:
        require(change != text, 'mutation not applied')
        broken.write_text(change)
        try:
            read(broken, TIME_KEYS)
        except ValueError:
            continue
        raise ValueError('accepted malformed CSV')
    print('synthetic only: 9 real probe/discovery/validation records, 32 mock times, 4 contrasts, rejected',
          len(challenges) + 5, 'damaged frames')


def incumbent_code(root, arch, cell):
    logic = root / f'panel/logic{arch}'
    entry = keyed(read(logic / 'manifest.csv'), 'cell')[str(cell),]
    states = yaml.load((logic / entry['out_file']).read_bytes(), Loader=yaml.CSafeLoader)['Solutions']
    return states[int(entry['inc_built_index'])]['SolutionUID']


def fingerprints(root, archive):
    data = inputs(root, 942)

    def pin(cell, arm, index, code):
        item = data[0][str(cell), arm]
        return dict(index=str(index), uid=code, name=item['name'], kernel=item['symbol'])

    require(incumbent_code(root, 942, 11) == IDS[0], 'incumbent UID')
    pins = {arm: pin(11, arm, index, IDS[index - 24]) for arm, index in [('inc', 24), ('sk4', 26), ('sk4_ws', 27)]}
    listed = [pins['inc'], pin(26, 'inc', 28, incumbent_code(root, 942, 26))]
    prediction = keyed(table(FREEZE, 'data/feature_enable_p3_fingerprint_pred.csv'), 'grid')
    require(set(prediction) == {(str(cap),) for cap in CAPS}, 'cap frame')
    current = (archive / 'fp14v5').is_dir()
    if current:
        require(digest(archive) == CAPS_V5, 'changed v5 fingerprint frame')
    for cap, frozen in CAPS.items():
        folder = archive / (f'fp{cap}v5' if current else f'fp{cap}')
        require(current or digest(folder) == frozen, (cap, 'archive changed'))
        meta, = read(folder / 'meta.csv')
        require(meta['guard'] == ('fail-closed-v5' if current else 'fail-closed-v4'), 'wrong cap protocol')
        times = read(folder / 'timing.csv', TIME_KEYS)
        text = (folder / 'logs/cell111.log').read_text()
        if current:
            text = receipts(text, times)
        samples = replay(meta, times, text, 942, 111, data, pins, 6, cap=cap, env=f'TENSILE_PERSISTENT_MAX_CUS={cap}',
                         listed=listed)
        result = prediction[str(cap),]
        expected = float(result['rounds_wqs1']) / float(result['rounds_wqs0']) - 1
        print(cap, 'iterations', meta['iters'], 'predicted S/Q %', round(100 * expected, 4),
              'means A,Q,S (us)', *(round(mean(values), 4) for values in samples.values()))
        for reference, edit, stats, blocks in contrasts(samples):
            if edit != 'sk4_ws':
                continue
            match = aligned(samples)[int(reference == 'inc')]
            print('S/' + reference, 'mean, min, ref null, S null, both floor, matched, blocks (%)',
                  *(round(100 * stats[key], 4) for key in ('meas_delta_mean', 'meas_delta_min', 'aa_noise_maxabs',
                                                          'edit_noise', 'both_floor')),
                  round(100 * match, 4), [round(100 * value, 4) for value in blocks])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--fingerprints', type=Path)
    args = parser.parse_args()
    if args.fingerprints:
        fingerprints(args.root, args.fingerprints)
        return
    with TemporaryDirectory() as folder:
        controls(args.root, Path(folder))
    order_checks()


if __name__ == '__main__':
    main()
