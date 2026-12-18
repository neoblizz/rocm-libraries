# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Usage: OPTGRAPH_SCORER=/path/to/origami-score python -m pytest optgraph/tests/real_logic.py"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from ..contracts import decode, encode, sha256

HIPBLASLT = Path(__file__).resolve().parents[3]
LOGIC = (
    HIPBLASLT
    / "library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
    / "aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml"
)


def cli(*args, seed="13"):
    return subprocess.run(
        [sys.executable, "-B", "-m", "optgraph", *args, "--json"],
        cwd=HIPBLASLT / "utilities",
        env=dict(
            os.environ,
            HIP_VISIBLE_DEVICES="-1",
            ROCR_VISIBLE_DEVICES="-1",
            CUDA_VISIBLE_DEVICES="-1",
            PYTHONHASHSEED=seed,
        ),
        capture_output=True,
        timeout=120,
    )


@pytest.mark.parametrize("scheme", [None, "logic-row-v1"])
def test_gfx942_planner_scorer_and_cli(tmp_path, scheme):
    cache = tmp_path / "never.csv"
    args = [
        "run",
        "--logic",
        str(LOGIC),
        "--scorer",
        os.environ.get("OPTGRAPH_SCORER", "origami-score"),
        "--dry-run",
        "--explain",
        "--overlay",
        str(cache),
    ]
    if scheme:
        args += ["--edit-id-scheme", scheme]
    first, second = (cli(*args, seed=seed) for seed in ("13", "37"))
    assert first.returncode == second.returncode == 0, first.stderr
    report = decode(first.stdout)
    assert first.stdout == second.stdout == encode(report)
    assert report["inputs"]["logic"] == sha256(LOGIC.read_bytes())
    assert report["score_provenance"]["input_sha256"] == report["inputs"]["plan"]
    assert report["score_provenance"]["hardware"]["arch"] == "gfx942"
    assert report["score_provenance"]["tensilelite_git"] == report["source"]["tensilelite_git"]
    if scheme:
        assert (
            report["source"]["edit_id_scheme"]
            == report["score_provenance"]["edit_id_scheme"]
            == scheme
        )
    assert report["arch"] == "gfx942" and len(report["candidates"]) == 4
    assert [row["edit_id"] for row in report["previews"]] == report["ranking"]
    assert len(report["ranking"]) == 3
    for row in report["candidates"]:
        assert row["expected_backend"] == "formocast"
        assert row["expected_validation"] == "unvalidated"
        assert {score["backend"] for score in row["scores"]} == {"origami-analytical", "formocast"}
    assert report["verification"] == report["emitted"] == []
    saved = tmp_path / "verified.json"
    saved.write_bytes(first.stdout)
    replay = cli("emit", "--report", str(saved), "--dry-run", "--overlay", str(cache))
    assert replay.returncode == 0 and replay.stdout == first.stdout
    assert not cache.exists()


@pytest.mark.parametrize("name", ["nonlogic.yaml", "wrong.yml"])
def test_invalid_logic_reports_bad_input(name, tmp_path):
    path = tmp_path / name
    path.write_text("---\nNotLogic: true\n")
    process = cli("plan", "--logic", str(path))
    assert process.returncode == 2
    assert decode(process.stdout)["exit_code"] == 2
    assert b"Traceback" not in process.stderr
