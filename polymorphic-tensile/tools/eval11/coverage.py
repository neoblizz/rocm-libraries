#!/usr/bin/env python3
"""Usage: masked PYTHONPATH=tools python3 -B -m eval11.coverage [--write]. Inventory, not a pooled estimator."""

import argparse
from collections import Counter, defaultdict

from eval11 import registry, release
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9.panel import compact, save


PANELS = ('A', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L11', 'L13', 'L14')
INDEX = registry.OUT / 'mi300x-coverage.json'


def directions(rows):
    groups = defaultdict(list)
    for row in rows:
        addition = row['natural'] == 1
        require(row['natural'] >= 1 and row['parts'] == (2 if addition else 1) and row['pair'] == 'ST'
                and row['ga'] in (2, 3), 'not a registered GSU edit')
        groups['add' if addition else 'remove'].append(row)
        groups['GA' + str(row['ga'])].append(row)
    counts = {}
    for name, subset in [('all', rows), *groups.items()]:
        resolved = [row for row in subset if row['resolved']]
        require(all(row['observed'] != 0 for row in resolved), 'resolved tie')
        counts[name] = dict(bodies=len(subset), resolved=len(resolved), wins=sum(row['observed'] < 0 for row in resolved))
    return counts


def panel(group, event):
    def artifact(suffix):
        return verified(registry.path(group, suffix), 'HEAD')

    raw = artifact('score.json')
    report = parse(raw)
    labels = artifact('labels.jsonl')
    observed = list(map(parse, labels.splitlines()))
    measured = parse(verified(release.edit_file(group), 'HEAD'))['measured_delta']
    source = report['source']
    require(report['panel'] == group and not source['gate_fingerprint_changes']
            and sha(raw) == event['sha256'] == measured['report_sha256']
            and sha(labels) == source['labels_sha256'] == measured['sha256'] == parse(artifact('commitment.json'))['labels_sha256']
            and sha(artifact('trace.json')) == source['trace_sha256'] and sha(artifact('release.json')) == source['release_sha256'],
            'score, ledger, trace or graph drift: ' + group)
    plan = parse(artifact('plan.json'))
    require([row['id'] for row in plan['rows']] == [row['case'] for row in observed]
            and all(all(case[key] == label[key] for key in ('uid', 'symbol', 'body', 'problem', 'logic_file', 'ga'))
                    for case, label in zip(plan['rows'], observed, strict=True)), 'registration drift: ' + group)
    counts = directions(observed)
    first = counts['all']
    require(report['bodies'] == first['bodies'] == event['bodies'] and report['files'] == Counter(
            row['logic_file'] for row in observed) and report['repeats'] == sum(row['repeat'] is not None for row in observed)
            and report['population']['resolved'] == first['resolved']
            and first['resolved'] - first['wins'] == report['population']['always_slower']['hits'], 'counts: ' + group)
    eligible = sum(method['s94']['passed'] for cell in report['cells'].values() for method in cell.get('methods', {}).values())
    windows = report['windows']
    return observed, dict(score_sha256=sha(raw), labels_sha256=sha(labels), files=len(report['files']), counts=counts,
                          repeats=report['repeats'], primary=report['primary'], s94_cells_by_method=eligible,
                          telemetry={key: windows[key] for key in ('suite_s', 'idle_pct', 'mean_busy_pct', 'ptq')})


def inventory():
    ledger = verified('orchestration/ledger/ledger.jsonl', 'HEAD')
    events = unique((event['panel'], event) for event in map(parse, ledger.splitlines())
                    if event['kind'] == 'eval11_score' and event['arch'] == 'gfx942' and event['panel'] in PANELS)
    panels, files, rows = {}, defaultdict(Counter), []
    for group in PANELS:
        cases, panels[group] = panel(group, events[group])
        for case in cases:
            files[case['logic_file']][group] += 1
        rows.extend(cases)
    history, digest = registry.history()
    hits = registry.crosscheck(history, [dict(row, id=row['case']) for row in rows])
    return dict(schema='eval11/gfx942-through-L14/1', panels=panels, counts=directions(rows), files=files,
                historical_intersections=hits, history_sha256=digest, repeats=sum(item['repeats'] for item in panels.values()),
                scope='Primary MI300X first passes; registrations and directions counted, no pooled treatment effect. '
                      'L10 unused; L12 refused before timing. Repeats, exposed controls and other venues not pooled.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    data = inventory()
    save(INDEX, compact(data), parser.parse_args().write)
    print(sha(compact(data)), len(data['panels']), 'panels', len(data['files']), 'files', data['repeats'], 'repeats')
    print(data['counts'], data['historical_intersections'])
