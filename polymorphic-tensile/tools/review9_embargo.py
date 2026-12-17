#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_embargo.py [revision ...] (no prices, no launches)."""

from collections import Counter
import json
import subprocess
import sys

from review9_clock import blob, git, require, sha


FRAME = 'graph/perfwave9/e-plan.json'
REGISTRATION = '2301a8476b9'


def main(*refs):
    raw = blob(REGISTRATION, FRAME)
    plan = json.loads(raw)
    require(plan['seed'] == 9420917 and plan['cohort'] == 'E' and 'no pricing' in plan['embargo'], 'embargo')
    require(Counter((row['ga'], row['natural'], row['parts']) for row in plan['rows']) ==
            {(3, 1, 2): 128, (3, 2, 1): 128, (3, 4, 1): 128, (3, 8, 1): 122}, 'cells')
    tokens = {row[field] for row in plan['rows'] for field in ('uid', 'body', 'symbol', 'id')}
    require(len(tokens) == 2024, 'unique tokens')
    print('registration', sha(raw), 'tokens', len(tokens))
    for ref in (REGISTRATION, *refs):
        revision = git('rev-parse', '--verify', ref + '^{commit}').decode().strip()
        search = subprocess.run(['git', 'grep', '--threads=2', '-lF', '-f', '-', revision, '--', '.'],
                                input=('\n'.join(sorted(tokens)) + '\n').encode(), stdout=subprocess.PIPE)
        require(search.returncode in (0, 1), 'git grep failed')
        files = {name.split(':', 1)[1].removeprefix('polymorphic-tensile/')
                 for name in search.stdout.decode().splitlines()}
        registered = subprocess.run(['git', 'merge-base', '--is-ancestor', REGISTRATION, revision]).returncode == 0
        print(revision[:11], 'matched files', len(files))
        require(files == ({FRAME} if registered else set()), 'unexpected E identities outside registration')
        if registered:
            require(blob(revision, FRAME) == raw, 'registration changed')


if __name__ == '__main__':
    main(*sys.argv[1:])
