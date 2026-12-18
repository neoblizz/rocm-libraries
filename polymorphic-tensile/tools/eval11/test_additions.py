"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_additions.py"""

import pytest

from eval11 import additions, registry


def test_base_scale_counts_one_storage_read_and_one_write_and_batch():
    cell = dict(M=64, N=64, K=64, batch=3, dtype='f16', dtypeB='bf16')
    assert additions.proxy(cell, 'f32') == pytest.approx(3 * 8 * 64**2 / 5.3e6)
    cell.update(M=4096, N=4096, K=4096)
    assert additions.proxy(cell, 'f16') == pytest.approx(3 * 2 * 4096**3 / 1.3074e9)


def test_matching_uses_augmenting_path_and_prefers_scarce_cell():
    def edge(body, problem, stratum, rank):
        return dict(body=body, problem=problem, stratum=stratum, id=f'case{rank:04x}', panel_stratum='A')

    options = [edge('first', 'shared', 'common', 0xffff), edge('first', 'other', 'common', 2),
               edge('last', 'shared', 'common', 3), edge('free', 'third', 'scarce', 1),
               edge('free', 'fourth', 'common', 0xffff)]
    result = additions.match(options)
    assert result == additions.match(list(reversed(options)))
    assert {row['problem'] for row in result} == {'shared', 'other', 'third'}
    assert len({row['body'] for row in result}) == 3


def test_batch_never_changes_the_single_draw_or_reuses_an_alias():
    def edge(number):
        return dict(id=f'case{number:04x}', stratum='one', uid=f'0u{number}', symbol=str(number),
                    problem=f'problem{number}', body=f'body{number}', macro='macro')

    primary = edge(1)
    batch = [edge(2)] + [dict(edge(index + 3), **{key: primary[key]})
                         for index, key in enumerate(registry.IDENTITY)]
    rows, remaining = additions.sequential([primary], batch)
    assert remaining == [edge(2)] and rows == [primary, edge(2)]


def test_replica_coverage_is_deterministic_and_preserves_small_strata():
    rows = [dict(uid=f'0u{index}', id=f'case{index}', noise_cell='a' if index < 7 else 'b') for index in range(34)]
    repeats = registry.replicas(rows, 'A')
    assert repeats == registry.replicas(rows[::-1], 'A')
    assert len(repeats) == 5
    assert sum(row['id'] in repeats for row in rows[:7]) == 2


def test_strata_account_for_padded_allocation_and_grid_increment():
    row = dict(ga=2, id='base', problem='shape', uid='0u5', out='f16', tiles=128,
               cell=dict(dtype='f16', dtypeB='f16', M=2040, N=256, K=512, MT0=64, MT1=64, batch=1))
    kernel = dict(recipe=dict(size=dict(CUOccupancy=1)))
    result = additions.stratify(row, kernel, 'test')
    assert not result['extra_cohort'] and result['workspace_bytes'] == 4 << 20
    assert result['stratum'] == 'GA2/single/t0/w1'
    row['tiles'] = 256
    row['cell']['batch'] = 2
    result = additions.stratify(row, kernel, 'test')
    assert result['extra_cohort'] and result['stratum'] == 'GA2/batch/t0/w1'
