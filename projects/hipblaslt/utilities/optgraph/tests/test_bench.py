# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import math
import subprocess
from types import SimpleNamespace

import pytest

from ..bench import BenchVerifier, bench_argv
from ..contracts import SchemaError, encode
from ..overlay import KEY_COLUMNS
from .test_cli import edit


def bench_case():
    proposal = edit(2219, 4)
    proposal["problem"].update(m=2, n=5888, k=32768)
    key = dict.fromkeys(KEY_COLUMNS, 0)
    key.update(
        m=2,
        n=5888,
        k=32768,
        batch_count=1,
        a_type="bf8_fnuz_r",
        b_type="bf8_fnuz_r",
        c_type="f16_r",
        d_type="f16_r",
        compute_type="f32_r",
        transA="N",
        transB="N",
        lda=2,
        ldb=32768,
        ldc=2,
        ldd=2,
        epilogue=4,
        bias_vector=1,
        scaleA=1,
        scaleB=1,
        CUs=304,
        gcnArchName="gfx942",
        uniform_summation_order=1,
    )
    device = dict(
        git_sha="a" * 40,
        gpu_sku="TEST",
        pci_device="0x74a9",
        pci_revision="0x00",
        power_cap_w=750,
        vbios="TEST-1",
        rocm_version="7.2.0",
    )
    case = dict(key=key, solution_uid="0uExample")
    return proposal, dict(
        schema="optgraph.bench/1", provenance=device, cases={proposal["id"]: case}
    )


def printed(command, elapsed):
    row = dict(
        transA="N",
        transB="N",
        m=2,
        n=5888,
        k=32768,
        batch_count=1,
        a_type="bf8_fnuz_r",
        b_type="bf8_fnuz_r",
        c_type="f16_r",
        d_type="f16_r",
        compute_type="f32_r",
        alpha=1,
        beta=0,
        use_gpu_timer=1,
        flush=0,
        rotating_buffer=0,
        grouped_gemm=0,
        activation_type="none",
        us=elapsed,
    )
    row["hipblaslt-Gflops"] = 2 * 2 * 5888 * 32768 / (elapsed * 1000)
    if "--splitk" in command:
        row["splitK"] = command[command.index("--splitk") + 1]
    if "--wgm" in command:
        row["wgm"] = command[command.index("--wgm") + 1]
    return (
        "[0]:"
        + ",".join(row)
        + "\n    "
        + ",".join(map(str, row.values()))
        + "\n    --Solution index: 2219\n    --Solution UID: 0uExample\n"
        "    --Solution name: incumbent\n    --kernel name: kernel\n"
    )


def test_frozen_e1b_pilot_and_wgm():
    proposal, manifest = bench_case()
    key = manifest["cases"][proposal["id"]]["key"]
    base = (
        "hipblaslt-bench -m 2 -n 5888 -k 32768 --batch_count 1 --transA N --transB N "
        "--a_type bf8_fnuz_r --b_type bf8_fnuz_r --c_type f16_r --d_type f16_r --compute_type f32_r "
        "--alpha 1 --beta 0 --c_equal_d --api_method cpp --algo_method index --solution_index 2219 "
        "--print_kernel_info --uniform_summation_order 1 --workspace 268435456 --bias_vector "
        "--bias_type f32_r --scaleA 1 --scaleB 1"
    ).split()
    timing = "-j 4 -i 48 --use_gpu_timer".split()
    assert bench_argv(proposal, key) == [base + timing, base + ["--splitk", "1"] + timing]
    proposal.update(param="WorkGroupMapping", direction="change", to=2)
    assert bench_argv(proposal, key) == [
        base + timing,
        base + ["--splitk", "0", "--wgm", "2"] + timing,
    ]


def test_fresh_pairs_median_identity_and_no_path(monkeypatch):
    proposal, manifest = bench_case()
    times = iter([10, 9, 12, 11, 8, 7, 10, 8, 500, 100])
    calls = []

    def run(command, **kwargs):
        assert (
            kwargs["timeout"] == 10
            and kwargs["check"]
            and "HIPBLASLT_TUNING_FILE" not in kwargs["env"]
        )
        calls.append(command)
        return SimpleNamespace(stdout=printed(command, next(times)))

    monkeypatch.setenv("HIPBLASLT_TUNING_FILE", "not-allowed")
    monkeypatch.setattr(subprocess, "run", run)
    record = BenchVerifier(manifest, executable="/private/bin/hipblaslt-bench").verify(proposal)
    assert len(calls) == 10 and ["--splitk" in call for call in calls] == [False, True] * 5
    assert [call[1:] for call in calls] == [call[1:] for call in record["argv"]]
    assert record["decision"] == "win" and record["bitwise_ok"] is None
    assert record["ln_ratio"] == math.log(9 / 10) and record["s_median_us"] == 10
    assert b"/private/" not in encode(record)


@pytest.mark.parametrize(
    "bad", ["wrong-kernel", "wrong-uid", "no-override", "unsupported", "ambiguous", "failed"]
)
def test_bad_slot_refuses_the_whole_row_without_retries(monkeypatch, bad):
    proposal, manifest = bench_case()
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        text = printed(command, 9)
        if len(calls) == 2:
            if bad == "failed":
                raise subprocess.TimeoutExpired(command, 10)
            text = {
                "wrong-kernel": text.replace("name: kernel", "name: other"),
                "wrong-uid": text.replace("0uExample", "0uOther"),
                "ambiguous": text + text,
                "unsupported": text + "not supported\n",
                "no-override": printed([], 9),
            }[bad]
        return SimpleNamespace(stdout=text)

    monkeypatch.setattr(subprocess, "run", run)
    record = BenchVerifier(manifest).verify(proposal)
    assert record["decision"] == "error" and record["ln_ratio"] is None
    assert len(calls) == 2


def test_provenance_is_an_allowlist():
    _, manifest = bench_case()
    manifest["provenance"]["extra"] = "reject"
    with pytest.raises(SchemaError):
        BenchVerifier(manifest)
