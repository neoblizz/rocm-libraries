"""Usage: tools/cpu11/shadow.sh support --write|--check. No draws, prices or GPU calls."""

import argparse
from collections import Counter
from pathlib import Path

from cpu11 import supply
from cpu11.instrument import instrument
from detaxis.packet import uid_number
from gfx1201_9 import panel
from graph_origami.evidence import encode, git, parse, publish, require, sha, unique, verified


GF = '2c607a49e9f25f64f6cb9abfcc62708bcddfb6b0'
CONTRACT = '509a089fb0b560da4cc41838a70c89cb0faca4d5'
SINGLE = Path('graph/gfx1201-10/single')
DATA = Path.home() / 'pt-data/codex-cpu11/w1'
MODULES = DATA / 'private'
CASES = supply.OUT / 'w-supply.jsonl'
PROOFS = supply.OUT / 'w-paths.jsonl'
SUPPORT = supply.OUT / 'w-support.json'


def gf(directory, blocked):
    git('merge-base', '--is-ancestor', GF, 'origin/pt/codex-eval11')
    raw = supply.blob(GF, 'graph/eval11/gf-plan.json')
    plan = parse(raw)
    require(len(plan['rows']) == 229 and plan['cohort'] == 'GF' and
            sha(raw) == '1d3a4b2c45a2ee432cdfb3ef54c4cd2d28ba19e8a17d6b2fadeb37754fd9bf6e', 'GF plan changed')
    for row in plan['rows']:
        identity = directory[row['index']]
        require(identity == {field: (str(uid_number(row[field])) if field == 'uid' else row[field])
                             for field in supply.AXES} and all(identity[key] in blocked[key] for key in identity)
                and supply.problem_key(row['shape']) == row['problem'] and row['problem'] in blocked['problem'],
                'GF not in W0 reserved set')
    return dict(revision=GF, sha256=sha(raw), included=len(plan['rows']))


def controls():
    raw = verified(SINGLE / 'panel.jsonl', supply.BASE)
    cases = list(map(parse, raw.splitlines()[:4]))
    require([case['id'] for case in cases] == ['s000', 's001', 's002', 's003'], 'changed exposed controls')
    tables = parse(verified(SINGLE / 'inventory.json', supply.BASE))['tables']
    proofs, refused, images = instrument(tables, cases, MODULES)
    require(not refused and len(proofs) == 4, 'unproved exposed control')
    return cases, proofs, images


def candidate(row, directory, blocked):
    index = row['solution_index']
    identity = directory[index]
    require(identity['uid'] == str(uid_number(row['uid'])) and
            all(identity[key] not in blocked[key] for key in identity) and row['problem'] not in blocked['problem']
            and all(identity[key] == row[key] for key in ('symbol', 'body', 'code')), 'exposed W key')
    shape = [row['M'], row['N'], 1, row['K']]
    require(supply.problem_key(shape) == row['problem'] and row['starts'] == 1 and
            row['prediction']['axis_su_on'] == ['rows', 'cols'], 'wrong start regime')
    name = 'w11-' + sha(encode([index, shape]))[:16]
    return dict(row, id=name, index=index, shape=shape)


def screen():
    census = parse(verified(supply.OUT / 'w-supply.json', CONTRACT))
    directory, bundles, _ = panel.release()
    supply.closure(directory)
    screens, proof = supply.history(directory, bundles)
    blocked = screens['reserve_GF']
    registration = gf(directory, blocked)
    tables, counts, pool = supply.candidates(directory, bundles)
    rows = supply.eligible(pool, blocked)
    require(census['inputs'] == proof and census['counts'] == counts and
            census['limits']['reserve_GF'] == supply.coverage(rows), 'changed W0 census')
    exposed, pilot_proofs, pilot_images = controls()
    cases = [candidate(row, directory, blocked) for row in rows
             if row['cohort'] == 'single' and row['budget'] in ('short', 'original')]
    unique((case['id'], case) for case in cases)
    proofs, refused, images = instrument(tables, cases, MODULES)
    roster = [row for row in cases if row['index'] in proofs]
    require(len(roster) + sum(row['index'] in refused for row in cases) == len(cases), 'missing decision')
    material = panel.json_lines(roster)
    paths = panel.json_lines([dict(index=index, **proofs[index]) for index in sorted(proofs)])
    limits = supply.coverage(roster)
    support = dict(schema='cpu11/W1/1', contract=CONTRACT, gf=registration, masks=supply.summary(blocked),
                   exposed=dict(ids=[row['id'] for row in exposed], proofs=pilot_proofs, images=pilot_images),
                   images=images, roster_sha256=sha(material), paths_sha256=sha(paths),
                   lengths=dict(keys=len(cases), accepted=len(proofs), refused=len(refused)),
                   refused=refused, reasons=Counter(refused.values()),
                   capacity={name: limits[name]['single'] for name in ('original', 'short_only', 'W')},
                   status='Offline linked windows only. No live admissions or registrations.')
    return material, paths, support


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    material, paths, support = screen()
    publish(CASES, material, args.write)
    publish(PROOFS, paths, args.write)
    publish(SUPPORT, encode(support), args.write)
    print(support['lengths'], support['reasons'], support['capacity']['W'])
