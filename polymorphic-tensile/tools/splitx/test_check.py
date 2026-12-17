"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_check.py"""

from collections import Counter

import pytest

from graph_origami.evidence import encode, sha, verified
from splitx.audit import folder, timing_cases
from splitx.check import compare, reviewer, table
from splitx.protocol import canonical, plan
from splitx.score import panel
from splitx.test_splitx_score import fixtures


def test_published_primary_freeze_preserves_every_existing_forecast():
    local_pin = 'af105a91dcc9dc9aa3bb5818fb4004ab7e7aa6ff'
    primary_pin = '83247f9094f731d62d6a3e2ec4dc44195244d88a'
    local = canonical(verified(folder('L') / 'freeze.json', local_pin))
    primary = canonical(verified(folder('P') / 'freeze.json', primary_pin))
    gate = canonical(verified(folder('P') / 'gate.json', primary['gate_pin']))
    assert primary['prior'] == gate['prior'] == local_pin
    assert primary['primary'] == 'gfx942.overall.uid.all-minus-zero'
    assert primary.keys() == local.keys()
    assert {key for key in local if encode(local[key]) != encode(primary[key])} == {
        'forecasts', 'gate_pin', 'gate_sha256', 'pending', 'prior', 'support', 'timing_arch', 'track'}
    old, new = local['forecasts'], primary['forecasts']
    assert len(old) == 50 and new.keys() - old.keys() == set(local['pending'])
    assert encode(old) == encode({key: new[key] for key in old})
    existing = {key: new[key] for key in old if key.startswith('gfx942-')}
    assert len(existing) == 17
    assert sha(encode(existing)) == '205aadabfce09a26b6d58224d7bfbec00676e47f35b5d95108994b6032818ed0'
    allowed = timing_cases(plan(), gate, primary, 'P')
    assert allowed == existing.keys() | set(local['pending'])
    assert Counter(new[key]['lane'] for key in allowed) == {'bare': 12, 'scheduled': 9}
    assert all(new[key]['lane'] == gate['passed'][key]['lane'] for key in allowed)


def test_independent_arm_reference_unit_cross_product():
    review = reviewer()
    rows = fixtures()
    results = panel(rows)['units']
    assert table(review, rows, results) == 36
    assert table(review, [], {}) == 0
    with pytest.raises(ValueError):
        table(review, [], results)
    results['uid']['models']['all']['vs_zero']['ci'][1] += .1
    with pytest.raises(ValueError, match='discrepancy: ci'):
        table(review, rows, results)


def test_null_statistic_is_not_a_numeric_zero():
    for expected, actual in [(None, 0.), (0., None), (0., float('nan'))]:
        with pytest.raises(ValueError):
            compare({'rank': expected}, {'rank': actual})
