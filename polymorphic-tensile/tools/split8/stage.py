#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.stage register | stage NEW_DIR (offline, no Git credentials)."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from split8.protocol import FREEZE


GUARD = '84a484854acd35560db271baaf697f371eb95bff'
GUARDS = dict(ptq='orchestration/bin/ptq', ptpool='orchestration/ptpool.sh')
REGISTRY = 'orchestration/ledger/frozen.json'
STAGED = ('graph/split8/plan.json', 'graph/split8/wave2.json', 'graph/split8/cpu.json',
          'tools/detaxis/packet.py', 'tools/graph_origami/evidence.py', 'tools/splitx/protocol.py',
          'tools/splitx/trace.py', 'tools/splitcost/trace.py', 'tools/split8/protocol.py',
          'tools/split8/trace.py', 'tools/split8/worker.py')


def guards():
    return {key: subprocess.check_output(['git', 'show', f'{GUARD}:polymorphic-tensile/{name}'], cwd=ROOT)
            for key, name in GUARDS.items()}


def prepare(target):
    target.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=target, check=True)
    project = target / ROOT.name
    for key, raw in guards().items():
        path = project / GUARDS[key]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        path.chmod(0o755)
    return project


def register():
    with TemporaryDirectory() as scratch:
        project = prepare(Path(scratch) / 'guard')
        sample = project / FREEZE.relative_to(ROOT)
        sample.parent.mkdir(parents=True)
        sample.write_bytes(FREEZE.read_bytes())
        path = project / REGISTRY
        target = ROOT / REGISTRY
        if target.exists():
            require(str(FREEZE.relative_to(ROOT.parent)) not in parse(target.read_bytes()), 'already frozen')
            path.parent.mkdir(parents=True)
            path.write_bytes(target.read_bytes())
        subprocess.run([project / GUARDS['ptq'], 'freeze', sample], cwd=project, check=True)
        target.write_bytes(path.read_bytes())


def stage(target):
    """Export the real published HEAD and only the Git trees/blobs needed for read-only guard checks."""
    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-split8')
    frozen = parse(verified(FREEZE, pin))
    require(frozen['guards'] == {key: sha(raw) for key, raw in guards().items()}
            and frozen['staged'] == {name: sha(verified(name, pin)) for name in STAGED}, 'changed workers')
    project = prepare(target)
    objects = {pin, git('rev-parse', pin + '^{tree}')}
    for name in (*STAGED, REGISTRY, FREEZE.relative_to(ROOT)):
        source = verified(name, pin)
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source)
        relative = path.relative_to(target)
        while relative.parts:
            objects.add(git('rev-parse', f'{pin}:{relative}'))
            relative = relative.parent
    pack = subprocess.check_output(['git', 'pack-objects', '--stdout'], cwd=ROOT,
                                   input=('\n'.join(sorted(objects)) + '\n').encode())
    subprocess.run(['git', 'unpack-objects', '-q'], cwd=target, input=pack, check=True)
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', pin], cwd=target, check=True)
    subprocess.run([project / GUARDS['ptq'], 'check-frozen', project / FREEZE.relative_to(ROOT)], check=True)
    print('detached published snapshot', pin)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('register')
    actions.add_parser('stage').add_argument('target', type=Path)
    args = parser.parse_args()
    if args.action == 'register':
        register()
    else:
        stage(args.target.resolve())
