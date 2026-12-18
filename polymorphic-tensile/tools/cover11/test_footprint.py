"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_footprint.py."""

import pytest

from cover11 import footprint


def test_selected_counts_texts_not_exact_key_weights():
    cell = 'small/large/longK'
    row = dict(logic_file='source', macro_class='small', size_class='large/longK', stratum=cell,
               noise_cell='GA3/g1', body='one')
    band = cell + '/GA3/g1'
    file = dict(solutions=4, keys=53, by_stratum={cell: dict(eligible=51, exposed=2)}, eligible={band: 51},
                selected={band: 1}, dtype='fp8/fp8/f32', layout='NN')
    screen = dict(files={'source': file}, selected=1, selected_files=1, selected_cells=1, eligible_cells=1,
                  directions={'GA3/g1': 1}, reasons=dict(eligible=51, exposed=2))
    result = footprint.summarize([row], screen)
    assert result['totals']['exact_keys'] == 53
    assert result['strata']['size']['large/longK'] == dict(eligible=51, selected=1)
    with pytest.raises(ValueError, match='unique body'):
        footprint.summarize([row, row], dict(screen, selected=2))
    with pytest.raises(ValueError, match='outside supply'):
        footprint.summarize([dict(row, noise_cell='GA3/g>1')], screen)
