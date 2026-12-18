#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_embargo.py [session ...] (before E forecast only)."""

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
INPUTS = {
    'graph/eval10/e-jobs.json': ('aebd1dfc6a5', 'd41367a66ca'),
    'graph/eval10/e-packets.tsv': ('aebd1dfc6a5',),
}
GATE = 'graph/eval10/e-gate.json'


def main(*sessions):
    os.chdir(Path(__file__).resolve().parents[2])
    frame = blob(REGISTRATION, FRAME)
    tokens = {item[key] for item in json.loads(frame)['rows'] for key in ('uid', 'id', 'symbol', 'body')}
    require(len(tokens) == 2024 and frame == blob(BASE, FRAME), 'initial E identities')
    pattern = re.compile(b'|'.join(map(re.escape, sorted(token.encode() for token in tokens))))
    for session in sessions or ('codex-eval10', 'codex-ga3-10', 'codex-gfx1201-10', 'codex-review-11', 'claude-steer-10'):
        tip = git('rev-parse', 'origin/pt/' + session).decode().strip()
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
                require(session == 'codex-eval10', (session, commit, path))
                if path == GATE:
                    require(sha(raw) == 'f7e67f00e5b0f8056808d45412de1d173c26657113980c9c47828a64006dace8',
                            'new gate needs transcript review')
                else:
                    require(any(blob(pin, path) == raw for pin in INPUTS.get(path, ())), (commit, path))
                counts[path] += 1
        print(session, tip[:11], len(commits), 'commits; changed E files', dict(counts))


if __name__ == '__main__':
    main(*sys.argv[1:])
