"""Usage: python3 -B tools/burst11/d21_stage.py check|stream [EXPORT] (pipe stream to xz and SSH; no disk copy)."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile


DATA = Path.home() / 'pt-data'
PANELS = dict(A='a', L3='abi1', L4='abi1', L5='abi2v', L6='abi2i', L7='abi2g')
RELEASES = {'GridBased-HHS': 'codex-detaxis/device/GridBased', 'GridBased2': 'claude-steer-8/device2',
            'GridF32': 'codex-perfwave9/f32', 'EqBias': 'codex-eval10/eqbias'}
PINS = dict(eval11='a427478d19fc4f93625cc54e24522e896817bcfd', cover11='c9ac5a9fdf8fba8ab39114cff83ca56fcefa7115',
            add11='3ec4a2a3f0dbc29fbba79157281e6c3b0fd9a3e2')
SOURCES = {
    'eval11': ['detaxis/pack.cpp', 'detaxis/pack.sh', 'splitx/probe.cpp', 'split8/build.sh', 'split8/pack.patch',
               'split8/probe.patch', 'perfwave9/build.sh', 'perfwave9/pack.patch', 'perfwave9/probe.patch',
               'perfwave9/worker.py', 'eval10/build.sh', 'eval10/strided.patch'],
    'cover11': ['cover11/prepare.sh', 'cover11/scalar.patch', 'cover11/vector.patch', 'cover11/integer.patch',
                'cover11/gradient.patch'],
    'add11': ['add11/build.sh', 'add11/probe.patch', 'add11/control.cpp', 'add11/g1-probe.patch', 'add11/g1-build.sh'],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(snapshot, owner, name):
    relative = 'polymorphic-tensile/' + name
    raw = (snapshot / owner / relative).read_bytes()
    expected = subprocess.check_output(['git', 'rev-parse', PINS[owner] + ':' + relative]).decode().strip()
    require(hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest() == expected, 'owner drift: ' + name)
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def files(snapshot):
    for owner, names in SOURCES.items():
        for name in names:
            yield 'tools/' + name, pinned(snapshot, owner, 'tools/' + name)
    releases = {}
    for panel in PANELS:
        stem = 'graph/eval11/' + panel.lower()
        raw = pinned(snapshot, 'eval11', stem + '-jobs.json')
        build = json.loads(raw)['build']
        require(build['host'] == '5ecc792883c8a818715620243f2b4195dc23917e', 'unexpected host revision')
        for name, images in build['releases'].items():
            require(releases.setdefault(name, images) == images, 'different release scope')
        payload = (snapshot / 'prepared' / (panel + '.input')).read_bytes()
        packets = pinned(snapshot, 'eval11', stem + '-packets.tsv')
        require(build['input_sha256'] == sha(payload) and build['packets_sha256'] == sha(packets), 'packet drift')
        yield 'panels/' + panel + '.input', payload
        yield 'panels/' + panel + '.tsv', packets
        yield 'panels/' + panel + '.json', raw
    require(len(releases) == 28 and sum(map(len, releases.values())) == 350, 'release count')
    for name, images in sorted(releases.items()):
        folder = DATA / RELEASES.get(name, 'codex-cover11/' + name) / 'Tensile/library/gfx942'
        for filename, expected in sorted(images.items()):
            require(Path(filename).name == filename and filename not in ('.', '..'), 'not a file name')
            raw = (folder / filename).read_bytes()
            require(sha(raw) == expected, 'device image drift: ' + name)
            yield 'inputs/' + name + '/' + filename, raw


def put(archive, name, raw):
    entry = tarfile.TarInfo(name)
    entry.mode = 0o700 if name.endswith('.sh') else 0o600
    entry.size = len(raw)
    archive.addfile(entry, io.BytesIO(raw))


def stage(snapshot, archive):
    manifest = {}
    size = 0
    for name, raw in files(snapshot):
        require(shutil.disk_usage('/').free >= 2**30, 'D22 headroom')
        require(name not in manifest, 'duplicate file')
        manifest[name] = sha(raw)
        size += len(raw)
        if archive:
            put(archive, name, raw)
    checks = ''.join(f'{digest}  {name}\n' for name, digest in sorted(manifest.items())).encode()
    if archive:
        put(archive, 'SHA256SUMS', checks)
    print(len(manifest), size, sha(checks), file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'stream'])
    parser.add_argument('export', nargs='?', type=Path, default=DATA / 'codex-burst11/snap3')
    args = parser.parse_args()
    subprocess.run(['df', '-B1G', '--output=avail', '/'], check=True, stdout=sys.stderr)
    require(shutil.disk_usage('/').free >= 4 * 2**30, 'D22 headroom')
    if args.action == 'stream':
        require(not sys.stdout.isatty(), 'pipe archive directly to transport')
        with tarfile.open(mode='w|', fileobj=sys.stdout.buffer) as bundle:
            stage(args.export, bundle)
    else:
        stage(args.export, None)
