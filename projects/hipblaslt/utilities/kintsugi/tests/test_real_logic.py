# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Exercise a shipped Equality file with the CPU planner and origami-score."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("tensilelite.Kintsugi", reason="requires the TensileLite Python environment")
pytest.importorskip("rocisa", reason="requires the TensileLite rocisa module")

from ..schema import decode, encode, sha256

HIPBLASLT = Path(__file__).resolve().parents[3]
LOGIC = (
    HIPBLASLT
    / "library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
    / "aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml"
)


@pytest.fixture(scope="module", autouse=True)
def prerequisites():
    if not shutil.which(os.environ.get("KINTSUGI_SCORER", "origami-score")):
        pytest.skip("set KINTSUGI_SCORER or put origami-score on PATH")
    if not LOGIC.is_file():
        pytest.skip("requires the shipped gfx942 Equality logic")


def cli(*args, seed="13"):
    return subprocess.run(
        [sys.executable, "-B", "-m", "kintsugi", *args, "--json"],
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


def test_gfx942_planner_scorer_and_cli(tmp_path):
    cache = tmp_path / "never.csv"
    saved = tmp_path / "report.json"
    html = tmp_path / "report.html"
    args = [
        "run",
        "--logic",
        LOGIC,
        "--dry-run",
        "--output",
        saved,
        "--overlay",
        cache,
        "--html",
        html,
    ]
    first, second = (cli(*args, seed=seed) for seed in ("13", "37"))
    assert first.returncode == second.returncode == 0, (first.stdout, first.stderr)
    report = decode(first.stdout)
    assert first.stdout == second.stdout == saved.read_bytes() == encode(report)
    assert html.read_text(encoding="utf-8").lower().startswith("<!doctype html>")
    provenance = report["prediction_provenance"]
    assert (
        report["source"]["logic_sha256"] == provenance["logic_sha256"] == sha256(LOGIC.read_bytes())
    )
    assert report["arch"] == provenance["hardware"]["arch"] == "gfx942"
    assert report["source"]["tensilelite_git"] == provenance["tensilelite_git"]
    assert report["source"]["edit_id_scheme"] == provenance["edit_id_scheme"] == "logic-row-v1"
    assert len(report["candidates"]) == 4
    assert [record["edit_id"] for record in report["measurements"]] == report["queue"]
    assert len(report["queue"]) == 3
    for row in report["candidates"]:
        assert row["expected_backend"] == "formocast"
        assert {result["backend"] for result in row["predictions"]} == {
            "origami-analytical",
            "formocast",
        }
    assert report["exported"] == []
    assert all(record["verifier"] == "fixture" for record in report["measurements"])
    replay = cli("export", "--report", saved, "--overlay", cache)
    assert replay.returncode == 3 and decode(replay.stdout)["exported"] == []
    assert not cache.exists()


@pytest.mark.parametrize("name", ["nonlogic.yaml", "wrong.yml"])
def test_invalid_logic_reports_bad_input(name, tmp_path):
    path = tmp_path / name
    path.write_text("---\nNotLogic: true\n")
    process = cli("candidates", "--logic", path)
    assert process.returncode == 2
    result = decode(process.stdout)
    assert result["exit_code"] == 2 and result["error"]
    assert b"Traceback" not in process.stderr
