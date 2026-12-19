"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_outputs.py"""

from collections import Counter
from copy import deepcopy

import pytest

from cov12b import census, directory, outputs, side
from graph_origami.evidence import parse


def test_output_cut():
    data = parse(outputs.OUT.read_bytes())
    counts = data['counts']
    assert counts['files'] == 98 and counts['keys'] == sum(counts['reasons'].values()) == 549
    assert not data['registration'] and not counts['unlocked']
    seen = Counter()
    for record in data['files'].values():
        for audit in record['decisions']:
            seen[audit['reason']] += 1
            if audit['predicate_amax']:
                assert audit['reason'] == 'AmaxDCheck_requires_GSU1' and audit['gsu'] == 1
            if record['tranche'] == directory.X3:
                assert audit['instruction'] == [32, 32, 2, 1]
                assert (audit['minimum_split_bytes'] > data['logical_cap']) == (audit['physical'] not in ('L', 'F'))
    assert seen == counts['reasons'] and seen['AmaxDCheck_requires_GSU1'] == 326
    assert sum(parse((census.OUT / f'supply-{name}.json').read_bytes())['counts']['files']
               for name in set(census.OUTPUTS) - outputs.OPEN) == 76
    support = data['non_amax_problems_before_schedule']
    assert support[side.REDUCE] == support[side.HALF] and len(support[side.HALF]) == 3
    assert len(support[side.FNUZ]) == 2


def test_preflight_is_not_a_release():
    data = parse(outputs.OUT.read_bytes())
    frame = data['diagnostic']
    receipt = outputs.packet_check(frame)
    assert receipt == data['preflight'] and receipt['d27']['flags'] == {'11111': 62}
    assert set(receipt['packet_hashes']) == {row['id'] for row in frame['rows'] if not row['gradient']}
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        for change in (dict(bias_type='bf16'), dict(auxiliary='other'), dict(scale_cd=True), dict(index=-1)):
            with pytest.raises(ValueError):
                side.identity(dict(row, **change), kernel)
        swapped = deepcopy(kernel)
        swapped['recipe']['size']['matrixInstruction'][3] = 2
        with pytest.raises(ValueError):
            side.identity(row, swapped)
        if row['release'] not in (side.HALF, side.FNUZ):
            with pytest.raises(ValueError, match='not a B4 E'):
                side.bind(outputs.frame_for(frame, [row]), '')


def test_amax_and_e_predicates_are_not_optional():
    files = directory.population()
    for name, flag, value in [('fp8_amax', 'AmaxDCheck', False), ('fp8_E', 'DataTypeE', 'none')]:
        path = next(key for key, info in files.items() if info['tranche'] == name)
        table = directory.read({path: files[path]})[path]
        outputs.check_contract(table)
        predicate = next(iter(table.records.values()))['problemPredicate']['value']
        next(item for item in predicate if item['type'] == flag)['value'] = value
        with pytest.raises(ValueError):
            outputs.check_contract(table)
