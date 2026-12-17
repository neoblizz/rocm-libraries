#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.stage dp|sk|repeat gate|A|B|R NEW_SNAPSHOT"""

import argparse
from pathlib import Path
import subprocess

from graph_origami.evidence import ROOT, git, require, verified
from perfwave9.worker import PEER, POOL, PTQ, RECORDS, check_release, filenames


def paths(lane):
    jobs, prices, _ = filenames(lane)
    return [POOL, PTQ, ROOT / 'tools/perfwave9/worker.py', jobs, prices, RECORDS / 'tranches.json']


def export(lane, mode, target):
    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-perfwave9')
    files = paths(lane)
    peer = None
    if mode in ('A', 'B', 'R'):
        files.extend([filenames(lane)[2], ROOT / 'orchestration/ledger/frozen.json'])
    if mode == 'B':
        subprocess.run(['git', 'fetch', '-q', 'origin', 'pt/codex-busyrate9'], cwd=ROOT, check=True)
        peer = check_release()
        files.append(RECORDS / 'release-b.json')
    target.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=target, check=True)
    objects = {pin, git('rev-parse', pin + '^{tree}')}
    shallow = [pin]
    if peer:
        revision = peer['revision']
        shallow.append(revision)
        objects.update([revision, git('rev-parse', revision + '^{tree}')])
        objects.update(git('rev-list', '--ancestry-path', f"{revision}..{peer['observed_tip']}").splitlines())
        relative = Path(peer['path'])
        while relative.parts:
            objects.add(git('rev-parse', f'{revision}:{relative}'))
            relative = relative.parent
    for path in files:
        source = verified(path, pin)
        relative = path.relative_to(ROOT.parent)
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source)
        dest.chmod(path.stat().st_mode & 0o777)
        while relative.parts:
            objects.add(git('rev-parse', f'{pin}:{relative}'))
            relative = relative.parent
    pack = subprocess.check_output(['git', 'pack-objects', '--stdout'], cwd=ROOT,
                                   input=('\n'.join(sorted(objects)) + '\n').encode())
    subprocess.run(['git', 'unpack-objects', '-q'], cwd=target, input=pack, check=True)
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', pin], cwd=target, check=True)
    (target / '.git/shallow').write_text('\n'.join(shallow) + '\n')
    if peer:
        subprocess.run(['git', 'update-ref', 'refs/remotes/' + PEER, peer['observed_tip']], cwd=target, check=True)
    require(subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True, cwd=target).strip() == pin, 'stage')
    if mode != 'gate':
        subprocess.run([target / PTQ.relative_to(ROOT.parent), 'check-frozen',
                        target / filenames(lane)[2].relative_to(ROOT.parent)], cwd=target, check=True)
    print('published snapshot', pin)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=['dp', 'sk', 'repeat'])
    parser.add_argument('mode', choices=['gate', 'A', 'B', 'R'])
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    export(args.lane, args.mode, args.target.resolve())
