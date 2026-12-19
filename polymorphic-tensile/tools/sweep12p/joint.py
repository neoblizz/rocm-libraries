"""Usage: imported by sweep12p.register for post-C19 closure over both builders' catalogs."""

import subprocess

from graph_origami.evidence import ROOT, git, parse, require, sha
from perfwave9.panel import compact
from sk11 import fresh


PIN = '69a7fcfa22e'
PREFIX = 'polymorphic-tensile/graph/codex-cov12/'


def blob(revision, filename):
    return subprocess.check_output(['git', 'show', f'{revision}:{PREFIX}{filename}'], cwd=ROOT.parent)


def extend(blocked, entries, proof):
    owner = proof['tips']['origin/pt/codex-cov12']
    git('merge-base', '--is-ancestor', PIN, owner)
    raw = blob(PIN, 'joint.json')
    audit = parse(raw)
    git('merge-base', '--is-ancestor', audit['B0a'], proof['tips']['origin/pt/codex-cov12b'])
    require(sha(compact(entries)) == audit['base'] and audit['joint']['bridges'] == 0, 'alias base drift')
    for name, count in [('eq-aliases.json', 232), ('b0-aliases.json', 651)]:
        data = blob(PIN, name)
        require(sha(data) == audit['inputs'][name] and len(parse(data)) == count, 'builder directory drift')
        entries.extend(parse(data))
    require(len(entries) == audit['total'] and sha(compact(entries)) == audit['digest'], 'joint directory drift')
    fresh.close(blocked, entries)
    controls = []
    for name in ['eqf-plan.json', 'eqs-plan.json']:
        plan = blob(audit['C16'], name)
        require(sha(plan) == proof['plans'][PREFIX + name], 'missing or changed C16 controls')
        controls.extend(parse(plan)['rows'])
    require(len(controls) == 7, 'incomplete C16')
    expected = {key: set() for key in fresh.packets.KEYS}
    fresh.include(expected, controls)
    require(all(values <= blocked[key] for key, values in expected.items()), 'control axis escaped')
    proof.update(C19=dict(revision=git('rev-parse', PIN), receipt=sha(raw), digest=audit['digest'],
                          inputs=audit['inputs'], controls=len(controls), entries=len(entries)))
