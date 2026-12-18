#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_embargo.py [session ...] (default: final pre-freeze snapshots)."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from review9_clock import blob, git, require, sha
from review9_embargo import FRAME, REGISTRATION


BASE = '117f0c31d76'
SNAPSHOTS = {'codex-eval10': '33f8cdb6aec', 'codex-ga3-10': 'c7a432d1b9e^',
             'codex-gfx1201-10': '0eb45218261', 'codex-review-11': '43c0537de8e',
             'claude-steer-10': 'f542d07e7e9'}
INPUTS = {
    'graph/eval10/e-jobs.json': ('aebd1dfc6a5', 'd41367a66ca'),
    'graph/eval10/e-packets.tsv': ('aebd1dfc6a5',),
}
GATE = 'graph/eval10/e-gate.json'
ADMISSION = 'graph/ga3-10/admission.json'


def main(*sessions):
    os.chdir(Path(__file__).resolve().parents[2])
    frame = blob(REGISTRATION, FRAME)
    tokens = {item[key] for item in json.loads(frame)['rows'] for key in ('uid', 'id', 'symbol', 'body')}
    require(len(tokens) == 2024 and frame == blob(BASE, FRAME), 'initial E identities')
    pattern = re.compile(b'|'.join(map(re.escape, sorted(token.encode() for token in tokens))))
    for session in sessions or SNAPSHOTS:
        ref = 'origin/pt/' + session if sessions else SNAPSHOTS[session]
        tip = git('rev-parse', ref).decode().strip()
        git('merge-base', '--is-ancestor', BASE, tip)
        require(blob(tip, FRAME) == frame, 'changed registration')
        commits = git('rev-list', '--reverse', BASE + '..' + tip).decode().splitlines()
        counts = Counter()
        for commit in commits:
            require(not pattern.search(git('show', '-s', '--format=%B', commit)), (commit, 'message'))
            changed = git('diff-tree', '--no-commit-id', '--name-only', '--diff-filter=ACMRT', '-r', '-m',
                          '--relative', '-z', commit, '--', '.').decode().split('\0')
            paths = sorted(set(changed) - {''})
            if not paths:
                continue
            matches = subprocess.run(['git', 'grep', '--threads=2', '-lF', '-f', '-', commit, '--', *paths],
                                     input=('\n'.join(sorted(tokens)) + '\n').encode(), stdout=subprocess.PIPE)
            require(matches.returncode in (0, 1), 'identity scan failed')
            for line in matches.stdout.decode().splitlines():
                name = line.split(':', 1)[1]
                require(name.startswith('polymorphic-tensile/'), (commit, name))
                path = name.removeprefix('polymorphic-tensile/')
                raw = blob(commit, path)
                if session == 'codex-ga3-10' and path == ADMISSION:
                    require(sha(raw) == 'ce93d2790489fec90e0401745b0d945c5c5ac66cb79263f387f006ce8a64b6ca',
                            'new admission needs blind review')
                elif session != 'codex-eval10':
                    raise ValueError((session, commit, path))
                elif path == GATE:
                    require(sha(raw) == 'f7e67f00e5b0f8056808d45412de1d173c26657113980c9c47828a64006dace8',
                            'new gate needs transcript review')
                else:
                    require(any(blob(pin, path) == raw for pin in INPUTS.get(path, ())), (commit, path))
                counts[path] += 1
        print(session, tip[:11], len(commits), 'commits; changed E files', dict(counts))


if __name__ == '__main__':
    main(*sys.argv[1:])
