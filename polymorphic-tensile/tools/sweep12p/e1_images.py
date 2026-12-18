"""Usage: python3 -B e1_images.py <e1-sample.json (CPU only, on the MI300X pool)."""

from hashlib import sha256
import json
from pathlib import Path
import sys


def digest(file):
    if not file.is_file():
        return None
    with file.open('rb') as stream:
        value = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
        return value.hexdigest()


def audit(folder, bench, rows):
    images = {name: digest(folder / name) for name in sorted({row['main'] for row in rows})}
    helper = digest(folder / 'Kernels.so-000-gfx942.hsaco')
    return dict(bench=digest(bench), mains=images, helper=helper,
                present=sum(images[row['main']] is not None for row in rows),
                exact_main=sum(images[row['main']] == row['image'] for row in rows),
                exact_helper_archive=sum(helper in row['helpers'].values() for row in rows))


def collect():
    raw = sys.stdin.buffer.read()
    rows = json.loads(raw)['sample']
    data = Path.home() / 'pt-data'
    stack = Path('/opt/rocm')
    results = {'installed': audit(stack / 'lib/hipblaslt/library', stack / 'bin/hipblaslt-bench', rows)}
    for name in ['codex-splitx', 'codex-ws', 'codex-handoff9', 'codex-handoff9/product/swizzle']:
        build = data / name / 'build-gfx942'
        results[name] = audit(build / 'Tensile/library/gfx942', build / 'clients/hipblaslt-bench', rows)
    return dict(schema='sweep12p/e1-image-check/1', scope='Static archives only, not actual dispatch',
                sample=sha256(raw).hexdigest(), rocm=(stack / '.info/version').read_text().strip(), builds=results)


if __name__ == '__main__':
    print(json.dumps(collect(), sort_keys=True, separators=(',', ':')))
