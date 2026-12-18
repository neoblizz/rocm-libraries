"""Usage: python3 -B tools/burst11/w_images.py pack > w-images.gz; on masked compute: w_images.py restore SHA256."""

import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from w import MANIFEST, require, sha


PILOT = '3a1b9fb43ac20aa600acae1f5795a387a1822e12'
RELEASE = '9c3ef857160b532237060bf96ed282b2850b01e6'
SUPPORT = '9f9bf11b4af13b804b554e07989bddefd8c32375b948dc4e3cf9788b8dcb3acf'
WIDTH = 728


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sources():
    from receipts import git, parse
    git('merge-base', '--is-ancestor', PILOT, 'origin/pt/codex-cpu11')
    prefix = PILOT + ':polymorphic-tensile/graph/cpu11/w-'
    support = git('show', prefix + 'support.json')
    paths = git('show', prefix + 'paths.jsonl')
    require(digest(support) == SUPPORT and digest(paths) == parse(support)['paths_sha256'], 'wrong W1 source')
    proofs = list(map(parse, paths.splitlines()))
    images = parse(support)['images']
    require(len(images) == 11 and len(proofs) == len({row['index'] for row in proofs}) == 439 and
            {row['image'] for row in proofs} == {item['shadow'] for item in images.values()}, 'incomplete sources')
    return images, proofs


def pack():
    from receipts import DATA, git, parse
    images, proofs = sources()
    tables = parse(git('show', RELEASE + ':polymorphic-tensile/graph/gfx1201-10/single/inventory.json'))['tables']
    records = []
    for name, item in sorted(images.items()):
        shadow = item['shadow']
        raw = (DATA.parent / 'codex-cpu11/w1/private' / (shadow + '.hsaco')).read_bytes()
        require(len(raw) == item['bytes'] and digest(raw) == shadow, 'changed owner image')
        patches = []
        for row in proofs:
            if row['image'] != shadow:
                continue
            offset = row['offset'] + row['decode']
            window = raw[offset:offset + WIDTH]
            require(len(window) == row['join'] - row['decode'] == WIDTH and digest(window) == row['window'],
                    'unverified W1 window')
            patches.append([offset, base64.b64encode(window).decode()])
        table = tables[name]
        require(len(patches) == item['sites'], 'incomplete W1 image')
        records.append(dict(**item, patches=sorted(patches), co=table['release'].removesuffix('.dat.zlib') + '.co',
                            co_sha256=table['co_sha256']))
    return gzip.compress(json.dumps(records, sort_keys=True).encode(), mtime=0)


def overlay(raw, item):
    require(len(raw) == item['bytes'] and digest(raw) == item['native'] and
            len(item['patches']) == item['sites'], 'wrong unbundled native image or patch set')
    output = bytearray(raw)
    previous = 0
    for offset, encoded in item['patches']:
        window = base64.b64decode(encoded, validate=True)
        require(previous <= offset <= len(raw) - WIDTH and len(window) == WIDTH, 'overlap or invalid patch')
        previous = offset + WIDTH
        output[offset:previous] = window
    require(digest(output) == item['shadow'], 'shadow not byte-identical')
    return output


def restore(expected):
    require(os.environ['PT_CPU_ONLY'] == '1' and os.environ['HIP_VISIBLE_DEVICES'] == '-1' and
            os.environ['ROCR_VISIBLE_DEVICES'] == '' and Path(os.environ['PT_JOB_DIR']) == Path.cwd(), 'not masked')
    base = Path.cwd().parents[1]
    archive = base / 'stage/w-images.gz'
    bundler = Path(os.environ['ROCM_PATH']) / 'llvm/bin/clang-offload-bundler'
    require(sha(archive) == expected and sha(base / 'kit/SHA256SUMS') == MANIFEST, 'wrong kit or overlay')
    report = dict(archive=expected, bundler=sha(bundler), script=sha(Path(__file__)), images={})
    with tempfile.TemporaryDirectory(dir=base) as directory:
        folder = Path(directory)
        native = folder / 'native.hsaco'
        for item in json.loads(gzip.decompress(archive.read_bytes())):
            binary = base / 'kit/gfx1201' / item['co']
            require(binary.name == item['co'] and sha(binary) == item['co_sha256'], 'different bundled library')
            args = [bundler, '--type=o', f'--input={binary}']
            targets = subprocess.check_output([*args, '--list'], text=True).splitlines()
            target, = [name for name in targets if name.startswith('hip')]
            require(target.split(':')[0] == 'hipv4-amdgcn-amd-amdhsa--gfx1201', 'wrong target')
            subprocess.run([*args, '--unbundle', f'--targets={target}', f'--output={native}'], check=True)
            image = overlay(native.read_bytes(), item)
            native.unlink()
            path = folder / (item['shadow'] + '.hsaco')
            with path.open('xb') as stream:
                stream.write(image)
            require(sha(path) == item['shadow'], 'write mismatch')
            report['images'][item['shadow']] = {key: item[key] for key in ('native', 'bytes', 'sites')}
        require(len(report['images']) == 11 and not (base / 'w-images').exists(), 'incomplete or existing kit')
        folder.rename(base / 'w-images')
    Path('images.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    if sys.argv[1:] == ['pack']:
        sys.stdout.buffer.write(pack())
    elif len(sys.argv) == 3 and sys.argv[1] == 'restore':
        restore(sys.argv[2])
    else:
        sys.exit(__doc__)
