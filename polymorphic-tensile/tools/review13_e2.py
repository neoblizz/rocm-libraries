#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e2.py [--coverage] (masked CPU; read-only)."""

from collections import Counter
import json
import math
from pathlib import Path
from statistics import median, stdev
import subprocess
import sys
from tempfile import TemporaryDirectory

import yaml

from review9_clock import blob, git, require, sha
from review13_receipts import digest, parse


BASE = 'e08c461685e'
PRODUCT = '04ea93860a3'
LIBRARY = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/'
DATA = Path.home() / 'pt-data'
E1C = DATA / 'claude-steer-12/e1c'
E2 = DATA / 'codex-p13-cli/e2/evidence'
PREREG = 'd527b172fe9'
SESSION = 'polymorphic-tensile/sessions/codex-p13-cli/'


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


def gate(rows):
    tracked = git('show', PREREG + ':' + SESSION + 'e2-freeze.json')
    frozen = json.loads(pinned(E2 / 'e2-freeze.json', sha(tracked)))
    for name, checksum in frozen['build'].items():
        pinned(E2 / name, checksum)
    require(frozen['build']['rocm-cmake-source.json'] == frozen['build']['rocm-cmake-copy.json'],
            'dependency drift')
    for name, checksum in frozen['sources'].items():
        path = SESSION + name
        if name.startswith('optgraph/'):
            path = 'projects/hipblaslt/utilities/' + name
        if name == 'ptpool.sh':
            path = 'polymorphic-tensile/orchestration/ptpool.sh'
        require(pinned(E2 / 'bundle' / name, checksum) == git('show', PREREG + ':' + path), name)
    require(pinned(E2 / 'e2_apply.cpp', frozen['build']['e2_apply.cpp']) ==
            git('show', PREREG + ':' + SESSION + 'e2_apply.cpp'), 'consumer source')
    require(not git('diff', '--name-only', PRODUCT, PREREG, '--', 'projects', 'shared'), 'product drift')
    flight = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-preflight.json'))
    library = flight['library_manifest']
    require(frozen['original'] == library['binaries'] and frozen['libraries']['e1c_manifest_sha256']
            == digest(library) and digest(frozen['libraries']) == frozen['library_sha256'], 'host pin')
    artifacts = {Path(path).name: checksum for name in ('apply', 'binaries')
                 for checksum, path in (line.split() for line in (E2 / (name + '.sha256')).read_text().splitlines())}
    require(artifacts.pop('e2_apply.cpp') == frozen['build']['e2_apply.cpp']
            and artifacts == frozen['libraries']['artifacts']['patched'], 'binary manifest')
    anchors = json.loads(pinned(E2 / 'e1b-freeze.json', frozen['witnesses']))['rows']
    pinned(E2 / 'inputs/selection.json', frozen['selection'])
    for pins, row in zip(frozen['rows'], rows, strict=True):
        folder = E2 / 'inputs' / str(row['lane'])
        for name, checksum in pins['inputs'].items():
            pinned(folder / name, checksum)
        prepared = json.loads((folder / 'row.json').read_bytes())
        require(pins['lane'] == row['lane'] and pins['index'] == row['index']
                and pins['solution_uid'] == row['solution_uid'] and pins['bench_argv_sha256'] == digest(row['argv'])
                and pins['key_sha256'] == digest(prepared['key']) and pins['identity_sha256'] == digest(prepared['identity'])
                and pins['installed_files'] in library['objects'].values(), 'frozen row')
        for arm in 'ST':
            expected, = anchors[row['index']]['witness'][arm]['stages']
            require(pins['stages'][arm] == [{field: expected[field] for field in ('image', 'symbol', 'launch')}],
                    'dispatch pins')
    print('prereg', sha(tracked), 'matches private evidence')
    return frozen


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


def restriction(row, bench, anchors):
    folder = E2 / 'inputs' / str(row['lane'])
    selected = json.loads((folder / 'row.json').read_bytes())
    binding = json.loads((folder / 'restriction.json').read_bytes())
    command = row['argv'][0]
    key = full_key(command, bench.KEY_COLUMNS)
    require(selected['key'] == key and selected['argv'] == row['argv'] and selected['index'] == row['index']
            and selected['identity']['solution_uid'] == row['solution_uid']
            and selected['identity']['solution_index'] == int(command[command.index('--solution_index') + 1]),
            'installed key or identity changed')
    source = git('show', PRODUCT + ':' + binding['source'])
    require(sha(source) == binding['source_sha256'], 'wrong source logic')
    restricted = pinned(folder / 'logic.yaml', binding['restricted_sha256'])
    config = yaml.safe_load(restricted)
    solution, = config['Solutions']
    exact, = config['ExactLogic']
    require(exact[0] == [key['m'], key['n'], 1, key['k']] and exact[1][0] == 0
            and solution['SolutionUID'] == row['solution_uid'] and solution['GlobalSplitU'] == 2
            and solution['InternalSupportParams']['SupportUserGSU'], 'wrong restricted key')
    header, solutions = source.split(b'Solutions:\n')
    solutions, tail = solutions.split(b'IndexOrder: [2, 3, 0, 1]\nExactLogic:\n')
    table, footer = tail.split(b'RangeLogic: null\n')
    slot = binding['slot']
    original = b'- SolutionIndex: ' + solutions.split(b'- SolutionIndex: ')[slot + 1].rstrip(b'\n')
    offset = 2 * binding['exact_index']
    entry = b'\n'.join(table.splitlines()[offset:offset + 2])
    require(sha(original) == binding['solution_sha256'] and sha(entry) == binding['exact_sha256']
            and yaml.safe_load(entry)[0][1][0] == slot, 'wrong exact reference')
    proposal = original.replace(b'\n  GlobalSplitU: -1\n', b'\n  GlobalSplitU: 2\n')
    require(original != proposal and sha(proposal) == binding['specialized_sha256'], 'specialization')
    require(restricted == header + b'Solutions:\n' + proposal + b'\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n'
            + entry.replace(f'\n  - [{slot},'.encode(), b'\n  - [0,') + b'\nRangeLogic: null\n' + footer,
            'unapproved input change')
    tiles = math.prod(math.ceil(key[axis] / solution[f'MacroTile{dim}']) for dim, axis in enumerate('mn'))
    require(min(304 // tiles, key['k'] // (3 * solution['DepthU'])) == 2, 'unexpected auto GSU')
    for arm, split in [('S', 2), ('T', 1)]:
        stage, = anchors[row['index']]['witness'][arm]['stages']
        require(stage['launch'] == f'{tiles * split * 256} 1 1 256 1 1 0 0', 'dispatch anchor')
    rank = json.loads((folder / 'rank.json').read_bytes())
    plan = json.loads(pinned(folder / 'plan.json', rank['inputs']['plan']))
    pinned(folder / 'scores.json', rank['inputs']['scores'])
    edit, = [edit for edit in plan['edits'] if edit['id'] == rank['ranking'][0]]
    require(plan['source']['logic_sha256'] == sha(restricted) and edit['id'] == selected['edit_id']
            and (edit['param'], edit['from'], edit['to']) == ('GlobalSplitU', 2, 1)
            and edit['solution_id'] == row['solution_uid'], 'wrong first edit')
    bench.check_case(dict(selected['identity'], key=key), 'gfx942', edit, plan['source'])
    require(bench.bench_argv(edit, key, solution_index=selected['identity']['solution_index']) * 5
            == row['argv'], 'verification command drift')


def stock_coverage(lanes, denied):
    grid = LIBRARY + 'Tensile/Logic/asm_full/aquavanjaram/gfx942'
    admitted = [row for lane in lanes for _, _, row in lane]
    patterns = ['-eSolutionUID: ' + row['solution_uid'] for row in admitted + denied]
    files = subprocess.check_output(['rg', '-lF', *patterns, grid]).decode().splitlines()
    matches = {}
    for path in files:
        source = git('show', PRODUCT + ':' + path)
        solutions, table = source.split(b'\nExactLogic:\n')
        for row in admitted + denied:
            marker = f"\n  SolutionUID: {row['solution_uid']}\n".encode()
            if marker not in solutions:
                continue
            at = solutions.index(marker)
            start = solutions.rindex(b'\n- SolutionIndex: ', 0, at) + 1
            end = solutions.find(b'\n- SolutionIndex: ', at)
            config, = yaml.safe_load(solutions[start:end if end >= 0 else solutions.index(b'\nIndexOrder:')])
            slot = solutions[:start].count(b'\n- SolutionIndex: ')
            command = row['argv'][0]
            dims = [int(command[command.index(flag) + 1]) for flag in ('-m', '-n', '--batch_count', '-k')]
            require(table.count(f'- - {dims}\n  - [{slot},'.encode()) == 1, 'missing exact incumbent')
            require(row['index'] not in matches, 'ambiguous UID')
            require(config['InternalSupportParams']['SupportUserGSU'], 'unsupported override')
            if 'GlobalSplitU' not in config:
                print('omitted GSU, default 1:', row['index'])
            matches[row['index']] = config.get('GlobalSplitU', 1)
    require(len(matches) == len(admitted) + len(denied), 'missing incumbent UID')
    require(len(admitted) == 32 and all(matches[row['index']] == -1 for row in admitted),
            'stock auto coverage changed')
    print('stock splits', Counter(matches.values()), 'row 21', matches[21], 'files', len(files))
    groups = {}
    for row in denied:
        split = matches[row['index']]
        command = row['argv'][1]
        target = int(command[command.index('--splitk') + 1])
        emitted = split > 0 and target == (1 if split > 1 else 2)
        groups.setdefault((split, target, emitted), []).append(row['index'])
    for key, indices in sorted(groups.items()):
        print('FNUZ (split, target, proposed)', key, len(indices), indices)


def selection():
    bench = product_module()
    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    witness = blob(freeze['rows_ref'], 'graph/codex-sweep12p/e1b-freeze.json')
    require(sha(witness) == freeze['freeze_sha256'], 'E1b launch pin')
    anchors = json.loads(witness)['rows']
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    published = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    lanes = [[] for _ in range(8)]
    rejected = []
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
                rejected.append(row)
                continue
            lanes[index % 8].append((excess, index, row))
    print('full-key rejects / accepts:', len(rejected), sum(map(len, lanes)))
    if '--coverage' in sys.argv:
        stock_coverage(lanes, rejected)
    selected = []
    for lane, wins in enumerate(lanes):
        wins.sort(reverse=True)
        require(len(wins) >= 2 and wins[0][0] > wins[1][0], 'no unique maximum')
        excess, index, row = wins[0]
        restriction(row, bench, anchors)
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
    gate(selection())
