#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.shadow  # masked W1 supply check; no registration or timing."""

from collections import Counter
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory

from eval10.timed import REGISTRY, blob
from eval11 import g1, gf, local_history as history
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact


BRANCH = 'origin/pt/codex-cpu11'
CONTROL = '3a1b9fb43ac'
PEER = Path.home() / 'pt-data/codex-cpu11/w1'
PROBE = PEER / 'shadow/pt9events'
PREFIX = 'polymorphic-tensile/graph/cpu11/w-'
WIRE_SEED = 11008
SEED = 1201120
BOOTSTRAP = 11020
SIZE = 96


def peer(name, pin=CONTROL):
    return blob(pin, PREFIX + name)


@lru_cache(maxsize=1)
def wire():
    pin = parse(peer('pilot.json'))['wire']
    git('merge-base', '--is-ancestor', pin, CONTROL)
    git('merge-base', '--is-ancestor', CONTROL, BRANCH)
    path = 'polymorphic-tensile/tools/cpu11/wire.py'
    source = blob(pin, path)
    require(source == blob(CONTROL, path), 'changed W1 protocol')
    with TemporaryDirectory() as work:
        target = Path(work) / 'wire.py'
        target.write_bytes(source)
        spec = spec_from_file_location('cpu11_wire', target)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
    require(module.SEED == WIRE_SEED and module.LABELS == tuple('NBGHJU') and len(module.SLOTS) == 144
            and module.PAIRS == ('B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N'), 'W1 rule drift')
    return module


def controls(support):
    ledger = parse(blob(CONTROL, REGISTRY))
    raw = peer('pilot.json')
    pilot = parse(raw)
    require(sha(raw) == ledger[PREFIX + 'pilot.json']['sha256'] and
            sha(peer('pilot-forecast.jsonl')) == ledger[PREFIX + 'pilot-forecast.jsonl']['sha256'], 'unfrozen pilot')
    exposed = support['exposed']
    cases = list(map(parse, verified('graph/gfx1201-10/single/panel.jsonl', history.CPU).splitlines()[:4]))
    require(pilot['cases'] == cases and [row['id'] for row in cases] == exposed['ids'] == ['s000', 's001', 's002', 's003']
            and pilot['proofs'] == exposed['proofs'] and pilot['images'] == exposed['images'], 'unexpected W controls')
    require([wire().job(row, pilot['proofs'][str(row['solution_index'])]) for row in cases] == pilot['jobs'],
            'wrong exposed W commands')
    require(sha(PROBE.read_bytes()) == pilot['local']['binary'], 'W1 probe drift')
    return pilot


def closure(pilot, support):
    directory, blocked, digest = history.load()
    for pin, file in [(g1.SEAL, 'g1-pilot.json'), (g1.WIRE, 'g1-supply.jsonl')]:
        data = blob(pin, g1.PREFIX + file)
        samples = parse(data)['samples'] if file.endswith('.json') else list(map(parse, data.splitlines()))
        for row in samples:
            index = row['index']
            require(all(row[key] == value for key, value in directory[index].items()), 'G1 identity mismatch')
            height, width, batch, depth = row['shape']
            blocked['index'].add(index)
            blocked['problem'].add(history.problem(dict(M=height, N=width, K=depth, batch=batch)))
        history.prior.expand(blocked, directory)
    require(history.summary(blocked) == support['masks'], 'different W exposure mask')
    plan = verified(gf.path('plan.json'), support['gf']['revision'])
    require(sha(plan) == support['gf']['sha256'] and len(parse(plan)['rows']) == support['gf']['included'] == 229,
            'wrong GF anchor')
    for rows in (parse(plan)['rows'], pilot['cases']):
        roster = history.keys(rows, directory)
        require(all(roster[key] <= blocked[key] for key in history.AXES), 'W mask misses GF or pilot')
    return directory, blocked, digest


def draw(rows):
    ordered = sorted(rows, key=lambda row: sha(compact([SEED, row['id']])))
    chosen = []
    used = {key: set() for key in history.AXES}
    for row in ordered:
        if any(row[key] in used[key] for key in history.AXES):
            continue
        for key in history.AXES:
            used[key].add(row[key])
        chosen.append(row)
        if len(chosen) == SIZE:
            return chosen
    raise ValueError('W1: insufficient supply')


def candidates():
    support = parse(peer('support.json'))
    raw, proof_raw = peer('supply.jsonl'), peer('paths.jsonl')
    require(support['schema'] == 'cpu11/W1/1' and sha(raw) == support['roster_sha256']
            and sha(proof_raw) == support['paths_sha256'], 'wrong W support')
    pilot = controls(support)
    directory, blocked, digest = closure(pilot, support)
    rows = list(map(parse, raw.splitlines()))
    proofs = {item['index']: item for item in map(parse, proof_raw.splitlines())}
    require(len(rows) == len({row['id'] for row in rows}) == support['capacity']['W']['keys']
            and len(proofs) == len(proof_raw.splitlines()) == support['lengths']['accepted'], 'roster collision')
    for row in rows:
        index = row['solution_index']
        proof = proofs[index]
        require(index == row['index'] and row['cohort'] == 'single' and row['starts'] == 1
                and row['shape'] == [row['M'], row['N'], 1, row['K']] and row['budget'] in ('short', 'original')
                and proof['code'] == row['code'] and proof['image'] == support['images'][row['file']]['shadow'],
                'wrong W1 candidate')
        history.check([row], directory, blocked)
    selected = draw(rows)
    hits = history.check(selected, directory, blocked)
    chosen_proofs = {row['index']: proofs[row['index']] for row in selected}
    jobs = [wire().job(row, chosen_proofs[row['index']]) for row in selected]
    for image in {job['image'] for job in jobs}:
        require(sha((PEER / 'private' / (image + '.hsaco')).read_bytes()) == image, 'wrong shadow image')
    summary = dict(schema='eval11/w-screen/1', inputs=len(rows), size=SIZE, seed=SEED, mask=support['masks'],
                   history_sha256=digest, hits=hits, pilot_sha256=sha(peer('pilot.json')),
                   support_sha256=sha(peer('support.json')), budget=Counter(row['budget'] for row in selected),
                   codes=len({row['code'] for row in selected}), files=Counter(row['file'] for row in selected))
    return selected, chosen_proofs, jobs, summary


if __name__ == '__main__':
    selected, proofs, jobs, summary = candidates()
    print('W preview only', summary['inputs'], len(selected), len(proofs), len(summary['files']), summary['budget'],
          summary['hits'], sha(compact(jobs)))
