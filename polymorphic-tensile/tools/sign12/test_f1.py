"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sign12/test_f1.py."""

from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
import sys

import pytest

from graph_origami.evidence import parse
from sign12 import clear, counters, f1


def test_refuse_incomplete_or_ambiguous_profiles(monkeypatch):
    with TemporaryDirectory() as scratch:
        f1.check_sources(Path(scratch), export=True)
        subprocess.run([sys.executable, '-B', '-c', 'from sign12 import f1; import sys; '
                        'f1.instrument(f1.Path(sys.argv[1]))', scratch], check=True)
        monkeypatch.syspath_prepend(scratch)
        from sweep12p.dispatch import attribute

        expected = [(arm, 0, (grid, 256)) for _ in range(4) for arm, grid in [('S', 64), ('T', 32)] for _ in range(2)]
        rows = [dict(id=index, start=index * 20, end=index * 20 + 10, queue=1, kernel=2, groups=grid,
                     width=width, counts=[grid * 4]) for index, (_, _, (grid, width)) in enumerate(expected)]
        metrics = ['SQ_WAVES_sum']
        assert attribute(rows, expected, metrics) == {'S-main': [10, 256], 'T-main': [10, 128]}
        duplicate = [dict(row, kernel=3, id=row['id'] + len(rows)) for row in rows]
        for invalid in (rows[:-1], rows + duplicate, [dict(rows[0], width=128), *rows[1:]],
                        [dict(rows[0], counts=[255]), *rows[1:]], [dict(rows[0], queue=2), *rows[1:]],
                        [dict(rows[0], id=1), *rows[1:]]):
            with pytest.raises(ValueError):
                attribute(invalid, expected, metrics)


def test_sweep_before_g1():
    files = ['p11-plan.json', 'p12-plan.json', 'p12-release.json']
    assert clear.outstanding(files) == ['p11', 'p12']
    assert clear.outstanding([*files, 'p11-labels.jsonl', 'p12-terminal.json']) == []


@pytest.mark.parametrize('failed,other', [('C', 'R'), ('R', 'C')])
@pytest.mark.parametrize('partial', [False, True])
def test_independent_groups(monkeypatch, failed, other, partial):
    spec = parse(f1.FREEZE.read_bytes())
    cases = spec['panels']['SG']['cases']
    rows = spec['predicted_delta']['rows']
    labels = {case: dict(natural=rows[case]['split'], parts=1, ga=3, resolved=True,
                         observed=-1 if index % 2 else 1) for index, case in enumerate(cases)}

    def capture(spec, group, audit):
        if group == failed and not partial:
            raise ValueError('no first chunk')
        records = []
        for case in cases:
            row = rows[case]
            receipt = dict(group=group, case=case, packet=row['packet'])
            medians = {arm + '-main': [1, row['waves'][arm], *([1] * (len(spec['metrics'][group]) - 1))]
                       for arm in 'ST'}
            records.append(dict(group=group, case=case, receipt=receipt, medians=medians))
        return [], records[:-1] if group == failed else records

    monkeypatch.setattr(counters, 'capture', capture)
    monkeypatch.setattr(counters, 'telemetry', lambda *args: [])
    source = counters.audited(spec, b'', labels, None)
    telemetry, result = counters.replay(source, spec, labels)
    assert set(telemetry) == {other} and len(source[2].splitlines()) == 84
    assert set(result[failed]) == {'rejected'} and result[other]['cells']['fixed']['n'] == 42
    assert ('pursue_ticket' in result['C']) == (other == 'C')
