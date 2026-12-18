#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_live.py [E F G] (offline peer archives)."""

import json
from math import isclose, isfinite
from pathlib import Path
import sys

from review9_panel import unpack_plan
from review10_frontier import REFILL_US, extra, supported
from review10_gate import audit, batch, blob, load, opening, require, same_arm, sha
from review10_pool import audit as pool


RESULT = '27330ac1f6a'
JOINT = 'c7a432d1b9e'
ROOT = Path.home() / 'pt-data/codex-eval10'


def trace_slots(folder, panel, trace, rows, jobs):
    require(set(trace['replicates']) == set(jobs['replicate']) and trace['rows'].keys() == rows.keys(), panel)
    count = 0
    for name in trace['batches']:
        info, stream = batch(folder / (name + '.json'))
        require(next(stream) == trace['device'], name)
        group = trace['replicates' if info['replicate'] else 'rows']
        for case in info['cases']:
            row = rows[case]
            record = group[case]
            require(info['release'] == row['release'] and not record['failed'] and
                    opening(stream, case, jobs['jobs'][case]) == record['gates'] and next(stream) == 'PAIR ST', case)
            helper = [row['ga'] == 2 and row[key] > 1 for key in ('natural', 'parts')]
            durations = [[], []]
            calls = [9, 9]
            for block in range(8):
                for position, arm in enumerate((0, 1, 1, 0) if block % 2 == 0 else (1, 0, 0, 1)):
                    calls[arm] += 52
                    line = next(stream).split()
                    require(len(line) == 9 and line[0] == 'SLOT' and list(map(int, line[1:7])) ==
                            [block, position, arm, 48, calls[arm], calls[arm] * helper[arm]], case)
                    for output, value in zip(durations, map(float, line[7:]), strict=True):
                        require(isfinite(value) and value > 0, case)
                        output.append(value)
                    count += 1
            ending = [f'CALLS {arm} 841 {841 * flag}' for arm, flag in zip('ST', helper, strict=True)]
            require([next(stream) for _ in range(3)] == ending + ['END ' + case] and
                    record['pairs'] == {'ST': durations}, case)
        require(next(stream, None) is None, name)
    print(panel, count, 'timed slots bound; no fingerprint drift')


def forecast(panel, rows, trace, revision=RESULT):
    pin = {'G': '31ce5fd7317', 'L': 'f2f2d1aa58b', 'L2': '8d626dcf891'}.get(panel, JOINT)
    lane = panel.lower()
    path = 'graph/eval10/' + lane + '-'
    receipt = json.loads(blob(revision, path + 'release.json'))
    start = trace['start']
    raw = blob(pin, f'graph/ga3-10/held-{lane}.json')
    frozen = json.loads(raw)
    parent = json.loads(blob(JOINT, 'graph/ga3-10/held-e.json'))
    require(receipt['peer']['revision'].startswith(pin) and receipt['decision'] == 'released' and
            start['prices'] == receipt['peer']['joint'][panel] == sha(raw) and
            start['freeze'] == sha(blob(revision, path + 'release.json')) and
            start['jobs_sha256'] == sha(blob(revision, path + 'jobs.json')) and
            frozen['packets_sha256'] == receipt['packets_sha256'] == sha(blob(revision, path + 'packets.tsv')) and
            frozen['components_sha256'] == receipt['components_sha256'] ==
            sha(blob(pin, f'graph/ga3-10/{lane}-components.jsonl')), 'forecast identity')
    for field in ('adapter', 'refill', 'sources', 'profiles', 'graph_sha256', 'constants_sha256', 'reference_ghz'):
        require(frozen[field] == parent[field], field)
    for name, digest in parent['adapter'].items():
        require(sha(blob(pin, 'tools/ga3_10/' + name)) == digest, name)
    if panel == 'L2':
        prior = json.loads(blob('f2f2d1aa58b', 'graph/ga3-10/held-l.json'))
        for field in ('methods', 'native', 'decoder', 'graph_paths', 'ops', 'rate', 'wrapper', 'library_wrapper'):
            require(frozen[field] == prior[field], field)
        for field in ('wrapper', 'library_wrapper', 'replication_wrapper'):
            for name, digest in frozen[field].items():
                require(sha(blob(pin, 'tools/ga3_10/' + name)) == digest, name)
        require(frozen['kernels_sha256'] == sha(blob(revision, path + 'kernels.json')), 'manifest')
    plan = unpack_plan(blob(revision, 'graph/perfwave9/e-plan.json' if panel == 'E' else path + 'plan.json'),
                       blob(revision, path + 'kernels.json') if panel == 'L2' else None)
    methods = frozen['methods']
    require(methods == receipt['methods'] and rows.keys() == frozen['rows'].keys() == receipt['rows'].keys(), panel)
    supported_cases = supported(panel) if panel in ('F', 'L', 'L2') else set(rows)
    if panel in ('L', 'L2'):
        coverage = json.loads(blob(revision, path + 'coverage.json'))
        require(coverage['forecast_sha256'] == sha(raw) and not frozen['stock_refusals'] and
                coverage['rows'].keys() == rows.keys(), 'L pricing support')
        for case, row in rows.items():
            witness = coverage['rows'][case]
            require(witness['priced'] and witness['unpriced_reason'] is None and
                    bool(witness['native_fallback']) == (case not in supported_cases) and
                    all(witness[key] == row[key] for key in ('uid', 'logic_file', 'natural', 'parts')) and
                    witness['stratum'] == '/'.join([row['cell']['dtype'], row['out'], row['layout'], row['stratum']]), case)
    estimates = {}
    for case, row in rows.items():
        price = frozen['rows'][case]
        require(all(price[key] == row[key] for key in ('uid', 'body', 'natural', 'parts', 'tiles', 'ga')) and
                bool(price['native_fallback']) == (case not in supported_cases), case)
        for arm, parts in [('S', row['natural']), ('T', row['parts'])]:
            cycles = dict(zip(methods[:-1], price['cycles'][arm], strict=True))
            occupancy = plan['kernels'][row['uid']]['recipe']['size']['CUOccupancy']
            charge = 2100 * REFILL_US * extra(row['tiles'], occupancy, parts)
            require(all(isfinite(value) and value > 0 for value in cycles.values()) and
                    isclose(cycles[methods[6]], cycles['F2'] + charge, rel_tol=1e-13), case)
            if panel in ('G', 'L', 'L2'):
                require(isclose(cycles['Fp+M'], cycles['Fp'] + charge, rel_tol=1e-13), case)
            if case not in supported_cases:
                require(cycles['F1'] == cycles['F0'] and cycles['F2'] == cycles['Fp'], case)
        values = [100 * (after/before - 1) for before, after in
                  zip(price['cycles']['S'], price['cycles']['T'], strict=True)] + [0.0]
        delta = price['delta_pct']['gsu_strict']['edit']
        require(delta == receipt['rows'][case] and all(isclose(left, right, abs_tol=1e-11, rel_tol=1e-13)
                for left, right in zip(values, delta, strict=True)), case)
        estimates[case] = dict(zip(methods, delta, strict=True))
    print(panel, len(rows), 'bound forecasts, fallback', len(rows)-len(supported_cases))
    return estimates


def check(panel, revision=RESULT):
    lane = panel.lower()
    path = 'graph/eval10/' + lane + '-'
    folder = ROOT / (lane + '-run1')
    trace = pool(revision, path + 'trace.json', folder)
    rows, jobs = load(revision, panel)
    blind = json.loads(blob(revision, path + 'gate.json'))
    require(trace['device'] == blind['device'], panel)
    same_arm(blind, trace)
    trace_slots(folder, panel, trace, rows, jobs)
    return rows, trace, forecast(panel, rows, trace, revision)


if __name__ == '__main__':
    for panel in sys.argv[1:] or 'EFG':
        if panel == 'G':
            audit(ROOT, 'G', '7e93a8b066e', range(8), [('g-blind1', 756, [])])
        check(panel)
