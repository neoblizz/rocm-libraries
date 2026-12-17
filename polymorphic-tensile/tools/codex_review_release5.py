#!/usr/bin/env python3
"""Usage: codex_review_release5.py [--local-series] — verify the four final tips and replay the Origami handoff."""

import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_counterguard5 import snapshot_environment
from codex_review_freeze5 import BASE, sha
from codex_review_graphrows import Snapshot
from codex_review_pub4 import FORK, PREFIX, ancestor, git, history, patterns, published
from codex_review_queue import require
from codex_review_series5 import changed, inspect


EXTENSION = 'codex-origami-ext'
TIPS = {'codex-handoff': '3957e17864a', 'graph-reuse': '6996dcc3282',
        'codex-origami': 'c2ef95b09fc', EXTENSION: '14ccb8ecc1a'}
FIXED = ('graph/graph-v2.json', 'graph/param-graph.json', 'tools/graph_core.py', 'graph/measurements.csv')
PRE_GUARD = '79465d72e37'
GUARD = '8501dd8690b'
NATIVE = 'shared/origami/'
BINDING = 'bindings/python/rocm-origami/'
README = NATIVE + 'README.md'
SERIES = (
    ('3b8e2abde5a', '27c4945667f18e4528ef1597758a602e8ed33682',
     (NATIVE + 'CMakeLists.txt', NATIVE + 'include/origami/gemm_extensions.hpp', NATIVE + 'src/origami/gemm.cpp',
      NATIVE + 'src/origami/gemm_extensions.cpp', NATIVE + 'src/origami/gemm_traffic.hpp')),
    ('5735a7c73d2', '9a2f99177ed6c0bdb0ad52bc4e1c3b0821563cc0',
     (BINDING + 'csrc/bindings.cpp', BINDING + 'src/origami/__init__.py')),
    ('7eb3f5c3459', '52b64ac936a93d4b16d8c6de847b4faf2326843c',
     (BINDING + 'tests/test_gemm_extensions.py', NATIVE + 'tests/CMakeLists.txt', NATIVE + 'tests/test_gemm_extensions.cpp')),
    ('9c3a479c0f0', '35ddf84a1a73e046db04b65e15ab3f9addd5292b', (README,)),
    ('d4a29fdb585', '54512f4ce1d260f0d553016067d6905f6db3d199',
     (README, NATIVE + 'src/origami/gemm_extensions.cpp', NATIVE + 'tests/test_gemm_extensions.cpp')),
)


def origami_history(start, stop):
    """The only broad-domain matches must be the unmodified public GPU documentation link."""
    rules = patterns()
    span = start + '..' + stop
    reference = git('show', FORK + ':' + README).splitlines()[114]
    require(rules['bare-domain'].search(reference), 'expected public link at product baseline')
    listing = git('log', '--no-renames', '--name-only', '-m', '--format=%B', span)
    require(not any(rule.search(listing) for rule in rules.values()), 'message or path marker')
    entries = git('rev-list', '--no-commit-header', '--format=', '--objects', '--filter=object:type=blob', span)
    inherited = 0
    for entry in entries.decode().splitlines():
        blob, path = entry.split(' ', 1)
        content = git('cat-file', 'blob', blob)
        if path == README:
            require(content.splitlines().count(reference) == 1, 'public documentation link changed')
            content = content.replace(reference, b'', 1)
            inherited += 1
        require(not any(rule.search(content) for rule in rules.values()), 'unexpected history marker')
    require(inherited == 2, 'wrong README history')
    print('history', stop[:11], len(entries.splitlines()), 'blobs; only two inherited public links')


def publications():
    require(ancestor(BASE, 'origin/polymorphic-tensile'), 'unpublished shared base')
    for name, pin in TIPS.items():
        target = published(name)
        require(target.rev.startswith(pin) and ancestor(BASE, target.rev), 'review changed tip: ' + name)
        status = target.text(f'sessions/{name}/STATUS.md')
        require(re.findall(r'^Phase: (.*)$', status, re.M) == ['DONE'], 'phase: ' + name)
        git('diff', '--check', BASE, target.rev)
        require(not changed(BASE, target.rev, *(PREFIX + path for path in FIXED)), 'changed graph or outcomes')
        outside = {path for path in changed(BASE, target.rev) if not path.startswith(PREFIX)}
        if name == EXTENSION:
            require(ancestor(PRE_GUARD, GUARD) and ancestor(GUARD, target.rev), 'missing guard ancestry')
            require(outside == {path for _, _, paths in SERIES for path in paths}, 'unexpected product changes')
            require(not changed(GUARD, target.rev, NATIVE, BINDING), 'unreviewed product changes')
            require(sha(target.rev, 'handoff/origami-mechanisms.md') ==
                    '40d32f93215ca53ffb784ec46aed3412b17025caba9753590cc71590dc2e4068', 'changed handoff')
            origami_history(BASE, target.rev)
        else:
            require(not outside, 'unexpected product change: ' + name)
            history(BASE, target.rev)
        print(name, pin, 'DONE')


def replay(directory, local):
    """Reconstruct each product tree from published files, or apply the actual local mail patches."""
    env = snapshot_environment(Snapshot(FORK), directory)

    def scratch(*args, patch=None):
        return subprocess.check_output(['git', *args], cwd=directory, env=env, input=patch).decode().strip()

    scratch('read-tree', FORK)
    previous = FORK
    for pin, tree, paths in SERIES:
        if local:
            commit = Snapshot(pin).rev
            require(git('show', '-s', '--format=%P', commit).decode().strip() == previous, 'product ancestry')
            require(changed(previous, commit) == set(paths), 'unrelated or transient product changes')
            git('diff', '--check', previous, commit)
            patch = git('format-patch', '--stdout', '--no-signature', '--full-index', '-1', commit)
            previous = commit
        else:
            start, stop = (PRE_GUARD, GUARD) if pin == SERIES[-1][0] else (FORK, PRE_GUARD)
            require(changed(start, stop, *paths) == set(paths), 'missing published patch content')
            patch = git('diff', '--binary', '--no-ext-diff', '--no-textconv', start, stop, '--', *paths)
        scratch('apply', '--cached', '--whitespace=error', '-', patch=patch)
        require(scratch('write-tree') == tree, 'product tree mismatch: ' + pin)
        print('local patch' if local else 'published source', pin, tree)
    if local:
        require(previous == Snapshot('refs/heads/pt/handoff-origami-mechanisms').rev, 'wrong local tip')
        require(not changed(previous, GUARD, NATIVE, BINDING), 'local and published product trees differ')
        origami_history(FORK, previous)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-series', action='store_true', help='also require the local-only product ref')
    args = parser.parse_args()
    publications()
    inspect(False)
    with TemporaryDirectory() as root:
        replay(Path(root), False)
    if args.local_series:
        with TemporaryDirectory() as root:
            replay(Path(root), True)
