#!/usr/bin/env python3
"""Usage: codex_review_pub4.py [--base] [--history] [--strict] [--tips MAG MECH REVIEW]."""

import argparse
import ast
import base64
from collections import Counter
from hashlib import sha256
import re
import subprocess

from codex_review_graphrows import ROOT, Snapshot
from codex_review_mag_guard import MANIFEST
from codex_review_queue import require
from codex_review_support4 import BASE, archive


DATA = 'd41ad64c59a8bee7b943154f76d23727a62d035e'
FORK = '9adc6cf75025dfc31a29d9a20cd549ba87c15ea9'
TARGETS = ('graph-mag-2', 'codex-mech', 'codex-review-4')
PREFIX = 'polymorphic-tensile/'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def ancestor(earlier, later):
    return subprocess.run(['git', 'merge-base', '--is-ancestor', earlier, later], cwd=ROOT, check=False).returncode == 0


def published(name, revision=None):
    remote = 'refs/remotes/origin/pt/' + name
    snapshot = Snapshot(revision or remote)
    require(ancestor(BASE, snapshot.rev), 'wrong session base')
    require(ancestor(snapshot.rev, 'origin/polymorphic-tensile') or ancestor(snapshot.rev, remote),
            'unpublished session snapshot')
    return snapshot


def data_pin(target, strict):
    require(ancestor(DATA, BASE), 'unreachable shared data')
    lines = git('ls-tree', '-r', DATA, '--', PREFIX).decode().splitlines()
    pairs = [(path, meta.split()[2]) for line in lines for meta, path in [line.split('\t', 1)]
             if path.endswith('.csv')]
    digest = sha256(''.join(f'{path} {blob}\n' for path, blob in sorted(pairs)).encode()).hexdigest()
    require(len(pairs) == 185 and digest == MANIFEST, 'shared data pin changed')
    module = ast.parse(target.text('tools/graph_mag_design.py'))
    values = {node.targets[0].id: ast.literal_eval(node.value) for node in module.body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
              and node.targets[0].id in ('BASE_REF', 'MANIFEST_SHA')}
    ok = values == {'BASE_REF': DATA, 'MANIFEST_SHA': digest}
    print('shared data', DATA[:11], len(pairs), 'CSV blobs; design literal and manifest match', ok)
    require(ok or not strict, 'design still uses an unavailable source or incorrect digest')


def patterns():
    policy = archive().text('orchestration/finalize-history.sh')
    payload, = re.findall(r'printf %s ([A-Za-z0-9+/=]+) \| base64 -d', policy)
    return {
        'policy': re.compile(rb'\b(?:' + base64.b64decode(payload, validate=True) + rb')\b', re.I),
        'bare-domain': re.compile(rb'(?<!@)\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.amd\.com\b', re.I),
        'home-path': re.compile(rb'/home/[A-Za-z0-9][-_.a-z0-9]+/', re.I),
        'address': re.compile(rb'\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b'),
    }


def history(start, stop):
    """Scan each newly reachable blob once, plus paths and messages including merges; never echo matches."""
    require(ancestor(start, stop), 'unrelated histories')
    span = start + '..' + stop
    checks = patterns()
    listing = git('log', '--no-renames', '--name-only', '-m', '--format=%B', span)
    messages = {key: len(check.findall(listing)) for key, check in checks.items()}
    inventory = git('rev-list', '--no-commit-header', '--format=', '--objects', '--no-object-names',
                    '--filter=object:type=blob', span)
    blobs = inventory.splitlines()
    require(blobs and len(set(blobs)) == len(blobs), 'no distinct published content')
    hits = Counter()
    with subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        for blob in blobs:
            process.stdin.write(blob + b'\n')
            process.stdin.flush()
            identity, kind, extent = process.stdout.readline().split()
            require(blob == identity and kind == b'blob', 'incomplete blob')
            data = process.stdout.read(int(extent))
            require(len(data) == int(extent) and process.stdout.read(1) == b'\n', 'truncated blob')
            for key, check in checks.items():
                if check.search(data):
                    hits[key] += 1
        process.stdin.close()
        require(process.wait() == 0, 'Git read failed')
    print('history', start[:11], stop[:11], 'blobs', len(blobs), 'flagged blobs', dict(hits),
          'message/path hits', {key: count for key, count in messages.items() if count})
    require(not hits['policy'] and not messages['policy'], 'policy marker in published history')
    if start == BASE:
        require(not hits and not any(messages.values()), 'review session privacy flags before release')


def scope(snapshot, name):
    span = BASE + '..' + snapshot.rev
    names = git('log', '--format=', '--name-only', '--no-renames', '-m', span).decode().splitlines()
    paths = {path for path in names if path}
    require(paths and all(path.startswith(PREFIX) for path in paths), 'out-of-scope change')
    require(not any(re.search(r'/sessions/[^/]+/(?:STOP|PROMPT.md|ORCHESTRATOR.md)$', path)
                    for path in paths), 'private instruction artifact')
    status = snapshot.text(f'sessions/{name}/STATUS.md')
    phases = re.findall(r'^Phase: ([A-Z]+)$', status, re.M)
    require(len(phases) == 1 and phases[0] in {'SETUP', 'RESEARCH', 'BUILD', 'BENCH', 'WRITEUP', 'DONE', 'BLOCKED'},
            'canonical phase')
    print(name, snapshot.rev[:11], phases[0], 'commits', int(git('rev-list', '--count', span)), 'paths', len(paths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', action='store_true', help='also scan inherited project history')
    parser.add_argument('--history', action='store_true', help='scan session-divergent history')
    parser.add_argument('--strict', action='store_true', help='require merged-data repin')
    parser.add_argument('--tips', nargs=3, metavar=('MAG', 'MECH', 'REVIEW'))
    args = parser.parse_args()
    archive()
    if args.base:
        history(FORK, BASE)
    for name, revision in zip(TARGETS, args.tips or [None] * 3, strict=True):
        target = published(name, revision)
        scope(target, name)
        if args.history:
            history(BASE, target.rev)
        if name == TARGETS[0]:
            data_pin(target, args.strict)


if __name__ == '__main__':
    main()
