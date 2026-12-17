#!/usr/bin/env python3
"""Usage: codex_review_cap_trials4.py MAG_REV [--raw [DIR]] — M4 slots, packet probes and column trial receipts."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import math
from pathlib import Path
import re
import subprocess

from codex_review_cap4 import ARGS, FREEZE, LIBRARY, PIN, ROLES, SLOTS, check, commit_time
from codex_review_cross4 import read
from codex_review_graphrows import exact
from codex_review_id4 import timeline
from codex_review_library import encoded
from codex_review_mag import digest
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_tierraw import TIMING, sample


RESULT = '78550a77c99'
GATE_COPIES = '1e7eb3bac05'
SCOPE = '65a93e8692b'
GATE_FOLDER = 'data/graph_mag2_m4_gate'
AB = 'data/graph_mag2_m4_ab_gfx1201.csv'
KERNELS = 'data/graph_mag2_m4_ab_kernels_gfx1201.csv'
MANIFEST = 'data/graph_mag2_m4_raw_manifest.txt'
CELLS = 'data/graph_mag2_m4_cells_gfx1201.csv'
GATES = 'data/graph_mag2_m4_gate_gfx1201.csv'
SCORE = 'graph/eval/graph-mag2-m4-score.json'
RECORD = 'graph/edits/graph-mag2-m4-cap.json'
RAW = Path.home() / 'pt-data/graph-mag-2/m4/out'
FILES = {AB: 'uso_col_parity_ab.csv', KERNELS: 'uso_col_parity_ab.kernels.csv', ARGS: 'uso_col_parity_args.csv'}
GATE_ARMS = ('OFF', 'COL', 'E1')


def provenance(target, roster, raw):
    source = published('graph-mag-2', RESULT)
    paths = (AB, KERNELS, MANIFEST, CELLS, GATES, SCORE, RECORD)
    timeline(source, ((RESULT, paths),), start=FREEZE)
    require(ancestor(source.rev, target.rev), 'result ancestry')
    require(all(target.text(path) == source.text(path) for path in paths if path not in (SCORE, RECORD)), 'amended reduction')
    if ancestor(SCOPE, target.rev):
        update = published('graph-mag-2', SCOPE)
        require(target.text(RECORD) == update.text(RECORD), 'later record drift')
        record = read(update, RECORD)
        scope = record.pop('evidence_scope')
        require('one-sided' in scope and '512 equal column hashes' in scope and '2^-10' in scope and
                record == read(source, RECORD), 'record amendment exceeds scope')
    else:
        require(target.text(RECORD) == source.text(RECORD), 'record drift')
    if ancestor(GATE_COPIES, target.rev):
        amended = read(target, SCORE)
        require(amended.pop('full_coverage') == dict(all_repeats_complete=True, uid=366143595390346780) and
                set(amended.pop('caveats')) == {'predictions_inside_floor', 'C4', 'C5', 'state'} and
                amended == read(source, SCORE), 'score amendment exceeds metadata')
    else:
        require(target.text(SCORE) == source.text(SCORE), 'score drift')
    expected = set(FILES.values()) | {'uso_col_parity_ab.attempts', 'uso_col_parity_ab.raw.log',
                                       'uso_col_parity_args.raw.log'}
    expected.update(f'gate/gate_col_{name}_{arm}.txt{ext}' for name in roster for arm in GATE_ARMS for ext in ('', '.err'))
    manifest = {}
    for line in target.text(MANIFEST).splitlines():
        if line.startswith('#'):
            continue
        checksum, path = line.split('  ')
        require(path in expected and path not in manifest and re.fullmatch('[a-f0-9]{64}', checksum), 'manifest')
        manifest[path] = checksum
    require(set(manifest) == expected and all(digest(target, path) == manifest[name] for path, name in FILES.items()),
            'missing or mismatched raw extracts')
    if ancestor(GATE_COPIES, target.rev):
        copies = {GATE_FOLDER + '/' + name[5:]: value for name, value in manifest.items() if name.startswith('gate/')}
        require(len(copies) == 18 and all(digest(target, path) == value for path, value in copies.items()),
                'committed gate copies drifted')
        timeline(target, ((GATE_COPIES, tuple(copies)),), start=RESULT)
    if not raw:
        return
    for name, checksum in manifest.items():
        require(sha256((raw / name).read_bytes()).hexdigest() == checksum, 'raw digest mismatch')
    times = [raw / name for name in manifest if 'args' not in name]
    stamps = subprocess.check_output(['stat', '-c', '%W', *times], text=True).splitlines()
    first = min(map(int, stamps))
    stamp = commit_time(FREEZE)
    require(len(stamps) == len(times) and stamp.timestamp() < first <= commit_time(RESULT).timestamp(), 'creation order')
    print('manifest', len(expected), 'raw hashes; archive birth seconds (not an embedded launch time)',
          datetime.fromtimestamp(first, tz=stamp.tzinfo).isoformat(), 'after freeze s', int(first - stamp.timestamp()))


def gate_files(target, roster, symbol, raw):
    gate = keyed(target.csv(GATES).values(), 'cell', 'arm')
    require(set(gate) == {(name, arm) for name in roster for arm in GATE_ARMS}, 'incomplete gates')
    for (name, arm), row in gate.items():
        shape = roster[name]
        uniform = int(arm != 'OFF')
        distinct, first = (1, -1) if uniform else (2, 256)
        uso, library = uniform * 2, 'merged' if arm == 'COL' else 'e1'
        exact(row, uso=uso, ran=1, uniform=uniform, nonuniform=1-uniform, refused=0, algo_lines=3,
              distinct_max=distinct, first_diffs=first, nonfinite_max=0, kernel_ok=1, passes=uniform)
        require(re.fullmatch('[0-9a-f]{16}', row['hashes']), 'output digest')
        if raw or ancestor(GATE_COPIES, target.rev):
            filename = f'gate_col_{name}_{arm}.txt'
            text = (raw / 'gate' / filename).read_text() if raw else target.text(GATE_FOLDER + '/' + filename)
            header = f'# cell={name} arm={arm} lib={library} uso={uso} si={PIN}'
            pair = [f'NONFINITE {PIN} 0', f'ALGO {PIN} {distinct} of 512 first_diff={first} hash={row["hashes"]} name={symbol}']
            summary = (f'SUMMARY mode=col dtype=f16/f16/f16 layout=TN uso={uso} fill=wide M={shape["N_out"]} '
                       f'K={shape["K"]} N=512 ran=1 uniform={uniform} nonuniform={1-uniform} refused=0 alpha=0.0009765625')
            require(text.splitlines() == [header, *pair, *pair, *pair, summary], (name, arm, 'gate raw'))
    require(all(gate[name, 'COL']['hashes'] != gate[name, 'E1']['hashes'] for name in roster), 'C/F hash contrast')
    print('gate files', len(gate), 'C+F 6/6, A 0/3 first diff 256; distinct C/F hashes in all three cells')
    return gate


def slot_table(target, roster, record):
    times, actions = [keyed(target.csv(path).values(), 'cell', 'rep', 'slot_pos') for path in (AB, KERNELS)]
    keys = [(cell, str(rep), str(pos)) for cell in roster for rep in range(1, 5) for pos in range(8)]
    require(list(times) == list(actions) == keys, 'incorrect or missing slot')
    for key, row in times.items():
        name, _, pos = key
        expected = dict(arm=ROLES[int(pos)], slot=SLOTS[int(pos)])
        exact(row, **expected, **{field: value for field, value in roster[name].items() if field != 'name'})
        exact(actions[key], **expected, solution_index=PIN, uid=encoded(record['solutionUid']), kernel=record['kernelName'])
        mean, low, cv = (float(row[field]) for field in ('mean_us', 'min_us', 'cv'))
        require(0 < low <= mean and 0 <= cv and all(map(math.isfinite, (mean, low, cv))) and
                row['status'] in ('converged', 'stable', 'noisy'), 'invalid timing')
    print('slot status', dict(Counter(row['status'] for row in times.values())), 'max CV',
          max(float(row['cv']) for row in times.values()))
    return times


def calls(text, timing):
    starts = [match.start() for match in re.finditer(r'^hipBLASLt version:', text, re.M)]
    require(len(starts) == (96 if timing else 12), 'launch count')
    starts.append(len(text))
    for first, last in zip(starts, starts[1:]):
        body = text[first:last]
        require(body.startswith('hipBLASLt version: 100501\nhipBLASLt git version: b8d9dffca67\n'), 'bench build')
        require(body.count(TIMING) == int(timing), 'timing budget')
        header, data = re.findall(r'^\[0\]:(.+)\n    (T,N,.*)$', body, re.M)[0]
        require(body.count('[0]:') == 1 and len(header.split(',')) == len(set(header.split(','))), 'bench result')
        yield body, dict(zip(header.split(','), data.split(','), strict=True))


def identity(raw, values, shape, record):
    rows, cols, depth = [int(shape[key]) for key in ('N_out', 'tokens', 'K')]
    exact(values, transA='T', transB='N', grouped_gemm=0, batch_count=1, m=rows, n=cols, k=depth, alpha=1, beta=0,
          lda=depth, ldb=depth, ldc=rows, ldd=rows, stride_a=rows*depth, stride_b=cols*depth, stride_c=rows*cols,
          stride_d=rows*cols, a_type='f16_r', b_type='f16_r', c_type='f16_r', d_type='f16_r', compute_type='f32_r',
          rotating_buffer=0, flush=0, use_gpu_timer=0, activation_type='none', bias_vector=0, amaxD=0,
          scaleA=0, scaleB=0, scaleC=0, scaleD=0, swizzle_a=0, swizzle_b=0)
    for key, expected in [('Solution index', str(PIN)), ('Solution UID', encoded(record['solutionUid'])),
                          ('Solution name', record['name']), ('kernel name', record['kernelName'])]:
        require(re.findall(r'^    --' + key + r': +(\S+)$', raw, re.M) == [expected], 'raw ' + key)


def replay(target, raw, roster, times, record):
    plan = [f'{cell},{rep}' for cell in roster for rep in range(1, 5)]
    require((raw / 'uso_col_parity_ab.attempts').read_text().splitlines() == plan, 'attempts')
    timing = (raw / 'uso_col_parity_ab.raw.log').read_text()
    positions = re.findall(r'^cell (cap\d+x\d+x\d+) rep=(\d+)$', timing, re.M)
    require([','.join(pair) for pair in positions] == plan, 'rep order')
    blocks = re.split(r'^cell cap\d+x\d+x\d+ rep=\d+$', timing, flags=re.M)[1:]
    require(all(block.count('hipBLASLt version:') == 8 for block in blocks), 'slot frames')
    for (body, values), row in zip(calls(timing, True), times.values(), strict=True):
        identity(body, values, roster[row['cell']], record)
        exact(row, **{key: values[key] for key in ('mean_us', 'min_us', 'cv', 'status')})
        sample(values, row['arm'])
    probes = (raw / 'uso_col_parity_args.raw.log').read_text()
    packets = keyed(target.csv(ARGS).values(), 'cell', 'arm')
    require(re.findall(r'^=== (cap\d+x\d+x\d+) si=10555 (\w+) ===$', probes, re.M) == list(packets), 'probe order')
    for (body, values), ((name, arm), args) in zip(calls(probes, False), packets.items(), strict=True):
        identity(body, values, roster[name], record)
        words = re.findall(r'^\[4\.\.7\] internalArgs: ([\da-f ]+) \((\d+)\)$', body, re.M)
        require(len(words) == 3 and all(int.from_bytes(bytes.fromhex(blob), 'little') == int(word) ==
                                      int(args['internalArg0'], 16) for blob, word in words), (name, arm, 'args'))
    print('raw: 96 slot tables, 12 launch probes × 3 word copies, geometry, UID, index, symbol and adaptive units')


def audit(target, raw, library=LIBRARY):
    roster, forecast, record = check(target, library)
    provenance(target, roster, raw)
    gates = gate_files(target, roster, record['kernelName'], raw)
    times = slot_table(target, roster, record)
    if raw:
        replay(target, raw, roster, times, record)
    return roster, forecast, record, times, gates


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--raw', nargs='?', const=RAW, type=Path)
    parser.add_argument('--library', type=Path, default=LIBRARY)
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), options.raw, options.library)
