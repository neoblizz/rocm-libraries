#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_records.py (offline graph/score cross-check)."""

import json

from review9_clock import blob, require, sha


def checked(pin, path, digest):
    raw = blob(pin, path)
    require(sha(raw) == digest, path)
    if path.endswith('.jsonl'):
        return list(map(json.loads, raw.splitlines()))
    return json.loads(raw)


def pool(panel, evaluator='e34b4db03e0', builder='01baf06ae4d'):
    record = json.loads(blob(evaluator, f'graph/edits/codex-eval10-{panel}.json'))
    result = json.loads(blob(builder, f'graph/edits/codex-ga3-10-{panel}.json'))
    require(record['structural_changes'] == result['structural_changes'] == [], panel)
    forecast, measured = record['predicted_delta'], record['measured_delta']
    checked(forecast['original_commit'], f'graph/ga3-10/held-{panel}.json', forecast['original_sha256'])
    checked(evaluator, forecast['file'], forecast['sha256'])
    score = checked(evaluator, f'graph/eval10/{panel}-score.json', measured['report_sha256'])
    labels = checked(evaluator, measured['files'][0], measured['sha256'])
    observations = checked(builder, result['measured_delta']['file'], result['measured_delta']['sha256'])
    for label, observation in zip(labels, observations, strict=True):
        require(label['predicted_pct'] == observation['delta_pct'] and
                all(label[key] == observation[key] for key in label.keys() & observation.keys()), label['case'])
    tests = result['tests']
    primary = score['inference']
    require(score['methods'] == forecast['methods'] and primary == measured['primary'] and
            measured['key_secondary'] == score['key_secondary'] and tests['primary'] == primary['contrast'] and
            primary['upper_below_zero'] == result['verdict']['primary'], panel)
    paired = tests['overall']['paired'][tests['primary']]
    require(all(paired[key] == primary[key] for key in ('difference', 'interval95', 'upper_below_zero')), panel)
    require(result['qualified'] == record['recovery']['qualified_by_cell'] == {key: {} for key in score['cells']}
            and result['verdict']['enable'] is False, panel)
    overall = score['summaries']['primary' if panel == 'g' else 'all']
    for name, group in dict(score['cells'], overall=overall).items():
        audit = tests['overall'] if name == 'overall' else tests['cells'][name]
        require(group['n'] == audit['n'], name)
        if not group['n']:
            continue
        for method in score['methods']:
            one, two = group['methods'][method], audit['methods'][method]
            require(all(one[key] == two[key] for key in ('gains', 'above_two_floors', 'hits', 'resolved')),
                    (panel, name, method))
    print(panel, len(labels), 'paired records and gate summaries agree')
    return labels


def local(name, pin='4661396bca6'):
    edit = json.loads(blob(pin, 'graph/edits/codex-gfx1201-10-' + name + '.json'))
    reference = edit['evidence']['scores']
    scores = checked(pin, reference['path'], reference['sha256'])
    measured = edit['measured_delta']
    for key in measured.keys() & scores.keys():
        expected = scores[key]
        if name == 'measured' and key == 'recovery':
            expected = expected['all']
        if name == 'confirm' and key in ('active', 'controls'):
            expected = {contrast: group['resolution'] for contrast, group in expected.items()}
        require(measured[key] == expected, (name, key))
    require(measured['enable'] is False or (name == 'measured' and 'Not auto-enabled' in measured['enable']), name)
    print(name, 'score digest and embedded metrics agree')


if __name__ == '__main__':
    labels = [row for panel in ('e', 'f', 'g', 'l', 'l2') for row in pool(panel)]
    for field in ('case', 'uid', 'body', 'problem'):
        require(len(labels) == len({row[field] for row in labels}) == 4394, field)
    require(sum(row['repeat'] is not None for row in labels) == 447, 'replica count')
    for name in ('measured', 'confirm', 'wgm-measured', 'single-measured'):
        local(name)
