"""Usage: python3 -B -m pytest -q orchestration/tests/test_libsample_worker2.py"""

import json
from subprocess import CompletedProcess

import pytest

from orchestration.libsample import libsample_worker2 as worker


ROW = dict(id='x', file='logic', dtype='f16', layout='TN', M=128, N=64, K=6144,
           precision='f16_r', size_class='small', logic_index=4, mt='ignored')
SIZE = dict(staggerU=32, staggerUMapping=0, globalSplitU=1, globalAccumulation=3,
            workAssignment='StaticGrid', tileProcessingStrategy='None', macroTile=[64, 64, 1],
            depthU=64, workGroup=[16, 16, 1], PrefetchGlobalRead=2, staggerStrideShift=1,
            synchronizerSizePerWG=8)
IDENTITY = (7, '0uA', 'opaque_GSU1_SU32_SUM0')


def output(axis='row', rc=0, uid='0uA', verdict='pass'):
    text = (f'[0]:transA,transB,m,n,k,a_type,b_type,c_type,d_type,{axis}_uniform,count\n'
            f'T,N,128,64,6144,f16_r,f16_r,f16_r,f16_r,{verdict},0\n'
            f'--Solution index: 7\n--Solution UID: {uid}\n--Solution name: {IDENTITY[2]}\n')
    return CompletedProcess([], rc, text, '')


@pytest.mark.parametrize('field', ['staggerU', 'staggerUMapping', 'globalSplitU'])
def test_missing_or_malformed_launch_field(field):
    incomplete = SIZE.copy()
    del incomplete[field]
    for size in (incomplete, dict(SIZE, **{field: None}), dict(SIZE, **{field: True})):
        with pytest.raises(ValueError):
            worker.predict(ROW, size)


def test_single_split_only():
    assert worker.predict(ROW, SIZE)['axis_su_on'] == ['cols']
    assert worker.predict(dict(ROW, K=64), dict(SIZE, globalSplitU=-1))['axis_su_on'] == ['rows', 'cols']
    for changes in (dict(globalSplitU=-1), dict(globalSplitU=4), dict(globalSplitU=0),
                    dict(staggerUMapping=4), dict(staggerU=3), dict(workAssignment='StreamK')):
        with pytest.raises(ValueError):
            worker.predict(ROW, dict(SIZE, **changes))


@pytest.mark.parametrize('rc', [1, -9])
def test_nonzero_never_discovery_or_verdict(monkeypatch, rc):
    monkeypatch.setattr(worker, 'run', lambda *_: output(rc=rc))
    with pytest.raises(ValueError):
        worker.incumbent(ROW, 'lib')
    with pytest.raises(ValueError):
        worker.uniform(ROW, 'lib', IDENTITY, 'off', 'row')


def test_wrong_or_duplicate_gate(monkeypatch):
    duplicate = output()
    duplicate.stdout *= 2
    for result in (duplicate, output(uid='0uB'), output(axis='col'), output(uid='')):
        monkeypatch.setattr(worker, 'run', lambda *_: result)
        with pytest.raises(ValueError):
            worker.uniform(ROW, 'lib', IDENTITY, 'off', 'row')


def test_serialized_identity_and_no_gates_on_refusal(monkeypatch, tmp_path):
    shard, dest = tmp_path / 'shard', tmp_path / 'out'
    shard.write_text(json.dumps([ROW]))
    solution = dict(index=7, solutionUid=10, sizeMapping=SIZE)
    monkeypatch.setattr(worker, 'solution', lambda *_: solution)
    calls = []

    def run(args, lib):
        calls.append(args)
        return output(axis='col' if 'column' in args else 'row')

    monkeypatch.setattr(worker, 'run', run)
    for uid, split, count in [(11, 1, 1), (10, 4, 1), (10, 1, 5)]:
        calls.clear()
        solution.update(solutionUid=uid, sizeMapping=dict(SIZE, globalSplitU=split))
        worker.main(shard, dest)
        record = json.loads(dest.read_text().splitlines()[-1])
        assert len(calls) == count
        assert (record['status'] == 'ok') == (count == 5)
        assert ('axis_ok' in record) == (count == 5)
