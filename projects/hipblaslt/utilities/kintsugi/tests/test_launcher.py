# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Exercise the benchmarks package without a developer's Python environment."""

import shutil
import subprocess
import sys
from pathlib import Path

from ..schema import decode, encode
from .cases import candidates, edit, predictions


def test_installed_launcher_without_generator(tmp_path):
    package = Path(__file__).resolve().parents[1]
    share = tmp_path / "share" / "hipblaslt"
    shutil.copytree(
        package, share / "kintsugi", ignore=shutil.ignore_patterns("tests", "__pycache__")
    )
    helpers = package.parents[1] / "tensilelite" / "tensilelite"
    for name in ("SolutionIdGen.py", "Kintsugi/parameters.py", "Kintsugi/tunable_parameters.json"):
        target = share / "tensilelite" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(helpers / name, target)
    launcher = tmp_path / "bin" / "hipblaslt-kintsugi"
    launcher.parent.mkdir()
    shutil.copy(package / launcher.name, launcher)

    def run(*args):
        return subprocess.run(
            [sys.executable, "-ISB", launcher, *args, "--json"], cwd=tmp_path, capture_output=True
        )

    plan = candidates(edit())
    (tmp_path / "plan.json").write_bytes(encode(plan))
    (tmp_path / "predictions.json").write_bytes(encode(predictions(plan)))
    result = run("prioritize", "--candidates", "plan.json", "--predictions", "predictions.json")
    assert result.returncode == 0, result.stderr
    assert decode(result.stdout)["queue"] == [plan["edits"][0]["id"]]
    result = run("candidates", "--logic", "logic.yaml")
    assert result.returncode == 2 and "TensileLite" in decode(result.stdout)["error"]

    result = run("structure", "--logic", "logic.yaml")
    assert result.returncode == 2
    assert "requires the TensileLite generator" in decode(result.stdout)["error"]
