#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.exposure [--write] (CPU only)."""

from collections import defaultdict
import subprocess
import sys

from chanphase.run import BASE, original
from codex_review_exposure7 import counts, extend, inverse, keys
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from graph_origami.fresh import numeric


STEERING = '22a3ab2d44c72876efebaf25647b0558e3a4434b'
LEDGER = 'd8415bec0cb5d692ff89814706ae48cc2b6ab530e6205702e3abdcf9db624907'
PATH = 'graph/steer7/exposure-ledger.json'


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


def steering_file(path):
    git('merge-base', '--is-ancestor', STEERING, 'origin/pt/graph-steer-7')
    return subprocess.check_output(['git', 'show', f'{STEERING}:polymorphic-tensile/{path}'], cwd=ROOT)


def ledger():
    support, summary = phase_six()
    raw = steering_file(PATH)
    require(sha(raw) == LEDGER, 'wrong ledger 7')
    document = parse(raw)
    old = parse(verified('graph/steer6/exposure-ledger.json', BASE))
    for field in ('body', 'macro', 'problem', 'symbol', 'uid'):
        hard = set(document['keys']['hard'][field])
        soft = set(document['keys']['soft'][field])
        prior = set(old['keys']['hard'][field]) | set(old['keys']['soft'][field])
        expected = support[field] if field != 'uid' else {str(numeric(uid)) for uid in support[field]}
        require(not hard & soft and prior <= hard | soft and expected <= hard, 'incomplete ledger: ' + field)
    incumbents = original()['incumbent_keys']
    require(incumbents == [], 'reader cannot admit a GEMM')
    return summary | dict(ledger=dict(commit=STEERING, path=PATH, sha256=LEDGER),
                          counts=document['counts'], reader_incumbents=incumbents,
                          scope='Historical coverage, not admission. No GEMM identity in the private reader.')


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    publish(ROOT / 'graph/origami/chanphase/ledger7.json', encode(ledger()), '--write' in sys.argv)
