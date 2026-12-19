#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.coverage [--write]. Count verified first passes only."""

import argparse
from collections import Counter, defaultdict

from eval10 import census, panel, timed
from eval11 import coverage as prior, registry
from eval12 import pool, release
from eval12.history import BASE, OUT, path
from eval12.long import selected_frame
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from perfwave9.panel import compact, save, uid_number


INDEX = OUT / 'mi300x-coverage.json'
LEDGER = ROOT / 'orchestration/ledger/ledger.jsonl'


def prior_frame(phase, name):
    if phase == 10:
        frame = panel.plan(name)
        for row in frame['rows']:
            family = 'Equality' if row['release'] == 'EqBias' else 'GridBased'
            file = f"gfx942/{family}/" + frame['kernels'][row['uid']]['filename']
            require(row.setdefault('logic_file', file) == file, 'changed phase-10 logic file')
        return frame, verified(timed.path(name, 'labels.jsonl'), BASE)
    return (parse(verified(registry.path(name, 'plan.json'), BASE)),
            verified(registry.path(name, 'labels.jsonl'), BASE))


def measured(name, event):
    labels = verified(path(name, 'labels.jsonl'), 'HEAD')
    raw = verified(path(name, 'score.json'), 'HEAD')
    score = parse(raw)
    edit = parse(verified(release.edit_file(name), 'HEAD'))
    receipt = parse(verified(path(name, 'commitment.json'), 'HEAD'))
    require(event['arch'] == 'gfx942' and event['bodies'] == score['bodies'] == edit['measured_delta']['bodies'] and
            sha(labels) == event['labels_sha256'] == edit['measured_delta']['sha256'] == receipt['labels_sha256'] and
            sha(raw) == event['sha256'] == edit['measured_delta']['report_sha256'], 'coverage hash mismatch')
    for suffix in ['trace', 'release', 'commitment', 'reveal', 'plan']:
        require(sha(verified(path(name, suffix + '.json'), 'HEAD')) == score['source'][suffix + '_sha256'] ==
                event[suffix + '_sha256'], 'receipt drift: ' + suffix)
    trace = parse(verified(path(name, 'trace.json'), 'HEAD'))
    gpus = pool.timed_lanes(name)
    require(trace['windows'] == score['windows'] and not trace['gate_fingerprint_changes'] and
            trace['start']['gpus'] == gpus and
            trace['end']['codes'] == trace['start']['initial'] == [0] * len(gpus), 'invalid timed panel')
    sample = dict(first_batch=trace['windows']['first_batch_bracket'],
                  close=max(entry['end'] for entry in trace['windows']['per_gpu'].values()),
                  before=trace['start']['initial'], after=trace['end']['final'],
                  meta=str(path(name, 'trace.json').relative_to(ROOT)) + ':start.before,end.after,ledger',
                  missing_ptq_samples=trace['end']['missed_pool_samples'],
                  **{key: trace['windows'][key] for key in ('samples', 'suite_s', 'including_locks_s', 'ptq',
                                                            'idle_pct', 'mean_busy_pct', 'offset_s', 'uncertainty_s')})
    frame = parse(verified(path(name, 'plan.json'), 'HEAD'))
    return selected_frame(frame), labels, dict(score_sha256=sha(raw), pool=sample)


def counts(rows):
    output = dict(n=len(rows), files=len(set(row['file'] for row in rows)))
    for field in ('case', 'uid', 'body', 'symbol', 'problem'):
        values = {row[field] for row in rows}
        require(len(values) == len(rows), 'not disjoint on ' + field)
        output[field + '_sha256'] = sha(compact(sorted(values)))
    output['families'] = Counter(file.split('/')[1] for file in set(row['file'] for row in rows))
    return output


def resolution_count(name, labels):
    if name in ('P16', 'P19', 'P20'):
        require(len(labels) == 1 and labels[0]['resolved'] is None and labels[0]['repeat'] is not None,
                'expected descriptive singleton')
        return None
    return sum(row['resolved'] for row in labels)


def inventory(sweep=False):
    population = verified(census.OUTPUT, BASE)
    available = parse(population)['files']
    require(len(available) == 859, 'different file frame')
    events = unique((entry['panel'], entry) for entry in map(parse, verified(LEDGER, 'HEAD').splitlines())
                    if entry['kind'] == 'eval12_score')
    require({path(name, 'score.json') for name in events} == set(OUT.glob('*-score.json')), 'unledgered panel')
    if sweep:
        additional = unique((entry['panel'], entry) for entry in map(parse, verified(LEDGER, 'HEAD').splitlines())
                            if entry['kind'] == 'sweep12p_score')
        require(all(pool.sweep(name) for name in additional) and
                {path(name, 'score.json') for name in additional} == set(path('P01', '').parent.glob('*-score.json')),
                'unledgered sweep')
        events.update(additional)
    panels, phases, combined, files = {}, {}, [], defaultdict(Counter)
    sweep_rows = []
    for phase, names in [(10, timed.ARCHIVED), (11, (*prior.PANELS, 'L15')), (12, sorted(events))]:
        current = []
        for name in names:
            if phase == 12:
                frame, raw, extra = measured(name, events[name])
            else:
                frame, raw = prior_frame(phase, name)
                extra = {}
            labels = list(map(parse, raw.splitlines()))
            rows = []
            for row, observation in zip(frame['rows'], labels, strict=True):
                require(row['id'] == observation['case'] and row['logic_file'] in available and
                        all(observation[key] == row[key] for key in ('body', 'uid', 'problem')) and
                        all(observation.get(key, row[key]) == row[key] for key in ('logic_file', 'symbol')),
                        'not an admitted first pass')
                rows.append(dict(case=row['id'], uid=str(uid_number(row['uid'])), symbol=row['symbol'],
                                 problem=row['problem'], body=row['body'], file=row['logic_file']))
                files[row['logic_file']][name] += 1
            panels[name] = dict(phase=phase, **counts(rows), labels_sha256=sha(raw),
                                resolved=resolution_count(name, labels),
                                repeats=sum(row['repeat'] is not None for row in labels), **extra)
            current.extend(rows)
            if pool.sweep(name):
                sweep_rows.extend(rows)
        phases[str(phase)] = counts(current)
        combined.extend(current)
        if phase == 11:
            require((phases['10']['n'], phases['10']['files'], phases['11']['n'], phases['11']['files'],
                     counts(combined)['files']) == (4394, 26, 13270, 137, 143), 'prior coverage changed')
    result = dict(schema='eval12/coverage/1', panels=panels, phases=phases, cumulative=counts(combined), files=files,
                population_sha256=sha(population), denominator=len(available),
                scope='MI300X phase 10 E/F/G/L/L2, phase 11 A + L3-L15 measured only, phase 12 revealed only. '
                      'One first pass per distinct incumbent. Repeats, gates, unpriced parents, other venues excluded.',
                utilization='Per-suite active-window sensor samples and separate ptq lock windows. '
                            'Not elapsed project utilization or bounds. No pooling of treatment effects.')
    if sweep:
        base = parse(verified(INDEX, 'HEAD'))
        require(all(panels[name] == record for name, record in base['panels'].items()), 'prior ledger drift')
        result.update(schema='sweep12p/coverage/1', baseline=sha(compact(base)),
                      sweep=counts(sweep_rows))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--sweep12p', action='store_true')
    args = parser.parse_args()
    result = inventory(args.sweep12p)
    if args.sweep12p:
        INDEX = path('P01', '').parent / 'coverage.json'
    raw = compact(result)
    if args.write and INDEX.exists():
        prior_panels = parse(verified(INDEX, 'HEAD'))['panels']
        require(all(result['panels'][name] == record for name, record in prior_panels.items()), 'historical drift')
        INDEX.write_bytes(raw)
    else:
        save(INDEX, raw, args.write)
    for phase, counts_by_phase in [*result['phases'].items(), ('union', result['cumulative'])]:
        print(phase, counts_by_phase['n'], counts_by_phase['files'], counts_by_phase['families'])
    print(sha(raw))
