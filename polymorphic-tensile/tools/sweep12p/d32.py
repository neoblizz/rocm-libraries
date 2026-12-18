"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.d32 --stopped [--write] for the terminal D32 prefix."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from unittest.mock import patch

from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12p import e1_score, e1b
from sweep12p.e1_release import DATA, OUT, meta


PREFIX = '254ca84bfc3aac3e8179854fa3e04ea5ff145ed3c55a36ed2d542b4d79c72748'
STARTS = (0, 8, *range(16, 272, 4))


def windows(folder, records):
    require(len(records) == 272 and [row['index'] for row in records] == list(range(272)), 'incomplete D32 capture')
    return brackets(folder, records, STARTS)


def brackets(folder, records, starts):
    for side in ('before', 'after'):
        require(set(folder.glob(side + '-*.json')) == {folder / f'{side}-{first}.json' for first in starts},
                'wrong D32 window set')
    previous = 0
    proofs = []
    for first, stop in zip(starts, (*starts[1:], len(records)), strict=True):
        files = [folder / f'{side}-{first}.json' for side in ('before', 'after')]
        before, after = map(meta, files)
        low, high = [datetime.fromisoformat(item['time']).timestamp() for item in (before, after)]
        require(0 <= high - low <= 300 and previous < low + 1, 'invalid D32 bracket')
        for row in records[first:stop]:
            events = [row['start'], *(slot[key] for slot in row['slots'] for key in ('start', 'end')), row['end']]
            stamps = [datetime.fromisoformat(value).timestamp() for value in events]
            require(stamps == sorted(stamps) and max(previous, low) <= stamps[0] <= stamps[-1] < high + 1,
                    'outside physical D32 window')
            previous = stamps[-1]
        proofs.append(dict(first=first, stop=stop, before=before, after=after,
                           sha256=[sha(file.read_bytes()) for file in files]))
    return proofs


def inputs():
    seal = verified(e1b.FILE, 'HEAD')
    manifest = verified(OUT / 'e1-scorer.sha256', 'HEAD')
    require(sha(manifest) == parse(seal)['scorer'], 'scorer manifest drift')
    for line in manifest.decode().splitlines():
        digest, name = line.split()
        require(sha(verified(ROOT / name, 'HEAD')) == digest, 'scorer drift')
    source = DATA / 'e1b-timed'
    raw = (source / 'time.jsonl').read_bytes()
    require(sha(b''.join(raw.splitlines(keepends=True)[:16])) == PREFIX, 'D32 prefix drift')
    return seal, source, raw


def stopped():
    controller = DATA / 'e1b-d32'
    receipt = (controller / 'exit').read_bytes()
    log = (controller / 'log').read_bytes()
    require(sha(receipt) == '45e638c8dc4d2c98cab41c6c1e467a66f5b4cbedd0c2409a8b4df990cf22bdf2'
            and sha(log) == 'a564d4a9df652d69bd6bdf2a8c965ce5b417509569465a8680cddda2bed09165', 'wrong stop')
    seal, source, raw = inputs()
    freeze = parse(seal)
    proof = parse((DATA / 'e1b/e1-witness.json').read_bytes())
    require(sha(seal) == proof['sha256'] and seal == verified(e1b.FILE, proof['publication']['revision']), 'seal drift')
    cutoff = datetime.fromisoformat(proof['publication']['pushed']).timestamp() + 60
    sample = verified(OUT / 'e1-sample.json', 'HEAD')
    require(sha(sample) == freeze['sample'] and sha(raw) == 'bcce1c13d1ad06a9f9447a6a262fe6b824d362b4b5fb5c5cb3574818afc5d3a5',
            'not the stopped capture')
    records = list(map(parse, raw.splitlines()))
    require(len(records) == 184 and len(parse(sample)['sample']) == len(freeze['rows']) == 272, 'prefix length')
    physical = brackets(source, records, tuple(start for start in STARTS if start < len(records)))
    rows = []
    logs = set()
    with patch.object(e1_score, 'TIMED', source):
        for index, (record, item, case) in enumerate(zip(records, parse(sample)['sample'][:184], freeze['rows'][:184], strict=True)):
            require(record['index'] == index and record['case'] == item['case'] == case['case']
                    and record['admitted'] == case['admitted'] and datetime.fromisoformat(record['start']).timestamp() >= cutoff,
                    'order, gate or timing drift')
            for slot, call in enumerate(record['slots']):
                file = source / f"{index:03}-{slot}-{call['arm']}.log"
                require(call['arm'] == ''.join(freeze['order'])[slot] and sha(file.read_bytes()) == call['sha256'], 'slot drift')
                logs.add(file)
            rows.append(e1_score.assess(item, case, record, freeze))
    require(logs == set(source.glob('*.log')), 'extra or missing logs')
    valid = [row for row in rows if 'gap' in row]
    groups = {}
    for name, gain in [('gain', True), ('loss', False)]:
        subset = [row for row in rows if (row['research'] < 0) == gain]
        groups[name] = dict(n=len(subset), agree=sum(row['agree'] for row in subset))
    return dict(schema='sweep12p/e1b-stopped/1', panel='E1b', purpose='Exposed prefix only; no primary verdict or coverage',
                controller=receipt.decode().splitlines(), controller_log=sha(log), probe=log.decode().splitlines()[-5:],
                captures=sha(raw), publication=proof, physical_windows=physical, planned=272, n=len(rows), unrun=272-len(rows),
                agree=sum(row['agree'] for row in rows), by_label=groups, gap_n=len(valid),
                median_abs_log_gap=median(row['gap'] for row in valid) if valid else None,
                noisy=sum(row['noisy'] for row in valid), refusals=Counter(row['refusal'] for row in rows if 'refusal' in row),
                rows=rows)


def score():
    receipt = (DATA / 'e1b-d32/exit').read_text().splitlines()
    require(len(receipt) == 5 and receipt[0].startswith('exit=0 local=') and receipt[1] == 'timing 268..272'
            and receipt[2].startswith('pool=') and receipt[-1] == '272', 'not a completed D32 run')
    _, source, raw = inputs()
    physical = windows(source, list(map(parse, raw.splitlines())))
    with TemporaryDirectory() as directory:
        view = Path(directory)
        for file in [source / 'time.jsonl', *source.glob('*.log')]:
            (view / file.name).symlink_to(file)
        for first in range(0, 272, 8):
            last = first if first < 16 else first + 4
            (view / f'before-{first}.json').symlink_to(source / f'before-{first}.json')
            (view / f'after-{first}.json').symlink_to(source / f'after-{last}.json')
        with patch.multiple(e1_score, FILE=e1b.FILE, DATA=DATA / 'e1b', TIMED=view):
            result = e1_score.score()
    require(result['captures'] == sha(raw), 'capture changed during replay')
    result.update(schema='sweep12p/e1b-score/1', panel='E1b', physical_windows=physical, controller=receipt,
                  windows_scope='Eight-pair outer brackets only; physical_windows are the 66 actual lock windows')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--stopped', action='store_true')
    args = parser.parse_args()
    report = stopped() if args.stopped else score()
    save(OUT / 'e1b-result.json', compact(report), args.write)
    print({key: value for key, value in report.items() if key not in ('rows', 'windows', 'physical_windows')})
