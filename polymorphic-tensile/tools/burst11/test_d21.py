"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/burst11/test_d21.py (offline)."""

import hashlib
import json
import math

import pytest

import d21
import d21_read


def example(case, index):
    first = 'S 1 0 0 3 14 17 0 5 256 abc def 0'
    second = 'T 1 2 0 3 14 17 1024 10 256 ghi jkl 1 256 mno pqr'
    return dict(weight=index, command=f'{case} 16 16 64 1 NN f16 f16 2 {first} {second} ST', release='one')


def test_clone():
    original = example('case', 1)['command']
    command = d21.clone(original)
    assert command.endswith('T 1 0 0 3 14 17 0 5 256 abc def 0 ST')
    assert command.split(' T ')[0] == original.split(' T ')[0]
    for other in (original.replace('14 17 1024', '14 18 1024'), original.replace('S 1', 'S 0'),
                  original.replace(' ST', ' TS')):
        with pytest.raises(ValueError):
            d21.clone(other)


def test_schedule():
    jobs = {str(index): example(str(index), index) for index in range(100)}
    data = dict(jobs=jobs, replicate=['5', '18', '40'])
    gpus = [0, 1]
    first = list(d21.batches(data, gpus, True))
    assigned = {case: gpu for gpu, _, _, cases, repeat in first if not repeat for case in cases}
    assert assigned.keys() == jobs.keys()
    assert sorted(case for _, _, _, cases, repeat in first if repeat for case in cases) == sorted(data['replicate'])
    assert max(len(cases) for _, _, _, cases, _ in first) == 24
    assert max(len(cases) for _, _, _, cases, _ in d21.batches(data, gpus, False)) == 16
    for gpu, _, _, cases, _ in first:
        assert all(assigned[key] == gpu for key in cases)
    controls = d21.controls(data, gpus)
    assert controls == d21.controls(dict(data, jobs=dict(reversed(list(jobs.items())))), gpus)
    assert len(controls['replicate']) == 16 and sorted(controls['jobs']) == controls['replicate']
    for gpu, _, _, cases, _ in d21.batches(controls, gpus, True):
        assert all(assigned[key] == gpu for key in cases)
    with pytest.raises(ValueError, match='short control'):
        d21.controls(dict(jobs={'1': jobs['1']}), gpus)


def test_bus_map(tmp_path):
    static = dict(product='AMD Instinct MI300X', runtime=70125424, driver=70125424)
    devices = {}
    for index, address in enumerate(['0000:80:00.0', '0000:10:00.0']):
        devices[str(index)] = dict(static, bus_sha256=hashlib.sha256(address.encode()).hexdigest(),
                                   smi=str(1 - index), compute_mode='SPX')
        (tmp_path / f'hip{index}').write_text(json.dumps(dict(static, bus=address)))
    plan = dict(binding=dict(cu=304, rocm='7.1.0', device='mi300x', devices=devices), ordinals=['0', '1'])
    assert d21.bus_map(plan, tmp_path) == {0: '0000:80:00.0', 1: '0000:10:00.0'}
    with pytest.raises(ValueError, match='binding'):
        d21.bus_map(dict(plan, ordinals=['0']), tmp_path)
    (tmp_path / 'hip0').write_bytes((tmp_path / 'hip1').read_bytes())
    with pytest.raises(ValueError, match='PCI'):
        d21.bus_map(plan, tmp_path)


def test_aa_floor():
    assert d21_read.p90(range(1, 17)) == 15
    for invalid in ([], [1, float('inf')], [float('nan')], [-.1]):
        with pytest.raises(ValueError, match='invalid'):
            d21_read.p90(invalid)
    limits = dict(device_log={'0': math.log1p(.02)})
    small = dict(gpu=0, resolved=True, small=True, first=dict(observed=2.5), repeat=dict(observed=2.4))
    assert d21_read.conservative(small, limits)
    for change in (dict(resolved=False), dict(first=dict(observed=2)), dict(repeat=None), dict(repeat=dict(observed=1))):
        assert not d21_read.conservative(dict(small, **change), limits)
    assert d21_read.conservative(dict(small, small=False, repeat=None, first=dict(observed=-4)), limits)


def test_missing_replication_never_scored():
    frame = dict(primary={'seed': 11001}, replicate=['1'])
    cases = {'1': {}, '2': {}}
    release = dict(primary=frame['primary'], rows=cases)
    data = dict(jobs=cases, replicate=frame['replicate'])
    for partial in (dict(rows={'1': {}}, replicates={'1': {}}), dict(rows=cases, replicates={})):
        with pytest.raises(ValueError, match='descriptive only'):
            d21_read.analyze(frame, release, data, partial, {})


def test_barrier(tmp_path):
    def moment(second):
        return f'2026-12-18T08:00:{second:02}+00:00'

    data = dict(jobs={str(index): example(str(index), index) for index in range(4)}, replicate=['2', '3'])
    proof = dict(start=moment(0), end=moment(50))
    for gpu, index, release, cases, repeat in d21.batches(data, [0, 1], True):
        start = 25 if repeat else 5
        batch = dict(release=release, cases=cases, replicate=repeat, started=moment(start), finished=moment(start + 5))
        (tmp_path / f'gpu{gpu}-{index:04}.json').write_text(json.dumps(batch))
        (tmp_path / f'primary{gpu}.json').write_text(json.dumps(dict(finished=moment(15))))
    d21_read.chronology(tmp_path, data, [0, 1], proof, True)
    for invalid in (9, 26):
        (tmp_path / 'primary1.json').write_text(json.dumps(dict(finished=moment(invalid))))
        with pytest.raises(ValueError, match='barrier'):
            d21_read.chronology(tmp_path, data, [0, 1], proof, True)
