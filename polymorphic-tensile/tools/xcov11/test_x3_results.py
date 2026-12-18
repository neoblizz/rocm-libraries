"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_x3_results.py (synthetic only)."""

from copy import deepcopy

import pytest

from xcov11 import price, results


def test_null_fallback_is_not_an_inline_service_indicator():
    held = dict(rows={str(case): dict(ga=mode, native_fallback=reason) for case, (mode, reason) in enumerate(
        [(2, None), (3, None), (2, 'different_helper'), (2, 'outside_profile')])},
        fallback=dict(inline=2, different_helper=1, outside_profile=1))
    assert results.services(held) == dict(inline=1, profiled_post=1, different_helper=1, outside_profile=1)
    held['fallback']['inline'] = 1
    with pytest.raises(ValueError, match='service counts'):
        results.services(held)
    held['rows']['2']['ga'] = 3
    with pytest.raises(ValueError, match='unknown reduction'):
        results.services(held)


def test_repeats_cannot_replace_first_passes_or_switch_gpus():
    frame = dict(rows=[dict(id=case, logic_file='table') for case in ('aa', 'bb')], replicate=['aa', 'bb'])
    trace = {}
    for key, cost in [('rows', 1.3), ('replicates', 1.4)]:
        samples = [[1., cost, cost, 1., cost, 1., 1., cost] * 4, [1.] * 32]
        trace[key] = {case: dict(gpu=0, failed=False, pairs={'ST': samples}) for case in frame['replicate']}
    first, repeat = (results.score.measure(data['aa']['pairs']['ST']) for data in trace.values())
    drifts = results.score.uid_drifts(dict(case=case, dp_pct=first['observed'], repeat_pct=repeat['observed'])
                                      for case in frame['replicate'])
    labels = [dict(case=case, first=first, repeat=repeat, logic_file='table', gpu=0, pair='ST', observed=first['observed'],
                   drift_log=drifts[case], **results.score.resolve(case, first, repeat, drifts)) for case in frame['replicate']]
    results.acquisitions(frame, trace, labels)
    for override in [dict(observed=repeat['observed']), dict(repeat=None), dict(floor_pp=-1)]:
        with pytest.raises(ValueError):
            results.acquisitions(frame, trace, [dict(labels[0], **override), labels[1]])
    trace['replicates']['aa']['gpu'] = 1
    with pytest.raises(ValueError, match='GPU'):
        results.acquisitions(frame, trace, labels)


def test_zero_supply_is_explicit_and_cannot_be_filled_by_a_repeat():
    seed = 11009
    held = dict(cohort='L9', primary=dict(GA3=['Fp', 'zero'], seed=seed, draws=10000), methods=price.METHODS)
    prices = dict(zip(price.METHODS, [2., 2., 3., 3., 0.], strict=True))
    rows = [dict(case=str(index), observed=index + 1., predicted_pct=prices, natural=1, floor_pp=.5, resolved=True)
            for index in range(3)]
    empty = dict(n=0, reason='untested: no supply')
    cells = {cell: empty for cell in ('GA2/g1', 'GA2/g>1', 'GA3/g>1')}
    paired = results.score.paired(rows, price.METHODS, seed, [('Fp', 'zero')])
    cells['GA3/g1'] = dict(results.score.describe(rows, price.METHODS, eligible=True), comparisons=paired)
    summary = dict(bodies=3, cells=cells, seed=seed, draws=10000,
                   primary=dict(GA3=results.score.contrast_test(rows, 'Fp', 'zero', seed, comparisons=paired)),
                   summaries=dict(GA2=empty, GA3=dict(results.score.describe(rows, price.METHODS), comparisons=paired)))
    replay = results.compare({'GA3': rows}, held, summary)
    assert replay['GA2']['cells']['GA2/g1'] == replay['GA3']['cells']['GA3/g>1'] == empty
    changed = deepcopy(summary)
    changed['cells']['GA3/g>1'] = dict(n=1)
    with pytest.raises(ValueError, match='empty cell'):
        results.compare({'GA3': rows}, held, changed)
    del changed['cells']['GA3/g>1']
    with pytest.raises(ValueError, match='missing mode'):
        results.compare({'GA3': rows}, held, changed)
    with pytest.raises(ValueError, match='missing mode'):
        results.compare({'GA3': rows + rows[:1]}, held, summary)
