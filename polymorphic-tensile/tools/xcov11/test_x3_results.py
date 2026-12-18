"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_x3_results.py (synthetic only)."""

from copy import deepcopy

import pytest

from xcov11 import price, results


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
