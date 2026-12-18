#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh project. Verify K4 source hashes only; no model calls or panel draw."""

import math
import subprocess

from graph_origami.evidence import ROOT, parse, require, sha, unique
from perfwave9.panel import compact
from sk11 import census, jobs, packets


FREEZE = '359f4dadf66a6b002584ec1c7d41616be1d89a93'
OFFER = '4281dd15b2b43df9fbaeb36b0ee764035e790b90'


def source():
    """Read the content-addressed K4 census, not a current implementation or a timing file."""
    def original(pin, filename):
        return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/graph/sk11/{filename}'], cwd=ROOT)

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
                 **{key: summary[key] for key in ('product', 'path', 'regime', 'caveat', 'all_sha256', 'bound_sha256')})
    return proof, parse(build)['build'], rows, eligible, bills


def check_offer(row, offered, command):
    require(sha(compact(row)) == offered['row_sha256'] and
            all(row[key] == value for key, value in offered.items() if key not in ('row_sha256', 'command_sha256')),
            'masked row differs from offer')
    require(jobs.command(row, aa=False) == command and sha(command.encode()) == offered['command_sha256'],
            'wrong S/T command')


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


if __name__ == '__main__':
    print(source()[0])
