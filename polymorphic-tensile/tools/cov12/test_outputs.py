"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_outputs.py."""

from collections import Counter

import pytest

from cov12 import census, outputs
from graph_origami.evidence import ROOT, parse, sha


def test_amax_requires_both_guards():
    row = dict(problemType={'outputAmaxD': True}, problemPredicate={'value': [{'type': 'AmaxDCheck', 'value': True}]},
               sizeMapping={'globalSplitU': 1, 'tileProcessingStrategy': 'None', 'globalAccumulation': 2})
    outputs.check_amax(row)
    with pytest.raises(ValueError):
        outputs.check_amax(dict(row, problemPredicate={'value': []}))
    with pytest.raises(ValueError):
        outputs.check_amax(dict(row, sizeMapping=dict(row['sizeMapping'], globalSplitU=-1)))


def test_output_partition():
    files, problems = set(), Counter()
    for group, size in outputs.SIZES.items():
        raw = (census.OUT / f'supply-{group}.json').read_bytes()
        frame = parse(raw)
        record = parse((ROOT / 'graph/edits' / f'codex-cov12-{group}.json').read_bytes())
        assert sha(raw) == record['evidence']['sha256'] and record['predicted_delta'] is None
        assert not frame['registration'] and not frame['rows'] and len(frame['files']) == size
        assert files.isdisjoint(frame['files'])
        files.update(frame['files'])
        for row in frame['files'].values():
            assert row['solutions'] > 0 and row['refusal'] and not row['bindable_now']
            if row.get('prewire'):
                assert group == 'auxiliary' and row['use_e']
                problems.update(item['problem'] for item in row['prewire'])
    assert len(files) == 98
    assert problems == {'gfx942|1|1|128|1': 6, 'gfx942|4096|1024|1024|1': 1}
