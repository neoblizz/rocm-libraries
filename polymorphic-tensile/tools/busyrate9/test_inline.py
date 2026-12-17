"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/busyrate9/test_inline.py. CPU only."""

from statistics import median

import pytest

from busyrate9 import inline, inline_context, inline_replay, p20_bills, p20_replay
from graph_origami.evidence import parse, sha


def test_inline_split_bill_and_out_of_domain():
    shape = dict(tiles=305, mt0=64, mt1=96, width=256, rows=64, cols=96 * 305, out='f32')
    fixed = inline.price(shape, 2, True)
    elected = inline.price(shape, 2, False)
    assert fixed['sync'] == 2 * 2135 / 2100
    assert fixed['read'] == elected['read'] / 2 == fixed['store']
    assert fixed['full_minus_writers'] == pytest.approx(fixed['sync'] + fixed['read'])
    assert fixed['full_minus_elect'] == pytest.approx(fixed['read'] + fixed['store'])
    assert elected['full_minus_writers'] == pytest.approx(elected['sync'] + elected['full_minus_elect'])
    for variant in ((1, False), (3, False), (4, True)):
        with pytest.raises(ValueError, match='unsupported inline'):
            inline.price(shape, *variant)


def test_inline_mirrors_preserve_signed_gaps_and_block_pairing():
    events = []
    for block, delta in enumerate([5, 6, 7, 8, 2, 1, 1]):
        base = 10 * (block + 1)
        slots = ('WEFFEW', 'FEWWEF')[block % 2]
        for position, name in enumerate(slots):
            events.append(base + {'W': 0, 'E': -1, 'F': delta}[name] + (1 if position < 3 else -1))
    result = inline_replay.mirrored(events)
    assert result['FW'] == 5 and result['F'] - result['W'] == 8
    assert result['EW'] == -1 and result['FE'] == 6 and result['floor'] == 2
    for bad in (events[:-1], [*events[:-1], float('nan')]):
        with pytest.raises(ValueError, match='event series'):
            inline_replay.mirrored(bad)


def test_clock_rejection_requires_invalid_intervals_and_respects_limit():
    shape = dict(index=3, tiles=3)
    row = dict(variant='fixed2', retries=[])
    valid = 'CLOCK 3 2 1 2 0 0 1 5 300 100 50 400 60 40 80 100 20 1 0 0'
    with pytest.raises(ValueError, match='valid slot'):
        inline_replay.rejection(valid, shape, row)
    wrapped = valid.replace(' 400 ', ' 18446744073512557055 ')
    for attempt in range(2):
        line = wrapped.replace(' 2 0 0 1 5', f' 2 0 {attempt} 1 5')
        row['retries'].append(inline_replay.rejection(line, shape, row))
    with pytest.raises(ValueError, match='bad clock rejection'):
        inline_replay.rejection(wrapped.replace(' 2 0 0 1 5', ' 2 0 2 1 5'), shape, row)


def test_published_inline_calibration_is_not_a_price():
    report = parse(inline_replay.EDIT.read_bytes())
    raw = inline_replay.EVENTS.read_bytes()
    rows = list(map(parse, raw.splitlines()))
    assert report['calibration_only'] and not report['enable']
    assert report['events_sha256'] == sha(raw) and len(rows) == report['cases'] == 3532
    assert inline_replay.diagnostics(rows) == report['diagnostics']
    for name, result in report['measured_delta'].items():
        arm = [row for row in rows if row['variant'] == name]
        assert len(arm) == 883 and len({row['case'] for row in arm}) == 883
        assert result['FW']['measured_us'] == median(row['us']['FW'] for row in arm)
        assert result['FW']['predicted_us'] == median(row['predicted_us'] for row in arm)


def test_split_residual_reverses_both_ratios_not_percentages():
    identity = dict(case='case', panel='C', uid='body')
    add = dict(**identity, counts=[1, 2], observed=100., prices={'F1': 25.}, median_us=[10., 20.], host_at_least_event=0)
    remove = dict(add, counts=[2, 1], observed=-50., prices={'F1': -20.}, median_us=[20., 10.])
    for arm, pair in [('T', add), ('S', remove)]:
        shape = dict(**identity, split=2, split_arm=arm)
        result = inline_context.orient(shape, pair)
        assert result['split_us'] == 20. and result['excess'] == 10.
        assert result['missing'] == {'F1': 7.5}
        with pytest.raises(ValueError, match='different packet'):
            inline_context.orient(shape, dict(pair, counts=[1, 3]))
    with pytest.raises(ValueError, match='ratio'):
        inline_context.ratio(-100., 'S')


def test_exposed_comparison_has_no_odd_split_interpolation_or_repricing():
    report = parse(inline_context.REPORT.read_bytes())
    assert report['calibration_only'] and not report['enable']
    result = report['measured_delta']
    assert report['cut_sha256'] == sha(inline_context.CUT.read_bytes())
    assert result['matched'] == 668 and sum(result['excluded'].values()) == 215
    for name, panel in result['panels'].items():
        assert set(panel['paths']) == set(inline_context.VARIANT.values())
        assert set(panel['matched']['methods']) == ({'ext', 'F0', 'F1', 'F2'} if name == 'C' else {'ext'})
        assert sum(cell['n'] for cell in panel['paths'].values()) == panel['matched']['n']


def test_anchor_reversal_precedes_median_of_raw_blocks():
    events = []
    for block, ratio in enumerate([1., 2., 3., 4., 8., 9., 10., 11.]):
        for slot in range(4):
            edited = (slot in (1, 2)) != bool(block % 2)
            events.append(ratio if edited else 1.)
    samples = (events, [.5] * 32)
    direct = p20_replay.measure(samples)
    reverse = p20_replay.measure(samples, reverse=True)
    assert direct['observed'] == 500.
    assert reverse['observed'] == 100. * ((1 / 4 + 1 / 8) / 2 - 1)
    assert reverse['median_us'] == direct['median_us'][::-1]
    assert reverse['observed'] != 100. * (1 / 6 - 1)
    with pytest.raises(ValueError, match='bad slots'):
        p20_replay.measure((events[:-1], samples[1]))


def test_implied_missing_growth_sums_floors_without_rescaling():
    before = dict(H=5., F2=8., gemm_floor=3., instrument_floor=1.)
    after = dict(H=9., F2=5., gemm_floor=2., instrument_floor=2.)
    delta = p20_replay.difference(before, after)
    assert delta == dict(H=4., F2=-3., gemm_floor=5., instrument_floor=3.)
    assert p20_replay.contrast([delta], 'H', 'F2')['resolved_both'] == 0
    bill = dict(cycles={'1': [10, 20, 30], 'S': [14, 30, 60]},
                comparisons={'4': dict(anchor='1', split='S', handoff=1, full=2, floor=.5)})
    result = p20_replay.levels(bill, {'4': dict(median_us=[10., 34.], observed=200., floor=5.)})['4']
    assert result['raw'] == 20. and result['gemm_floor'] == .5
    assert result['F2'] == 10. and result['F1'] == 15.


def test_p20_is_paired_posthoc_evidence_not_an_enable_rule():
    report = parse(p20_replay.REPORT.read_bytes())
    estimates = {row['case']: row for row in map(parse, p20_bills.BILLS.read_bytes().splitlines())}
    observations = {row['case']: row for row in map(parse, p20_replay.OUTCOMES.read_bytes().splitlines())}
    assert report['calibration_only'] and not report['enable'] and 'post hoc' in report['status']
    assert p20_replay.diagnostics(estimates, observations) == report['measured_delta']
    main = report['measured_delta']['all']['4to8']
    assert main['n'] == 528 and main['positive']['F2'] == 504
    assert main['comparisons']['H']['F2']['positive_within_factor_two'] == 277
    assert main['comparisons']['H']['F0']['spearman'] < 0
