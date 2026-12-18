"""Usage: tools/model12/cpu.sh test -k work (synthetic identities, no timings)."""

from itertools import product
from math import inf

import pytest

from model12 import work, work_probe


def table():
    return [dict(parts=count, threads=threads, output_bytes=width, tiles=tiles, words=words,
                 nonterminal=-width * words, terminal=tiles * words + count)
            for count in work_probe.SPLITS for threads, width, tiles, words in product(
                work_probe.THREADS, work_probe.BYTES, work_probe.counts(count), work_probe.WORDS)]


def launch(parts=2, tiles=14, area=1024):
    cell = dict(batch=1, M=area * tiles, N=1, K=8192, dtype='bf8', dtypeB='fp8', MT0=area, MT1=1)
    row = dict(id='case', cell=cell, uid='incumbent', problem='bound', body='body', symbol='main',
               arch='gfx942', ga=3, scale_ab='Scalar', out='bf16', natural=parts, parts=1, tiles=tiles)
    size = dict(globalAccumulation=3, WavefrontSize=64, waveNum=4, macroTile=[area, 1, 1],
                nonTemporalA=0, nonTemporalB=0, hasTemporalHint=False, temporalHintA=0, temporalHintB=0)
    kernel = dict(recipe=dict(arch='gfx942', size=size), static=True, mbsk=0, threads=256,
                  scale_ab='Scalar', out='bf16')
    pair = {}
    for arm, count in [('S', parts), ('T', 1)]:
        main = dict(raw=[1, 49152 + count, 0, count * tiles, area * tiles, 1, 1, 8192], symbol='main',
                    groups=count * tiles, gsu=count, width=256, space=0 if arm == 'T' else tiles * count * area * 4)
        pair[arm] = dict(gsu=count, control=49152 + count, launches=[main])
    return row, kernel, pair


@pytest.mark.parametrize('parts', work_probe.SPLITS)
def test_wave_elections_and_signed_interpolation(parts):
    row, kernel, pair = launch(parts=parts, area=1792)
    shape = work.schedule(row, kernel, pair)
    assert shape['tickets'] == shape['terminal_waves'] == 14 * 4
    assert shape['nonterminal_waves'] == 14 * 4 * (parts - 1)
    assert shape['producer_waves'] == 14 * 4 * (1 if parts == 2 else parts)
    rates = work.WorkService(table()).lookup(shape)
    assert rates['nonterminal'] == pytest.approx(-14)
    assert rates['terminal'] == pytest.approx(14 * 7 + parts)
    assert shape['adds'] == parts - 1


def test_same_native_clock_and_exactly_one_replacement():
    row, kernel, pair = launch()
    shape = work.schedule(row, kernel, pair)
    rates = dict(nonterminal=-20, terminal=120)
    baseline = dict(S=50000, T=60000)
    clocks = dict(S=1.05, T=2.1)
    result = work.replace(shape, baseline, clocks, 1000, rates)
    assert result['work']['replacement'] == pytest.approx(400)
    assert result['cycles']['S'] == {'Fp8': 50000, 'Fp8+W': 49400}
    assert result['cycles']['T'] == {'Fp8': 60000, 'Fp8+W': 60000}
    assert result['work']['Qhat_S'] == pytest.approx((49400 - 9900) * 28 / 2)
    assert result['work']['Qhat_T'] == pytest.approx((60000 - 9900) * 14)
    assert result['sign'] == {'Fp8': 1, 'Fp8+W': 1, 'zero': 0}
    with pytest.raises(ValueError):
        work.replace(shape, baseline, clocks, 0, rates)


@pytest.mark.parametrize('kwargs', [dict(parts=3), dict(tiles=153), dict(area=384), dict(area=513 * 256)])
def test_absent_support_is_not_a_price(kwargs):
    row, kernel, pair = launch(**kwargs)
    frame = dict(abi='abi1', rows=[row], kernels={row['uid']: kernel})
    result = work.calculate(frame, {row['id']: pair}, None, power_cap_w=750, cus=304)['case']
    assert result['abstain'] and result['cycles'] is result['delta_pct'] is result['sign'] is None


def test_bad_count_or_schedule_does_not_become_an_abstention():
    row, kernel, pair = launch()
    pair['S']['launches'][0]['raw'][1] ^= 1
    with pytest.raises(ValueError):
        work.schedule(row, kernel, pair)
    with pytest.raises(ValueError):
        work.schedule(row, dict(kernel, mbsk=1), pair)


def test_invalid_service_table_rejected():
    items = table()
    with pytest.raises(ValueError):
        work.WorkService(items[:-1])
    items[0]['nonterminal'] = inf
    with pytest.raises(ValueError):
        work.WorkService(items)


def test_no_fp8_fallback_without_calibration():
    row, kernel, pair = launch()
    frame = dict(abi='abi1', rows=[row], kernels={row['uid']: kernel})
    with pytest.raises(ValueError, match='no admitted wave-work calibration'):
        work.calculate(frame, {row['id']: pair}, None, power_cap_w=750, cus=304)
