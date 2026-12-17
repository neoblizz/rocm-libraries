#!/usr/bin/env python3
"""Usage: codex_review_id4.py MECH_REV — independent reduction of three pinned identification contrasts."""

import argparse
from hashlib import sha256
import json
import math
import re
from statistics import median, stdev

from codex_review_local4 import COLS, DEPTH, ELEMENTS, HELPER, ROWS, SOURCE, SYMBOL, UID, exact_digest
from codex_review_mag import digest
from codex_review_pub4 import BASE, PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_remote4 import DIRECTORY, GATE, TIMED, packed, pins
from codex_review_schedule4 import FREEZE, PROGRAM


ASSEMBLY = '9cd45c510fd'
ESTIMATOR = '5a9b7b014eb'
RESULT = '4aa82dc0135'
STAGES = (
    (FREEZE, ('tools/codex_mech.py',)),
    (ASSEMBLY, ('graph/edits/codex-mech-prior.json', DIRECTORY + 'assembly.json')),
    (ESTIMATOR, (DIRECTORY + 'gate.txt', DIRECTORY + GATE, 'tools/codex_mech_id.py')),
    (RESULT, (DIRECTORY + 'measure.txt', DIRECTORY + TIMED, DIRECTORY + 'id.json',
              'graph/edits/codex-mech-identification.json')),
)
NAMES = ('0025038ed9871fab6ad5d2ec1d895611bde41a364c6f1832438425d74ade8dd9',
         'fb202854847996714d366e383550f73b2bc97218b906f2c973bbffc0cadbc9aa')
IDS = ('0uR2vufj0wCw', '0ubQaPmjDYJQ')
FIELDS = ('transA,transB,grouped_gemm,batch_count,m,n,k,alpha,lda,stride_a,beta,ldb,stride_b,'
          'ldc,stride_c,ldd,stride_d,a_type,b_type,c_type,d_type,compute_type,scaleA,scaleB,scaleC,'
          'scaleD,amaxD,swizzle_a,swizzle_b,activation_type,bias_vector,bias_type,aux_type,'
          'rotating_buffer,flush,use_gpu_timer,hipblaslt-Gflops,hipblaslt-GB/s,us')


def timeline(snapshot, stages, start=BASE):
    previous = git('rev-parse', start).decode().strip()
    commits = []
    for expected, paths in stages:
        revision = git('rev-parse', expected).decode().strip()
        require(previous != revision and ancestor(previous, revision) and ancestor(revision, snapshot.rev),
                ('not strictly ordered', previous, revision))
        for path in paths:
            history = git('log', '--full-history', '-m', '--no-renames', '--format=%H', '--name-status',
                          f'{start}..{snapshot.rev}', '--', PREFIX + path).decode().splitlines()
            require([line for line in history if line] == [revision, 'A\t' + PREFIX + path],
                    ('missing, modified or reordered', path))
        commits.append(revision[:11])
        previous = revision
    print('strict, unchanged', ' -> '.join(commits))


def near(actual, expected, field='result'):
    if isinstance(expected, dict):
        for key in expected:
            near(actual[key], expected[key], field + '.' + key)
    elif isinstance(expected, (tuple, list)):
        for left, right in zip(actual, expected, strict=True):
            near(left, right, field)
    elif isinstance(expected, float):
        require(type(actual) in (float, int) and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-11),
                (field, actual, expected))
    else:
        require(type(actual) is type(expected) and actual == expected, field)


def ordered(block):
    return (1, 0, 0, 1) if block % 2 else (0, 1, 1, 0)


def empty():
    return [[[], []] for _ in range(7)]


def rdna(snapshot):
    gate, timed = (snapshot.text(DIRECTORY + name).splitlines() for name in ('gate.txt', 'measure.txt'))
    require(len(gate) == 28 and len(timed) == 56 and gate[:26] == timed[:26] and gate[0] == 'SOURCE ' + SOURCE,
            'mixed build or gates')
    require(gate[-2:] == ['END R 6 0 6 6', 'IDLE dxg 0'] and timed[-2:] == ['END R 734 0 734 734', 'IDLE dxg 0'],
            'wrong call totals')
    for arm in range(2):
        parts = arm + 1
        expected = f'BIND R {arm} {ROWS} {COLS} {DEPTH} 10424 {UID} {SYMBOL} {parts} {parts} {parts * 16}'
        require(gate[12 + arm] == expected + (f' {8 * ELEMENTS} {HELPER}' if arm else ' 0 direct'), 'wrong binding')
    checks = {}
    for line in gate[14:26]:
        tag, cell, arm, axis, trial, count, errors, signature = line.split(' ')
        require((tag, cell, errors) == ('GATE', 'R', '0') and int(count) == ELEMENTS
                and re.fullmatch('[a-f0-9]{64}', signature), 'bad check')
        checks[arm, axis, trial] = signature
    for arm in ('0', '1'):
        for axis in ('exact', 'rows', 'cols'):
            require(checks[arm, axis, '0'] == checks[arm, axis, '1'], 'prefill mismatch')
        require(checks[arm, 'exact', '0'] == exact_digest(ROWS, DEPTH), 'nonmatching exact reference')
    require(len(set(checks.values())) == 5, 'expected different axis hashes across arms, not between prefills')
    series = empty()
    calls = [6, 6]
    for number, line in enumerate(timed[26:54]):
        block, pos = divmod(number, 4)
        arm = ordered(block)[pos]
        calls[arm] += 52
        prefix, elapsed = line.rsplit(' ', 1)
        require(prefix == f'SLOT R {block} {pos} {arm} 48 {calls[arm]} {arm * calls[arm]}', 'misordered run')
        require(re.fullmatch(r'\d+\.\d{9}', elapsed), 'bad event precision')
        series[block][arm].append(float(elapsed))
    return series


def sequence(validation):
    if validation:
        for cell in 'WS':
            for arm in (0, 1):
                yield cell, arm, -1, -1
    else:
        for block in range(7):
            for cell in ('SW' if block % 2 else 'WS'):
                for pos, arm in enumerate(ordered(block)):
                    yield cell, arm, block, pos


def client(record, cell, validation):
    width = 19456 if cell == 'W' else 9728
    lines = record['stdout'].splitlines()
    size = 161 if cell == 'W' else 80
    blocks = '1 (Capped to max iters: 1)' if validation else ('4' if cell == 'W' else '7')
    require(len(lines) == 15 and ' gfx942:' in lines[3] and lines[8] == 'Is supported 1 / Total solutions: 1'
            and lines[7] == f'Rotating buffer 512 MiB. Needed Size: {size} MiB. Needed block count: {blocks}',
            'client inventory or rotation')
    heading = FIELDS + (',CPU-Gflops,CPU-us,norm_error,atol,rtol' if validation else '')
    require(lines[9] == '[0]:' + heading, 'unexpected schema')
    values = lines[10].strip().split(',')
    fields = dict(zip(heading.split(','), values, strict=True))
    expected = (f'N,T,0,1,16,{width},4352,1,16,69632,0,{width},{4352*width},16,{16*width},16,{16*width},'
                'f8_fnuz_r,f16_r,f8_fnuz_r,f8_fnuz_r,f32_r,0,0,0,0,0,0,0,none,0,f8_fnuz_r,f8_fnuz_r,512,0,0')
    require(values[:heading.split(',').index('hipblaslt-Gflops')] == expected.split(','),
            'unexpected problem or epilogue')
    for prefix in (['hipblaslt-', 'CPU-'] if validation else ['hipblaslt-']):
        elapsed = float(fields['CPU-us' if prefix == 'CPU-' else 'us'])
        work = elapsed * 1e3 * float(fields[prefix + 'Gflops'])
        require(0 < elapsed < math.inf and math.isclose(work, 2 * 16 * width * 4352, rel_tol=2e-5), 'bad units')
    if validation:
        require(0 <= float(fields['norm_error']) < .01 and all(0 < float(fields[key]) <= .1
                for key in ('atol', 'rtol')), 'validation failure')
    return float(fields['us'])


def cdna(snapshot):
    assembly = json.loads(snapshot.text(DIRECTORY + 'assembly.json'))
    series = {cell: empty() for cell in 'WS'}
    gate = None
    for validation, file in [(True, GATE), (False, TIMED)]:
        raw = snapshot.text(DIRECTORY + file).encode('ascii')
        rows = [json.loads(line) for line in raw.splitlines()]
        require(packed(rows) == raw, 'duplicate keys or wrong encoding')
        header, *records, footer = rows
        context = header['context']
        require(context['gpu'] == 'gfx942' and type(context['cu']) is int and context['cu'] == 304
                and assembly['bundle_sha256'] in context['files'].values() and footer['complete'] is True,
                'incomplete or wrong library')
        if validation:
            gate = header | {'gate': sha256(raw).hexdigest()}
            require(header['gate'] is None, 'gate chaining')
        else:
            require(header == gate, 'mismatched binary, gate or initial readings')
        for slot, record in zip(sequence(validation), records, strict=True):
            cell, arm, block, pos = slot
            require(record['slot'] == [cell, ('inc', 'sk3')[arm], block, pos] and record['rc'] == 0, 'bad slot')
            trace = record['trace']
            width = 19456 if cell == 'W' else 9728
            tiles = width // 64
            grid = 304 if arm else tiles
            tail = [272, tiles * 272 // grid, grid, tiles, 1, 1] if arm else [0] * 6
            expected = [204 + 40 * arm, grid, 1, 0x23200001 - arm, grid, 16, width, 1, 4352, *tail]
            near(trace, dict(packet=expected, calls=2 if validation else 544, runtime=70226015, driver=70226015))
            lines = record['stdout'].splitlines()[-4:]
            index, uid, name, symbol = (line.split(':', 1)[1].strip() for line in lines)
            require(index == str(32 + arm) and uid == IDS[arm] and sha256(name.encode()).hexdigest() == NAMES[arm]
                    and trace['symbol'] == symbol and sha256(symbol.encode()).hexdigest() == assembly['symbol_sha256'][arm],
                    'incorrect scoped launch identity')
            elapsed = client(record, cell, validation)
            if not validation:
                series[cell][block][arm].append(elapsed)
    return series


def contrast(series):
    require(len(series) == 7 and all(len(pair) == 2 and all(len(slots) == 2 and all(
            type(value) in (int, float) and 0 < value < math.inf for value in slots) for slots in pair)
            for pair in series), 'incomplete block')
    blocks = [[sum(slots) / 2 for slots in pair] for pair in series]
    ratios = [edit / base for base, edit in blocks]
    abs_null, rel_null = [], []
    for arm in (0, 1):
        gaps = [abs(pair[arm][0] - pair[arm][1]) for pair in series]
        abs_null.append(median(gaps))
        rel_null.append(median(gap / pair[arm] for gap, pair in zip(gaps, blocks, strict=True)))
    return dict(blocks=blocks, base_edit_us=[median(values) for values in zip(*blocks, strict=True)],
                arm_sd_us=[stdev(values) for values in zip(*blocks, strict=True)],
                null_us=max(abs_null), null_pct=100 * max(rel_null), null_ok=max(rel_null) <= .05,
                delta_pct=100 * (median(ratios) - 1), sd_pct=100 * stdev(ratios))


def controls(cell, series, summary):
    near(contrast([[slots[::-1] for slots in pair] for pair in series]), summary)
    scaled = contrast([[[2 * value for value in slots] for slots in pair] for pair in series])
    near(scaled, {key: summary[key] for key in ('delta_pct', 'sd_pct', 'null_pct')} |
         {'null_us': summary['null_us'] * 2})
    differences = [100 * (after / before - 1) for before, after in summary['blocks']]
    leave = [median(differences[:index] + differences[index + 1:]) for index in range(7)]
    print(cell, 'delta %.6f SD %.6f null %.6f %% %.6f us' % tuple(summary[field] for field in
          ('delta_pct', 'sd_pct', 'null_pct', 'null_us')), 'ABBA %.6f BAAB %.6f leave [%.6f,%.6f]' %
          (median(differences[::2]), median(differences[1::2]), min(leave), max(leave)))


def review(snapshot):
    timeline(snapshot, STAGES)
    require(digest(snapshot, 'tools/codex_mech.py') == PROGRAM, 'model changed')
    expected = pins(published('codex-mech', RESULT))
    require(pins(snapshot) == expected and all(digest(snapshot, DIRECTORY + name) == check
            for name, check in expected.items()), 'bad raw pins')
    series = {'R': rdna(snapshot), **cdna(snapshot)}
    reduced = {cell: contrast(data) for cell, data in series.items()}
    published_id = json.loads(snapshot.text(DIRECTORY + 'id.json'))
    near(published_id, dict(evidence=expected, model_commit=FREEZE, contrasts=reduced))
    for cell, data in series.items():
        controls(cell, data, reduced[cell])
    return reduced


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    review(published('codex-mech', parser.parse_args().revision))
