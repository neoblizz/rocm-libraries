#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.stage LANE gate|A|B|C|R|R2 NEW_SNAPSHOT"""

import argparse
from datetime import datetime
from pathlib import Path
import subprocess

from graph_origami.evidence import ROOT, git, require, sha, verified
from perfwave9.worker import C_DEADLINE, MODES, PEER, POOL, PTQ, RECORDS, check_release, digest, filenames


HISTORICAL = {'dp': '079c535fa8f', 'sk': 'a0a1ecb9580', 'repeat': '39a5f0cd534', 'repeat2': 'f13a1753f0a',
              'c': '50ee0fae9f2'}


def paths(lane):
    jobs, prices, _ = filenames(lane)
    registration = ['c-plan.json', 'c-commitment.json'] if lane == 'c' else ['tranches.json']
    return [POOL, PTQ, ROOT / 'tools/perfwave9/worker.py', jobs, prices, *(RECORDS / name for name in registration)]


def staged_hashes(lane, historical=False):
    revision = HISTORICAL.get(lane) if historical else None
    if revision:
        return {str(path.relative_to(ROOT)): sha(subprocess.check_output(
            ['git', 'show', f'{revision}:{path.relative_to(ROOT.parent)}'], cwd=ROOT)) for path in paths(lane)}
    return {str(path.relative_to(ROOT)): digest(path) for path in paths(lane)}


def export(lane, mode, target):
    require(mode in MODES[lane] and mode != 'trial', 'wrong stage')
    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-perfwave9')
    files = paths(lane)
    peer = None
    if mode != 'gate' or lane == 'c':
        files.append(ROOT / 'orchestration/ledger/frozen.json')
    if mode != 'gate':
        files.append(filenames(lane)[2])
    if mode in ('B', 'C'):
        subprocess.run(['git', 'fetch', '-q', 'origin', 'pt/codex-busyrate9'], cwd=ROOT, check=True)
        peer = check_release(mode)
        files.append(RECORDS / f'release-{mode.lower()}.json')
        if mode == 'C':
            first = git('log', '-1', '--format=%cI', '--', 'polymorphic-tensile/graph/perfwave9/release-c.json')
            require(first and datetime.fromisoformat(first) <= C_DEADLINE, 'C release not committed by cutoff')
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
    if lane == 'c':
        subprocess.run([target / PTQ.relative_to(ROOT.parent), 'check-frozen',
                        target / (RECORDS / 'c-commitment.json').relative_to(ROOT.parent)], cwd=target, check=True)
    if mode != 'gate':
        subprocess.run([target / PTQ.relative_to(ROOT.parent), 'check-frozen',
                        target / filenames(lane)[2].relative_to(ROOT.parent)], cwd=target, check=True)
    print('published snapshot', pin)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=MODES)
    parser.add_argument('mode')
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    export(args.lane, args.mode, args.target.resolve())
