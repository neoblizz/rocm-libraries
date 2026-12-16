#!/usr/bin/env python3
"""Usage: codex_review_skprobe3.py MAG_REV [--raw DIR] — audit copied phase-3 Stream-K probes, no remote calls."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
import math
from pathlib import Path
import re
import shlex

from codex_review_archive2 import keyed
from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_mag import digest, dimensions
from codex_review_mag_id import binding
from codex_review_pub3 import introduced
from codex_review_queue import require
from codex_review_tier3 import CORE, PRIOR
from codex_review_tierraw import receipt


RAW = Path.home() / 'pt-data/graph-mag/sk'
RUNNER = 'bench/remote/fe2_run.py'
TOOLS = 'tools/graph_mag_sk.py'
PLAN = 'data/graph_mag_sk_idset_gfx942.csv'
FREEZE = 'graph/edits/graph-mag-sk-frozen.json'
SOURCE = 'data/feature_enable_p3_measured_gfx942.csv'
LOCK = '9cb3e4f1b7feb3e711583e9d1edef898fae1be59558b9603ec038a881f87381a'
RUNNER_HASH = '5a504a459005a4d895e54b514309cf0470567ca48a9048b9c89a67821aba7b76'
RAW_HASH = '74615f756db60ee94e4fcbca5c57d90b7f24812cc1a7ec29dfd7b46e97647f4a'
ARMS = ('inc', 'sk3')


def load_runner(source):
    path = ROOT / 'polymorphic-tensile' / RUNNER
    require(sha256(path.read_bytes()).hexdigest() == digest(source, RUNNER) == RUNNER_HASH, 'runner mismatch')
    spec = spec_from_file_location('fe2_audit', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inputs(snapshot):
    source = introduced(snapshot, FREEZE)
    require(introduced(snapshot, PLAN).rev == source.rev and digest(source, FREEZE) == LOCK, 'freeze or set drift')
    stored = json.loads(source.text(FREEZE))
    inputs = dict(set=PLAN, constants_v2=PRIOR, graph_core=CORE, feature_enable='tools/feature_enable.py', this_tool=TOOLS)
    require(stored['inputs'] == {name: binding(source, path) for name, path in inputs.items()}, 'freeze inputs')
    rows = {key: row for (key,), row in keyed(source.csv(PLAN).values(), 'cell').items()}
    require(list(map(int, rows)) == list(range(101, 131)) == [item['cell'] for item in stored['cells']], 'cell order')
    return source, rows, stored


def table(path):
    source = csv.DictReader(StringIO(path.read_text()), strict=True)
    require(source.fieldnames and len(set(source.fieldnames)) == len(source.fieldnames), 'CSV header')
    rows = list(source)
    require(all(None not in row and None not in row.values() for row in rows), 'CSV width')
    return rows


def descriptions(runner, raw, frozen, plan):
    path = raw / 'cells_sk.txt'
    require(sha256(path.read_bytes()).hexdigest() == frozen['cells_file_sha256'], 'runner descriptors')
    descriptions = {}
    for line in path.read_text().splitlines():
        cell, arguments, _, name, _, edits, error = runner.parse_cell_line(line)
        key = str(cell)
        require(not error and key in plan and key not in descriptions and len(edits) == 1 and edits[0][0] == 'sk3', key)
        row = plan[key]
        args = shlex.split(arguments)
        problem, missing = runner.problem_from_args(args)
        require(not missing and len(args) == 2 * len(set(args[::2])), 'missing/duplicate arguments')
        problem.update(runner.call_settings(args + ['--rotating', '512', '--workspace', '134217728']))
        exact(problem, m=row['M'], n=row['N'], k=row['K'], transA=row['transA'], transB=row['transB'], batch_count=1)
        descriptions[key] = arguments, problem, dict(inc=name, sk3=edits[0][1])
    require(descriptions.keys() == plan.keys(), 'descriptor coverage')
    return descriptions


def identity(row, meta, names, source):
    exact(source, inc_kernel=names['inc'], edit_kernel=names['sk3'], edit_uid=row['sk3_uid'])
    exact(meta, cell=row['cell'], common='--rotating 512 --workspace 134217728', parser='paren-aware-v2',
          inc_probe_ok=1, sk3_probe_ok=1, inc_rc=0, sk3_rc=0, sk3_dpOnly='no', sk3_effective='StaticGrid',
          sk3_changedBy='none', sk3_sk_ran=1, sk3_summary_ok=1, sk3_launched_ok=1, sk3_launched=meta['sk3_symbol'],
          sk3_final=row['grid'], sk3_tiles=row['tiles'], sk3_skTiles=row['probe_skTiles'], sk3_skSplit=row['probe_skSplit'],
          sk3_reduction=row['probe_reduction'], sk3_given=row['probe_workspace'])
    expected = {}
    for arm in ARMS:
        exact(meta, **{arm + '_kernel': names[arm], arm + '_index': row[arm + '_index'], arm + '_uid': row[arm + '_uid']})
        expected[arm] = dict(index=int(row[arm + '_index']), uid=row[arm + '_uid'], name=names[arm],
                             kernel=meta[arm + '_symbol'])
    require(expected['inc']['index'] + 1 == expected['sk3']['index'], 'edit index')
    return expected


def probe(runner, text, row, meta, problem, expected, counts, timing=False):
    check = not timing and math.prod(dimensions(row, 'MNK')) <= 3e10
    prefix, *blocks = text.split('## ')
    stages = ['discover', 'summary inc', 'summary sk3'] + (['validate inc', 'validate sk3'] if check else [])
    require(not prefix and len(blocks) == len(stages), 'probe calls')
    for label, block in zip(stages, blocks, strict=True):
        header, body = block.split('\n', 1)
        require(header == label + ' rc=0', ('stage', label))
        headers = re.findall(r'^\[\d+\]:(transA,.*)\n    (.+)$', body, re.M)
        for labels, values in headers:
            fields = dict(zip(runner.split_csv(labels), runner.split_csv(values), strict=True))
            require(math.isfinite(float(fields['us'])) and float(fields['us']) > 0, 'probe row')
            counts[label.split()[0]] += 1
        if label == 'discover':
            listings, problems = runner.parse_listings_strict(body)
            found = [item for item in listings if item['name'] == expected['inc']['name']]
            require(not problems and len(found) == int(meta['inc_listings']) > 0 and
                    all(item == expected['inc'] for item in found) and len(listings) == len(headers) ==
                    int(meta['n_solutions_listed']), 'incumbent discovery')
            rows = runner.parse_rows(body)
            require(len(rows) == len(headers) and not any(runner.row_problems(item, problem) for item in rows),
                    'discovery rows')
            continue
        stage, arm = label.split()
        _, reason = runner.check_call(0, body, expected[arm], problem=problem, validate=stage == 'validate')
        require(not reason and len(headers) == 1, ('check_call', row['cell'], label, reason[:40]))
        summary, problems = runner.parse_sk_summary_strict(body)
        if label == 'summary sk3':
            require(not problems and not runner.summary_problems(summary) and
                    not runner.dynamic_bytes_problems(summary, problem) and summary['kernel'] == expected[arm]['kernel'],
                    'launch summary')
            exact(meta, **{'sk3_' + name: value for name, value in summary.items() if name != 'kernel'})
        else:
            require(not problems and summary['n_summaries'] == 0, 'unexpected SK launch')
        if stage == 'validate':
            exact(meta, **{arm + '_norm_error': runner.parse_norm(body)})
    verdict = 'pass' if check else 'skipped(size)'
    exact(meta, inc_valid=verdict, sk3_valid=verdict)
    if not timing:
        exact(row, inc_valid=verdict, sk3_valid=verdict)
    return check


def audit(snapshot, raw):
    source, plan, frozen = inputs(snapshot)
    runner = load_runner(source)
    directory = raw / 'probe1'
    require(sha256((directory / 'meta.csv').read_bytes()).hexdigest() == frozen['probe_meta_sha256'], 'probe digest')
    require(not table(directory / 'timing.csv'), 'dedicated probe timings')
    catalog = descriptions(runner, raw, frozen, plan)
    meta = keyed(table(directory / 'meta.csv'), 'cell')
    published = keyed([item for item in source.csv(SOURCE).values() if item['arm'] == 'sk3'], 'cell')
    require(len(meta) == len(plan), 'metadata frame')
    logs = {path.name: path.read_bytes() for path in (directory / 'logs').glob('cell*.log')}
    require(len(logs) == len(plan), 'probe logs')
    receipt(logs, RAW_HASH)
    bindings, checked, skipped, counts = {}, set(), [], Counter()
    for key, row in plan.items():
        entry = meta[key,]
        args, problem, names = catalog[key]
        exact(entry, args=args, status='checked (see *_valid per arm)')
        exact(row, probe_complete=1, probe_why='', probe_final=row['grid'], probe_tiles=row['tiles'],
              probe_prov=frozen['probe_prov'][0])
        bound = identity(row, entry, names, published[row['src_cell'],])
        require(bindings.setdefault(row['kernel'], bound) == bound, 'index drift across sizes')
        if probe(runner, logs['cell' + key + '.log'].decode(), row, entry, problem, bound, counts):
            checked.add((row['kernel'], row['stratum']))
        else:
            skipped.append(key)
    require(len(bindings) == 5 and all((row['kernel'], row['stratum']) in checked for row in plan.values()),
            'kernel/stratum coverage')
    for field in ('index', 'uid'):
        require(len({item[field] for record in bindings.values() for item in record.values()}) == 10, 'identity collision')
    print('positive us fields', dict(counts), 'strict checks per arm', len(plan) - len(skipped), 'skips', skipped)
    print('incumbent discovery multiplicity', Counter(item['inc_listings'] for item in meta.values()))
    print('indices', {name: [item['index'] for item in record.values()] for name, record in bindings.items()})
    return runner, plan, catalog, bindings


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    args = parser.parse_args()
    audit(Snapshot(args.mag), args.raw)
