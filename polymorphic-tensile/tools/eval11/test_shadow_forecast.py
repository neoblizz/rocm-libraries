"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_shadow_forecast.py"""

from types import SimpleNamespace

import pytest

from eval11 import shadow_forecast as forecast, shadow_raw as raw
from gfx1201_9.predict import transition
from graph_origami.evidence import encode, sha


@pytest.fixture
def sample():
    wire = SimpleNamespace(LABELS='NBGHJU', TRAVERSAL=dict(N=8, B=1, G=8, H=24, J=1, U=8),
                           PAIRS=['B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N'])
    case = dict(id='case', uid=8, index=99, code='text')
    job = dict(id='case', image='shadow')
    arms = {}
    for tag, price in zip(wire.LABELS, [10, 6, 10, 8, 6, 10], strict=True):
        arms[tag] = dict(traversal=wire.TRAVERSAL[tag], positive=price != 6, order=8 if price == 10 else 1,
                         valu_slots=33 if price != 6 else 0, cycles=dict.fromkeys(forecast.METHODS[1:], price))
    contrasts = {pair: transition(arms, pair, forecast.METHODS[1:]) for pair in wire.PAIRS}
    for item in contrasts.values():
        item['delta_cycles']['zero'] = 0
    row = dict(case, image=job['image'], command_sha256=sha(encode(job)), arms=arms, contrasts=contrasts)
    return case, job, row, wire


@pytest.mark.parametrize('field', ['delta_cycles', 'log_ratio'])
def test_w_checks_every_transmitted_endpoint_difference(sample, field):
    projected = forecast.projection(*sample)
    assert len(projected) == 7 and projected['B/N'] == projected['J/G']
    sample[2]['contrasts']['J/H'][field]['issue'] += .0001
    with pytest.raises(ValueError, match='contrast'):
        forecast.projection(*sample)


@pytest.mark.parametrize('change', [dict(positive=False), dict(order=8), dict(traversal=1), dict(valu_slots=0)])
def test_w_separates_guarded_work_from_tile_order(sample, change):
    sample[2]['arms']['H'].update(change)
    with pytest.raises(ValueError, match='traversal'):
        forecast.projection(*sample)


def test_w_requires_a_frozen_forecast_without_waiting_for_a_timing_release(tmp_path, monkeypatch):
    monkeypatch.setattr(forecast, 'FILE', tmp_path / 'w-forecast.json')
    with pytest.raises(ValueError, match='open peer on W'):
        forecast.witness()


def test_w_four_contiguous_slices_per_pass_with_full_barrier():
    cases = list(range(96))
    schedule = list(raw.schedule('timed', cases))
    assert [entry[1][-2] for entry in schedule] == ['first'] * 4 + ['repeat'] * 4
    assert [entry[2] for entry in schedule] == [0, 24, 48, 72] * 2
    assert len(list(raw.schedule('gate', cases))) == 4
    for invalid in (cases[:-1], cases[:-1] + [cases[0]]):
        with pytest.raises(ValueError, match='order or size'):
            list(raw.schedule('timed', invalid))


def test_w_d25d_changes_only_the_admitted_generic_name():
    card = dict(runtime=70125424, driver=70125424, product='AMD Radeon RX 9070 XT', reported_product='AMD Radeon Graphics')
    binding = dict(max_mhz=2400, devices={'0': card})
    header = b'DEVICE gfx1201 32 70125424 70125424 2400000 AMD Radeon Graphics\n'
    tail = b'PICK unchanged\nAMD Radeon Graphics\nEND\n'
    assert raw.adapt(header + tail, binding) == header.replace(b'Graphics', b'RX 9070 XT') + tail
    for bad in (header.replace(b'Graphics', b'RX 9070'), header.replace(b'2400000', b'2500000'), header[:-1]):
        with pytest.raises(ValueError, match='device drift'):
            raw.adapt(bad + tail, binding)
