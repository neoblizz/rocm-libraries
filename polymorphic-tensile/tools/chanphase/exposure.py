#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.exposure (CPU, registration support only)."""

from collections import defaultdict

from chanphase.run import BASE
from codex_review_exposure7 import counts, extend, inverse, keys
from graph_origami.evidence import encode, git, parse, require, sha, verified


def phase_six():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    support = defaultdict(set)
    inputs = {}

    def frame(name, size):
        path = 'graph/' + name + '.json'
        raw = verified(path, BASE)
        inputs[path] = sha(raw)
        data = parse(raw)
        require(len(data['rows']) == len({row['id'] for row in data['rows']}) == size, 'incomplete frame')
        return data

    def add(row, kernel, images, field):
        text = kernel['abi'][field]
        aliases = kernel['aliases']
        require(text == row['body'] and all(alias.get('body', text) == text for alias in aliases), 'wrong body')
        extend(support, keys(row, aliases, text, inverse(row['arch'], images)))
        support['macro'].update(alias['macro'] for alias in aliases)

    plan = frame('splitcost/plan', 175)
    extra = frame('splitcost/supplement', 12)
    require(extra['plan_sha256'] == inputs['graph/splitcost/plan.json'], 'supplement join')
    for row in plan['rows'] + extra['rows']:
        panel = plan['panels'][row['arch']]
        add(row, panel['kernels'][row['uid']], panel['images'], 'text_sha256')
        support['problem'].add(row['source'])
    require(len(support['problem']) == 228 and len(support['body']) == 51, 'missing split source or body')
    for label, size in [('probe', 8), ('panel', 32), ('local', 6)]:
        panel = frame('origami/usotail/' + label, size)
        for row in panel['rows']:
            add(row, panel['kernels'][row['uid']], panel['release']['images'], 'body')
    digest = sha(encode({name: sorted(values) for name, values in support.items()}))
    require(digest == '7bbc39cfab839ea4494f06abbe66a52ccb76c5189a08b30e231db11d825789dd', 'exposure drift')
    return dict(support), dict(base=BASE, inputs=inputs, phase6_counts=counts(support), phase6_sha256=digest)


if __name__ == '__main__':
    _, summary = phase_six()
    print(summary['phase6_counts'], summary['phase6_sha256'])
