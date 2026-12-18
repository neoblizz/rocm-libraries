"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_adopt.py."""

from copy import deepcopy

import pytest

from eval10 import panel
from graph_origami import gsu
from perfwave9 import protocol


@pytest.fixture(scope='module')
def registered():
    frame = panel.plan('E')
    images = protocol.bind(frame, (panel.OUT / 'e-packets.tsv').read_text(), resolve=panel.strict)
    row = frame['rows'][0]
    return row, frame['kernels'][row['uid']], images[row['id']]


@pytest.mark.parametrize('defect', ['cap', 'body', 'index', 'batch', 'static', 'ga', 'uid', 'helper', 'grid',
                                     'mask', 'control', 'packet', 'op', 'missing'])
def test_default_refuses_unprotected_or_different_launch(registered, defect):
    row, kernel, arms = deepcopy(registered)
    split = arms['T']
    main, = split['launches']
    if defect in ('body', 'uid', 'index', 'ga'):
        row[defect] = 2 if defect == 'ga' else None
    elif defect == 'batch':
        row['cell']['batch'] = 2
    elif defect == 'static':
        kernel['static'] = False
    elif defect == 'helper':
        split['launches'].append(main)
    elif defect == 'grid':
        main['groups'] += 1
    elif defect == 'mask':
        split['mask'] = 1
    elif defect == 'control':
        main['raw'][1] ^= 1 << 14
    elif defect == 'packet':
        main['sha'] = arms['S']['launches'][0]['sha']
    elif defect == 'op':
        split['ops'] += '; set(WorkGroupMapping=2)'
    elif defect == 'missing':
        del arms['S']
    with pytest.raises(ValueError):
        gsu.predict(row, kernel, arms, power_cap_w=700 if defect == 'cap' else 750)


def test_joint_delta_is_after_minus_before_once(registered, monkeypatch):
    row, kernel, arms = registered
    calls = []

    def measured_endpoint(sample, recipe, item, graph, rates):
        assert sample is row and recipe is kernel['recipe']
        assert len(rates) == 4 and len(rates[0]) == 4
        calls.append(item['gsu'])
        return dict(GSU=item['gsu']), dict(cycles=20 if item is arms['S'] else 17)

    monkeypatch.setattr(gsu, 'endpoint', measured_endpoint)
    price = gsu.predict(row, kernel, arms, power_cap_w=750)
    assert calls == [1, 2] and price['method'] == 'Fp' and not price['deployment']
    assert price['delta_cycles'] == -3 and price['delta_pct'] == -15
    assert 'perf:GRID_FILL->TIME' in price['edge_ids'] and price['aggregation'] == 'joint_once'
