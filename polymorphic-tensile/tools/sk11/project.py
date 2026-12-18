#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh project [--registration | GATE_COMMIT [--write --ledger]]. Never draw or re-price."""

import argparse
import math
import re
import subprocess

from graph_origami.evidence import ROOT, git, parse, require, sha, unique
from perfwave9.panel import compact, save
from sk11 import census, jobs, packets


FREEZE = '359f4dadf66a6b002584ec1c7d41616be1d89a93'
OFFER = '4281dd15b2b43df9fbaeb36b0ee764035e790b90'
REGISTRATION = 'f647b5253a4e47a940835ac2764d98c2580621f4'
R91 = '63f30de0d664e986ee925502e176ccd12918cd7cff1295827e793bc373aba539'
OUTPUT = census.OUT / 'held-l15.json'
EDIT = ROOT / 'graph/edits/codex-sk11-l15.json'
EVALUATOR = 'origin/pt/codex-eval11'
FILES = {key: f'graph/eval11/l15-{key}.json' for key in ('plan', 'jobs', 'screen', 'packets', 'gate')}


def original(pin, filename):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/graph/sk11/{filename}'], cwd=ROOT)


def registered(pin, key):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{FILES[key]}'], cwd=ROOT)


def source():
    """Read the content-addressed K4 census, not a current implementation or a timing file."""
    prices = original(FREEZE, 'prices.json')
    binding = original(FREEZE, 'binding.json')
    build = original(FREEZE, 'jobs.json')
    offer = original(OFFER, 'l15-supply.json')
    summary, supply = parse(prices), parse(offer)
    bound = packets.BOUND.read_bytes()
    raw = (census.DATA / 'all-prices.json').read_bytes()
    require(sha(raw) == summary['all_sha256'] and sha(prices) == parse(original(FREEZE, 'freeze.json'))['prices_sha256']
            and sha(bound) == summary['bound_sha256'] == parse(binding)['bound_sha256']
            and supply['sources'] == dict(bound=sha(bound), binding=sha(binding), build=sha(build),
                                          exposed=sha(original(FREEZE, 'exposed.json'))), 'K4/K6 inputs changed')
    rows = unique((row['id'], row) for row in parse(bound))
    eligible = unique((row['id'], row) for row in supply['rows'])
    bills = parse(raw)
    require(len(rows) == 3093 and len(eligible) == 771 and eligible.keys() < rows.keys() == bills.keys(),
            'different native domain')
    proof = dict(freeze=FREEZE, offer=OFFER, prices_sha256=sha(prices), supply_sha256=sha(offer),
                 freeze_sha256=sha(original(FREEZE, 'freeze.json')),
                 **{key: summary[key] for key in ('product', 'path', 'regime', 'caveat', 'all_sha256', 'bound_sha256')})
    return proof, rows, bills


def check_roster(rows, eligible):
    """Verify an existing registration against R91, never sample from eligible or see a label."""
    roster = unique((row['id'], row) for row in rows)
    ranked = sorted(roster, key=lambda case: (sha(compact([9421115, case])), case))
    require(len(roster) == 256 and roster.keys() <= eligible.keys() and sha(compact(ranked)) == R91,
            'not the independently reproduced L15 draw')
    for key in packets.KEYS:
        require(len({eligible[case][key] for case in roster}) == len(roster), 'repeated ' + key)
    require(list(roster) == ranked and all(dict(eligible[case], noise_cell=eligible[case]['kind']) == row
                                          for case, row in roster.items()),
            'unbound registered identity')
    return roster


def check_blind(cases, gate):
    require(gate['schema'] == 'eval11/blind/1' and gate['device'].startswith('DEVICE gfx942 304 ')
            and gate['run']['codes'] and all(code == 0 for code in gate['run']['codes'])
            and gate['rows'].keys() == cases.keys() and not gate['replicates'], 'incomplete blind gate')
    for entry in gate['rows'].values():
        arms = entry['gates']
        require(not entry['failed'] and not entry['pairs'] and arms.keys() == set(packets.ARMS)
                and all(len(checks) == 4 and all(len(result) == 2 and result[0] == 8 for result in checks)
                        for checks in arms.values()) and arms['S'][0] == arms['T'][0], 'blind gate failure')


def check_offer(row, offered, command):
    require(sha(compact(row)) == offered['row_sha256'] and
            all(row[key] == value for key, value in offered.items() if key not in ('row_sha256', 'command_sha256')),
            'masked row differs from offer')
    require(jobs.command(row, aa=False) == command and sha(command.encode()) == offered['command_sha256'],
            'wrong S/T command')


def registration():
    """Check only registered identities, packets and the locked design. No gate or price access."""
    git('merge-base', '--is-ancestor', REGISTRATION, EVALUATOR)
    raw = {key: registered(REGISTRATION, key) for key in ('plan', 'jobs', 'packets', 'screen')}
    hashes = {key + '_sha256': sha(data) for key, data in raw.items()}
    frame, manifest, arms, screen = (parse(raw[key]) for key in ('plan', 'jobs', 'packets', 'screen'))
    require(frame['cohort'] == 'L15' and frame['seed'] == 9421115 and frame['ids_sha256'] == R91
            and frame['primary'] == dict(GA4=['F0', 'zero'], draws=10000, seed=11015)
            and frame['secondary'] == list(packets.KINDS) and frame['forecasts'] == {'codex-sk11': 'all'}
            and frame['price_revision'] == FREEZE and frame['offer'] == OFFER, 'unexpected L15 design')
    require(manifest['plan_sha256'] == hashes['plan_sha256'] and frame['screen_sha256'] == hashes['screen_sha256']
            and frame['packets_sha256'] == manifest['packets_sha256'] == hashes['packets_sha256']
            and manifest['replicate'] == frame['replicate'] and len(set(manifest['replicate'])) == 26
            and set(manifest['replicate']) <= arms.keys() and screen['components'] == 256
            and screen['hits'] == dict.fromkeys(packets.KEYS, 0), 'wrong registration envelope')
    offer = original(OFFER, 'l15-supply.json')
    bound = packets.BOUND.read_bytes()
    require(sha(offer) == frame['offer_sha256'] and sha(bound) == parse(offer)['sources']['bound']
            and manifest['build'] == parse(original(FREEZE, 'jobs.json'))['build'], 'different masked build')
    eligible = unique((row['id'], row) for row in parse(offer)['rows'])
    roster = check_roster(frame['rows'], eligible)
    rows = unique((row['id'], row) for row in parse(bound))
    require(arms.keys() == manifest['jobs'].keys() == roster.keys(), 'unpaired jobs or packets')
    for case in roster:
        task, row = manifest['jobs'][case], rows[case]
        check_offer(row, eligible[case], task['command'])
        require(task['release'] == row['layout'] and arms[case] == row['arms']
                and task['packets_sha256'] == sha(compact(arms[case]))
                and all(task[key] == row[key] for key in (*packets.KEYS, 'kind')), 'unbound registered job')
    return frame, manifest, hashes


def project(row, bill, caveat):
    """Copy the original values, checking both inputs and the arithmetic independently."""
    wgm = packets.check_pair(row)
    require(all(bill[key] == row[key] for key in ('uid', 'body', 'kind')) and bill['caveat'] == caveat
            and bill['hints'] == [0, 0] and bill['F0'] and not bill.get('abstain')
            and bill['zero'] == dict(delta_cycles=0., delta_pct=0., log_ratio=0.), 'unsupported or different K4 bill')
    cycles = {}
    for arm in packets.ARMS:
        launch, cost = row['arms'][arm], bill['endpoints'][arm]
        require(cost['parts'] == (row['parts'] if arm == 'S' else 1) and cost['wgm'] == wgm
                and all(cost[key] == launch[key] for key in ('budget', 'workspace', 'grid', 'reduction'))
                and cost['calls'] == len(launch['launches']) and cost['packets'] == [call['sha'] for call in launch['launches']]
                and math.isfinite(cost['cycles']) and cost['cycles'] > 0, 'wrong endpoint')
        cycles[arm] = [cost['cycles']]
    before, after = [cycles[arm][0] for arm in packets.ARMS]
    require(bill['F0']['delta_cycles'] == after - before and bill['F0']['delta_pct'] == 100 * (after / before - 1),
            'inconsistent frozen delta')
    vector = [bill[method]['delta_pct'] for method in ('F0', 'zero')]
    return dict({key: row[key] for key in (*packets.KEYS, 'kind', 'code_object')}, cycles=cycles,
                caveat=caveat, bill_sha256=sha(compact(bill)), comparisons={'gsu_strict': {'edit': 'ST'}},
                delta_pct={'gsu_strict': {'edit': vector}})


def admission(revision):
    require(re.fullmatch('[0-9a-f]{11,40}', revision), 'expected pushed gate commit')
    pin = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', REGISTRATION, pin)
    git('merge-base', '--is-ancestor', pin, EVALUATOR)
    frame, manifest, hashes = registration()
    raw = registered(pin, 'gate')
    gate = parse(raw)
    require(all(sha(registered(pin, key)) == hashes[key + '_sha256'] for key in FILES if key != 'gate')
            and gate['run']['jobs_sha256'] == hashes['jobs_sha256']
            and all(gate['snapshot'][FILES[key]] == hashes[key + '_sha256'] for key in ('plan', 'jobs')),
            'gate snapshot drift')
    check_blind(manifest['jobs'], gate)
    return frame, manifest, dict(hashes, gate_commit=pin, gate_sha256=sha(raw), registration=REGISTRATION)


def forecast(revision):
    frame, manifest, hashes = admission(revision)
    proof, rows, bills = source()
    require(all(proof[key] == frame[key] for key in ('caveat', 'all_sha256', 'freeze_sha256')),
            'wrong registered price source')
    projected = {}
    for record in frame['rows']:
        case = record['id']
        row = rows[case]
        item = project(row, bills[case], proof['caveat'])
        projected[case] = dict(item, ga=4, natural=row['parts'], parts=record['parts'], target_parts=1,
                               row_sha256=record['row_sha256'], command_sha256=record['command_sha256'],
                               packets_sha256=manifest['jobs'][case]['packets_sha256'], F0=bills[case]['F0'], zero=bills[case]['zero'])
    return dict(schema='sk11/held/1', cohort='L15', methods=['F0', 'zero'], rows=projected, **hashes,
                source=proof, primary=frame['primary'], ordered_ids_sha256=R91,
                price_revision=FREEZE, all_sha256=proof['all_sha256'], freeze_sha256=proof['freeze_sha256'],
                caveat=proof['caveat'], graph_paths={'gsu_strict': proof['path']},
                intervention='WorkspaceBudget S=256 MiB -> T=0; GSU 0 throughout; p>1 -> 1; no substitution')


def edit(document):
    raw = subprocess.check_output(['git', 'show', FREEZE + ':polymorphic-tensile/graph/edits/codex-sk11-workspace.json'],
                                  cwd=ROOT)
    frozen = parse(raw)
    require(frozen['measured_delta'] is None and frozen['freeze_sha256'] == document['freeze_sha256']
            and frozen['predicted_delta']['path'] == document['graph_paths']['gsu_strict'], 'different intervention')
    prediction = dict(path=frozen['predicted_delta']['path'], methods=document['methods'],
                      units='cycles T-S; percent 100*(T/S-1); positive means slower',
                      cases_from='graph/sk11/held-l15.json:rows.*.delta_pct.gsu_strict.edit',
                      n=len(document['rows']), sha256=sha(compact(document)))
    return dict(id='codex-sk11-l15', parent=frozen['id'], ops=frozen['ops'], nodes=frozen['nodes'], edges=frozen['edges'],
                invariant=frozen['invariant'], regime=frozen['regime'] + ', zero A/B hints, L15 disjoint sample',
                caveat=frozen['caveat'], predicted_delta=prediction, measured_delta=None,
                evaluator='codex-eval11 (P7); no held-out labels in this record',
                evidence=['graph/sk11/held-l15.json', 'graph/sk11/l15-supply.json', 'notes/codex-sk11.md',
                          REGISTRATION + ':' + FILES['plan'], document['gate_commit'] + ':' + FILES['gate']])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gate_commit', nargs='?')
    parser.add_argument('--registration', action='store_true')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    if args.registration:
        require(not args.gate_commit and not args.write and not args.ledger, 'registration check only')
        print(registration()[2])
        return
    if not args.gate_commit:
        require(not args.write and not args.ledger, 'verification only without a gate commit')
        print(source()[0])
        return
    document = forecast(args.gate_commit)
    raw = compact(document)
    record = compact(edit(document))
    save(OUTPUT, raw, args.write)
    save(EDIT, record, args.write)
    print(sha(raw), len(document['rows']), document['caveat'])
    if args.ledger:
        census.ledger('projection', OUTPUT, 'L15: K4 projection only. ' + document['caveat'],
                      source=FREEZE, plan=document['plan_sha256'], gate=document['gate_sha256'], n=len(document['rows']))


if __name__ == '__main__':
    main()
