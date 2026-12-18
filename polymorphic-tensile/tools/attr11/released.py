"""Usage: imported by attr11.atlas. Only committed evidence, no probe or device dependency."""

from collections import Counter
from math import isclose
from statistics import median
import subprocess

from eval10.score import audit_method
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified


OUT = ROOT / 'graph/attr11'
FORECAST = ROOT / 'graph/edits/codex-attr11-forecast.json'
PIN = 'c5c4bde745e03a788bec5b0c776e41e34a05fb21'
T19_PIN = 'fa274607159dfac29f04edc81ed998c5da9b5ba6'
T27_RUNNER = 'e3cd11acb7acd123c3ea7c90eeb1a09b9df4a78b'
T34_RUNNER = '5da92c0d2e7ea0089b777b172a33328fd4676c21'
L3_COUNTERS = '8e3d962cbb245e726032b60e8b8ef02791051794'
PASSES = {'A': 'RWC', 'L3': 'C', 'L4': 'RWC', 'L5': 'RWC', 'L6': 'RWC'}
PAIR = ['ea_total', 'ea_read', 'ea_write', 'ea_main_read', 'tcp_read', 'tcp_write']


def read_at(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{name}'], cwd=ROOT)


def keyed(raw, expected):
    rows = unique((row['case'], row) for row in map(parse, raw.splitlines()))
    require(len(rows) == expected, 'incomplete body list')
    return rows


def cell(price):
    return f"GA{price['ga']}/" + ('add' if price['natural'] == 1 else 'remove')


def prices(panel):
    require(panel in PASSES, 'outside revealed census')
    plan = parse(verified(FORECAST, PIN))['predicted_delta'][panel]
    require(plan['passes'] == PASSES[panel], 'unexpected counter panel')
    return projected_prices(panel, plan, PIN, plan['bodies'], (2, 3))


def followup(group):
    from attr11.suite19 import FROZEN, PANELS, REVEALS

    require(group in PANELS, 'outside T19 census')
    panel, mode, size = PANELS[group]
    plan = parse(verified(FROZEN, T19_PIN))['predicted_delta'][group]
    require(plan['panel'] == panel and plan['ga'] == mode and plan['bodies'] == size and plan['passes'] == 'RWC'
            and plan['evidence']['reveal'] == REVEALS[panel], 'wrong T19 partition')
    population = sum(count for parent, _, count in PANELS.values() if parent == panel)
    return projected_prices(panel, plan, T19_PIN, population, (mode,))


def projected_prices(panel, plan, pin, population, modes):
    raw = verified(plan['path'], pin)
    require(sha(raw) == plan['sha256'], 'unbound prediction')
    forecast = keyed(raw, plan['bodies'])
    require(Counter(map(cell, forecast.values())) == plan['groups'], 'direction counts')
    evidence = plan['evidence']
    prefix = f'graph/eval11/{panel.lower()}-'
    raw = read_at(evidence['reveal'], prefix + 'labels.jsonl')
    require(sha(raw) == evidence['hashes']['labels.jsonl'], 'changed labels')
    labels = {case: row for case, row in keyed(raw, population).items() if row['ga'] in modes}
    require(labels.keys() == forecast.keys(), 'wrong forecast denominator')
    for case, price in forecast.items():
        label = labels[case]
        require(label['pair'] == 'ST' and label['observed'] == label['first']['observed'] and
                all(label[key] == price[key] for key in ('natural', 'parts', 'ga')), 'wrong edit')
    score = parse(read_at(evidence['reveal'], prefix + 'score.json'))['summaries']
    for mode in modes:
        rows = [dict(label, predicted_pct=forecast[case]['delta_pct'])
                for case, label in labels.items() if label['ga'] == mode]
        for method in rows[0]['predicted_pct']:
            result = audit_method(rows, method, False)
            original = score[f'GA{mode}']['methods'][method]
            require(all(result[key] == original[key] for key in ('hits', 'resolved', 'gains', 'median_abs_log_error')),
                    'scorecard mismatch')
    return forecast, labels


def add11(forecast):
    """L3 only: recover paired requests, never assign byte widths to the peer's EA pass."""
    git('merge-base', '--is-ancestor', L3_COUNTERS, 'origin/pt/codex-add11')
    record = parse(read_at(L3_COUNTERS, 'graph/edits/codex-add11-ea.json'))
    proof, prior = record['evidence'], record['predicted_delta']
    raw = read_at(prior['commit'], 'graph/edits/codex-add11-ea-forecast.json')
    require(sha(raw) == prior['sha256'] and proof['paired'] == PAIR[1:], 'L3 forecast or request order')
    binding = parse(raw)['predicted_delta']
    raw = read_at(L3_COUNTERS, proof['rows'])
    require(sha(raw) == proof['sha256'] and proof['columns'][6:] == ['TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum'],
            'L3 columns or results changed')
    rows = keyed(raw, len(forecast))
    require(rows.keys() == binding.keys() == forecast.keys(), 'L3 census mismatch')
    for case, row in rows.items():
        price, witness = forecast[case], binding[case]
        require(price['packets_sha256'] == witness['packets_sha256'] and price['padded'] == witness['padded_flops']
                and price['partial_each_way'] == witness['partial_delta_bytes_each_way'] and cell(price) == witness['cell']
                and witness['prior_pct'] == {key: price['delta_pct'][key] for key in ('F0', 'Fp-reuse')}, 'L3 join')
        visits = row.pop('paired')
        require(len(visits) == 6 and all(len(visit) == len(PAIR) - 1 for visit in visits), 'L3 visits')
        row.update(sizes=None, change=[median(read + write for read, write, *_ in visits),
                                      *map(median, zip(*visits, strict=True))])
    return rows, record['measured_delta']


def check_add11(results, peer):
    for group, theirs in peer.items():
        ours = results[group]
        require(theirs['valid'] == ours['n'] and all(isclose(theirs['rho'][field][method],
                ours['requests'][field]['rho'][method], abs_tol=1e-12)
                for field in PAIR for method in ('F0', 'Fp-reuse')), 'L3 A31 replay drift')


def counters(panel, kind, forecast):
    from attr11 import budget34
    from attr11.suite19 import PANELS, OUT as SECOND
    from attr11.suite27 import PANELS as STREAM, OUT as THIRD

    require(len(kind) == 1 and ((panel in PANELS or panel in STREAM) and kind in 'RWC'
            or kind in PASSES.get(panel, '')), 'unregistered pass')
    out = THIRD if panel in STREAM else SECOND if panel in PANELS else OUT
    if panel == budget34.GROUP:
        out = budget34.OUT
    path = out / f'{panel.lower()}-{kind.lower()}.jsonl'
    rows = keyed(path.read_bytes(), len(forecast))
    require(rows.keys() == forecast.keys(), 'wrong cases')
    runs = {item['run']: item for item in map(parse, (out / 'runs.jsonl').read_bytes().splitlines())
            if item['run'].startswith(panel + '-' + kind + '-')}
    checked = Counter()
    invalid = Counter()
    for row in rows.values():
        run = row['run']
        control = runs[run]['controls'][str(row['gpu'])]
        checked[run] += 1
        invalid[run] += bool(row['invalid'])
        if kind == 'C':
            require(control['supported'] or not any(key in row for key in ('pair', 'bill', 'split')), 'bad instrument')
        elif not row['invalid']:
            require((row['sizes'] is not None) == control['bytes_ok'], 'calibration mismatch')
    for run, receipt in runs.items():
        _, _, low, high, _ = run.split('-')
        require(checked[run] == int(high) - int(low) and invalid[run] == receipt['invalid'], 'wrong run coverage')
    return rows
