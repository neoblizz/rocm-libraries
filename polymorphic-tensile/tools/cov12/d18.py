"""Usage: from cov12.d18 import tips, close. Identity-only D18 closure including both coverage builders."""

from cov12 import history, operands
from eval12 import history as registry
from graph_origami.evidence import git, require, sha
from perfwave9.panel import compact
from sk11 import fresh


PRIOR = 'daf322e56f7'
OWNER = 'codex-cov12'
PEER = 'codex-cov12b'


def tips():
    return dict(history.tips(), **{PEER: git('rev-parse', 'origin/pt/' + PEER)})


def close(directory, revisions, *, own_plans=None):
    """Keep the old four-way replay intact. Union all later plans except the exact self-recheck receipts."""
    require(revisions.keys() == set(history.BRANCHES) | {PEER}, 'incomplete D18 cut')
    git('merge-base', '--is-ancestor', PRIOR, revisions[OWNER])
    initial = {name: revisions[name] for name in history.BRANCHES}
    initial[OWNER] = git('rev-parse', PRIOR)
    blocked, entries, manifests, proof = history.closure(initial)
    require(not any('/' + OWNER + '/' in path for path in proof['plans']), 'expected pre-control C15')
    proof.update(tips=revisions, rechecked={}, path_bytes='unchanged UTF-8 graph/eval10/l-census.json:files key')
    pending = dict(own_plans or {})
    for owner in (OWNER, PEER):
        for path, digest, rows in history.plans(owner, revisions[owner]):
            if owner == OWNER and path in pending:
                require(path.endswith('-plan.json') and digest == pending.pop(path), 'changed own registration')
                proof['rechecked'][path] = digest
                continue
            fresh.include(blocked, rows)
            proof['plans'][path] = dict(sha256=digest, rows=len(rows))
    require(not pending, 'missing pushed registration')
    added = operands.catalog(directory)
    entries.extend(added)
    fresh.close(blocked, entries)
    axes = {key: blocked[key] for key in fresh.packets.KEYS}
    proof.update(additions=dict(sha256=sha(compact(added)), entries=len(added)), closed=registry.digest(axes),
                 counts={key: len(values) for key, values in axes.items()})
    return blocked, entries, manifests, proof
