#!/usr/bin/env python3
"""Usage: REMAP_SESSION=codex-remap-r2 python3 -B paired_check.py [--local] (CPU only)."""

import argparse
from copy import deepcopy
from pathlib import Path

from paired import ARMS, CASES, DATA, DENSE, audit, gate_id, read_chunk, solutions, validate_gate
from paired_stats import decode, interval, records
from pitch import distinct_start, predict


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
    check(parser.parse_args().local)
