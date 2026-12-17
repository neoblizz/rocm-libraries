#!/usr/bin/env python3
"""Usage: codex_review_d0build4.py MAG_REV [--browser] [--diagnose] — isolated D0 rebuild and drift checks."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_corefolds import load
from codex_review_fill_guard4 import snapshot
from codex_review_pub4 import PREFIX, git, published
from codex_review_queue import require
from codex_review_viz3 import MODULES, VIEWER, equal, parse, receipts


BASE = 'graph/param-graph.json'
V2 = 'graph/graph-v2.json'
PINS = VIEWER + '/evidence.sha256'
RECORD = 'graph/edits/graph-core-p3-frozen.json'
OUTPUT = Path.home() / 'pt-data/codex-review-4'


@contextmanager
def workspace(target):
    paths = git('ls-tree', '-r', '--name-only', target.rev, '--', PREFIX + 'graph', PREFIX + VIEWER)
    files = [path.removeprefix(PREFIX) for path in paths.decode().splitlines()]
    require(len(files) == len(set(files)) and all(item in files for item in (BASE, V2, PINS, RECORD)), 'inputs')
    with snapshot(target, files, MODULES) as (root, env):
        yield root, env


def invoke(root, env, command, label):
    result = subprocess.run(command, cwd=root, env=env, capture_output=True, timeout=240)
    context = result.stdout + result.stderr
    if result.returncode:
        OUTPUT.mkdir(exist_ok=True, parents=True)
        (OUTPUT / (label + '.log')).write_bytes(context)
        print('failed', label, 'exit', result.returncode, 'see private', label + '.log')
    return result.returncode, context


def drift(before, after):
    if before == after:
        print('committed overlay matches rebuilt bytes')
        return False
    old, new = map(json.loads, (before, after))
    print('overlay differs', sha256(before).hexdigest()[:16], '->', sha256(after).hexdigest()[:16],
          'fields', sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key)))
    for field in ('nodes', 'edges'):
        previous, current = [{item['id'] for item in obj[field]} for obj in (old, new)]
        print(field, len(previous), '->', len(current), 'missing', sorted(current - previous),
              'extra', sorted(previous - current))
    return True


def smoke(root, env, document):
    checker = VIEWER + '/check_browser.py'
    require('--disable-gpu' in (root / checker).read_text(), 'not CPU-only')
    OUTPUT.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=OUTPUT) as folder:
        page = Path(folder) / 'graph.html'
        page.write_bytes(document)
        status, log = invoke(root, env, [sys.executable, '-B', checker, str(page)], 'browser')
        require(not status and b'No browser errors or requests outside the local document' in log, 'browser check')
    print('browser offline control passed')


def exercise(target, root, env, browser, menus):
    document = (root / 'direct.html').read_bytes()
    data = parse(document, root)
    equal(data['base'], json.loads((root / BASE).read_bytes()), 'base')
    equal(data['graph'], json.loads((root / V2).read_bytes()), 'overlay')
    for name, digest in data['sha256'].items():
        require(sha256((root / 'graph' / name).read_bytes()).hexdigest() == digest, 'viewer input binding')
    require(sha256((root / 'tools/graph_core.py').read_bytes()).hexdigest() == data['evaluator'], 'core mismatch')
    with load(target) as model:
        graph = model.Graph(root / V2, root / BASE)
        constants = model.load_constants(root / 'graph/constants-v2.json')
        equal(data['constants'], constants, 'price vector')
        receipts(target, root, data, model, graph, constants, menus)
    if browser:
        smoke(root, env, document)


def check(target, browser, diagnose, direct_only=False, menus=False):
    with workspace(target) as (root, env):
        first = (root / V2).read_bytes()
        manifest = (root / PINS).read_bytes()
        cli = [sys.executable, '-B', VIEWER + '/generate.py', '-o', 'direct.html']
        direct, _ = invoke(root, env, cli, 'direct')
        require(first == (root / V2).read_bytes(), 'generator overwrote input')
        if direct_only:
            require(not direct, 'direct generation failed')
            exercise(target, root, env, browser, menus)
            return
        command = ['bash', VIEWER + '/rebuild.sh', '-o', 'rebuilt.html', '--no-browser']
        code, output = invoke(root, env, command, 'rebuild')
        stale = drift(first, (root / V2).read_bytes())
        changed = manifest != (root / PINS).read_bytes()
        print('direct exit', direct, 'pin refresh', changed, 'rebuild exit', code)
        if code and b'stale graph references: edits/graph-core-retro-option-b.json' in output:
            print('stale graph references: edits/graph-core-retro-option-b.json')
        require(not code, 'rebuild failed')
        count, = re.findall(rb'Ran (\d+) tests? in ', output)
        print('viewer tests', int(count))
        document = (root / 'rebuilt.html').read_bytes()
        data = parse(document, root)
        print('fields', sorted(data), 'HTML matches direct', not direct and document == (root / 'direct.html').read_bytes())
        if browser:
            smoke(root, env, document)
        require(diagnose or (not stale and not changed and not direct and
                             document == (root / 'direct.html').read_bytes()), 'stale D0 snapshot')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--diagnose', action='store_true')
    parser.add_argument('--direct-only', action='store_true', help='replay committed state without rebuilding it')
    parser.add_argument('--menus', action='store_true', help='also compare direct viewer menus with live graph')
    options = parser.parse_args()
    check(published('graph-mag-2', options.graph), options.browser, options.diagnose,
          options.direct_only, options.menus)
