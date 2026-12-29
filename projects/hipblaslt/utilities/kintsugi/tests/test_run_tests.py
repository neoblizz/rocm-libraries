# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Run the CPU test script against a tiny checkout, without recursing into this suite."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from .coverage_report import check_totals


def test_the_full_check_requires_more_than_95_percent_of_each_metric():
    counts = dict(num_statements=40, covered_lines=39, num_branches=20, covered_branches=20)
    check_totals(counts, "full")
    for metric, hits in (("lines", 38), ("branches", 19)):
        partial = {**counts, f"covered_{metric}": hits}
        check_totals(partial, "fast")
        with pytest.raises(SystemExit, match=f"exceed 95% for {metric}"):
            check_totals(partial, "full")


def test_workloads_are_disjoint_and_keep_pytest_failures(tmp_path):
    utility = tmp_path / "utilities/kintsugi"
    scripts = utility / "scripts"
    scripts.mkdir(parents=True)
    for script in ("run-tests.sh", "test-env.sh"):
        shutil.copy(Path(__file__).parents[1] / "scripts" / script, scripts)
    tests = utility / "tests"
    tests.mkdir()
    (utility / "pytest.ini").write_text("[pytest]\nmarkers =\n    slow\n    timing\n    resource\n")
    (tests / "test_example.py").write_text(
        """import os
import pytest

@pytest.mark.parametrize("name", [
    "quick",
    pytest.param("slow", marks=pytest.mark.slow),
    pytest.param("clock", marks=pytest.mark.timing),
    pytest.param("memory", marks=[pytest.mark.slow, pytest.mark.resource]),
])
def test_work(name):
    for runtime in ("HIP", "ROCR", "CUDA"):
        assert os.environ[runtime + "_VISIBLE_DEVICES"] == "-1"
    for library in ("OMP", "OPENBLAS", "MKL"):
        assert os.environ[library + "_NUM_THREADS"] == "1"
    with open("ran", "a") as log:
        print(name, file=log)
    assert name != os.environ.get("FAIL_CASE"), "deliberate failure"
"""
    )
    env = dict(os.environ, KINTSUGI_TEST_WORKERS="1", PYTEST_ADDOPTS="", PYTHONPATH="")
    for name in (
        "KINTSUGI_TEST_REQUIRE",
        "KINTSUGI_TEST_NO_SKIP",
        "KINTSUGI_TEST_TIMEOUT",
        "FAIL_CASE",
    ):
        env.pop(name, None)

    def run(*arguments):
        return subprocess.run(
            [scripts / "run-tests.sh", "utility", *arguments],
            cwd=tmp_path,
            env=env,
            text=True,
            capture_output=True,
            timeout=60,
        )

    result = run()
    assert result.returncode == 0, result.stdout + result.stderr
    log = utility.parent / "ran"
    assert log.read_text().splitlines() == ["clock", "memory", "slow", "quick"]
    timed = run("--timing", "--coverage")
    assert timed.returncode == 2 and "without coverage" in timed.stderr
    duplicate = run("utility")
    assert duplicate.returncode == 2 and "duplicate suite" in duplicate.stderr
    empty = run("--fast", "--", "-m", "slow")
    assert empty.returncode != 0
    env["FAIL_CASE"] = "quick"
    failed = run("--", "-k", "quick")
    assert failed.returncode != 0 and "deliberate failure" in failed.stdout
    assert log.read_text().splitlines() == ["clock", "memory", "slow", "quick", "quick"]
