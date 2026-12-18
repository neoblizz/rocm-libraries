"""Usage: python3 -B tools/burst12/stage95.py >graph/burst12/equality-sources.json."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
DATA = Path.home() / 'pt-data/codex-burst12'
ORIGINAL = DATA.with_name('codex-gfx950-11') / 'supply/source-frame.jsonl'
FRAME = '70e7b8ec5492474153c2b468d222b5733cb77d2b4ffa78a9b48c05535e5cf49e'
PIN = '18690473d08b6db1a447c3fd026b179f5013c3af'
LOGIC = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx950'


def frame():
    raw = ORIGINAL.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    if (hashlib.sha256(raw).hexdigest() != FRAME or len(rows) != 428 or len({row['source'] for row in rows}) != 9
            or any(not row['frame'] or not row['source'].startswith('gfx950_id75a3/Equality/') for row in rows)):
        raise ValueError('not the P6.2 frame')
    return rows


def stage():
    rows = frame()
    folder = DATA / 'equality'
    folder.mkdir(exist_ok=True)
    files = {}
    for number, name in enumerate(sorted({row['source'] for row in rows}), 1):
        key = f'{number:02}'
        raw = subprocess.check_output(['git', 'show', f'{PIN}:{LOGIC}/{name}'], cwd=ROOT)
        source = [row for row in rows if row['source'] == name]
        digest = hashlib.sha256(raw).hexdigest()
        path = 'gfx950/' + name[:-5]
        if any(row['source_sha256'] != digest or row['logic_filter'] != path for row in source):
            raise ValueError('logic drift')
        (folder / (key + '.yaml')).write_bytes(raw)
        (folder / (key + '.filter')).write_text(f'{path} {digest}\n')
        files[key] = dict(path=path, sha256=digest, counts=Counter(row['reduction'] for row in source))
    return dict(frame=FRAME, files=files, source=PIN)


if __name__ == '__main__':
    print(json.dumps(stage(), indent=2, sort_keys=True))
