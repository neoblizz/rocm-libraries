"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_swizzle.py."""

from copy import deepcopy

import pytest

from graph_origami.evidence import parse, sha
from xcov11 import capacity, census, proof, wire
from xcov11.inventory import dense_grid
from xcov11.swizzle import offset


@pytest.mark.parametrize('dtype,mi_k,mi_k_vector,width', [('f16', 16, 4, 2), ('bf16', 16, 4, 2), ('fp8', 32, 8, 1)])
def test_matches_client_nested_swizzle(dtype, mi_k, mi_k_vector, width):
    """Reference loop: clients/common/include/testing_matmul.hpp:swizzle_tensor, ld=K, colMaj=false."""
    pack_k = 16 // mi_k_vector // width
    vector = mi_k_vector * pack_k
    extent, depth = 48, 5 * mi_k * pack_k
    address = 0
    for tile_block in range(extent // 16):
        for outer in range(depth // (mi_k * pack_k)):
            for group in range(mi_k // mi_k_vector):
                for lane in range(16):
                    for component in range(vector):
                        tile = 16 * tile_block + lane
                        inner = (outer * (mi_k // mi_k_vector) + group) * vector + component
                        assert offset(dtype, extent, depth, tile, inner) == address
                        address += 1
    assert address == extent * depth
    for size, inner in [(extent, depth - 1), (extent - 1, depth)]:
        with pytest.raises(ValueError):
            offset(dtype, size, inner, 0, 0)


def test_grid_projection_requires_dense_tn_strides_in_d_c_a_b_order():
    header = b'IndexOrder: [2, 3, 0, 1]\nExactLogic:\n'
    short = header + b'- - [1, 127, 1, 127]\n  - [0, 0.0]'
    full = short.replace(b'127]', b'127, 1, 1, 127, 127]')
    assert dense_grid(full) == dense_grid(short) == short
    for wrong in [b'127, 127, 1, 1', b'2, 1, 127, 127', b'1, 1, 127']:
        with pytest.raises(ValueError, match='non-dense'):
            dense_grid(full.replace(b'1, 1, 127, 127]', wrong + b']'))
    with pytest.raises(ValueError, match='projection'):
        dense_grid(full.replace(b'2, 3', b'3, 2'))


def test_each_exposed_packed_word_and_the_operand_side_are_bound():
    frame = parse((census.OUT / 'x3sa-plan.json').read_bytes())
    text = (census.OUT / 'x3sa-packets.tsv').read_text()
    packets = wire.bind(frame, text)
    assert {row['bias'] for row in frame['rows']} == {0, 1}
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        for changed in (dict(swizzle='B'), dict(scale_ab='Vector'), dict(bias=1 - row['bias']), dict(code='other')):
            with pytest.raises(ValueError):
                wire.identity(dict(row, **changed), kernel)
        for arm, item in packets[row['id']].items():
            main, = item['launches']
            for index in range(len(main['raw'])):
                corrupted = deepcopy(main)
                corrupted['raw'][index] ^= 1
                with pytest.raises(ValueError, match='TN main'):
                    wire.validate(row, kernel, arm, item, corrupted, None)


@pytest.mark.parametrize('field', ['uid', 'symbol', 'body', 'code', 'problem'])
def test_exposed_proofs_cannot_hit_open_panel(field):
    row = parse((census.OUT / 'x3sa-plan.json').read_bytes())['rows'][0]
    other = parse((census.OUT / 'x3fa-plan.json').read_bytes())['rows'][0]
    proof.no_hits([row], [other])
    with pytest.raises(ValueError, match=field):
        proof.no_hits([row], [other | {field: row[field]}])


def test_empty_and_unwitnessed_tables_are_distinct():
    empty = dict(keys=5, schedule_keys=5, eligible=0, eligible_codes=0, eligible_by_ga={},
                 by_first_reason=dict(swizzle_padding=4, exact_pattern_or_split_depth=1), specimens={})
    wide = dict(keys=5, schedule_keys=5, eligible=5, eligible_codes=2, eligible_by_ga=dict(GA2=5),
                by_first_reason=dict(eligible=5), specimens={})
    tables = dict(empty=empty, wide=wide, ready=dict(wide, specimens=dict(test='GA2')))
    report = dict(schema='xcov11/supply/1', source=sha((census.OUT / 'source.json').read_bytes()), tables=tables)
    assert capacity.check(report, set(tables)) == dict(empty='no_legal_split', wide='no_bounded_specimen')
    with pytest.raises(ValueError, match='incomplete'):
        capacity.check(report, {'ready'})
    empty['specimens'] = dict(forged='GA2')
    with pytest.raises(ValueError, match='supply'):
        capacity.check(report, set(tables))
