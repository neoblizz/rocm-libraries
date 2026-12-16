#!/usr/bin/env python3
"""Usage: codex_review_service.py TRUSTED_REV [--strict] [--peer MAG_REV]

Offline audit of the two pinned controls and the synthetic queue test. No
candidate code on the reduction path. Only the mutation test imports a reader.
"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import re
from statistics import mean, median, stdev
import struct
from unittest.mock import patch

import numpy as np

from codex_review_graphrows import ROOT, Snapshot
from codex_review_library import unique
from codex_review_mag import digest
from codex_review_mag_guard import reader, sub
from codex_review_pub3 import introduced
from codex_review_queue import require


OUT = 'graph/codex-2/'
DEVICE = 'tools/codex_graph2_device/'
SHAPES = {'collision': (4352, 16384, 1), 'replay': (3968, 15872, 8)}
UID = '366143595342083825'
SYMBOL = '72f43b314e54497ca083294d65ae45aaac90b5ad7e3cf2309df2f4007d795e18'
POST = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU8_VW4'
PROBES = {'empty': (1, 0), 'chain64': (1, 64), 'chain128': (1, 128), 'pop64': (304, 64), 'pop128': (304, 128)}
LOCK = {
    'gate': 'a4012e7ca131a52153ca1ef9df2e42c18f34c2a3c3ae5aa3455da261c3840216',
    'measure': '2077b5ef50ddb1a0846e6e2b30714b041e1b25d209a7204ef99a10b2bf437230',
    'service': 'ba26d8eb35199299494c3836008c15a09d006c25f825e4251c892529951e7f28',
}
ACQUISITION = '50fce687253dbd0631f71fab959f1f96553a9ab8c2b9cd45a5aceb8a3258dca9'
REPLAY = '429e5ccfe5e5dcf437019ac39c2be778711a4d21648b05549588c51992b1f0fe'


def close(left, right, label):
    require(math.isclose(left, right, rel_tol=1e-11, abs_tol=1e-11), (label, left, right))


def publication(snapshot):
    audit = json.loads(snapshot.text(OUT + 'identification.json'), object_pairs_hook=unique)
    for path, expected in audit['sha256'].items():
        current = digest(snapshot, path)
        if path == 'tools/codex_graph2_probe.py':
            require(expected == ACQUISITION and current in (ACQUISITION, REPLAY), 'unreviewed reader')
            print('reader acquisition/replay', expected[:16], current[:16])
        else:
            require(current == expected, path)
    for label in ('prior', 'identified'):
        record = json.loads(snapshot.text(OUT + label + '.json'), object_pairs_hook=unique)
        require(record['pre_measurement'] == audit['pre_measurement'], label)
        for path, expected in record['sources'].items():
            require(digest(snapshot, path) == expected, path)
        require(digest(snapshot, record['model']) == record['model_sha256'], 'model')
        require(digest(snapshot, OUT + label + '.csv') == record['predictions_sha256'], label)
        expected = audit['services'] if label == 'identified' else audit['pre_measurement']['priors']
        require(record['services'] == expected and record['n'] == 809, label)
    originals = {name: snapshot.text(OUT + name + '.txt') for name in LOCK}
    require({name: sha256(text.encode()).hexdigest() for name, text in originals.items()} == LOCK, 'raw drift')
    return originals, audit


def take(lines, *expected):
    fields = next(lines).split(' ')
    require(all(fields) and fields[:len(expected)] == list(map(str, expected)), ('frame', expected))
    return fields[len(expected):]


def slot(lines, launches, *prefix):
    text, = take(lines, 'SLOT', *prefix)
    value = float(text)
    require(math.isfinite(value) and value > 0, 'invalid duration')
    event = struct.unpack('f', struct.pack('f', value * launches / 1000))[0]
    require(f'{event * 1000 / launches:.9f}' == text, 'event conversion')
    return value


def exact_digest(height, depth):
    first = 1 + np.arange(height) % 7
    second = 1 + np.arange(128) % 5
    matrix = np.outer(second, first) * (depth / 1024)
    return sha256(matrix.astype('<f2').tobytes()).hexdigest()


def gates(lines, key):
    height, depth, parts = SHAPES[key]
    exact = exact_digest(height, depth)
    cells = height * 128
    for mode, groups in enumerate((1, parts)):
        workspace = 4 * cells * groups if groups > 1 else 0
        require(not take(lines, 'BIND', key, mode, height, 128, depth, 729, UID, SYMBOL, groups,
                         groups if mode else 0x01200001, height // 32 * groups, workspace,
                         POST if workspace else 'direct'), 'binding')
    for pattern, extent in [('exact', 1), ('rows', height), ('cols', 128)]:
        for mode in (0, 1):
            first, second = [take(lines, 'GATE', key, mode, pattern, trial) for trial in (0, 1)]
            require(first == second, 'prefill')
            count, unequal, result = first
            require(re.fullmatch('[0-9a-f]{64}', result) and 0 < int(count) <= cells, 'gate')
            if pattern == 'exact':
                require(result == exact and int(count) == cells, 'wrong reference digest')
            if unequal == '0':
                require(int(count) % extent == 0, 'uniformity contradicts nonzero count')
            else:
                require(pattern == 'rows' and mode == 0 and 0 < int(unequal) <= cells - 128, 'axis failure')
    return exact


def local(raw):
    gate, timed = (raw[name].splitlines() for name in ('gate', 'measure'))
    require(gate[:9] == timed[:9] and gate[7] == 'IDLE dxg 0' and gate[8].startswith('DEVICE gfx1201 32 '), 'host')
    traces = [iter(rows[9:]) for rows in (gate, timed)]
    pairs = defaultdict(list)
    for key, (_, _, split) in SHAPES.items():
        hashes = [gates(frame, key) for frame in traces]
        require(hashes[0] == hashes[1], 'different reference')
        print(key, 'two-stage exact digest', hashes[0][:16])
        calls = [6, 6]
        for block in range(9):
            times = {0: [], 1: []}
            for pos, mode in enumerate((0, 1, 1, 0) if block % 2 == 0 else (1, 0, 0, 1)):
                calls[mode] += 4 + 48
                post = calls[mode] if split > 1 and mode else 0
                times[mode].append(slot(traces[1], 48, key, block, pos, mode, 48, calls[mode], post))
            pairs[key].append((times[0], times[1]))
        for frame, expected in zip(traces, (6, 942), strict=True):
            require(not take(frame, 'END', key, expected, 0, expected, expected if split > 1 else 0), 'calls')
    require(all(not list(frame) for frame in traces), 'extra local records')
    require([line for line in timed if not line.startswith(('END ', 'SLOT '))] ==
            [line for line in gate if not line.startswith('END ')], 'gate drift')
    return pairs


def signature(grid, steps, reps):
    if grid == 1:
        index = 1
        for _ in range(steps):
            index = (1664525 * index + 1013904223) & 8191
        return index
    tickets = steps * (grid // 8)
    return 8 * sum(range(tickets * (reps - 1), tickets * reps))


def remote(text):
    lines = iter(text.splitlines()[3:])
    require(len(take(lines, 'IDLE', '0x74a9', 0, 0)) == 2, 'busy start')
    require(take(lines, 'DEVICE', 'gfx942', 304)[2:] == ['2100000'], 'wrong clock')
    capacity, = take(lines, 'CAPACITY', 64)
    require(191 << 30 <= int(capacity) <= 192 << 30, 'capacity')
    for label, (grid, length) in PROBES.items():
        require(not take(lines, 'GATE', label, grid, length, signature(grid, length, 1)), 'service gate')
    pairs, dispatch = defaultdict(list), []
    for block in range(9):
        order = list(PROBES)
        order = order[block % 5:] + order[:block % 5]
        times = defaultdict(list)
        for pos, label in enumerate(order + order[::-1]):
            grid, length = PROBES[label]
            times[label].append(slot(lines, 64, block, pos, label, grid, length, 64, signature(grid, length, 64)))
        dispatch.append(mean(times['empty']))
        for mechanism in ('chain', 'pop'):
            pairs[mechanism].append((times[mechanism + '64'], times[mechanism + '128']))
    require(not take(lines, 'END', 90) and len(take(lines, 'IDLE', '0x74a9', 0, 0)) == 2 and not list(lines), 'end')
    return pairs, dispatch


def measure(key, samples, report):
    require(len(samples) == report['blocks'] == 9, 'block count')
    left, right = zip(*[(mean(pre), mean(post)) for pre, post in samples], strict=True)
    ratios = [post / pre for pre, post in zip(left, right, strict=True)]
    null = 100 * median(abs(pre[1] / pre[0] - 1) for pre, _ in samples)
    sd = 100 * stdev(ratios)
    effect = 100 * (median(ratios) - 1)
    expected = dict(median_null_pct=null, paired_sd_pct=sd, measured_pct=effect, floor_pct=max(null, sd),
                    base_us=median(left), edit_us=median(right), base_sd_us=stdev(left), edit_sd_us=stdev(right))
    for name, value in expected.items():
        close(report[name], value, (key, name))
    require(report['resolved'] is True and effect > max(null, sd), key)
    print(key, 'delta/null/paired SD, %', *(round(number, 6) for number in (effect, null, sd)))
    return ratios


def coefficients(key):
    height, depth, parts = SHAPES[key]
    left, right, dest = 2 * height * depth, 256 * depth, 256 * height
    total = left + right + dest
    require(left >= 64 * 1024 ** 2 and depth % (64 * parts) == 0 and depth >= 32 * 128, 'regime')
    tiles = height // 64

    def exposure(groups, stagger):
        def pairs(n_tiles, driver):
            origins = Counter()
            for index in range(min(n_tiles, 64)):
                for part in range(groups):
                    offset = (index % 32) * 128 if driver else part * 64
                    origins[(2 * (index * 64 * depth + offset) // 256) % 16] += 1
            count = origins.total()
            return sum(math.comb(freq, 2) for freq in origins.values()) / math.comb(count, 2)
        return (left * pairs(tiles, stagger) / 2 + right * pairs(2, False) / tiles) / total

    reload = (right / total * min(31 * 128 / depth, 1 / math.ceil(2 * tiles / 64))) if parts == 1 else 0
    risk = (left + right) / total if parts > 1 else 0
    extra = 2 * 4 * height * 128 * parts / total if parts > 1 else 0
    return exposure(1, True), reload, exposure(parts, False), risk, extra


def solve(ratios):
    matrix, rhs = [], []
    for key in SHAPES:
        base, reload, debt, risk, extra = coefficients(key)
        ratio = median(ratios[key])
        matrix.append((debt - ratio * base, risk))
        rhs.append(ratio * (1 + reload) - (1 + extra))
    return np.linalg.solve(matrix, rhs)


def prices(values):
    collision, replay = values
    ratios = []
    for key in SHAPES:
        base, reload, debt, risk, extra = coefficients(key)
        ratios.append((1 + collision * debt + replay * risk + extra) / (1 + collision * base + reload))
    return np.array(ratios)


def verify(raw, audit):
    pairs = local(raw)
    other, empty = remote(raw['service'])
    ratios = {key: measure(key, rows, audit['contrasts'][key]) for key, rows in (pairs | other).items()}
    inferred = solve(ratios)
    for key, ratio, value, prior in zip(SHAPES, prices(inferred), inferred, prices((.5, 1.)), strict=True):
        close(100 * (prior - 1), audit['pre_measurement']['rdna_pct'][key], 'prior')
        close(ratio, median(ratios[key]), 'inverse')
        close(value, audit['services'][key], 'inferred')
    step = 1e-5
    slopes = np.array([(np.log(prices(inferred * np.exp(direction))) - np.log(prices(inferred * np.exp(-direction))))
                       / (2 * step) for direction in np.eye(2) * step]).T
    np.testing.assert_allclose(slopes, audit['log_jacobian']['matrix'], atol=1e-10, rtol=0)
    print('Jacobian determinant / condition', np.linalg.det(slopes), np.linalg.cond(slopes))
    close(median(empty), audit['services']['dispatch_us'], 'dispatch')
    close(stdev(empty), audit['zero_step_sd_us'], 'dispatch sd')
    for key, service in [('chain', 'dependent_us'), ('pop', 'ticket_us')]:
        means = [(mean(pre), mean(post)) for pre, post in other[key]]
        differences = [(post - pre) / 64 for pre, post in means]
        intercepts = [2 * pre - post for pre, post in means]
        close(median(differences), audit['services'][service], service)
        close(median(intercepts), audit['slope_checks'][key]['implied_intercept_us'], 'intercept')
        print(key, 'max implied intercept / min zero-step us', max(intercepts), min(empty))


def challenge(snapshot, raw, strict):
    modules = ('codex_graph_evidence', 'codex_graph_schema', 'codex_graph_model', 'codex_graph2',
               'codex_graph2_freeze', 'codex_graph2_probe')
    files = (DEVICE + 'incumbent.cpp', DEVICE + 'service.cpp')
    gate, measure, service = (raw[name] for name in LOCK)
    with reader(snapshot, modules, files) as (module, _):
        def parse(local_gate, local_time, remote_time):
            module.read_local(local_time.encode(), local_gate.encode())
            module.read_service(remote_time.encode())

        parse(gate, measure, service)
        cases = {}
        for label, pattern, new, hits in (
            ('wrong-uid', UID, '1', 4), ('wrong-index', ' 729 ', ' 728 ', 4), ('wrong-geometry', '4352 128 ', '4096 128 ', 2),
            ('wrong-word', ' 8 8 992 ', ' 8 1 992 ', 1), ('wrong-post', POST, 'direct', 1),
            ('exact-bytes', exact_digest(4352, 16384), 'a' * 64, 4),
            ('row-count', r'(GATE collision 1 rows [01]) 557056 ', r'\1 1 ', 2),
            ('column-count', r'(GATE replay 1 cols [01]) 507904 ', r'\1 1 ', 2),
            ('unequal-edit', r'(GATE replay 1 rows [01] 507904) 0 ', r'\1 1 ', 2),
            ('unequal-control', r'(GATE collision 0 rows [01] 557056) 6464 ', r'\1 557055 ', 2),
        ):
            cases[label] = (sub(gate, pattern, new, hits), sub(measure, pattern, new, hits), service)
        for label, pattern, new in (
            ('short', r'^SLOT collision 0 0 .*\n', ''), ('extra', '^SLOT collision 0 0 ', 'SLOT 0\nSLOT collision 0 0 '),
            ('wrong-stage', r'^SLOT replay 0 1 1', 'SLOT replay 0 1 0'), ('corrupt-end', '^END replay 942', 'END replay 6'),
        ):
            cases[label] = (gate, sub(measure, pattern, new), service)
        for label, pattern, new in (
            ('service-short', r'^SLOT 0 0 .*\n', ''), ('bad-return', 'GATE chain64 1 64 6721', 'GATE chain64 1 64 0'),
            ('bad-time', r'^SLOT 0 0 .*', 'SLOT 0 0 empty 1 0 64 1 nan'), ('wrong-cu', 'gfx942 304', 'gfx942 256'),
        ):
            cases[label] = (gate, measure, sub(service, pattern, new))
        accepted = []
        for label, damaged in cases.items():
            try:
                parse(*damaged)
            except ValueError:
                continue
            accepted.append(label)
        parse(gate, measure, service)
        print('pre-digest reader false accepts', len(accepted), '/', len(cases), accepted)
        require(not strict or not accepted, 'raw reader false accepts remain')


def comparison(snapshot, mag):
    modules = ('codex_graph_evidence', 'codex_graph_schema', 'codex_graph_model', 'codex_graph2', 'codex_graph2_freeze',
               'codex_graph2_probe', 'codex_graph2_identify', 'codex_graph2_archive', 'codex_graph2_common',
               'codex_graph2_score', 'codex_graph2_compare')
    roster = OUT + 'common-roster.csv'
    with reader(snapshot, modules, ('graph/measurements.csv', roster)) as (module, root), \
            patch.object(module, 'ROOT', ROOT / 'polymorphic-tensile'):
        source = introduced(mag, module.FREEZE)
        with patch.object(module, 'PEER', '0' * 40):
            require(module.peer_revision() == source.rev, 'freeze discovery')
        blobs = {}
        git_blob = module.git_blob

        def capture(revision, path):
            require(revision == source.rev, path)
            blobs[path] = git_blob(revision, path)
            return blobs[path]

        with patch.object(module, 'git_blob', side_effect=capture):
            original = module.read_peer(source.rev)
        require(len(original) == 893 and len(blobs) == 10, 'peer control')
        for path in blobs:
            with patch.dict(blobs, {path: blobs[path] + b'\n'}), \
                    patch.object(module, 'git_blob', side_effect=lambda revision, key: blobs[key]):
                try:
                    module.read_peer(source.rev)
                except ValueError as exc:
                    require(str(exc) in ('unpublished peer bytes', 'peer tool drift', 'peer input drift'), path)
                else:
                    raise ValueError(('peer blob not bound', path))
        path = root / roster
        approved = path.read_bytes()
        require(module.digest(approved) == module.ROSTER, 'roster control')
        path.write_bytes(approved + b'\n')
        try:
            next(module.comparisons(source.rev))
        except ValueError as exc:
            require(str(exc) == 'changed comparison roster', 'wrong roster rejection')
        else:
            raise ValueError('mutable roster')
        path.write_bytes(approved)
        require(original == module.read_peer(source.rev), 'peer control drift')
        print('service peer discovery and 893 controls pass; rejected', len(blobs), 'changed blobs and local roster')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--peer', metavar='MAG_REV')
    options = parser.parse_args()
    target = Snapshot(options.revision)
    records, report = publication(target)
    verify(records, report)
    challenge(target, records, options.strict)
    if options.peer:
        comparison(target, Snapshot(options.peer))
