"""Usage: tools/sign12/cpu.sh test. Synthetic reveal guards; no held-out prices or labels."""

from copy import deepcopy

import pytest

from graph_origami.evidence import parse
from sign12 import outcome, score, sg_replay


def sample():
    identity = dict(uid='u', problem='p', body='b', ga=3, natural=2, parts=1)
    forecast = {score.CONTROL: 0., score.EDGE: 0., 'zero': 0.}
    labels = [dict(identity, case='one', observed=5., resolved=False, predicted_pct=forecast)]
    price = dict(identity, delta_pct=deepcopy(forecast), abstain='outside', premium_us=None,
                 removed_cycles=None, cycles={})
    return labels, {'one': price}


def test_explicit_unrounded_fallback_and_unresolved_first_pass():
    rows = outcome.attach(*sample())
    assert sg_replay.describe(rows)['S_change_cycles'] is None
    summary = outcome.describe(rows)
    assert summary['active'] is None and summary['all'] == summary['fallback'] == summary['2']
    record = parse(outcome.delta(rows[0]))
    assert record['measured_pct'] == 5. and not record['resolved'] and record['abstain'] == 'outside'


@pytest.mark.parametrize('defect', ['partial', 'wrong_uid', 'rounded', 'missing_control'])
def test_no_partial_substitution_or_implicit_p1(defect):
    rows, prices = sample()
    if defect == 'partial':
        prices.clear()
    elif defect == 'wrong_uid':
        prices['one']['uid'] = 'v'
    elif defect == 'rounded':
        prices['one']['delta_pct'][score.EDGE] = -1e-14
    else:
        del rows[0]['predicted_pct'][score.CONTROL]
    with pytest.raises(ValueError):
        outcome.attach(rows, prices)


def test_no_read_ahead_of_reveal(monkeypatch):
    def read(pin, name):
        assert name == 'reveal.json'
        raise FileNotFoundError

    monkeypatch.setattr(outcome, 'git', lambda *args: '1' * 40)
    monkeypatch.setattr(outcome, 'blob', read)
    with pytest.raises(FileNotFoundError):
        outcome.disclosure('1' * 40)


def test_registration_changes_only_wire_and_stratum():
    original = [dict(natural=2, body='b', stratum=None), dict(natural=4, body='c', stratum=None)]
    roster = [dict(row, wire='x1', stratum=f"g{row['natural']}") for row in original]
    assert outcome.strip_annotations(roster) == original and roster[0]['stratum'] == 'g2'
    roster[1]['wire'] = 'x3f'
    with pytest.raises(ValueError, match='annotation'):
        outcome.strip_annotations(roster)
