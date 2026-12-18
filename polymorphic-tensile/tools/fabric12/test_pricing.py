"""Usage: tools/fabric12/cpu.sh test -k pricing"""

from copy import deepcopy
from functools import lru_cache

import pytest

from eval10 import panel
from fabric12 import edge, pricing, replay, sign
from graph_origami.evidence import parse, verified


@lru_cache(maxsize=2)
def fixture(group):
    def read(suffix):
        return verified(f'graph/eval11/{group}-{suffix}', sign.BASE)

    frame = parse(read('plan.json'))
    panel.attach_kernels(frame, read('kernels.json'))
    first = next(row for row in frame['rows'] if (row['ga'], row['natural']) == (2, 1))
    packets = [line for line in read('packets.tsv').decode('ascii').splitlines() if line.split()[0] == first['id']]
    return dict(frame, rows=[first], kernels={first['uid']: frame['kernels'][first['uid']]}), packets


def test_only_native_float_can_enter_public_arm():
    frame, packets = fixture('l8')
    _, bound = pricing.bind(frame, '\n'.join(packets))
    assert [len(item['launches']) for item in next(iter(bound.values())).values()] == [1, 2]
    other, packets = fixture('l7')
    with pytest.raises(ValueError, match='fabric ABI'):
        pricing.bind(other, '\n'.join(packets))
    assert len(pricing.bind(other, '\n'.join(packets), exposed='L7')[1]) == 1


@pytest.mark.parametrize('fault', ['main', 'post', 'grid', 'width', 'missing', 'extra', 'kernel', 'edit'])
def test_rejects_nonidentical_packet_or_incumbent(fault):
    frame, packets = deepcopy(fixture('l8'))
    post = '0' if fault == 'main' else '1'
    index = next(pos for pos, line in enumerate(packets) if line.split()[1] == 'T' and line.split()[4] == post)
    fields = packets[index].split()
    if fault in ('main', 'post'):
        payload = bytearray.fromhex(fields[-1])
        payload[4 if fault == 'main' else 25 * 4] ^= 1
        fields[-1] = payload.hex()
    if fault in ('grid', 'width'):
        field = 6 if fault == 'grid' else 7
        fields[field] = str(int(fields[field]) + 1)
    packets[index] = ' '.join(fields)
    if fault == 'missing':
        packets.pop(index)
    if fault == 'extra':
        packets.append(packets[index])
    if fault == 'kernel':
        frame['rows'][0]['body'] = '0' * 64
    if fault == 'edit':
        frame['edit'] = 'unprotected'
    with pytest.raises(ValueError):
        pricing.bind(frame, '\n'.join(packets))


def test_p1_scope_is_mandatory_before_pricing():
    frame, packets = fixture('l8')
    frame, bound = pricing.bind(frame, '\n'.join(packets))
    for cap, cus in [(749, 304), (750, 303)]:
        with pytest.raises(ValueError, match='P1 GA2'):
            pricing.prices(frame, bound, {}, power_cap_w=cap, cus=cus)


def test_replay_requires_all_five_released_methods_and_extra_p1_f1():
    prior = {key: 0. for key in replay.RELEASED}
    result = dict(cycles={'S': {'F1': 1.}, 'T': {'F1': 2.}},
                  delta_pct={**prior, 'F1': 100., edge.METHOD: 5.})
    replay.exact(result, prior)
    for key in [*prior, 'F1']:
        changed = deepcopy(result)
        changed['delta_pct'][key] += .01
        with pytest.raises(ValueError, match='comparator drift'):
            replay.exact(changed, prior)


def test_replacement_removes_native_post_and_counts_increment_once():
    direct = dict(epilogue=1200., post=0.)
    split = dict(epilogue=1600., post=4500., fp=30_000.)
    active = dict(epilogue=1600., old=4500., new=8000., store_floor=200., total=33_700.)
    result = pricing.debit(direct, split, active, None)
    assert result == dict(direct_epilogue=1200., split_epilogue=1600., incremental_store=200., active_post=8000.)
    for key in ('old', 'new', 'total', 'store_floor', 'epilogue'):
        with pytest.raises(ValueError, match='post replacement'):
            pricing.debit(direct, split, dict(active, **{key: active[key] + 1}), None)
    with pytest.raises(ValueError, match='fallback'):
        pricing.debit(direct, split, active, 'outside_profile')


def test_unprofiled_is_one_native_post_without_extra_store():
    direct = dict(epilogue=1200., post=0.)
    split = dict(epilogue=1600., post=4500., fp=30_000.)
    result = pricing.debit(direct, split, dict(total=30_000.), 'unprofiled_output')
    assert result == dict(direct_epilogue=1200., split_epilogue=1600., incremental_store=0., active_post=4500.)
    with pytest.raises(ValueError, match='native post'):
        pricing.debit(direct, dict(split, post=0.), dict(total=30_000.), 'unprofiled_output')


@pytest.mark.parametrize('gap', [0., 2500.])
def test_experimental_arm_leaves_default_refill_and_ladder_alone(gap):
    cycles = {key: {'F0': 25_000., 'F2': 20_000., edge.BASELINE: total}
              for key, total in [('S', 20_000.), ('T', 22_500.)]}
    original = dict(default=edge.BASELINE, predicted_delta=12.5, cycles=cycles,
                    delta_pct={'F0': 0., 'F2': 0., edge.BASELINE: 12.5, 'zero': 0.})
    result = pricing.extend(deepcopy(original), dict(gap=gap, refill=2500.))
    assert result['cycles']['S'].pop(edge.METHOD) == 20_000.
    assert result['cycles']['T'].pop(edge.METHOD) == 22_500. + gap
    assert result['delta_pct'].pop(edge.METHOD) == 12.5 + gap / 200
    assert result.pop('fabric')['delta_cycles'] == 2500. + gap
    assert result == original
