#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e2.py (masked CPU; read-only)."""

import json
import math
from pathlib import Path
from statistics import median, stdev
import subprocess
import sys
from tempfile import TemporaryDirectory

from review9_clock import blob, git, require, sha
from review13_receipts import parse


BASE = 'e08c461685e'
PRODUCT = '04ea93860a3'
LIBRARY = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/'
DATA = Path.home() / 'pt-data'
E1C = DATA / 'claude-steer-12/e1c'
E2 = DATA / 'codex-p13-cli/e2/evidence'


def sources():
    owned = {'TuningCacheStore.cpp', 'UserDrivenTuningParser.cpp', 'include/TuningCacheStore.hpp',
             'include/UserDrivenTuningParser.hpp', 'rocblaslt_auxiliary.cpp', 'tensile_host.cpp'}
    paths = git('diff', '--name-only', BASE, PRODUCT, '--', 'projects/hipblaslt/library').decode().splitlines()
    require(set(paths) == {LIBRARY + name for name in owned}, 'unexpected library changes')
    return {name: {rev: sha(git('show', f'{rev}:{name}')) for rev in (BASE, PRODUCT)}
            for name in paths}


def pinned(path, expected):
    raw = path.read_bytes()
    require(sha(raw) == expected, 'digest mismatch: ' + path.name)
    return raw


def build():
    pins = sources()
    for name, revision in [('unmodified', BASE), (BASE, BASE), (PRODUCT, PRODUCT)]:
        lines = (E2 / (name + '.sha256')).read_text().splitlines()
        actual = {path: digest for digest, path in (line.split() for line in lines)}
        require(len(lines) == len(pins) and actual == {path: revs[revision] for path, revs in pins.items()},
                'source manifest ' + name)
    require((E2 / 'library.diff').read_bytes() == git('diff', '--binary', BASE, PRODUCT, '--',
                                                     'projects/hipblaslt/library'), 'library patch')
    for path, hashes in pins.items():
        pinned(E2 / 'patched' / path, hashes[PRODUCT])

    def cache(name):
        entries = {}
        for line in (E2 / name).read_text().splitlines():
            if not line or line.startswith(('#', '//')):
                continue
            key, value = line.split('=', 1)
            key = key.split(':')[0]
            require(key not in entries, 'duplicate cache setting ' + key)
            entries[key] = (value.replace('codex-detaxis/host/', 'codex-p13-cli/e2/')
                            .replace('/build-gfx942', '/build'))
        return entries

    before, after = cache('original-CMakeCache.txt'), cache('CMakeCache.txt')
    revision = git('rev-parse', PRODUCT).decode().strip()
    require(before.pop('CMAKE_MAKE_PROGRAM-ADVANCED') == '1'
            and before.pop('FETCHCONTENT_UPDATES_DISCONNECTED_ROCM-CMAKE') == 'OFF'
            and before.pop('FETCHCONTENT_SOURCE_DIR_ROCM-CMAKE') == ''
            and after.pop('FETCHCONTENT_SOURCE_DIR_ROCM-CMAKE').endswith('/build/_deps/rocm-cmake-src')
            and after.pop('PROJECT_VERSION_TWEAK') == revision and before == after, 'build options')
    require(revision in (E2 / 'hipblaslt-version.h').read_text(), 'generated version stamp')
    pinned(E2 / 'CMakeCache.txt', 'f9a0dca6066ff917e01d482c9c062566fe5d0265343dd050365e19ac26576b78')
    print('six preimages, library patch, six postimages, stamp and', len(after), 'common settings match')


def margin(pairs):
    arms = [[pair[arm] for pair in pairs] for arm in 'ST']
    require(len(pairs) == 5 and all(math.isfinite(us) and us > 0 for arm in arms for us in arm),
            'invalid pair series')
    baseline, edited = map(median, arms)
    dispersion = math.hypot(*(stdev(map(math.log, arm)) for arm in arms))
    gain = -math.log(edited / baseline)
    if 100 * (baseline - edited) > baseline and gain > dispersion:
        return gain - max(-math.log1p(-.01), dispersion)
    return None


def full_key(command, columns, arch='gfx942:sramecc+:xnack-', cus=304):
    def value(name, default=None):
        return command[command.index(name) + 1] if name in command else default

    key = dict.fromkeys(columns, 0)
    for field in ('a_type', 'b_type', 'c_type', 'd_type', 'compute_type', 'transA', 'transB'):
        key[field] = value('--' + field)
    inputs = {'f32_r': 0, 'f16_r': 4, 'bf16_r': 7, 'f8_fnuz_r': 11, 'bf8_fnuz_r': 12}
    hip = {'f32_r': 0, 'f16_r': 2, 'bf16_r': 14, 'f8_fnuz_r': 1000, 'bf8_fnuz_r': 1001}
    rows, cols, depth = (int(value('-' + dim)) for dim in 'mnk')
    batch = int(value('--batch_count'))
    require('--bias_vector' in command and value('--bias_type') == 'f32_r', 'unexpected bias')
    key.update(m=rows, n=cols, k=depth, batch_count=batch, gcnArchName=arch, CUs=cus,
               lda=rows if key['transA'] == 'N' else depth, ldc=rows, ldd=rows,
               ldb=cols if key['transB'] == 'T' else depth, aux_type=hip[key['d_type']],
               compute_input_type_a=inputs[key['a_type']], compute_input_type_b=inputs[key['b_type']],
               uniform_summation_order=int(value('--uniform_summation_order')), epilogue=4, bias_vector=1)
    if batch > 1:
        key.update(stride_a=rows*depth, stride_b=cols*depth, stride_c=rows*cols, stride_d=rows*cols)
    for name in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        key[name] = int(value('--' + name, 0))
    key['scaleA_format'] = key['scaleB_format'] = int(bool(key['scaleA'] or key['scaleB']))
    return key


def product_module():
    package = 'projects/hipblaslt/utilities'
    with TemporaryDirectory(dir=DATA / 'codex-review-13') as temp:
        subprocess.run(['tar', '-xf', '-', '-C', temp], check=True,
                       input=git('archive', PRODUCT, package + '/optgraph'))
        sys.path.insert(0, str(Path(temp) / package))
        try:
            from optgraph import bench
            require(Path(bench.__file__).is_relative_to(temp), 'unexpected verifier import')
            return bench
        finally:
            sys.path.pop(0)


def selection():
    bench = product_module()
    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    witness = blob(freeze['rows_ref'], 'graph/codex-sweep12p/e1b-freeze.json')
    require(sha(witness) == freeze['freeze_sha256'], 'E1b launch pin')
    anchors = json.loads(witness)['rows']
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    published = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    lanes = [[] for _ in range(8)]
    rejected = 0
    require(len(set(roster['order'])) == len(roster['order']) == published['rows'] == 272, 'roster')
    for index, identifier in enumerate(roster['order']):
        key = f'{index:03}'
        pins = published['per_row'][key]
        case = roster['cases'][identifier]
        row = json.loads(pinned(E1C / 'run/records' / (key + '.json'), pins['record_sha256']))
        receipt = json.loads(pinned(E1C / 'run/slots' / (identifier + '.json'), pins['receipt_sha256']))
        require(not row['pending'] and not receipt['pending'] and not receipt['failure']
                and row['slots'] == receipt['slots'] and row['edit_id'] == identifier
                and row['lane'] == case['lane'] == index % 8 and row['index'] == case['index'] == index
                and row['bitwise_ok'] is None and row['decision'] != 'error', 'D37 record ' + key)
        times = []
        for slot, arm in enumerate('ST' * 5):
            raw = pinned(E1C / 'run/slots' / key / f'{slot}-{arm}.log', pins['logs_sha256'][slot])
            times.append(parse(raw, case['argv'][slot], case['solution_uid'], case['stage_digests'][arm]))
        pairs = [dict(S=base, T=edit) for base, edit in zip(times[::2], times[1::2], strict=True)]
        require(times == receipt['samples'] and pairs == row['pairs_us'], 'D37 samples ' + key)
        excess = margin(pairs)
        if excess is not None:
            key_fields = full_key(case['argv'][0], bench.KEY_COLUMNS)
            problem = {axis: key_fields[axis] for axis in 'mnk'}
            problem['batch'] = key_fields['batch_count']
            try:
                bench.check_key(key_fields, 'gfx942', {'problem': problem})
            except bench.SchemaError as exc:
                require(str(exc) == 'unsupported precision' and key_fields['d_type'].endswith('_fnuz_r'),
                        'unexpected key rejection')
                rejected += 1
                continue
            lanes[index % 8].append((excess, index, row))
    print('full-key rejects / accepts:', rejected, sum(map(len, lanes)))
    selected = []
    for lane, wins in enumerate(lanes):
        wins.sort(reverse=True)
        require(len(wins) >= 2 and wins[0][0] > wins[1][0], 'no unique maximum')
        excess, index, row = wins[0]
        stages = row['stage_digests']
        launches = []
        for arm in 'ST':
            arm_stages = anchors[index]['witness'][arm]['stages']
            require([stage['symbol'] for stage in arm_stages] == stages[arm], 'stage pin')
            launches.append([stage['launch'] for stage in arm_stages])
        require(launches[0] != launches[1], 'unidentifiable override')
        command = row['argv'][1]
        print(lane, len(wins), index, f'{excess:.9f}', command[command.index('--d_type') + 1],
              command[command.index('--splitk') + 1], stages['S'] == stages['T'],
              *(arm[0].split()[0] for arm in launches))
        selected.append(row)
    return selected


if __name__ == '__main__':
    build()
    print('lane wins index margin output target same-symbol S-X T-X')
    selection()
