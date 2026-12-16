#!/usr/bin/env python3
"""Usage: codex_review_transpose_guard.py 5c170e12a33 R57/square. Synthetic parser controls, NOT timing evidence."""

import argparse
from copy import deepcopy
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from codex_review_graphrows import Snapshot
from codex_review_queue import require
from codex_review_ring import panel


READER = '5c170e12a33'
HARDENED = 'b2e251688fd'
HOT = 'kv8192'


def digest(value):
    return sha256(value.encode()).hexdigest()


def export(snapshot, root):
    baseline = Snapshot(READER)
    paths = [f'tools/col_ring/{name}.py' for name in ('panel', 'layout', 'generate', 'evidence', 'report')]
    paths += ['tools/col_transpose/checks.py', 'tools/col_transpose/images.py', 'data/codex_col_square_gfx1201.json']
    for path in paths:
        text = snapshot.text(path)
        require(text in (baseline.text(path), Snapshot(HARDENED).text(path)),
                ('inspect changed reader before import', path))
        destination = root / path
        destination.parent.mkdir(exist_ok=True, parents=True)
        destination.write_text(text)
    sys.path.insert(0, str(root / 'tools/col_transpose'))
    reader = import_module('checks')
    info = {field: digest(field) for field in ('client', 'images', 'frontend', 'sources', 'host', 'patched_host')}
    info.update(baseline='2722efdab34', candidate=READER)
    reader.PLAN.write_text(json.dumps(info))
    return reader, info


def envelope(host, lines):
    return dict(exit=0, err='', host=host, lines=lines)


def fixture(reader, name, source, info, ordinal):
    case = reader.CASES[name]
    old = (source / 'verify.log').read_text().splitlines()
    original = {tuple(line.split()[1:4]): line.split() for line in old if line.startswith('VALID ')}

    def validation(arm, fill, trial):
        base = arm if arm in ('A', 'N') else 'C'
        row = original[base, fill, str(trial)].copy()
        row[1] = arm
        if case.hot and arm in ('P', 'V') and fill == 'general':
            row[-2:] = [digest('fixture' + value) for value in row[-2:]]
        return ' '.join(row)

    probes = {}
    for key in case.probes:
        arm = 'A' if key == 'control' else key
        prior = 'A' if arm == 'A' else 'R' if arm == 'T' else 'C'
        data = (source / (prior + '.log')).read_text().splitlines()
        packet = case.packet(arm)
        stamp = info['patched_host' if key in ('control', 'P') else 'host']
        for number, line in enumerate(data):
            if line.startswith('loaded code object '):
                fragment = line.split('/library/gfx1201/')[1]
                directory = 'square' if arm == 'T' else 'base'
                data[number] = f'loaded code object $BUILD/{directory}/library/gfx1201/{fragment}'
            elif line.startswith('OBS '):
                data[number] = 'OBS ' + arm + line[5:]
            elif line.startswith('WGM: '):
                data[number] = line.replace('WGM: 8,', f'WGM: {packet[8]},')
            elif line.startswith('StaggerUMapping:'):
                data[number] = (f'StaggerUMapping: {packet[7] >> 5}, StaggerU: {packet[6]}, '
                                f'StaggerUStrideShift: {packet[7] & 31}')
            elif line.startswith(('[4..7] internalArgs:', '[8..11] internalArgs1:')):
                offset = 4 if line.startswith('[4') else 8
                field = packet[offset:offset + 4]
                data[number] = line.split(':')[0] + ': ' + field.hex(' ') + f' ({int.from_bytes(field, "little")})'
            elif line.startswith('VALID '):
                data[number] = validation(arm, 'general', 0)
        probes[key] = envelope(stamp, data)

    def invocation(chunk=None):
        stage = 'verify' if chunk is None else 'bench'
        arms = case.checked if chunk is None else case.timed
        receipts = {arm: reader.binding(case, case.item, arm) for arm in arms}
        lines = [old[0], old[1].replace('verify', stage), *('DISPATCH ' + receipt for receipt in receipts.values())]
        for fill in reader.FILLS if chunk is None else ('general',):
            for arm in arms:
                lines.extend(validation(arm, fill, trial) for trial in range(3 if chunk is None else 1))
        if chunk is not None:
            for block, slot, arm in case.schedule(chunk):
                values = ' '.join(f'{1000 * (1 + (ordinal * 4096 + block * 10 + slot + pos) / 65536) / case.launches:.9f}'
                                  for pos in range(7))
                lines.append(f'SLOT {block} {slot} {arm} {digest(receipts[arm])} {case.launches} {values}')
        lines.append(f'COMPLETE {stage} {name}')
        return envelope(info['host'], lines)

    return dict(gate=dict(probes=probes, verify=invocation()), chunks=[invocation(chunk) for chunk in range(32)])


def change(lines, prefix, field, value):
    selected, = [number for number, line in enumerate(lines) if line.startswith(prefix)]
    parts = lines[selected].split(' ')
    require(parts[field] != value, (prefix, field))
    parts[field] = value
    lines[selected] = ' '.join(parts)


def gate_faults(gate):
    for label, field, value in [('wrong-uid', 4, '77'), ('missing-uid', 4, ''), ('index', 3, '13'),
                                ('mode', 2, '0'), ('symbol', 5, '0' * 64), ('workspace', 6, '1')]:
        modified = deepcopy(gate)
        change(modified['probes']['P']['lines'], 'OBS P ', field, value)
        yield label, modified
    for label, token, bad in [('grid', ' g(512,', ' g(16,'), ('mapping', 'WGM: 1,', 'WGM: 8,'),
                              ('word', '01 00 20 01 (', '01 00 20 02 ('),
                              ('bundle', '$BUILD/base/', '$BUILD/square/'), ('validation', 'VALID P ', 'FAILED P ')]:
        modified = deepcopy(gate)
        lines = modified['probes']['P']['lines']
        lines[:] = [line.replace(token, bad) for line in lines]
        require(gate != modified, label)
        yield label, modified
    for label, prefix, field, value in [('image', 'DISPATCH T ', 6, 'f' * 64),
                                         ('packet', 'DISPATCH P ', 7, 'a' * 64),
                                         ('wrong-path', 'DISPATCH P ', 8, '1'),
                                         ('mismatch', 'VALID P columns 0 ', 6, '1'),
                                         ('failed-reference', 'VALID V general 2 ', 8, digest('bad')),
                                         ('changed-output', 'VALID E columns 1 ', 8, digest('changed')),
                                         ('first-column', 'VALID A columns 0 ', 7, '-1'),
                                         ('partial-size', 'VALID P exact 0 ', 4, '1')]:
        modified = deepcopy(gate)
        change(modified['verify']['lines'], prefix, field, value)
        yield label, modified
    for label in ('missing-repeat', 'extra-repeat', 'wrong-host', 'bad-exit', 'missing-V',
                  'indistinguishable-phase', 'exact-as-P-columns', 'exact-as-E-columns'):
        modified = deepcopy(gate)
        lines = modified['verify']['lines']
        if label == 'wrong-host':
            modified['probes']['P']['host'] = modified['probes']['A']['host']
        elif label == 'bad-exit':
            modified['verify']['exit'] = False
        elif label == 'missing-V':
            modified['probes'].pop('V')
        elif label == 'indistinguishable-phase':
            hashes = next(line.split()[-2:] for line in lines if line.startswith('VALID E general 0 '))
            for group in (lines, *(modified['probes'][arm]['lines'] for arm in 'PV')):
                for number, line in enumerate(group):
                    if line.startswith(('VALID P general ', 'VALID V general ')):
                        group[number] = ' '.join(line.split()[:-2] + hashes)
        elif label.startswith('exact-as'):
            group = 'PV' if '-P-' in label else 'ET'
            hashes = next(line.split()[-2:] for line in lines if line.startswith('VALID A exact 0 '))
            for number, line in enumerate(lines):
                fields = line.split()
                if fields[0] == 'VALID' and fields[2] == 'columns' and fields[1] in group:
                    lines[number] = ' '.join(fields[:-2] + hashes)
        elif label.startswith('missing'):
            lines.pop(-2)
        else:
            lines.insert(-1, lines[-2])
        require(json.dumps(modified) != json.dumps(gate), label)
        yield label, modified


def bench_faults(chunk):
    for field, value in ((1, '1'), (2, '1'), (3, 'V'), (4, '0' * 64), (5, '12'), (6, 'nan'),
                         (7, '0.000000000'), (8, '1.123456789'), (9, ''), (10, '-1.000000000')):
        modified = deepcopy(chunk)
        change(modified['lines'], 'SLOT 0 0 ', field, value)
        yield f'slot-{field}', modified
    modified = deepcopy(chunk)
    modified['lines'].pop(-2)
    yield 'missing-slot', modified
    modified = deepcopy(chunk)
    modified['lines'].insert(-1, modified['lines'][-2])
    yield 'extra-slot', modified


def challenge(reader, info, archive):
    panel(archive, '0b9ed7ad655', True)
    cells = {name: fixture(reader, name, archive / 'raw' / name, info, ordinal)
             for ordinal, name in enumerate(reader.PANEL)}
    intact = dict(build=info, cells=cells)
    positive = reader.validate(intact)
    require(len(positive) == 5 and all(len(item[1]) == 32 for item in positive.values()), 'clean fixture')
    print('synthetic control: 5 cells x 32 complete parser fixtures; NOT measurements')
    hot = cells[HOT]
    valid, _ = reader.check_gate(HOT, hot['gate'], info)
    accepted = []
    count = 0
    for label, damaged in gate_faults(hot['gate']):
        count += 1
        try:
            reader.check_gate(HOT, damaged, info)
        except ValueError:
            continue
        accepted.append(label)
    for label, damaged in bench_faults(hot['chunks'][0]):
        count += 1
        try:
            reader.replay(HOT, damaged, valid, info, 0)
        except ValueError:
            continue
        accepted.append(label)
    for label in ('missing-lock', 'repeated-lock', 'renumbered-lock', 'missing-cell'):
        copy = deepcopy(intact)
        chunks = copy['cells'][HOT]['chunks']
        if label == 'missing-lock':
            chunks.pop()
        elif label == 'repeated-lock':
            chunks[1] = chunks[0]
        elif label == 'renumbered-lock':
            lines = chunks[1]['lines']
            for number, line in enumerate(chunks[0]['lines']):
                if line.startswith('SLOT '):
                    lines[number] = ' '.join(lines[number].split()[:6] + line.split()[6:])
        else:
            del copy['cells'][HOT]
        count += 1
        try:
            reader.validate(copy)
        except ValueError:
            continue
        accepted.append(label)
    require(reader.validate(intact) == positive, 'restored control')
    print('restored control passed; admitted', len(accepted), '/', count, accepted)
    return int(bool(accepted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        raise SystemExit(challenge(*export(Snapshot(args.revision), Path(folder)), args.archive))
