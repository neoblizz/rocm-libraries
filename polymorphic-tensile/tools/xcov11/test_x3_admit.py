"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_x3_admit.py."""

from copy import deepcopy

import pytest

from graph_origami.evidence import parse, sha
from perfwave9.panel import compact, uid_number
from xcov11 import admit, census, forecast, price


def test_unpadded_alias_then_symbol_then_unpadded_alias():
    blocked = {axis: set() for axis in admit.FIELDS}
    blocked['body'].add('old')
    mapping = {'old': 'one', 'short': 'one', 'another': 'two', 'long': 'two', 'fresh': 'three'}
    kernels = [dict(release='X', macro='shape', abi=dict(body=body),
                    recipe=dict(index=index, uid='0u' + str(index), symbol_sha256=symbol))
               for index, (body, symbol) in enumerate([('short', 'join'), ('another', 'join'), ('long', 'last'),
                                                        ('fresh', 'other')], start=1)]
    assert admit.close(kernels, blocked, mapping) == {'one', 'two'}
    assert blocked['body'] == set(mapping) - {'fresh'} and blocked['symbol'] == {'join', 'last'}
    assert blocked['uid'] == {str(uid_number('0u' + str(index))) for index in range(1, 4)}
    with pytest.raises(ValueError, match='missing code'):
        admit.close(kernels, blocked, {})


def test_partial_or_mixed_blind_windows_cannot_admit_l8():
    gate = parse((census.OUT / 'x3fa-gate.json').read_bytes())
    with pytest.raises(ValueError, match='window'):
        admit.blind_device('L8', gate)
    run = gate['run']
    run['chunks'] = [deepcopy(run), deepcopy(run)]
    gate['batches'] = {'part0/gpu4': {}, 'part1/gpu5': {}}
    admit.blind_device('L8', gate)
    for key, value in [('codes', [0, 1]), ('jobs_sha256', 'other'), ('commit', 'other')]:
        altered = deepcopy(gate)
        altered['run']['chunks'][1][key] = value
        with pytest.raises(ValueError, match='window'):
            admit.blind_device('L8', altered)
    run['chunks'][0]['after']['power_cap_w'][0] = 500
    with pytest.raises(ValueError, match='device metadata'):
        admit.blind_device('L8', gate)


def test_registered_price_definition_and_bootstrap_are_not_free_controls():
    frame = parse((census.OUT / 'x3fa-plan.json').read_bytes())
    frame.update(cover_revision=admit.FLOAT, cohort='L8', extension='x3f', abi='abi3f', edit=price.EDIT,
                 forecasts={'codex-xcov11': 'all'}, seed=9421108, primary=dict(seed=11008, draws=10000, GA3=['Fp', 'zero']),
                 prerequisite=dict(price_definition=admit.FLOAT, price_sha256=sha((forecast.TOOLS / 'price.py').read_bytes())),
                 limit=2000)
    for row in frame['rows']:
        row.update(noise_cell=admit.category(row), id='pw11-' + sha(compact([
            frame['seed'], row['uid'], row['problem']]))[:16])
    frame['replicate'] = admit.prior.replicas(frame['rows'], 'L8')
    admit.contract(frame, 'L8')
    for changed in [dict(primary=dict(frame['primary'], seed=11009)), dict(prerequisite={}), dict(calibration={}),
                    dict(seed=9421109), dict(abi='abi1'), dict(replicate=[])]:
        with pytest.raises(ValueError):
            admit.contract(dict(frame, **changed), 'L8')


def test_static_parallel_post_has_no_inline_prefetch_method():
    frame = parse((census.OUT / 'x3fa-plan.json').read_bytes())
    packets = admit.wire.bind(frame, (census.OUT / 'x3fa-packets.tsv').read_text())
    parallel = next(row for row in frame['rows'] if row['ga'] == 2)
    inline = next(row for row in frame['rows'] if row['ga'] == 3)
    uid = parallel['uid']
    frame['kernels'][uid]['mbsk'] = 0
    original = deepcopy(frame)
    model, modes = forecast.service_inputs(frame, packets)
    assert frame == original and modes['GA2/0->-1'] >= 1 and modes['GA3/0->0'] == 1
    assert model['kernels'][uid] == dict(frame['kernels'][uid], mbsk=-1)
    assert model['kernels'][inline['uid']] == frame['kernels'][inline['uid']]
    for row, value in [(parallel, 1), (inline, -1)]:
        changed = deepcopy(frame)
        changed['kernels'][row['uid']]['mbsk'] = value
        with pytest.raises(ValueError, match='prefetch'):
            forecast.service_inputs(changed, packets)
    next(item for item in packets[parallel['id']].values() if item['gsu'] > 1)['launches'].pop()
    with pytest.raises(ValueError, match='reduction ABI'):
        forecast.service_inputs(frame, packets)


def test_packet_assignment_endpoint_ratios_and_pressure_scope():
    rows = parse((census.OUT / 'x3fa-plan.json').read_bytes())['rows'][:2]
    identity = ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts')
    cycles = dict(S=[4, 4, 5, 6], T=[8, 8, 10, 12])
    forecast_rows = {row['id']: dict({key: row[key] for key in identity}, cycles=cycles, packets_sha256=row['symbol'],
                                      comparisons={price.EDIT: dict(edit='ST')},
                                      delta_pct={price.EDIT: dict(edit=price.typed.deltas(cycles))}) for row in rows}
    binding = sha(compact({row['id']: row['symbol'] for row in rows}))
    forecast.validate(dict(rows=rows), forecast_rows, binding)
    swapped = sha(compact({row['id']: other['symbol'] for row, other in zip(rows, reversed(rows), strict=True)}))
    with pytest.raises(ValueError, match='binding'):
        forecast.validate(dict(rows=rows), forecast_rows, swapped)
    altered = deepcopy(forecast_rows)
    item = altered[rows[0]['id']]
    item['cycles']['T'][1] = 9
    with pytest.raises(ValueError, match='ratios'):
        forecast.validate(dict(rows=rows), altered, binding)
    for row in altered.values():
        row['delta_pct'][price.EDIT]['edit'] = price.typed.deltas(row['cycles'])
    with pytest.raises(ValueError, match='Fp must equal F0'):
        forecast.validate(dict(rows=rows), altered, binding)
