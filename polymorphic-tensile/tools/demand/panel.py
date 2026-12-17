#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools:$BUILD/py python3 -B tools/demand/panel.py SHA [--write]."""

from collections import Counter
from math import sqrt
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, OUT, ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.fresh import numeric
from release import BASE, HOST, candidate, gate, release, shape_keys


STEER = '197e589ca2cac8180f5b05c68aacb6ec0911f933'
LEDGER = 'f2459165af1a7c879fa8daf04d8913a2b4274d91a494da4fd74b8514a7137a29'
REVIEW = '117843d9ae9a11b8a195cf5b04efb1b5082d1dea'
SPLIT = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'
STORE = OUT / 'demand'
DRIVER = Path(__file__).resolve().parent
STAGED = ('acquire.py', 'collect.py', 'protocol.py', 'guard.py', 'gpu-lock.sh', 'fresh_probe.cpp',
          'compile.sh', 'frame.patch', 'build.sh')


def source(name):
    if name == 'gpu-lock.sh':
        return ROOT / 'orchestration' / name
    if name == 'fresh_probe.cpp':
        return ROOT / 'tools/graph_origami' / name
    return DRIVER / name


def external(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT)


def screen(directory):
    raw = external(STEER, 'graph/steer5/exposure-ledger.json')
    require(sha(raw) == LEDGER, 'wrong exposure ledger')
    checker = external(STEER, 'tools/steer5/exposure_ledger.py')
    (directory / 'ledger.json').write_bytes(raw)
    (directory / 'check.py').write_bytes(checker)
    review = external(REVIEW, 'tools/codex_review_history6.py')
    (directory / 'independent.py').write_bytes(review)
    keys = subprocess.check_output([sys.executable, '-B', directory / 'independent.py', '--keys'])
    history = parse(keys)['gfx942']
    ledger = parse(raw)['keys']
    require(not history['unknown_macros'] and not history['indices'], 'unresolved historical keys')
    fields = ('uid', 'symbol', 'problem', 'macro')
    excluded = {}
    for name in fields:
        values = history[name + 's']
        if name == 'uid':
            values = [str(numeric(uid)) for uid in values]
        require(set(values) <= set(ledger['hard'][name]), 'ledger missing historical ' + name)
        excluded[name] = set(ledger['hard'][name] + ledger['soft'][name])
    cross = external(SPLIT, 'graph/splitx/CANDIDATES-gfx942.json')
    plan = external(SPLIT, 'graph/splitx/plan.json')
    other = parse(plan)['panels']['gfx942']['kernels']
    candidates = unique((row['uid'], row) for row in parse(cross))
    require(len(candidates) == 25 and candidates.keys() == other.keys(), 'split panel size')
    excluded['text'] = set()
    for uid, item in candidates.items():
        kernel = other[uid]
        require(kernel['recipe']['symbol_sha256'] == item['symbol'] and kernel['recipe']['index'] == item['index']
                and kernel['recipe']['uid'] == uid and item['arch'] == 'gfx942', 'split release identity')
        for name in fields:
            excluded[name].add(str(numeric(uid)) if name == 'uid' else item[name])
        excluded['text'].add(kernel['abi']['text_sha256'])
    receipt = dict(steering=STEER, ledger_sha256=LEDGER, checker_sha256=sha(checker), review=REVIEW,
                   review_sha256=sha(review), keys_sha256=sha(keys), split=SPLIT, split_sha256=sha(cross),
                   split_plan_sha256=sha(plan),
                   excluded_sha256=sha(encode({key: sorted(values) for key, values in excluded.items()})))
    return excluded, receipt


def collision(shape, kernel, excluded):
    problem, macro = shape_keys(shape, kernel)
    if problem in excluded['problem'] or macro in excluded['macro']:
        return 'historical_problem_or_macro'
    if kernel['abi']['text_sha256'] in excluded['text'] or any(
            str(numeric(alias['uid'])) in excluded['uid'] or alias['symbol'] in excluded['symbol']
            for alias in kernel['aliases']):
        return 'exposed_kernel_or_alias'
    return None


def audit(rows, registry):
    for key in ('id', 'uid', 'index', 'symbol', 'problem', 'text'):
        require(len({item[key] for item in rows}) == len(rows), 'duplicate ' + key)
    for row in rows:
        cell = row['cell']
        shape = tuple(cell[field] for field in ('M', 'N', 'batch', 'K'))
        require(type(row['index']) is int, 'invalid index')
        kernel = registry[row['index']]
        reference = candidate(shape, kernel)
        require(not gate(shape, kernel) and encode(reference) == encode(row), 'release identity drift')


def select():
    problems, kernels, manifest = release()
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        excluded, exposure = screen(directory)
        pool, rejected = [], Counter()
        for shape, index in problems.items():
            kernel = kernels[index]
            reason = gate(shape, kernel) or collision(shape, kernel, excluded)
            if reason:
                rejected[reason] += 1
            else:
                pool.append(candidate(shape, kernel))
        selected, controls, seen = [], 0, set()
        for row in sorted(pool, key=lambda item: (item['starts'] <= 1, item['id'])):
            if row['text'] in seen:
                rejected['alias_or_repeat'] += 1
                continue
            if row['starts'] <= 1 and controls == 20:
                rejected['control_limit'] += 1
                continue
            selected.append(row)
            seen.add(row['text'])
            controls += row['starts'] <= 1
        selected.sort(key=lambda row: row['id'])
        audit(selected, kernels)
        candidates = [dict({field: row[field] for field in ('id', 'arch', 'uid', 'index', 'symbol', 'macro', 'problem')},
                           build=HOST, declared_soft=[]) for row in selected]
        path = directory / 'candidates.json'
        path.write_bytes(encode(candidates))
        result = subprocess.check_output([sys.executable, '-B', directory / 'check.py', 'admit', path,
                                          '--ledger', directory / 'ledger.json', '--ledger-sha256', LEDGER,
                                          '--release', HOST], cwd=ROOT)
        exposure.update(candidates_sha256=sha(encode(candidates)), admit_sha256=sha(result),
                        excluded=dict(rejected), controls=controls, eligible=len(pool))
    return selected, {row['uid']: kernels[row['index']] for row in selected}, manifest, exposure, candidates


def trace(row, kernel, graph, native):
    api = backend.binding(native)
    before, after, *_ = backend.close(kernel, row['cell'], row['base'], row['edit'], graph, revision=native)
    sizes = {}
    for name, cell in [('off', before), ('on', after)]:
        launch, _ = extensions.resolved_launch(cell, kernel)
        options = extensions.options(api, launch, 'all')
        curve = api.demand_curve_t()
        curve.low_bytes, curve.high_bytes = 152 << 10, 608 << 10
        options.demand = curve
        inputs = backend.native(backend.arguments(kernel, cell), revision=native)
        sizes[name] = api.trace_demand_bytes(*inputs, options)
    return sizes


def build(native):
    require(git('rev-parse', native) == native and parse((STORE / 'replay.json').read_bytes())['native'] == native,
            'old prices must replay first')
    graph = parse(verified(GRAPH, BASE))
    rows, kernels, manifest, exposure, candidates = select()
    for row in rows:
        sizes = trace(row, kernels[row['uid']]['recipe'], graph, native)
        row['demand_bytes'] = sizes
        row['stratum'] = 'inactive' if row['starts'] <= 1 else ('high' if sizes['off'] >= 608 << 10 else 'low')
    counts = Counter(row['stratum'] for row in rows)
    counts.update(pooled=len(rows), active=len(rows) - counts['inactive'])
    sources = {name: sha(source(name).read_bytes()) for name in STAGED}
    document = dict(schema='demand/panel/1', native=native, exposure=exposure, device=manifest,
                    sources=sources, kernels=kernels, rows=rows, counts=dict(counts),
                    mde_log={name: .005 * sqrt(75 / count) for name, count in counts.items()},
                    models=['stock', 'ext', 'demand', 'zero'], blocks=10, slots=4, warm=4,
                    cases_per_window=1, rank='spearman', bootstrap=20000, seed=94205)
    return document, candidates


if __name__ == '__main__':
    if sys.argv[1:] == ['screen']:
        prepared, _, _, exclusion, _ = select()
        print(len(prepared), exclusion['controls'], exclusion['excluded'])
    else:
        frame, request = build(sys.argv[1])
        print(frame['counts'], frame['mde_log'])
        for side in ('off', 'on'):
            print(side, Counter((item['stratum'], item['l2_label'], 'below' if item['demand_bytes'][side] < 152 << 10
                                 else 'saturated' if item['demand_bytes'][side] >= 608 << 10 else 'between')
                                for item in frame['rows']))
        for label, payload in [('candidates', request), ('panel', frame)]:
            publish(STORE / (label + '.json'), encode(payload), sys.argv[2:] == ['--write'])
