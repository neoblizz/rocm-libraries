"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_census.py."""

from collections import Counter
import hashlib

import pytest

from cov12 import census
from graph_origami.evidence import parse, sha


@pytest.mark.parametrize('raw', [b'CUCount: 228\n', b'- {Architecture: gfx942, CUCount: 228}\n'])
def test_cu_count_requires_actual_predicate(raw):
    path = 'gfx942_228cu/GridBased/test.yaml'
    assert census.required_cus(path, raw, 304) == 228
    for wrong in (b'', raw + raw, raw.replace(b'228', b'80')):
        with pytest.raises(ValueError):
            census.required_cus(path, wrong, 304)
    with pytest.raises(ValueError):
        census.required_cus(path, raw, 228)


def test_partition_and_coverage():
    raw = census.OUTPUT.read_bytes()
    record = parse(raw)
    rows = record['files']
    assert len(rows) == 716 and record['keys'] == sum(row['keys'] for row in rows.values()) == 2993705
    assert Counter(row['first_reason'] for row in rows.values()) == record['by_first_reason']
    assert sum(record['by_required_cus'].values()) == 180
    assert not any(row['bindable_now'] for row in rows.values())
    assert sum(bool(row.get('cpu_d27')) for row in rows.values()) == 1
    for path, entry in rows.items():
        digit = hashlib.sha256(path.encode()).hexdigest()[0]
        assert entry['digit'] == digit
        assert entry['owner'] == ('codex-sweep12p' if int(digit, 16) < 8 else 'codex-sweep12s')
    assert parse(census.EDIT.read_bytes())['evidence']['sha256'] == sha(raw)
