"""Usage: imported by cov12.supply. Read only D18 registration identities, never timing artifacts."""

import subprocess

from eval12 import gaps, history, screen, sg2
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from sk11 import fresh

from cov12.census import EVAL


BRANCHES = ('codex-eval12', 'codex-sweep12p', 'codex-sweep12s', 'codex-cov12')


def tips():
    return {owner: git('rev-parse', 'origin/pt/' + owner) for owner in BRANCHES}


def plans(owner, pin):
    directory = 'polymorphic-tensile/graph/' + ('eval12' if owner == 'codex-eval12' else owner)
    for path in git('ls-tree', '-r', '--name-only', pin, '--', directory).splitlines():
        name = path.split('/')[-1]
        if owner == 'codex-eval12' and name in (screen.RECEIPT.name, sg2.OUT.name):
            verified(history.OUT / name, pin)
            continue
        if name.endswith('.json') and any(token in name for token in ('plan', 'reserv', 'control', 'proof')):
            raw = subprocess.check_output(['git', 'show', pin + ':' + path], cwd=ROOT.parent)
            yield path, sha(raw), parse(raw)['rows']


def closure(revisions):
    require(revisions.keys() == set(BRANCHES), 'all four registration tips required')
    blocked, entries, releases, proof = history.history()
    verified(history.ARTIFACT, EVAL)
    proof['tips'] = revisions
    proof['plans'] = {}
    proof['reservations'] = gaps.close_reservations(blocked, entries, parse(verified(sg2.OUT, EVAL)))
    for owner, pin in revisions.items():
        for path, digest, rows in plans(owner, pin):
            fresh.include(blocked, rows)
            proof['plans'][path] = dict(sha256=digest, rows=len(rows))
    fresh.close(blocked, entries)
    axes = {key: blocked[key] for key in fresh.packets.KEYS}
    proof['closed'] = history.digest(axes)
    proof['counts'] = {key: len(values) for key, values in axes.items()}
    return blocked, entries, releases, proof
