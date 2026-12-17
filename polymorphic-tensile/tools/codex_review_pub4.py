#!/usr/bin/env python3
"""Usage: codex_review_pub4.py [--active] [--base] [--history] [--records] [--strict] [--tips MAG PEER REVIEW]."""

import argparse
import ast
import base64
from collections import Counter
from functools import cache
from hashlib import sha256
import json
import re
import subprocess

from codex_review_graphrows import ROOT, Snapshot
from codex_review_library import unique
from codex_review_mag_guard import MANIFEST
from codex_review_queue import require
from codex_review_support4 import BASE, archive


DATA = 'd41ad64c59a8bee7b943154f76d23727a62d035e'
FORK = '9adc6cf75025dfc31a29d9a20cd549ba87c15ea9'
TARGETS = ('graph-mag-2', 'codex-mech', 'codex-review-4')
ACTIVE = ('graph-mag-2', 'codex-struct', 'codex-review-4')
STRUCT_BASE = 'cbc30b578f0'
PREFIX = 'polymorphic-tensile/'
PIN = r'\b(?:[0-9a-f]{11}|[0-9a-f]{40})\b'
LINK = re.compile(rf'(?:(?P<pin>{PIN}):\s*)?(?P<path>\b(?:graph|tools|notes|data|bench|handoff)/'
                  r'[\w./-]+\.(?:py|json|csv|md|txt|sh|cpp)\b)')
PEER_FILES = {
    'data/graph_mag2_m2_set_gfx1201.csv': 'ad8d825786c',
    'data/graph_mag2_m2_probe_gfx1201.csv': 'ad8d825786c',
    'data/graph_mag2_m2_cells_gfx1201.csv': '767e3ab34dc',
    'data/graph_mag2_m2_raw_manifest.txt': '767e3ab34dc',
    'data/graph_mag2_sk_idset_gfx942.csv': '3ad736bf4c1',
    'data/graph_mag2_sk_cells_gfx942.csv': 'cadbe20211f',
    'data/graph_mag2_sk_raw_manifest.txt': 'cadbe20211f',
    'graph/eval/graph-mag2-split.csv': 'f2a9605eb73',
    'graph/eval/graph-mag2-sk-e-predictions.csv': 'f2a9605eb73',
    'graph/edits/graph-mag2-sk-split-chain-saturation.json': 'bf363edd51e',
}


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


def fork_point(snapshot, name):
    if name == 'codex-struct':
        require(ancestor(STRUCT_BASE, snapshot.rev), 'missing structural spec')
        return Snapshot(STRUCT_BASE).rev
    if name == 'codex-review-4':
        common = git('merge-base', snapshot.rev, 'origin/polymorphic-tensile').decode().strip()
        if common != snapshot.rev:
            return common
    return BASE


def data_pin(target, strict):
    require(ancestor(DATA, BASE), 'unreachable shared data')
    lines = git('ls-tree', '-r', DATA, '--', PREFIX).decode().splitlines()
    pairs = [(path, meta.split()[2]) for line in lines for meta, path in [line.split('\t', 1)]
             if path.endswith('.csv')]
    digest = sha256(''.join(f'{path} {blob}\n' for path, blob in sorted(pairs)).encode()).hexdigest()
    require(len(pairs) == 185 and digest == MANIFEST, 'shared data pin changed')
    for arch in ('gfx942', 'gfx950'):
        path = f'data/feature_enable_p3_frozen_{arch}.csv'
        require(blob_digest('8f4c2e40182', path) == blob_digest(DATA, path) == blob_digest(target.rev, path),
                'legacy plan not reproducible from shared data')
    module = ast.parse(target.text('tools/graph_mag_design.py'))
    values = {node.targets[0].id: ast.literal_eval(node.value) for node in module.body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
              and node.targets[0].id in ('BASE_REF', 'MANIFEST_SHA')}
    ok = values == {'BASE_REF': DATA, 'MANIFEST_SHA': digest}
    print('shared data', DATA[:11], len(pairs), 'CSV blobs; design literal and manifest match', ok)
    require(ok or not strict, 'design still uses an unavailable source or incorrect digest')


@cache
def origin_of(pin):
    commit = Snapshot(pin).rev
    for branch in ('polymorphic-tensile', *(f'pt/{name}' for name in TARGETS), 'pt/handoff-col-band-cap',
                   'pt/handoff-uso2-start-count', 'pt/codex-struct'):
        if ancestor(commit, 'origin/' + branch):
            return branch
    raise ValueError(('not on an expected origin ref', pin))


def links(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from links(item)
    elif isinstance(value, dict):
        if 'sha256' in value and 'path' in value:
            yield value
        for key, item in value.items():
            match = LINK.fullmatch(key)
            if match and isinstance(item, str) and re.fullmatch('[a-f0-9]{64}', item):
                yield {'path': match['path'], 'commit': match['pin'], 'sha256': item}
            yield from links(item)


@cache
def blob_digest(revision, path):
    require(re.fullmatch(r'[\w./-]+', path) and '..' not in path, 'unsafe record path')
    return sha256(git('show', revision + ':' + PREFIX + path)).hexdigest()


def structural_sources(document, bindings):
    peer = {}
    batch_files = {}
    edits = 'graph/edits/codex-struct-'
    schema = document['schema']
    if schema == 'codex-struct/topology/1':
        published('graph-mag-2', document['repaired'])
        published('graph-mag-2', document['stale'])
        bindings.add((document['stale'], 'graph/graph-v2.json', document['stale_sha256']))
        bindings.add(('29b3a5e09e4', 'graph/codex-struct/panel.json', document['panel_sha256']))
    elif schema == 'codex-struct/prior/1':
        published('graph-mag-2', document['underlying_model'])
        bindings.add(('00d4a3b0861', 'tools/codex_struct/model.py', document['source_sha256']))
        bindings.add(('29b3a5e09e4', 'graph/codex-struct/panel.json', document['registration_sha256']))
    elif schema in ('codex-struct/id/1', 'codex-struct/forecast/1'):
        bindings.add((document['prior_commit'], edits + 'priors.json', document['prior_sha256']))
        if schema == 'codex-struct/id/1':
            batch_files['id'] = (document['id_commit'], document['evidence'])
        else:
            bindings.add(('219c57353ff', edits + 'identification.json', document['id_record_sha256']))
    elif schema == 'codex-struct/heldout/1':
        bindings.add((document['forecast'], edits + 'frozen.json', document['forecast_sha256']))
        require(set(document['batches']) == {'cap', 'pairs', 'under', 'full'}, 'test batches')
        for name, entry in document['batches'].items():
            require(entry['commit'] == document['forecast'], 'wrong test run revision')
            batch_files[name] = (document['measurement'], entry)
    elif schema == 'codex-struct/limits/1':
        bindings.add((document['scores'], edits + 'heldout.json', document['input_sha256']))
    elif schema == 'codex-struct/replay/1':
        model = published('graph-mag-2', document['source']).rev
        require(model == published('graph-mag-2', '34a55cd11db').rev, 'unregistered replay model')
        peer = dict.fromkeys(document['inputs'], model)
    elif schema == 'codex-struct/pattern-amendments/1':
        bindings.add((document['result'], edits + 'heldout.json', document['heldout_sha256']))
        model = published('graph-mag-2', document['source_commit']).rev
        require(model == published('graph-mag-2', '34a55cd11db').rev, 'unregistered model')
        sources = {f'graph/patterns/{key}.json': entry for key, entry in document['pattern_updates'].items()}
        sources['graph/edits/graph-mag2-m4-cap.json'] = document['historical_context_only']
        for path, record in sources.items():
            require(path == record['source'], 'wrong pattern or M4 receipt')
            bindings.add((model, path, record['sha256']))
            peer[path] = model
        peer['handoff/col-band-cap.md'] = '6a55be3ebd7'
        peer['handoff/uso2-start-count.md'] = '423a131c1c6'
    for batch, (pin, receipt) in batch_files.items():
        for stage, field in (('gate', 'gate_sha256'), ('measure', 'timed_sha256')):
            bindings.add((pin, f'graph/codex-struct/raw/{batch}-{stage}.txt', receipt[field]))
    return peer


def records(snapshot, name):
    start = fork_point(snapshot, name)
    paths = git('diff', '--name-only', start, snapshot.rev, '--', PREFIX + 'graph/edits').decode().splitlines()
    paths = [path.removeprefix(PREFIX) for path in paths if path.endswith('.json')]
    pins, citations, bindings = set(), set(), set()
    foreign = PEER_FILES if name == 'codex-mech' else {}
    for path in paths:
        document = json.loads(snapshot.text(path), object_pairs_hook=unique)
        if name == 'codex-struct':
            foreign = structural_sources(document, bindings)
        if name == 'codex-review-4':
            fields = ('id', 'edit_ops', 'nodes', 'edges', 'regime', 'predicted_delta', 'measured_delta', 'evidence')
            require(all(document.get(key) for key in fields), path)
            if path == 'graph/edits/codex-review-4-struct.json':
                receipt = document['predicted_delta']
                for field, checksum in (('panel', 'panel_sha256'), ('forecast', 'forecast_sha256'),
                                        ('test_forecast', 'test_sha256')):
                    if field in receipt or checksum in receipt:
                        match = LINK.fullmatch(receipt[field])
                        require(match and match['pin'], 'missing structured forecast pin')
                        bindings.add((match['pin'], match['path'], receipt[checksum]))
        for link in links(document):
            if isinstance(link, str):
                pins.update(re.findall(PIN, link))
                for match in LINK.finditer(link):
                    source = match['pin'] or foreign.get(match['path'], snapshot.rev)
                    citations.add((source, match['path']))
            else:
                source = link.get('commit') or foreign.get(link['path'])
                if name == 'codex-struct' and document.get('schema') in ('codex-struct/topology/1', 'codex-struct/prior/1'):
                    require(not source and link['path'] in document['inputs'], 'ambiguous graph source')
                    source = document.get('repaired') or document['underlying_model']
                bindings.add((source, link['path'], link['sha256']))
    require(paths and pins, 'no edit references')
    owners = Counter(origin_of(pin) for pin in sorted(pins))
    for revision, path in sorted(citations):
        if revision != snapshot.rev:
            origin_of(revision)
        blob_digest(revision, path)
    historical = []
    for pin, path, digest in bindings:
        require(re.fullmatch(r'[0-9a-f]{64}', digest), path)
        if pin:
            origin_of(pin)
        if blob_digest(pin or snapshot.rev, path) != digest:
            require(not pin, ('wrong explicit pin', pin, path))
            revisions = git('log', '--format=%H', start + '..' + snapshot.rev, '--', PREFIX + path).decode().splitlines()
            older = next((rev for rev in (*revisions, start) if blob_digest(rev, path) == digest), None)
            require(older, ('no corresponding source version', path))
            historical.append((path, older[:11]))
    print('records', len(paths), 'pins by origin', dict(owners), 'citations', len(citations),
          'path-digests', len(bindings), 'implicit archived inputs', sorted(historical))
    if name == 'codex-review-4':
        for path in ('notes/codex-review-4.md', 'sessions/codex-review-4/STATUS.md'):
            mentioned = set(re.findall(PIN, snapshot.text(path)))
            require(mentioned, 'missing review source pins')
            print(path, 'distinct revision tokens', len(mentioned), dict(Counter(origin_of(pin) for pin in sorted(mentioned))))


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
    if start != FORK:
        require(not hits and not any(messages.values()), 'review session privacy flags before release')


def scope(snapshot, name):
    span = fork_point(snapshot, name) + '..' + snapshot.rev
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
    parser.add_argument('--active', action='store_true', help='R46 steering: peer is codex-struct, not codex-mech')
    parser.add_argument('--base', action='store_true', help='also scan inherited project history')
    parser.add_argument('--history', action='store_true', help='scan session-divergent history')
    parser.add_argument('--records', action='store_true', help='verify edit pins, explicit links and path-digest pairs')
    parser.add_argument('--strict', action='store_true', help='require merged-data repin')
    parser.add_argument('--tips', nargs=3, metavar=('MAG', 'PEER', 'REVIEW'))
    args = parser.parse_args()
    archive()
    if args.base:
        history(FORK, BASE)
    for name, revision in zip(ACTIVE if args.active else TARGETS, args.tips or [None] * 3, strict=True):
        target = published(name, revision)
        scope(target, name)
        if args.history:
            history(fork_point(target, name), target.rev)
        if args.records:
            records(target, name)
        if name == TARGETS[0]:
            data_pin(target, args.strict)


if __name__ == '__main__':
    main()
