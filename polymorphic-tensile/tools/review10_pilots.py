#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_pilots.py [archive_root] [--partial] (offline)."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from struct import pack, unpack_from

from review9_clock import blob, require, sha
from review9_panel import encoded


PIN = 'd19955a9e48'
SEAL = '9c353c5bb32'
ROOT = Path.home() / 'pt-data/codex-gfx1201-10'


def panel():
    def frozen(filename):
        return blob(PIN, 'graph/gfx1201-10/' + filename)

    rows = map(json.loads, frozen('panel.jsonl').splitlines())
    prices = map(json.loads, frozen('predictions.jsonl').splitlines())
    modules = json.loads(frozen('remap.json'))
    return {row['id']: (row, price, modules.get(row['uid'], {})) for row, price in zip(rows, prices, strict=True)}


def decode(path, record, case, price, modules):
    key = record['id']
    raw = path.read_bytes()
    require(sha(raw) == record['transcript'] and record['status'] == 'ok' and not record['rc'], key)
    output, errors = raw.split(b'\nSTDERR\n')
    require(b'SLOT ' not in errors, key)
    lines = iter(output.decode().splitlines())
    device = next(lines).split()
    require(device[:3] == ['DEVICE', 'gfx1201', '32'] and device[-2:] == ['9070', 'XT'] and
            [int(value) for value in device[3:6]] == [record[field] for field in ('runtime', 'driver', 'clock_khz')], key)
    tag, index, uid, symbol = next(lines).split()
    require(tag == 'PICK' and encoded(int(uid)) == record['uid'] == case['uid'] == price['uid']
            and int(index) == record['index'] == case['solution_index'] and symbol == case['symbol'], key)
    packet = bytes.fromhex(record['normalized'])
    rows, cols, depth = (case[name] for name in 'MNK')
    words = unpack_from('<26I', packet)
    require(len(packet) in (172, 176, 204, 208) and not any(packet[104:]) and words[:12] ==
            (1, case['words'][1], price['traversal'], case['grid'], rows, cols, 1, depth, 0, 0, 0, 0), key)
    require(words[12:16] == (depth if case['layout'][0] == 'T' else rows, rows * depth,
                             cols if case['layout'][1] == 'T' else depth, cols * depth) and
            words[16:] == (0x3a800000, 0, 0, 0, 0, 0, rows, rows * cols, rows, rows * cols), key)
    identity = []
    for pattern in ('exact', 'rows', 'cols', 'mixed'):
        for ordinal, arm in enumerate(price['arms']):
            endpoint = price['ends'][arm]
            if pattern == 'exact':
                word = endpoint['word']
                identity.append(str(word))
                payload = packet[:4] + pack('<I', word) + packet[8:]
                module = modules[arm]['image'] if arm in ('panel', 'strip') else '-'
                threads = case['threads']
                require(next(lines) == f"BIND {ordinal} {case['grid'] * threads} {threads} {module} {payload.hex()}", key)
            misses, nonzero, bits = record['gates'][pattern][arm]
            require(next(lines) == f'GATE {pattern} {ordinal} {misses} {nonzero} {bits}' and
                    0 < nonzero <= rows * cols and 0 <= misses < rows * cols and len(bytes.fromhex(bits)) == 32, key)
            if pattern == 'exact':
                require(nonzero == rows * cols, key)
            if pattern in ('exact', 'mixed') or pattern in endpoint['axes']:
                require(misses == 0, (key, pattern, arm))
            if arm in ('remove', 'panel', 'strip'):
                require(bits == record['gates'][pattern]['strict'][2], key)
            identity.append(bits)
    require(record['identity'] == sha(''.join(identity).encode()) and next(lines) == 'IDENTITY ' + record['identity'], key)
    return lines


def release(items, seen, exceptions):
    directory = 'graph/gfx1201-10/'
    manifest = directory + 'release.json'
    raw = blob(SEAL, manifest)
    spec = json.loads(raw)
    require(spec['forecasts'].startswith(PIN) and spec['pilots']['final_holders'] == exceptions, 'pilot disposition')
    registry = json.loads(blob(SEAL, 'orchestration/ledger/frozen.json'))
    for path in (manifest, directory + 'jobs.jsonl'):
        require(sha(blob(SEAL, path)) == registry['polymorphic-tensile/' + path]['sha256'], path)
    for path, digest in {**spec['plan'], **spec['signatures']['sources']}.items():
        require(sha(blob(SEAL, path)) == digest, path)
    admissions = list(map(json.loads, blob(SEAL, directory + 'admissions.jsonl').splitlines()))
    require(admissions == [seen[key] for key in items], 'pilot drift')
    repeats = json.loads(blob(PIN, directory + 'screen.json'))['replicas']
    order = [('primary', key) for key in items] + [('replica', key) for key in repeats]
    jobs = list(map(json.loads, blob(SEAL, directory + 'jobs.jsonl').splitlines()))
    packets = 0
    for job, (run, key) in zip(jobs, order, strict=True):
        case, price, modules = items[key]
        payload = bytes.fromhex(seen[key]['normalized'])
        arms = {}
        for arm, endpoint in price['ends'].items():
            packet = payload[:4] + pack('<I', endpoint['word']) + payload[8:]
            text = modules[arm]['code'] if arm in ('panel', 'strip') else case['code']
            arms[arm] = dict(bytes=sha(packet), text=text)
        packets += len(arms)
        ratios = {name: value['log_ratio'] for name, value in price['contrasts'].items()}
        require(job == dict(id=key, run=run, active=case['starts'] > 1, grid=case['grid'], threads=case['threads'],
                            identity=seen[key]['identity'], index=case['solution_index'], uid=case['uid'], packets=arms,
                            proposal=price['proposal'], log_latency=ratios), (run, key))
    print('release', sha(raw), 'jobs', len(jobs), 'bound packets', packets)
    return jobs


def main(root, partial):
    items = panel()
    seen, flagged = {}, {}
    for meta_path in sorted(root.glob('pilot-*/meta.json')):
        meta = json.loads(meta_path.read_bytes())
        raw = meta_path.with_name('gates.jsonl').read_bytes()
        records = list(map(json.loads, raw.splitlines()))
        require(sha(raw) == meta['receipts_sha256'] and meta['run'] == 'pilot' and not meta['initial']['dxg_holders']
                and meta['lock_s'] < 300 and meta['statuses'] == {'ok': len(records)}, meta['chunk'])
        if meta['final']['dxg_holders']:
            flagged[meta['chunk']] = dict(first=meta['first'], last=meta['last'], n=len(records),
                                          holders=meta['final']['dxg_holders'], digest=sha(raw))
        for record in records:
            key = record['id']
            require(key not in seen and record['run'] == 'pilot' and record['chunk'] == meta['chunk']
                    and record['event_us'] == record['enqueue_us'] == [], key)
            lines = decode(meta_path.with_name(key), record, *items[key])
            require(list(lines) == ['END'], key)
            seen[key] = record
    counts = Counter(items[key][0]['cohort'] for key in seen)
    print('untimed records', len(seen), counts, 'end-holder exceptions', len(flagged))
    require(seen and (partial or seen.keys() == items.keys()), 'incomplete gate set')
    if not partial:
        release(items, seen, flagged)
    return seen


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=ROOT)
    parser.add_argument('--partial', action='store_true', help='only inspect completed chunks; no completeness claim')
    main(**vars(parser.parse_args()))
