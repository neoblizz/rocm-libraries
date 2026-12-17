"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_endpoints.py."""

from statistics import median

import pytest

from graph_origami.evidence import ROOT, parse, sha
from splitcost.endpoints import summarize
from splitcost.protocol import OUT, read


def test_absolute_diagnostic():
    prices = read(OUT / 'test-freeze.json')['forecasts']
    records = read(OUT / 'test.json')['passed']
    scores = read(OUT / 'scores.json')
    expected = read(OUT / 'endpoints.json')
    for arch, panel in expected['arches'].items():
        for name, summary in panel['transfer'].items():
            rows = [row for row in scores['rows'] if row['arch'] == arch and row['stratum'] == name and 'observed' in row]
            assert summarize(rows, prices, records, panel['reference_cycles_per_us']) == summary
            assert summary['sign_resolved'] == summary['resolved_faster'] + summary['resolved_slower']
            assert summary['n'] == scores['arches'][arch]['groups'][name]['complete']


def test_endpoint_mismatch():
    prices = read(OUT / 'test-freeze.json')['forecasts']
    records = read(OUT / 'test.json')['passed']
    row = next(row for row in read(OUT / 'scores.json')['rows'] if row['arch'] == 'gfx942' and 'observed' in row)
    for wrong in (row | dict(index=-1), row | dict(median_us=row['median_us'][::-1]), row | dict(attempt_sha256='')):
        with pytest.raises(ValueError, match='unpaired'):
            summarize([wrong], prices, records, 2100.)
    with pytest.raises(ValueError, match='repeated'):
        summarize([row, row], prices, records, 2100.)


def test_canonical_split_evidence():
    path = 'graph/patterns/graph-core-uso1-split.json'
    content = (ROOT / path).read_bytes()
    profile = parse(content)['qualification']
    assert profile['source_commit'] == '933285fba1d9ff8589d8e19d92d61ea83718e35e'
    assert profile['measurements']['gfx942_bf16_uso1_transfer'] == read(OUT / 'endpoints.json')['arches']['gfx942']['transfer']
    assert f'{sha(content)}  {path}' in (ROOT / 'tools/graph_viz/evidence.sha256').read_text().splitlines()


def test_clock_invariant_quotient():
    pattern = parse((ROOT / 'graph/patterns/graph-core-uso1-split.json').read_bytes())
    expected = pattern['qualification']['measurements']['gfx942_median_before_after_quotient']
    forecasts = read(OUT / 'test-freeze.json')['forecasts']
    rows = read(OUT / 'scores.json')['rows']
    assert set(expected) == {'long4', 'near2', 'bridge2'}
    for group, target in expected.items():
        quotients = []
        for row in rows:
            if row['arch'] == 'gfx942' and row['stratum'] == group and 'observed' in row:
                direct, split = row['median_us']
                price = forecasts[row['id']]
                quotients.append((price['before']['cycles']['ext'] / direct) /
                                 (price['after']['cycles']['ext+cost'] / split))
        assert len(quotients) == 25 and round(median(quotients), 3) == target
