#!/usr/bin/env python3
"""Usage: tools/codex_review_kprobe6.py. Replay K3 receipts and both predeclared transfer tests on CPU."""

from datetime import datetime
from hashlib import sha256
import re
from struct import pack

import numpy as np

from codex_review_kstart6 import DIRECTORY, PROBE, blob, encode, git, numeric, parse, require, sha
from codex_review_split6 import commit_time, stamp


ACQUISITION = '6607b168161caf96bf9c3833f327dadba30424c6'
RAW = '4e96cf4b690ad24b923781756acc0e628b8d8705'
DRIVER = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/graph_origami/fresh_probe.cpp',
          'tools/kstart/acquire.py', 'tools/kstart/worker.py', 'tools/kstart/frame.py', 'tools/kstart/build.sh',
          'tools/kstart/frame.patch')
IDENTITY = ('id', 'uid', 'index', 'symbol', 'body', 'lane', 'macro', 'problem')


def permits(approvals):
    result, last = {}, 0
    for label, pin, issued in approvals:
        instant = datetime.fromisoformat(issued).timestamp()
        require(instant > last and commit_time(pin) <= instant, 'premature or unordered approval')
        line, date = f'APPROVED {label} {pin}', f'issued {issued}'
        result[label] = dict(line=line, issued=date, sha256=sha(f'{line}\n{date}\n'.encode()))
        last = instant
    return result, last


def receipt(item, row, stage, pin, plan, signatures, previous, deadline, *, prior='-', freeze=None):
    head, tail, final, raw = (item[name] for name in ('begin', 'end', 'closing', 'stdout'))
    require(len(item) == 4 and len(head) == 3 and len(tail) == 9, 'unregistered metadata')
    checked = head['pins']['approval']['checked']
    expected = dict(stage=stage, revision=pin, approval=dict(permits=signatures, checked=checked),
                    path='OFF-heuristic/same-function/packet-replay', key={key: row[key] for key in IDENTITY},
                    prior=prior, sources={source: sha(blob(pin, source)) for source in DRIVER},
                    plan_sha256=sha(encode(plan)), forecast_sha256=sha(encode(freeze)) if freeze else None,
                    device_sha256=sha(encode(plan['device'])), frame=plan['binary'], compiled=plan['compiled'],
                    runtime=plan['runtime'], command=[stage, *row['launch'], prior])
    require(encode(expected) == encode(head['pins']) and tail['begin_sha256'] == sha(encode(head))
            and tail['stdout_sha256'] == sha(raw.encode('ascii')) and tail['stderr_sha256'] == sha(b''),
            'changed acquisition binding')
    opening = head['opening']
    left, right = stamp(opening['left']), stamp(final['right'])
    require(previous < stamp(checked) < left < stamp(opening['right']) < stamp(final['left']) < right < deadline
            and stamp(opening['device']) < stamp(head['started']) < stamp(tail['launched']) < stamp(tail['ended'])
            < stamp(final['device']), 'unbracketed launch')
    for side in (opening, final):
        require(len(side) == 3 and stamp(side['right']) - stamp(side['left']) < 15
                and abs(stamp(side['device']) - stamp(side['left'])) < 300, 'invalid clock')
    require(encode(tail['status']) == b'0\n' and tail['outcome'] == 'complete', 'not a complete receipt')
    for device in (tail['before'], tail['after']):
        require(len(device) == 3 and device['model'] == tail['before']['model'] in ('0x74a1', '0x74a9')
                and all(re.fullmatch(r'\([0-9]+Mhz\)', device[key]) for key in ('mclk', 'sclk')), 'device')
    return right, decode(row, raw, stage, prior)


def product(elements, depth):
    word = pack('<f', depth / 1024)
    require(not any(word[:2]), 'unrepresentable product')
    value = sha256()
    for offset in range(0, elements, 1 << 20):
        value.update(word[2:] * min(1 << 20, elements - offset))
    return value.hexdigest()


def decode(row, raw, stage, prior='-'):
    height, width, depth, _, index, uid, symbol, groups, word, calls, threads, _ = row['launch']
    require(index == row['index'] and uid == numeric(row['uid']) and symbol == row['symbol'], 'wrong launch ID')
    require(stage in ('probe', 'gate', 'measure') and (stage == 'measure') == (prior != '-')
            and raw.endswith('\n') and '\r' not in raw, 'bad stage or output')
    axes = 'MN' if stage == 'probe' else 'MN'[word >> 29]
    records = iter(raw[:-1].split('\n'))
    require(re.fullmatch('DEVICE gfx942 304 7[0-9]{7} 7[0-9]{7} [1-9][0-9]*', next(records))
            and next(records) == f'PICK {index} {uid} {symbol}', 'device or winner')
    images, outputs = row['packets'], {}
    require(len(images) == 2 + 2 * len(axes), 'incomplete packets')
    exact = product(height * width, depth)
    for pattern, extent in [('exact', 1), ('rows', height), ('cols', width), ('general', 1)]:
        values = []
        for arm, packet in enumerate(images):
            if pattern == 'exact':
                require(next(records) == f'BIND {arm} 136 {groups * threads} 1 1 {threads} 1 1 0 0 {packet}',
                        'packet identity')
            fields = re.fullmatch(f'GATE {pattern} {arm} ' + r'(0|[1-9]\d*) ([1-9]\d*) ([0-9a-f]{64})',
                                  next(records), re.ASCII)
            require(fields, 'wrong validation order')
            diff, count, digest = int(fields[1]), int(fields[2]), fields[3]
            require(diff <= height * width - height * width // extent and count <= height * width
                    and (diff or not count % extent) and not (arm % 2 and diff), 'USO or axis failure')
            if pattern == 'exact':
                require((count, digest) == (height * width, exact), 'wrong product')
            values.append((diff, count, digest))
            if arm >= 2 and (arm % 2 or packet == images[0]):
                require(values[-1] == values[arm % 2], 'control drift')
        outputs[pattern] = values
    identity = sha(raw.split('IDENTITY ', 1)[0].encode('ascii'))
    require(next(records) == 'IDENTITY ' + identity and prior in ('-', identity), 'gate drift')
    blocks, host = {}, []
    if stage != 'gate':
        blocks = {axis: np.empty((12, 4, 2)) for axis in axes}
        for block in range(12):
            roles = np.roll(np.arange(4), -block)
            for offset, axis in enumerate(axes[::-1] if block % 2 else axes):
                turn = axes.index(axis)
                for position, role in enumerate([*roles, *roles[::-1]]):
                    arm = (2 + 2 * turn, 1, 3 + 2 * turn, 1)[role]
                    header = f'SLOT {block} {8 * offset + position} {turn} {role} {arm} {calls}'
                    slot = re.fullmatch(header + r' ((?:0|[1-9]\d*)\.\d{9})' * 2, next(records), re.ASCII)
                    require(slot, 'wrong slot or incomplete repeats')
                    event, enqueue = map(float, slot.groups())
                    require(0 < event < 1e6 and 0 < enqueue < 1e6, 'invalid duration')
                    blocks[axis][block, role, position // 4] = event
                    host.append(enqueue / event)
    require(next(records) == 'END' and next(records, None) is None, 'partial or trailing frame')
    return dict(blocks=blocks, identity=identity, host=host, outputs=outputs)


def contrasts(blocks, ext):
    require(blocks.shape == (12, 4, 2) and np.isfinite(blocks).all() and blocks.min() > 0, 'mirror shape')
    mirror = np.median(abs(np.log(blocks[:, :, 1] / blocks[:, :, 0])), axis=0)
    spread, clamp, control, repeat = blocks.mean(axis=2).T
    active, sham = np.log(clamp / spread), np.log(repeat / control)
    adjusted = active - sham
    logs = np.stack((active, sham, adjusted, adjusted - np.log1p(ext / 100)))
    centers = np.median(logs, axis=1)
    shared = max(mirror.max(), abs(centers[1]))
    floor = np.maximum(np.maximum(np.log1p(.01), logs.std(axis=1, ddof=1)),
                       [mirror[:2].max(), mirror[2:].max(), shared, shared])
    agreed = (centers[:, None] * logs > 0).sum(axis=1)
    resolved = np.where((abs(centers) > floor) & (agreed >= 10), np.sign(centers), 0)
    return dict(log=centers.tolist(), floor=floor.tolist(), agreed=agreed.tolist(), resolved=resolved.astype(int).tolist())


def transfer(contrasts, draws):
    require(len(contrasts) == 8 and all(0 < pair['spread'] <= 1 for pair in contrasts), 'partial calibration')
    slopes = np.array([pair['log'][3] / pair['spread'] for pair in contrasts])
    bounds = np.quantile(np.median(slopes[draws], axis=1), [.025, .975])
    sign = int(bounds[0] > 0) - int(bounds[1] < 0)
    resolved = np.array([pair['resolved'] for pair in contrasts])
    signal = sign * resolved[:, [0, 2, 3]]
    pro, con = int((signal > 0).all(axis=1).sum()), int((signal < 0).any(axis=1).sum())
    shams = int(np.count_nonzero(resolved[:, 1]))
    center = float(np.median(slopes))
    return dict(median=center, ci=bounds.tolist(), concordant=pro, contrary=con, resolved_shams=shams,
                rate=center if pro >= 6 and not con and not shams else None,
                resolved=np.count_nonzero(resolved, axis=0).tolist())


def probe():
    for before, after in ((PROBE, ACQUISITION), (ACQUISITION, RAW), (RAW, 'origin/pt/codex-kstart')):
        git('merge-base', '--is-ancestor', before, after)
    plan = parse(blob(PROBE, DIRECTORY + 'probe.json'))
    raw = blob(RAW, DIRECTORY + 'probe-raw.json')
    data = parse(raw)
    require(data['registration'] == ACQUISITION and len(data) == 2 and len(plan['rows']) == 8
            and sha(raw) == '0c54696ecb109c8d3e5c675cf23f83dfe0d526b5dc22a5dc8462e183d4be39a5', 'wrong raw')
    signatures, issued = permits([('probe', PROBE, '2026-12-17T08:13:11Z'),
                                  ('acquisition', ACQUISITION, '2026-12-17T08:19:39Z')])
    previous, deadline = issued, commit_time(RAW) + 1
    pairs, host, failures, general = {'M': [], 'N': []}, [], [], []
    for row, item in zip(plan['rows'], data['attempts'], strict=True):
        require(row['lane'] == 'bare' and stamp(item['begin']['opening']['device']) > issued, 'lane or permit')
        previous, frame = receipt(item, row, 'probe', ACQUISITION, plan, signatures, previous, deadline)
        host.extend(frame['host'])
        for axis, blocks in frame['blocks'].items():
            price = row['prices'][axis]
            spread = price['endpoints']['spread']['spread']
            pairs[axis].append(dict(index=row['index'], spread=spread, **contrasts(blocks, price['delta_pct']['ext'])))
        outputs = frame['outputs']
        failures.append([outputs[pattern][0][0] for pattern in ('rows', 'cols')])
        general.append(outputs['general'][0][2] != outputs['general'][1][2])
    draws = np.random.default_rng(94217).integers(8, size=(20000, 8))
    return dict(axes={key: transfer(values, draws) for key, values in pairs.items()}, pairs=pairs,
                slots=len(host), host_slow=sum(value >= 1 for value in host), failures=failures, changed=sum(general))


if __name__ == '__main__':
    print(encode(probe()).decode(), end='')
