"""Usage: git fetch -q origin; tools/sign12/cpu.sh proof --live | --write | (replay pinned proof)."""

import argparse
from collections import Counter
import re
import subprocess

from eval11 import registry
from eval12 import history, screen
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9.panel import compact, uid_number
from sign12 import exposed, identity
from sk11 import fresh


OUTPUT = identity.OUT / 'disjoint.json'
PEERS = ('codex-sweep12p', 'codex-sweep12s', 'codex-cov12', 'codex-cov12b', 'codex-eval12')
EVALUATIONS = ('SG', 'ST', 'LK', 'FB', 'K2')
CATALOGS = ('eq-aliases.json', 'b0-aliases.json', 'aliases.json')


def blob(pin, name):
    return subprocess.check_output(['git', 'show', f'{pin}:{name}'], cwd=ROOT.parent)


def tips():
    return {peer: git('rev-parse', 'origin/pt/' + peer) for peer in PEERS}


def check(rows, blocked, entries):
    require(all(fresh.fresh(row, blocked) for row in rows), 'SG2 exposure detected')
    result = history.check(rows, blocked, entries)
    cross = {row[key] for row in rows for key in ('body', 'code')} & (blocked['body'] | blocked['code'])
    require(not cross and result['components'] == len(rows), 'padded/stripped or indirect collision')
    keys = {key: blocked[key] for key in fresh.packets.KEYS}
    return dict(**result, text_cross_hits=len(cross), digest=history.digest(keys),
                counts={key: len(values) for key, values in keys.items()})


def exposure(pins):
    rows, reserve = identity.reserve()
    blocked, entries, _, previous = history.history(EVALUATIONS)
    require(sha(compact(entries)) == parse(verified(history.ARTIFACT, exposed.BASE))['catalog'], 'wrong core aliases')
    design = {key: set() for key in fresh.packets.KEYS}
    earlier = [(name, row) for panel in screen.ORDER for name, row in screen.reserved(panel)]
    reserved = Counter(name for name, _ in earlier)
    require(len(earlier) == 5021 and reserved['parent'] == 2000 and reserved['scalar'] == 512,
            'quarantine or LK exclusion lost')
    fresh.include(blocked, [row for _, row in earlier])
    diagnosis = {panel: record['files'] for panel, record in
                 parse(verified(identity.OUT / 'diagnosis.json', 'dae2aa9e306'))['inputs'].items()}
    supplement = parse(verified(identity.OUT / 'sweeps.json', '05bffd5c3fe'))['sources']
    inputs, observed, catalogs = {}, {}, {}
    for cohort in exposed.S33:
        raw = verified(registry.path(cohort, 'plan.json'), exposed.BASE)
        require(sha(raw) == diagnosis[cohort]['plan.json'], 'different S33 exposure')
        panel = parse(raw)['rows']
        fresh.include(design, panel)
        observed[cohort] = dict(n=len(panel), sha256=sha(raw))
    for peer in PEERS:
        pin = pins[peer]
        owner = 'eval12' if peer == 'codex-eval12' else peer
        prefix = f'polymorphic-tensile/graph/{owner}'
        for name in git('ls-tree', '-r', '--name-only', pin, '--', prefix).splitlines():
            base = name.rsplit('/', 1)[-1]
            if not base.endswith('.json') or not re.search('plan|proof|control|reserv|alias|catalog|directory', base):
                continue
            data = blob(pin, name)
            if owner == 'eval12' and base in ('sg2-reserve.json', 'reservations.json'):
                require(verified(history.OUT / base, exposed.BASE) == data, 'changed reservation')
                continue
            if base in CATALOGS:
                require(base not in catalogs, 'duplicate alias source')
                catalogs[base] = data
                continue
            frame = parse(data)
            panel = frame['rows']
            require(panel and frame.get('cohort') != 'SG2', 'unexpected registration before sign seal')
            fresh.include(blocked, panel)
            inputs[f'{owner}/{base}'] = dict(n=len(panel), sha256=sha(data))
            cohort = base.split('-')[0].upper()
            if owner == 'eval12':
                require(previous['predecessors'][cohort] == sha(data), 'changed phase-12 predecessor')
            if cohort == 'SG' or cohort in supplement:
                for sources in (diagnosis, supplement):
                    if cohort in sources:
                        require(sources[cohort]['plan.json'] == sha(data), 'changed exposed roster')
                require(cohort not in observed, 'duplicate exposure')
                observed[cohort] = dict(n=len(panel), sha256=sha(data))
                fresh.include(design, panel)
    require(observed.keys() == diagnosis.keys() | supplement.keys(), 'missing design roster')
    require(set(catalogs) == set(CATALOGS) and catalogs['aliases.json'] == catalogs['b0-aliases.json'], 'B0a drift')
    c19 = parse(blob(pins['codex-cov12'], 'polymorphic-tensile/graph/codex-cov12/joint.json'))
    for key, count in [('eq-aliases.json', 232), ('b0-aliases.json', 651)]:
        additional = parse(catalogs[key])
        require(len(additional) == count and sha(catalogs[key]) == c19['inputs'][key], 'changed C19 directory')
        entries.extend(additional)
    require(sha(compact(entries)) == c19['digest'] and len(entries) == c19['total'], 'different C19 closure')
    require(sum(inputs[f'codex-cov12/eq{wire}-plan.json']['n'] for wire in ('f', 's')) == 7
            and inputs['codex-cov12b/b1ab-plan.json'] ==
            dict(n=1, sha256='404665af41f0f4020658cd684ff716ea6a83cfba9a80e5273ccd95d4431d83c4'),
            'missing controls or B1AB')
    directory = set(map(tuple, entries))
    require(all((str(uid_number(row['uid'])), row['symbol'], row['body'], row['code']) in directory for row in rows),
            'missing SG2 alias link')
    fresh.close(design, entries)
    fresh.close(blocked, entries)
    require(all(design[key] <= blocked[key] for key in fresh.packets.KEYS), 'design not in registration closure')
    return dict(schema='sign12/disjoint/1', scope='Before adding SG2 itself; no new labels or prices',
                tips=pins, prior=previous, plans=inputs, E4=reserved, design=observed,
                C19=dict(digest=c19['digest'], entries=len(entries), inputs=c19['inputs']),
                ordered_ids=reserve['ordered_ids'], n=len(rows), reserve=reserve['sha256'],
                design_check=check(rows, design, entries), full_check=check(rows, blocked, entries),
                calibration='Synthetic J/W only; zero GEMM bodies')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--live', action='store_true')
    args = parser.parse_args()
    report = exposure(tips() if args.live or args.write else parse(OUTPUT.read_bytes())['tips'])
    if not args.live:
        publish(OUTPUT, encode(report), args.write)
    print('design n', sum(value['n'] for value in report['design'].values()), 'full plans', len(report['plans']))
    print('design', report['design_check']['hits'], 'full', report['full_check']['hits'])
