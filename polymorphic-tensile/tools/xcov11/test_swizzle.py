"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_swizzle.py."""

import pytest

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
