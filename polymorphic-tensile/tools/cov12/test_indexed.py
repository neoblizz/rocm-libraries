"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_indexed.py."""

from collections import Counter

import pytest

from cov12 import census, controls, indexed
from graph_origami.evidence import ROOT, parse, sha


def test_all_indexed_accounted_once():
    raw = indexed.OUT.read_bytes()
    result = parse(raw)
    files = result['files']
    earlier = set(result['previously_released'])
    source = parse(census.OUTPUT.read_bytes())['files']
    assert not result['registration'] and not result['rows']
    assert parse(indexed.EDIT.read_bytes())['evidence']['sha256'] == sha(raw)
    assert len(earlier) == 7 and len(files) == 18 and not earlier.intersection(files)
    assert earlier | files.keys() == {name for name, item in source.items()
                                     if item['stage'] in {'structural', 'history', 'wire'}}
    for tag in controls.TAGS:
        path = controls.path(tag, 'plan.json')
        assert result['closure']['plans'][str(path.relative_to(ROOT.parent))]['sha256'] == sha(path.read_bytes())
    assert result['closure']['additions']['sha256'] == sha(controls.CATALOG.read_bytes())
    stages = Counter()
    for path, file in files.items():
        assert not file['fresh'] and file['keys'] == len(file['witnesses']) == source[path]['keys']
        assert file['source'] == source[path]['source'] and file['digit'] == census.partition(path)['digit']
        for key in file['witnesses']:
            stages[key['envelope'] + ':' + key['reason']] += 1
            assert key['reason'] != 'fresh'
            if key['reason'] in ('identity', 'problem'):
                assert key['hits'] and set(key['hits']) <= set(key['identity'])
                assert (key['hits'] == ['problem']) == (key['reason'] == 'problem')
    assert stages == result['counts']['first'] and sum(stages.values()) == 622
    assert stages['F:identity'] + stages['F:problem'] == 14


def test_physical_guard_cannot_override_batch_or_ordinary_key():
    for shape in ((1, 1, 1, 128), (65536, 65536, 2, 8192)):
        with pytest.raises(ValueError, match='not allocation-only'):
            indexed.physical(shape, None, None)
