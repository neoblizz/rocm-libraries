"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/eval12/test_decisions.py"""

from copy import deepcopy

import pytest

from eval12 import fabric, ga4, long, score, timed
from eval12.history import path
from graph_origami.evidence import parse


def signs():
    return [dict(predicted_pct={'model': price, 'clip': max(0, price)}, observed=observed, resolved=resolved)
            for price, observed, resolved in [(-1, -10, True), (-1, 10, True), (-1, -1, False),
                                              (0, 10, True), (3, -10, True), (-2, -11, True)]]


def test_sign_denominators_and_clip_zero():
    rows = signs()
    result = score.sign_test(rows, 'model', 12001, prior_gates=True)
    calls = result['calls']
    assert (calls['wins'], calls['losses'], calls['unresolved']) == (2, 1, 1)
    assert calls['difference'] == 1 / 6 and calls['precision'] == .5 and calls['recall'] == 2 / 3
    assert calls['precision_resolved'] == 2 / 3 and result['passed'] is False
    clipped = score.signs(rows, 'clip')
    assert clipped['binary_hits'] == clipped['always_slower_hits'] == 2
    assert clipped['strict_hits'] == 0 and clipped['precision'] is None
    assert not score.sign_test(rows, 'clip', 12001, prior_gates=True)['passed']


@pytest.mark.parametrize(('bounds', 'verdict'), [([-.1, 0], 'inconclusive'), ([0, .1], 'inconclusive'),
                                                 ([-.1, -.01], 'improved'), ([.001, .1], 'worse')])
def test_strict_two_sided_bounds(bounds, verdict):
    result = score.magnitude(dict(n=32, magnitude={'both minus helper-only': dict(interval95=bounds)}),
                             'both', 'helper-only')
    assert result['verdict'] == verdict and result['passed'] is (verdict == 'improved')


def test_lk_first_of_each_preserves_parent_order():
    rows = [dict(id=case) for case in ['z', 'g', 'd', 'b', 'a', 'f']]
    bills = {row['id']: dict(long_ga3=row['id'] in {'g', 'a'}) for row in rows[::-1]}
    selection, counts = long.select(rows, bills)
    assert counts == {'long': 2, 'short': 4}
    assert [(row['id'], row['stratum']) for row in selection] == [('z', 'short'), ('g', 'long'),
                                                                 ('d', 'short'), ('a', 'long')]
    bills.pop('a')
    with pytest.raises(ValueError):
        long.select(rows, bills)


def test_lk_membership_from_committed_parent_only():
    parent = parse(path('LK', 'plan.json').read_bytes())
    config = parse(path('LK', 'jobs.json').read_bytes())
    bills = parse(path('LK', 's-only.json').read_bytes())
    choice = parse(path('LK', 'draw.json').read_bytes())
    actual = long.draw(parent, config, bills)
    assert actual == choice and choice['counts'] == {'long': 99, 'short': 1901}
    subset = timed.config_for('LK', config)
    frame = long.selected_frame(parent)
    assert len(subset['jobs']) == 198 and len(subset['replicate']) == 20
    assert list(subset['jobs']) == choice['cases'] == [row['id'] for row in frame['rows']]
    assert all(job == config['jobs'][case] for case, job in subset['jobs'].items())
    with pytest.raises(ValueError):
        long.selected_frame(parent, dict(choice, cases=choice['cases'][::-1]))
    unselected = next(case for case in config['jobs'] if case not in subset['jobs'])
    bills['rows'][unselected]['t_f0_cycles'] = 1000
    with pytest.raises(ValueError):
        long.draw(parent, config, bills)


@pytest.mark.parametrize('change', ['geometry', 'S', 'T', 'both', 'command', 'body'])
def test_ga4_isolation_and_geometry(change):
    row = parse(path('K2', 'plan.json').read_bytes())['rows'][0]
    case = row['id']
    item = parse(path('K2', 'prices.json').read_bytes())['rows'][case]
    job = parse(path('K2', 'jobs.json').read_bytes())['jobs'][case]
    geometry = parse(path('K2', 'screen.json').read_bytes())['d27']['geometry'][case]
    assert ga4.project(row, item, job, geometry)['zero'] == 0
    wrong = deepcopy(item)
    if change == 'geometry':
        wrong['components']['geometry']['vw'] = 3 - geometry['vw']
    elif change in ('S', 'T'):
        wrong['cycles'][change]['both'] += 1
        wrong['delta_pct']['both'] = 100 * (wrong['cycles']['T']['both'] / wrong['cycles']['S']['both'] - 1)
    elif change == 'both':
        wrong['delta_pct']['both'] = None
    elif change == 'command':
        job['command'] += ' '
    else:
        wrong['body'] = None
    with pytest.raises(ValueError):
        ga4.project(row, wrong, job, geometry)


@pytest.mark.parametrize('change', ['S', 'T', 'gap', 'elements', 'direction', 'binding'])
def test_fabric_is_a_one_sided_charge_on_the_same_native_incumbent(change):
    prices = parse(path('FB', 'prices.json').read_bytes())['rows']
    row = next(row for row in parse(path('FB', 'plan.json').read_bytes())['rows']
               if prices[row['id']]['fabric']['gap'] > 0)
    case = row['id']
    job = parse(path('FB', 'jobs.json').read_bytes())['jobs'][case]
    item = prices[case]
    assert fabric.project(row, item, job)[fabric.ARM] == item['delta_pct'][fabric.ARM]
    if change in ('S', 'T'):
        item['cycles'][change][fabric.ARM] += 1
        before, after = [item['cycles'][arm][fabric.ARM] for arm in 'ST']
        item['delta_pct'][fabric.ARM] = 100 * (after / before - 1)
        item['fabric']['delta_cycles'] = after - before
    elif change in ('gap', 'elements'):
        item['fabric'][change] += 1
    elif change == 'direction':
        row['natural'], row['parts'] = 2, 1
    else:
        row['wire'] = 'x1'
    with pytest.raises(ValueError):
        fabric.project(row, item, job)
