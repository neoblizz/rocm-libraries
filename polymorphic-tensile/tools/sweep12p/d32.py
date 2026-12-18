"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.d32 [--write] after successful D32 exit only."""

import argparse
from datetime import datetime
from pathlib import Path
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
    for side in ('before', 'after'):
        require(set(folder.glob(side + '-*.json')) == {folder / f'{side}-{first}.json' for first in STARTS},
                'wrong D32 window set')
    previous = 0
    proofs = []
    for first, stop in zip(STARTS, (*STARTS[1:], 272), strict=True):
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


def score():
    receipt = (DATA / 'e1b-d32/exit').read_text().splitlines()
    require(len(receipt) == 5 and receipt[0].startswith('exit=0 local=') and receipt[1] == 'timing 268..272'
            and receipt[2].startswith('pool=') and receipt[-1] == '272', 'not a completed D32 run')
    seal = verified(e1b.FILE, 'HEAD')
    manifest = verified(OUT / 'e1-scorer.sha256', 'HEAD')
    require(sha(manifest) == parse(seal)['scorer'], 'scorer manifest drift')
    for line in manifest.decode().splitlines():
        digest, name = line.split()
        require(sha(verified(ROOT / name, 'HEAD')) == digest, 'scorer drift')
    source = DATA / 'e1b-timed'
    raw = (source / 'time.jsonl').read_bytes()
    require(sha(b''.join(raw.splitlines(keepends=True)[:16])) == PREFIX, 'D32 prefix drift')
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
    args = parser.parse_args()
    report = score()
    save(OUT / 'e1b-result.json', compact(report), args.write)
    print({key: value for key, value in report.items() if key not in ('rows', 'windows', 'physical_windows')})
