"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_operands.py."""

from collections import Counter

from cov12 import census, operands
from graph_origami.evidence import ROOT, parse, sha


def test_other_operands_are_not_price_cells():
    seen = Counter()
    for group, count in operands.SIZES.items():
        raw = (census.OUT / f'supply-{group}.json').read_bytes()
        data = parse(raw)
        record = parse((ROOT / 'graph/edits' / f'codex-cov12-{group}.json').read_bytes())
        assert record['evidence']['sha256'] == sha(raw) and record['predicted_delta'] is None
        assert not data['rows'] and len(data['files']) == count
        seen.update(data['files'].keys())
        for item in data['files'].values():
            assert not item['bindable_now'] and item['refusal'] and item['p1_method'] is None
            if group == 'converted':
                assert item['before'] == {'matrix_or_workgroup': item['keys']}
                assert item['release']['storage'] == ['Half', 'Half']
            if group == 'integer':
                assert item['problems_exposed'] == item['keys']
            if group == 'groupabi':
                assert item['grouped']
    assert len(seen) == 42 and set(seen.values()) == {1}
