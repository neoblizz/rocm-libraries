# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check a zero-shot request at parse, job submission and the frozen job record."""

import re

import pytest
from kintsugi.advisor import spec
from kintsugi.mcp import tools

from .advisor_cases import HIPBLASLT


def test_batch_limit_matches_the_matrix_layout_and_bench():
    handle = HIPBLASLT / "library/src/amd_detail/rocblaslt/src/include/handle.h"
    bench = HIPBLASLT / "clients/bench/src/client.cpp"
    bits = re.search(r"\bint(\d+)_t\s+batch_count\s*=", handle.read_text())[1]
    bench_bits = re.search(r"value<int(\d+)_t>\(&arg\.batch_count\)", bench.read_text())[1]
    assert bits == bench_bits
    maximum = (1 << (int(bits) - 1)) - 1
    for batch in (1, 65537, maximum):
        size = dict(m=1, n=1, k=1, batch=batch)
        tools.check(tools.REQUEST_PROPERTIES["problems"], [size])
        assert spec.problems_from([size, f"1x1x1x{batch}"]) == [size, size]
        assert spec.parse_text(f"fp16 batch_count={batch}").batch == batch
    for batch in (-1, 0, maximum + 1):
        with pytest.raises(ValueError, match=f"batch.*{maximum}"):
            spec.parse_text(f"fp16 batch {batch}")
        with pytest.raises(ValueError, match="batch"):
            tools.check(tools.REQUEST_PROPERTIES["problems"], [dict(size, batch=batch)])
