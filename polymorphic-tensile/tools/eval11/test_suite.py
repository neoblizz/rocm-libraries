"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_suite.py  # isolated mock, no device"""

import os
import subprocess

import pytest

from eval11.release import ROOT


@pytest.mark.parametrize('failure', [None, 'L3', 'occupied'])
def test_hold_is_unique_and_released_after_both_stages(tmp_path, failure):
    home = tmp_path
    data = home / 'pt-data/codex-eval11'
    hold = home / 'pt-locks/pool/HOLD'
    hold.parent.mkdir(parents=True)
    if failure == 'occupied':
        hold.write_text('other reservation\n')
    for group in ('a', 'l3'):
        root = data / (group + '-timed1-stage/polymorphic-tensile')
        module = root / 'tools/eval11/timed.py'
        module.parent.mkdir(parents=True)
        module.write_text("from pathlib import Path\nimport sys,os\n"
                          "owner=(Path.home() / 'pt-locks/pool/HOLD').read_text()\n"
                          "assert owner.startswith('codex-eval11 A+L3 ')\nprint(owner)\n"
                          "sys.exit(42 if sys.argv[2]==os.getenv('FAIL') else 0)\n")
        pool = root / 'orchestration/ptpool.sh'
        pool.parent.mkdir()
        pool.write_text('#!/bin/bash\n[[ $1 == gpus ]] && seq 0 7\n')
        pool.chmod(0o700)
    result = subprocess.run([ROOT / 'tools/eval11/suite.sh', 'A+L3', '1'], cwd=root,
                            env=dict(os.environ, HOME=str(home), FAIL=str(failure)), capture_output=True)
    if failure == 'occupied':
        assert result.returncode and hold.read_text() == 'other reservation\n' and not list(data.glob('*.exit'))
        return
    assert result.returncode == (42 if failure else 0) and not hold.exists()
    assert (data / 'a-timed1.log').read_text() == (data / 'l3-timed1.log').read_text()
    assert (data / 'a-timed1.exit').read_text().strip() == '0'
    assert int((data / 'l3-timed1.exit').read_text()) == result.returncode
