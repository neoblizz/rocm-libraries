"""Usage: PYTHONPATH=tools python3 -m pytest tools/graph_origami/test_extended_score.py. No GPU."""

import copy

import pytest

from graph_origami import device, extended_score as audit
from graph_origami.evidence import encode, parse, sha, verified


def test_complete_prospective_receipt_and_corrupt_slots():
    raw = verified(device.MEASURE, audit.MEASURE)
    data = parse(raw)
    device.validate(data, 'measure', audit.FROZEN, audit.GATE, publication=audit.MEASURE)
    for mutation in ('partial', 'duplicate', 'timestamp', 'date', 'binding', 'gate'):
        broken = copy.deepcopy(data)
        case = next(iter(broken['cases'].values()))
        if mutation == 'partial':
            case['lines'].pop(-2)
        elif mutation == 'duplicate':
            case['lines'][-2] = case['lines'][-3]
        elif mutation == 'timestamp':
            case['start'] = case['end']
        elif mutation == 'date':
            case['start'] = '2025-01-01T00:00:00+00:00'
        elif mutation == 'binding':
            case['freeze'] = audit.MODEL
        elif mutation == 'gate':
            case['lines'][6] = case['lines'][6][:-2] + 'aa'
            assert case['lines'][6] != next(iter(data['cases'].values()))['lines'][6]
        case['transcript_sha256'] = sha(encode(case['lines']))
        with pytest.raises(ValueError):
            device.validate(broken, 'measure', audit.FROZEN, audit.GATE)


def test_ratios_before_median_and_two_mirrors():
    blocks = [[[9., 11.], [15., 15.]]] * 6 + [[[42., 58.], [40., 60.]]] * 4
    summary = audit.floor_and_delta(blocks, [.2, 1.3] * 20)
    assert summary['floor'] == 20 and summary['observed'] == 50
    assert summary['mirror_null_pct'] == [20, 0] and summary['host_at_least_event'] == 20
    for broken in (blocks[:-1], blocks + [blocks[0]], [[[1], [2., 3.]]] + blocks[1:]):
        with pytest.raises(ValueError):
            audit.floor_and_delta(broken, [.1] * 40)


def test_switched_join_and_refusal():
    frame, forecasts, controls, _ = audit.archive(False)
    for index in (0, next(index for index, case in enumerate(frame['rows']) if case['refusal'])):
        for key in ('uid', 'edit', 'source_index', 'traffic'):
            forecast = copy.deepcopy(forecasts[index])
            if key == 'traffic':
                forecast['delta_pct'][key] = 33.33333
            else:
                forecast[key] = 'different'
            with pytest.raises(ValueError):
                audit.verify_price(frame['rows'][index], forecast, controls[index])
    assert sum(row['delta_pct']['stock'] is not None for row in forecasts) == 229
    assert sum(row['delta_pct']['all'] is not None for row in forecasts) == 228


def test_support_is_not_finiteness():
    row = dict(arch='gfx942', grid_match=False, prices={'traffic': 5., 'all': 4., 'stock': 0.}, flags=[])
    assert audit.support(row, 'traffic') == 'unsupported.schedule'
    assert audit.support(row, 'all') == 'priced_grid_proxy'
    assert audit.support(dict(row, grid_match=True), 'stock') == 'projected_tie'
    assert audit.support(dict(row, arch='gfx950'), 'all') == 'unsupported.off_mode'
    assert audit.support(dict(row, flags=['kring_work_unpriced']), 'all') == 'unsupported.coordinate'
    assert audit.support(dict(row, flags=['unverified_local_auto_gsu']), 'all') == 'unsupported.auto_gsu'


def test_blind_graph_receipt():
    frame, forecasts, controls, _ = audit.archive(True)
    assert len(frame['rows']) == len(forecasts) == len(controls) == 9
    assert all(row['delta_pct'] == 0 for row in controls)
    assert sum(row['delta_pct']['traffic'] != 0 for row in forecasts) == 2
    forecast = copy.deepcopy(forecasts[0])
    forecast['delta_pct']['p3_structure'] += 1.
    with pytest.raises(ValueError):
        audit.verify_price(frame['rows'][0], forecast, controls[0])
