#!/usr/bin/env python3
"""Usage: codex_review_mag_raw.py REV [--raw DIR] [--release DIR] [--first | --compare] [--regenerate]

Replay the two timing processes from independent launch and library checks. The
--first mode tests a complete first pass only, never derives retained cells.
"""

import argparse
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from hashlib import sha256
from importlib import import_module
from io import StringIO
import math
from pathlib import Path
import re
from statistics import mean, median
from types import SimpleNamespace

from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_mag import DESIGN, FREEZE, PROBES, by_id, digest, dimensions
from codex_review_mag_guard import CELL, RAW, TOOLS, faults, reader
from codex_review_queue import require
from codex_review_r2pins import metadata


AMEND = 'data/graph_mag_idset_amendments.csv'
RESULT = 'data/graph_mag_id_cells_gfx1201.csv'
BLIND = 'graph/eval/graph-mag-id-blind.json'
ARCHIVE_HASH = '5771fd581a30d22a00225ee1f3742d867a6d3831231cae7eb74ab512f8405a39'
FIRST_HASH = '958c5982b60139d7c125ff0d1833e72b64683d7b942e641c1f4cb9f724ec4f9f'
OUTPUTS = {RESULT: 'cd8db31749c87407a27c22bada710b1365cd6c6a50a2fc3a80173305e05b5fde',
           BLIND: 'b0dcde2a83575e8a946d1da6a0c9436452e26c1394d88e6ecd03eb0979756b62'}
EXCLUDED = {f'id-f16-3072x{width}x8192' for width in (16, 128, 224, 448)}
TYPES = {'Half': 'f16', 'BFloat16': 'bf16', 'Float8': 'f8', 'BFloat8': 'bf8', 'Float': 'f32'}
ORDER = ('OFF', 'ON', 'POL', 'NUL', 'NUL', 'POL', 'ON', 'OFF')
WARN = re.compile(r'Warning: Resource leak detected by SharedSignalPool, [1-9]\d* Signals leaked\.')
PROVENANCE = 'PROV harness=9c81300f3fbdfb3e hipblaslt=f6710f9044e502b8 tlhost=83b9879ee66a53d8 devlib=e7b7c0a19a3442b1'
INPUTS = {DESIGN: 'db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec',
          PROBES: '5afe98bb640fe6cc5935a24f762e521641600b5f9b5c868d124fc9f40d99c423',
          FREEZE: 'd6ae55fd911618444ca7abc812b4f2077fbebf5a857c8dc6f2f61d9f3abc6c2b',
          AMEND: '3d63734870fb2ac89497bbae51de754bfcb01c2c94d207d359ad84d7c4cded6e'}


def inputs(snapshot):
    require(all(digest(snapshot, path) == expected for path, expected in INPUTS.items()), 'frozen input drift')
    design, probes = (by_id(snapshot.csv(path).values()) for path in (DESIGN, PROBES))
    removed = snapshot.csv(AMEND).values()
    require(len(removed) == 4 and {row['cell_id'] for row in removed if row['amendment'] == 'A1'} == EXCLUDED,
            'unregistered or missing exclusion')
    require(design.keys() == probes.keys() and EXCLUDED < design.keys(), 'ID frame')
    return design, probes


def provenance(raw, release):
    return deployment(release, raw.parent / 'uso_timing_harness', PROVENANCE)


def deployment(release, executable, expected):
    def fingerprint(path):
        return sha256(path.read_bytes()).hexdigest()

    directory = release / 'Tensile/library'
    aggregate = sha256()
    for path in sorted(directory.rglob('*'), key=lambda item: item.as_posix()):
        if path.is_file() and not path.is_symlink():
            aggregate.update(f'{fingerprint(path)}  ./{path.relative_to(directory)}\n'.encode())
    files = [executable]
    for library in ('libhipblaslt.so', 'libtensilelite-host.so'):
        path, = release.rglob(library)
        files.append(path)
    hashes = [fingerprint(path)[:16] for path in files] + [aggregate.hexdigest()[:16]]
    require(hashes == re.findall('=([0-9a-f]{16})', expected), 'local deployment drift')
    return directory / 'gfx1201'


def identities(root, descriptors, probes):
    selected = metadata(root, {int(probe['pin']) for probe in probes.values()})
    require(len(selected) == len({item['solutionUid'] for item in selected.values()}) == 39, 'UID collision')
    pins, splits = {}, Counter()
    for key, row in descriptors.items():
        probe = probes[key]
        actual = selected[int(probe['pin'])]
        require(actual['solutionUid'] > 0, 'blank UID')
        state, problem = actual['sizeMapping'], actual['problemType']
        require(problem['transA'] and not problem['transB'] and state['globalSplitU'] in (-1, 1), key)
        exact(row, **{operand + '_type': TYPES[problem[operand + 'Type']] for operand in 'abd'})
        exact(probe, pin=actual['index'], heur_off=actual['index'], heur_on=actual['index'], kernel=actual['kernelName'],
              gsu=1, iarg_low16_OFF=1, MT0=state['macroTile'][0], MT1=state['macroTile'][1], DU=state['depthU'],
              PGR=state['PrefetchGlobalRead'], su_OFF=state['staggerU'], shift_OFF=state['staggerStrideShift'],
              map_OFF=state['staggerUMapping'], occupancy=state['CUOccupancy'], wgm=state['workGroupMapping'])
        height, width, _ = dimensions(row, 'MNK')
        exact(probe, grid=math.ceil(height / int(probe['MT0'])) * math.ceil(width / int(probe['MT1'])))
        require(state['ExpertSchedulingMode'] in (0, 2), 'unexpected packet variant')
        pins[key] = (actual['solutionUid'], math.prod(state['workGroup']), state['ExpertSchedulingMode'])
        splits[state['globalSplitU']] += 1
    print('compiled UID/index/name/shape checks', len(pins), 'distinct', len(selected), 'stored GSU', dict(splits))
    return pins


def match(text, pattern, label):
    found = re.fullmatch(pattern, text)
    require(found is not None, label)
    return found.groups()


def packet(lines, row, pin, identity, mode):
    _, threads, scheduling = identity
    height, width, depth = dimensions(row, 'MNK')
    mapping, stagger, shift = (int(pin[name + ('_ON' if mode else '_OFF')]) for name in ('map', 'su', 'shift'))
    wgm, grid = int(pin['wgm']), int(pin['grid'])
    expected = [f"OCCUPANCY: {pin['occupancy']}", f'WGM: {wgm}, WGMXCC: 1, WGMXCCCHUNK: 0, WGMXCCSPLITK: 0',
                f'StaggerUMapping: {mapping}, StaggerU: {stagger}, StaggerUStrideShift: {shift}',
                'PureGemmArgBit: 0 (capability 0)', 'Kernel ' + pin['kernel'],
                f' l({threads}, 1, 1) x g({grid}, 1, 1) = ({threads * grid}, 1, 1)']
    require([next(lines) for _ in expected] == expected, (row['cell_id'], mode, 'geometry'))
    word = 1 | (stagger << 16) | (shift << 24) | (mapping << 29)
    values = dict(gemm_count=1, internalArgs=word, internalArgs1=0x08010000 | wgm, numWorkGroups=grid,
                  size_0=height, size_1=width, size_2=1, size_3=depth, a=None, b=None,
                  strideA1=depth, strideA2=0, strideB1=depth, strideB2=0, alpha=0x3a800000, beta=0,
                  d=None, c=None, strideD1=height, strideD2=0, strideC1=height, strideC2=0)
    optional = ['ESMRuntimeSupported'] if scheduling == 2 else []
    rest = ('scaleA scaleB scaleC scaleD scaleAlphaVec bias bias_type strideBias activation_0 activation_1 '
            'activationType batchOffsetD batchOffsetC batchOffsetA batchOffsetB').split()
    values.update(dict.fromkeys(optional + rest, 0))
    offset, pointers = 0, {}
    for name, expected in values.items():
        size = 8 if name in ('a', 'b', 'c', 'd', 'bias') or name.startswith(('scale', 'batchOffset')) else 4
        line = next(lines)
        prefix = f'[{offset}..{offset + size - 1}] {name}: '
        require(line.startswith(prefix), (row['cell_id'], mode, name, 'packet schema'))
        raw, printed = match(line[len(prefix):], rf'((?:[0-9a-f]{{2}} ){{{size}}})\((\S+)\)', name)
        packed = int.from_bytes(bytes.fromhex(raw), 'little')
        if expected is None:
            require(packed and printed == hex(packed), name)
            pointers[name] = packed
        else:
            require(packed == expected and printed == ('0.000976562' if name == 'alpha' else str(expected)), name)
        offset += size
    require(pointers['c'] == pointers['d'] and len(set(pointers.values())) == 3, 'pointer aliasing')
    return pointers


def validate(line, mode, dtype):
    error, = match(line, rf'VALID uso={mode} maxerr_rel=(\d\.\d{{3}}e[+-]\d{{2}}) pass=1', 'validation')
    epsilon = {'f16': 2**-10, 'bf16': 2**-7, 'f32': 2**-23}[dtype]
    require(float(error) <= (1e-4 + 2 * epsilon) * 1.00051, 'impossible sampled error')


def decode(row, pin, identity, rep, timing, probe, stderr):
    require(all(text.endswith('DONE\nEXIT 0\n') for text in (timing, probe)) and WARN.fullmatch(stderr.removesuffix('\n')), 'exit')
    header = ('# cell={cell_id} shape={shape} M={M} N={N} K={K} a={a_type} b={b_type} d={d_type} '
              'phase=time rep=' + str(rep) + ' rounds=15 driver=graph_mag_id.sh/2 ts=').format(**row)
    lines = iter(timing.splitlines())
    first = next(lines)
    require(first.startswith(header), 'descriptor')
    stamp = datetime.fromisoformat(first[len(header):])
    require(stamp.tzinfo and stamp.isoformat() == first[len(header):], 'malformed timestamp')
    match(next(lines), r'BUSY none waited_s=\d+', 'busy')
    common = [f"HEUR off={pin['pin']} on={pin['pin']} same=1", f"POLICY mt_n_min=1073741824 N={row['N']} pol=0",
              'SUPPORTED off=0 on=0 pol=0 nul=0', f"PIN idx={pin['pin']} ws=0 name={pin['kernel']}"]
    require(next(lines) == PROVENANCE and [next(lines) for _ in common] == common, 'timing identity')
    validations = [next(lines), next(lines)]
    for mode, line in enumerate(validations):
        validate(line, mode, row['d_type'])
    dump = probe.splitlines()
    objects = [Path(line[19:]).name for line in dump if line.startswith('loaded code object ')]
    require(len(objects) == 2 and objects[0] == 'Kernels.so-000-gfx1201.hsaco' and
            re.fullmatch('TensileLibrary_.*_Alik_Bljk_Cijk_Dijk_gfx1201.co', objects[1]), 'loaded objects')
    require(sum(bool(WARN.fullmatch(line)) for line in dump) == 1, 'unexpected warning count')
    packets = iter(line for line in dump if not WARN.fullmatch(line) and not line.startswith('loaded code object '))
    require([next(packets) for _ in range(6)] == [first, PROVENANCE, *common], 'different probe')
    buffers = []
    for launch, mode in enumerate((0, 1, 0, 1)):
        if launch >= 2:
            require(next(packets) == ('PROBE_OFF', 'PROBE_ON')[mode], 'phase')
        buffers.append(packet(packets, row, pin, identity, mode))
        if launch < 2:
            require(next(packets) == validations[mode], 'validation mismatch')
    require(all(entry == buffers[0] for entry in buffers) and list(packets) == ['DONE', 'EXIT 0'], 'launch drift')
    count, estimate = match(next(lines), r'CAL iters=([1-9]\d*) est_us=(\d+\.\d{3})', 'calibration')
    def budget(duration):
        return min(5000, max(3, math.ceil(10000 / max(.5, duration))))
    require(float(estimate) > 0 and budget(float(estimate) + .000501) <= int(count) <=
            budget(float(estimate) - .000501), 'iteration count')
    host, off, on, nul, pol = [], [], [], [], []
    for trial in range(15):
        blocks = []
        for position, arm in enumerate(ORDER):
            values = match(next(lines), rf'BLK {trial} {position} {arm} (\d+\.\d{{4}}) (\d+\.\d{{4}})', 'ABBA')
            device, enqueue = map(float, values)
            require(0 < device < math.inf and 0 <= enqueue < math.inf, 'bad time')
            blocks.append(device)
            host.append(enqueue / device)
        control, edit, policy, null = (mean((blocks[pos], blocks[7-pos])) for pos in range(4))
        off.append(control)
        on.append(100 * (edit / control - 1))
        pol.append(100 * (policy / control - 1))
        nul.append(100 * (null / control - 1))
    require(list(lines) == ['DONE', 'EXIT 0'], 'extra timing records')
    return dict(stamp=stamp, off=median(off), delta=median(on), pol=median(pol), nul=median(nul),
                nulls=list(map(abs, nul)), host=median(host))


def reduce_pair(first, second):
    null = median(first['nulls'] + second['nulls'])
    scatter = abs(first['delta'] - second['delta']) / math.sqrt(2)
    retained = all(max(abs(item['nul']), abs(item['pol'])) <= 1 and item['host'] < .9 for item in (first, second))
    values = dict(retained=int(retained), delta_pct=mean((first['delta'], second['delta'])), floor_pct=max(null, scatter),
                  nul_med_pct=null, off_us=mean((first['off'], second['off'])), host_ratio=max(first['host'], second['host']))
    for rep, item in enumerate((first, second)):
        values.update({f'{column}{rep}_pct': item[name] for name, column in [('delta', 'd'), ('nul', 'nul'), ('pol', 'pol')]})
    return values


def regenerate(snapshot, raw):
    design, _ = inputs(snapshot)
    modules = (*TOOLS[:-1], 'graph_mag_design', 'graph_mag_id')
    with reader(snapshot, modules, (*INPUTS, 'graph/constants-v2.json')) as (module, root):
        import_module('graph_mag_design').PT = str(ROOT / 'polymorphic-tensile')
        frames = root / 'raw2'
        frames.mkdir()
        collected = sha256()
        for key in design:
            if key in EXCLUDED:
                continue
            for rep in (0, 1):
                for suffix in ('.txt', '.probe.txt', '.txt.err'):
                    name = f'time_{key}_rep{rep}{suffix}'
                    data = (raw / name).read_bytes()
                    collected.update(sha256(data).digest())
                    (frames / name).write_bytes(data)
        require(collected.hexdigest() == ARCHIVE_HASH, 'raw copy drift')
        for path, operation in ((RESULT, module.cmd_cells), (BLIND, module.cmd_score_frozen)):
            output = root / path
            output.parent.mkdir(parents=True, exist_ok=True)
            with redirect_stdout(StringIO()):
                status = operation(SimpleNamespace(raw=str(frames), out=str(output)))
            require(status == 0 and sha256(output.read_bytes()).hexdigest() == OUTPUTS[path], ('regeneration', path))
            print('byte-identical reader replay', path)


def audit(snapshot, raw, release, first, compare):
    design, probes = inputs(snapshot)
    pins = identities(provenance(raw, release), design, probes)
    reported = by_id(snapshot.csv(RESULT).values()) if compare else None
    if compare:
        require(reported.keys() == design.keys(), 'aggregate coverage')
        require(all(digest(snapshot, path) == checksum for path, checksum in OUTPUTS.items()), 'result drift')
    times, reduced = [], {}
    frame = sha256()
    for key, row in design.items():
        if key in EXCLUDED:
            if reported:
                exact(reported[key], retained=0, delta_pct='', floor_pct='')
            continue
        for rep in range(1 if first else 2):
            stem = f'time_{key}_rep{rep}'
            sample = []
            for suffix in ('.txt', '.probe.txt', '.txt.err'):
                payload = (raw / (stem + suffix)).read_bytes()
                frame.update(sha256(payload).digest())
                sample.append(payload.decode('ascii'))
            arguments = row, probes[key], pins[key], rep
            process = decode(*arguments, *sample)
            times.append((rep, process['stamp']))
            if key == CELL and rep == 0:
                for label, timing, probe in faults(*sample[:2]):
                    try:
                        decode(*arguments, timing, probe, sample[2])
                    except (ValueError, StopIteration):
                        continue
                    raise ValueError('false accept: ' + label)
                print('single-fault checks passed')
            if rep == 0:
                left = process
            else:
                values = reduced[key] = reduce_pair(left, process)
                if reported:
                    saved = reported[key]
                    require(bool(saved['why']) == (values['retained'] == 0), (key, 'reason'))
                    exact(saved, pin=probes[key]['pin'], rounds0=15, rounds1=15, prov=PROVENANCE,
                          **{field: row[field] for field in ('M', 'N', 'K', 'rho_band', 'k_band', 'token_band', 'dtype')})
                    for field, value in values.items():
                        digits = 3 if field in ('host_ratio', 'off_us') else 4
                        require(float(saved[field]) == round(value, digits), (key, field, value, saved[field]))
    order = [stamp for rep, stamp in times if rep == 0] + [stamp for rep, stamp in reversed(times) if rep == 1]
    require(order == sorted(set(order)), 'process order')
    require(frame.hexdigest() == (FIRST_HASH if first else ARCHIVE_HASH), 'raw frame drift')
    print('processes/packets/slots', len(order), len(order) * 4, len(order) * 120, order[0].isoformat(), order[-1].isoformat())
    print('ordered raw file hash digest', frame.hexdigest())
    if reduced:
        kept = [key for key, values in reduced.items() if values['retained']]
        print('eligible/retained/problems', len(reduced), len(kept), len({dimensions(design[key], 'MNK') for key in kept}))
        print('excluded by process rules', sorted(set(reduced) - set(kept)))
        print('failed controls (overlap allowed)', {
            field: sum(abs(entry[field]) > 1 for entry in reduced.values())
            for field in ('nul0_pct', 'nul1_pct', 'pol0_pct', 'pol1_pct')},
            'host', sum(entry['host_ratio'] >= .9 for entry in reduced.values()))
        print('kept median floor/null %', *(median(reduced[key][field] for key in kept) for field in ('floor_pct', 'nul_med_pct')))
        print('kept floor set by repeat SD / resolved / opposite sign',
              sum(reduced[key]['floor_pct'] > reduced[key]['nul_med_pct'] for key in kept),
              sum(abs(reduced[key]['delta_pct']) > max(1, 3 * reduced[key]['floor_pct']) for key in kept),
              sum(reduced[key]['d0_pct'] * reduced[key]['d1_pct'] < 0 for key in kept))
    return reduced


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=Path.home() / 'pt-build/gfx1201/release')
    parser.add_argument('--regenerate', action='store_true', help='also import trusted target readers into a temporary tree')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--first', action='store_true')
    mode.add_argument('--compare', action='store_true')
    args = parser.parse_args()
    require(not args.regenerate or args.compare, 'regeneration requires --compare')
    target = Snapshot(args.revision)
    audit(target, args.raw, args.release, args.first, args.compare)
    if args.regenerate:
        regenerate(target, args.raw)
