#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_exposure.py [--check] (analytic zero certificates, no parameter search)."""

import argparse
from collections import defaultdict
from statistics import median

from codex_graph2 import address_terms, issue_floor, predict, split_terms
from codex_graph2_archive import joined
from codex_graph2_freeze import OUT, check, publish, table


def certificate(cell, edit):
    path = predict(cell, edit).path
    if path == 'identity':
        return 'identity'
    check(path == 'address', 'not an address price')
    if edit == 'extent_rule':
        check(cell.cols > 16, 'inactive policy')
        edit = 'clamp'
    before = address_terms(cell, 'keep')
    after = address_terms(cell, edit)
    check(before[3] == after[3] == 1 and min(before[2], after[2]) >= 0, 'different serial paths')
    if before[0] <= after[1] and after[0] <= before[1]:
        return 'always-overlap'
    return 'priceable'


def split_floor(cell, edit):
    check(edit in ('b4', 'b4c') and certificate(cell, 'clamp') == 'always-overlap', 'no zero clamp proof')
    check(issue_floor(cell) <= 1, 'compute floor active')
    on, _, _ = split_terms(cell, 'keep')
    debt, risk, extra = split_terms(cell, edit)
    check(on > 0 and risk == 0 and extra > 0, 'no split bound')
    return 100 * (min(1 + extra, debt / on) - 1)


def diagnose(panel):
    groups, proofs = defaultdict(list), []
    for line, (point, item, _, prices) in enumerate(panel, 2):
        cell, edit = item.regime, item.edit
        if item.case in ('removal', 'column', 'policy'):
            label = certificate(cell, edit)
            if label != 'priceable':
                check(prices['prior'] == prices['identified'] == 0, 'false zero certificate')
            groups[item.case, label].append((item, prices['identified']))
        if item.case == 'split' and edit in ('b4', 'b4c') and certificate(cell, 'clamp') == 'always-overlap':
            before = address_terms(cell, 'keep')
            after = address_terms(cell, 'clamp')
            base, _, _ = split_terms(cell, 'keep')
            debt, _, extra = split_terms(cell, edit)
            proofs.append(dict(scored_line=line, key=item.key, floor=issue_floor(cell), forced_on=before[0],
                               possible_on=before[1], forced_off=after[0], possible_off=after[1],
                               split_base=base, split_debt=debt, extra=extra, min_pct=split_floor(cell, edit),
                               measured_vs_clamp_pct=item.vs_clamp_pct))
    counts = []
    for (family, label), observations in sorted(groups.items()):
        items, prices = zip(*observations)
        known = [item for item in items if item.noise_pct is not None]
        counts.append(dict(family=family, certificate=label, n=len(items), problems=len({item.regime.problem
                           for item in items}), zero_id=prices.count(0), known_floor=len(known),
                           outside_floor_and_1pp=sum(abs(item.delta_pct) > max(1, item.noise_pct) for item in known),
                           median_abs_observed_pct=median(abs(item.delta_pct) for item in items)))
    return counts, proofs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    verify = parser.parse_args().check
    counts, proofs = diagnose(joined())
    publish(OUT / 'exposure.csv', table(counts), verify)
    publish(OUT / 'split-bounds.csv', table(proofs), verify)
    print(table(counts), table(proofs), sep='', end='')
