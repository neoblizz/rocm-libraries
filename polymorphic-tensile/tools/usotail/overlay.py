#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m usotail.overlay (CPU replay)."""

from copy import deepcopy
import subprocess

from graph_core import uso1_observation
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, require, sha, verified
from usotail import model, worker
from usotail.facts import EDIT
from usotail.registry import BASE, RESULTS


EDGES = {'clamp:USO1->StaggerU', 'clamp:USO1->StaggerUMapping', 'clamp:USO1->strideShift',
         'breaks:row', 'breaks:col'}


def validate(graph):
    observation = uso1_observation()
    require(observation['sha256'] == sha(EDIT.read_bytes()), 'changed fact')
    fact = parse(EDIT.read_bytes())
    for pin in (worker.DESIGN, '82f65b6eb6fb82b1a56a99d976f5c801987b9b2d'):
        old_fact = parse(subprocess.check_output(['git', 'show', pin + ':polymorphic-tensile/graph/edits/'
                                                 + EDIT.name], cwd=ROOT))
        for section in ('facts', 'evidence'):
            for name, fields in old_fact[section].items():
                require(all(encode(fact[section][name][key]) == encode(value) for key, value in fields.items()),
                        'historical receipt changed')
    snapshot = deepcopy(graph)
    touched = set()
    for edge in snapshot['edges']:
        if edge['id'] in EDGES:
            require(encode(edge['provenance'].pop()) == encode(observation), 'wrong observation')
            touched.add(edge['id'])
    old = subprocess.check_output(['git', 'show', BASE + ':polymorphic-tensile/' + GRAPH], cwd=ROOT)
    require(touched == EDGES and encode(snapshot) == encode(parse(old)), 'not purely additive evidence')
    return graph


def replay(name, graph):
    require(name in ('local', 'probe'), 'not a U3 forecast')
    git('merge-base', '--is-ancestor', worker.PRE, 'origin/pt/codex-usotail')
    raw = verified(RESULTS / (name + '.json'), worker.DESIGN)
    plan = parse(raw)
    prices = parse(verified(RESULTS / (name + '-pre.json'), worker.PRE))
    require(prices['design_sha256'] == sha(raw) and prices['implementation_sha256'] == sha(
        verified('tools/usotail/model.py', worker.PRE)), 'changed pricing inputs')
    forecast = [model.forecast(row, plan['kernels'][row['uid']], graph) for row in plan['rows']]
    require(encode(forecast) == encode(prices['rows']), 'price or decomposition changed')
    return prices


if __name__ == '__main__':
    current = validate(parse((ROOT / GRAPH).read_bytes()))
    for cohort in ('local', 'probe'):
        print(cohort, len(replay(cohort, current)['rows']), 'unchanged')
