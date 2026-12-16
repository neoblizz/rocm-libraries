#!/usr/bin/env python3
"""Usage: REMAP_SESSION=codex-remap-r2 python3 -B paired_check.py [--strip] [--local] (CPU only)."""

import argparse
from copy import deepcopy
from pathlib import Path

from paired import ARMS, CASES, DATA, DENSE, STRIP_ARMS, audit, gate_id, read_chunk, solutions, validate_gate
from paired_stats import decode, interval, records
from pitch import distinct_start, predict
from strip_replay import ROOT, artifacts, read_evidence, validate


def rejects(operation, *args):
    try:
        operation(*args)
    except (AssertionError, ValueError):
        return
    raise RuntimeError('invalid evidence accepted')


def audit_logs(gates):
    assert DATA.name == 'codex-remap-r2', 'set REMAP_SESSION=codex-remap-r2 for raw logs'
    items = solutions(DENSE)
    for name, case in CASES.items():
        for arm in ARMS:
            log = (DATA / name / f'{arm}.log').read_text()
            symbol = items[case.index]['kernelName']
            observed = audit(log, case, arm, symbol)
            assert all(gates[name]['arms'][arm][key] == value for key, value in observed.items())
            if name == 'q128' and arm == 'pitch':
                for original, corrupt in [('80 10 00 00 (4224)', '00 10 00 00 (4224)'),
                                          ('00 00 80 3f (1)', '01 00 80 3f (1)'),
                                          ('x g(128, 1, 1)', 'x g(127, 1, 1)'),
                                          ('/panel/library/', '/release/Tensile/library/')]:
                    assert original in log
                    rejects(audit, log.replace(original, corrupt, 1), case, arm, symbol)
    print('All 160 raw launch records and four corruption tests passed.')


def audit_strips(gates, rows):
    assert DATA.name == 'codex-remap-r2' and records(None, strip=True) == (gates, rows)
    items = solutions(DENSE)
    for name, case in CASES.items():
        gate = gates[name]
        assert all(gate[key] == value for key, value in artifacts(case).items())
        symbol = items[case.index]['kernelName']
        assert read_evidence(name, symbol, gate['original']) == (gate['arms'], gate['packets'])
        log = (ROOT / name / 'strip.log').read_text()
        optional = 'ESMRuntimeSupported' if case.index != 784 else 'scaleA'
        for original, corrupt in [(optional + ': 00', optional + ': 01'), ('batchOffsetB: 00', 'batchOffsetB: 10'),
                                  ('[164..167]', '[168..171]'), ('/strip/library/', '/panel/library/')]:
            assert original in log
            rejects(audit, log.replace(original, corrupt, 1), case, 'strip', symbol)
    print('All strip raw logs, binaries, outputs and archived slots match. 16 log mutations rejected.')


def check_strips(local):
    folder = Path(__file__).resolve().parents[2] / 'data'
    original, _ = records(folder)
    gates, rows = records(folder, strip=True)
    cross_arm_checks(gates['q128'], validate)
    if local:
        audit_strips(gates, rows)
    assert interval(range(1, 9)) == (1, 8) and interval(range(1, 13)) == (3, 10)
    results = decode(gates, rows, strip=True)
    for name in CASES:
        assert gates[name]['images'] == gates['q128']['images']
        assert gates[name]['original'] == original[name]['build']
        for arm in STRIP_ARMS[:-1]:
            assert gates[name]['arms'][arm] == original[name]['arms'][arm]
        for stage in ('bench', 'cost'):
            blocks = results[name, stage]
            arms = STRIP_ARMS if stage == 'bench' else ('on', 'null', 'off', 'strip', 'packA', 'withA')
            assert len(blocks) == (12 if stage == 'cost' else 80 if name in ('q128', 'gate128') else 30)
            for arm in arms:
                assert all(len(block[arm]) == 2 for block in blocks)
                for other in set(arms) - {arm}:
                    count = sum(list(block).index(arm) < list(block).index(other) for block in blocks)
                    assert count * 2 == len(blocks)
                for position in range(len(arms)):
                    assert sum(list(block).index(arm) == position for block in blocks) * len(arms) == len(blocks)
    gate = gates['gate512']
    for section, key, value in [('packets', 'off', gate['packets']['off'] + '00000000'),
                                ('packets', 'on', gate['packets']['off']),
                                ('images', 'strip', gate['images']['panel']), ('images', 'dense', '')]:
        changed = deepcopy(gate)
        changed[section][key] = value
        rejects(validate, CASES['gate512'], changed)
    rejects(validate, CASES['gate512'], dict(gate, matches=gate['matches'][:-1]))
    rejects(validate, CASES['gate512'], dict(gate, matches=gate['matches'][::-1]))
    for selected in (rows[:-1], rows + rows[-1:], rows[1:] + rows[:1], rows[:1] + rows[:1] + rows[2:]):
        rejects(decode, gates, selected, True)
    for key, value in [('case', 'gate512'), ('arm', 'strip'), ('repeat', '4'), ('launches', '7'),
                       ('us3', 'inf'), ('us5', '-1'), ('gate', gate_id(original['q128']))]:
        rejects(decode, gates, [dict(rows[0], **{key: value}), *rows[1:]], True)
    print('Strip gates, balanced schedules, paired controls and 17 negative archive checks passed.')


def cross_arm_checks(gate, validator):
    case = CASES['q128']
    for key, value in [('units', '0'), ('runtime', 'foo'), ('gpu', 'gfx1201-other'),
                       ('reported', '64'), ('driver', '1'), ('maxClockKHz', '1'), ('lds', '1')]:
        changed = deepcopy(gate)
        changed['arms']['null']['config'][key] = value
        rejects(validator, case, changed)
    changed = deepcopy(gate)
    changed['arms']['null']['mismatches']['row'] = [1, 1]
    rejects(validator, case, changed)
    changed = deepcopy(gate)
    for arm in ('on', 'null'):
        changed['arms'][arm]['outputs']['row'] = changed['arms']['off']['outputs']['row']
    rejects(validator, case, changed)
    print('Rejected nine cross-arm contradictions before checking slot keys.')


def check(local):
    assert interval(range(1, 81)) == (31, 50) and interval(range(1, 31)) == (10, 21)
    assert [distinct_start(case) for case in CASES.values()] == [(64, 384), (64, 384), (32, 512), (64, 1536)]
    assert [round(predict(case)[1][2], 3) for case in CASES.values()] == [-2.609, -0.775, -1.545, -1.210]
    gates, rows = records(Path(__file__).resolve().parents[2] / 'data')
    if local:
        audit_logs(gates)
    results = decode(gates, rows)
    for name in CASES:
        blocks = results[name, 'bench']
        assert len(blocks) == (80 if name == 'q128' else 30)
        for arm in ARMS:
            assert all(len(block[arm]) == 2 for block in blocks)
            for other in set(ARMS) - {arm}:
                assert sum(list(block).index(arm) < list(block).index(other) for block in blocks) == len(blocks) // 2

    case, gate = CASES['q128'], gates['q128']
    cross_arm_checks(gate, validate_gate)
    for section, key, value in [('args', 'strideB1', 4096), ('args', 'internalArgs', 0x01200001),
                                ('config', 'uid', '0'), ('config', 'solution', '777'),
                                ('mismatches', 'integer', [0]), ('mismatches', 'row', [0, 1]),
                                ('outputs', 'general', '0' * 64)]:
        altered = deepcopy(gate)
        altered['arms']['pitch'][section][key] = value
        assert gate_id(altered) != gate_id(gate)
        rejects(validate_gate, case, altered)

    def read(frame):
        return list(read_chunk(frame, 'q128', 'bench', 0, gate))

    valid = rows[:100]
    assert len(read(valid)) == 100
    for frame in [valid[:-1], valid + valid[-1:], valid[1:] + valid[:1], valid[:1] + valid[:1] + valid[2:]]:
        rejects(read, frame)
    for key, value in [('arm', 'pitch'), ('launches', '63'), ('us1', 'nan'), ('us7', '0'), ('gate', '')]:
        rejects(read, [dict(valid[0], **{key: value}), *valid[1:]])
    print('Model, interval ranks, complete balanced records and 16 negative checks passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--strip', action='store_true')
    options = parser.parse_args()
    check(options.local)
    if options.strip:
        check_strips(options.local)
