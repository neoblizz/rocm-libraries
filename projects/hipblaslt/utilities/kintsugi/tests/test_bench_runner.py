# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import math
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from ..__main__ import main
from ..bench_runner import KEY_COLUMNS, BenchVerifier, bench_argv, check_case, parse_timing
from ..cache_export import cache_bytes, context_digest, overlay_rows, proof_digest
from ..decision import result
from ..receipts import Paused
from ..schema import SchemaError, decode, encode, sha256
from .test_cli import canonical, documents, edit, inputs, logical_documents


def bench_case():
    proposal = edit(2219, 4)
    proposal["problem"].update(m=2, n=5888, k=32768)
    proposal = canonical(dict(proposal, solution_id="0uExample"))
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
        compute_input_type_a=12,
        compute_input_type_b=12,
        aux_type=2,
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
        scaleA_format=1,
        scaleB_format=1,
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
    case = dict(
        key=key,
        solution_uid="0uExample",
        solution_index=2219,
        kernel_name="kernel",
        solution_name="incumbent with spaces",
    )
    return proposal, dict(
        schema="optgraph.bench/1",
        provenance=device,
        cases={proposal["id"]: case},
        library_manifest_sha256="b" * 64,
        plan_sha256=sha256(encode(documents(proposal)[0])),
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
        scaleA=1,
        scaleB=1,
        scaleC=0,
        scaleD=0,
        amaxD=0,
        swizzle_a=0,
        swizzle_b=0,
        bias_vector=1,
        bias_type="f32_r",
        aux_type="f16_r",
        us=elapsed,
    )
    row["hipblaslt-Gflops"] = 2 * 2 * 5888 * 32768 / (elapsed * 1000)
    row.update(
        lda=2,
        ldb=32768,
        ldc=2,
        ldd=2,
        stride_a=65536,
        stride_b=192937984,
        stride_c=11776,
        stride_d=11776,
    )
    annotation = ""
    if "--splitk" in command:
        row["splitK"] = command[command.index("--splitk") + 1]
        annotation = f" (Custom tuning: GSU: {row['splitK']})"
    if "--wgm" in command:
        row["wgm"] = command[command.index("--wgm") + 1]
        annotation = f" (Custom tuning: WGM: {row['wgm']})"
    return (
        "[0]:"
        + ",".join(row)
        + "\n    "
        + ",".join(map(str, row.values()))
        + "\n    --Solution index: 2219\n    --Solution UID: 0uExample\n"
        f"    --Solution name:  incumbent with spaces{annotation}\n"
        "    --kernel name: kernel; reduction helper\n"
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
    record = BenchVerifier(manifest, executable=sys.executable).verify(proposal)
    assert len(calls) == 10 and ["--splitk" in call for call in calls] == [False, True] * 5
    assert [call[1:] for call in calls] == [call[1:] for call in record["argv"]]
    assert record["decision"] == "unresolved" and record["bitwise_ok"] is None
    assert record["dispersion_log"] == math.hypot(*record["sd_log"].values())
    assert record["ln_ratio"] == math.log(9 / 10) and record["s_median_us"] == 10
    assert sys.executable.encode() not in encode(record)
    assert record["binary_sha256"] == sha256(Path(sys.executable).read_bytes())


@pytest.mark.parametrize(
    "bad",
    [
        "wrong-kernel",
        "wrong-solution",
        "wrong-uid",
        "no-override",
        "unsupported",
        "ambiguous",
        "failed",
    ],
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
                "wrong-solution": text.replace("incumbent with spaces", "other"),
                "wrong-uid": text.replace("0uExample", "0uOther"),
                "ambiguous": text + text,
                "unsupported": text + "not supported\n",
                "no-override": printed([], 9),
            }[bad]
        return SimpleNamespace(stdout=text)

    monkeypatch.setattr(subprocess, "run", run)
    record = BenchVerifier(manifest, executable=sys.executable).verify(proposal)
    assert record["decision"] == "error" and record["ln_ratio"] is None
    assert len(calls) == 2


def test_provenance_is_an_allowlist():
    _, manifest = bench_case()
    manifest["provenance"]["extra"] = "reject"
    with pytest.raises(SchemaError):
        BenchVerifier(manifest)


@pytest.mark.parametrize(
    "field,value",
    [
        ("compute_input_type_a", 999),
        ("compute_input_type_b", 11),
        ("aux_type", 42),
        ("scaleB_format", 0),
        ("bias_type", 1),
        ("gcnArchName", "gfx950"),
        ("bias_stride", 1),
        ("stride_d", 8),
        ("sm_count_target", 1),
        ("scaleE", 1),
    ],
)
def test_reject_keys_the_argv_cannot_represent(field, value):
    proposal, manifest = bench_case()
    case = manifest["cases"][proposal["id"]]
    case["key"][field] = value
    with pytest.raises(SchemaError):
        check_case(case, "gfx942", proposal)


@pytest.mark.parametrize("arch,units", [("gfx942", 228), ("gfx950", 304)])
def test_auto_gsu_requires_the_planner_device_profile(arch, units):
    explicit, manifest = bench_case()
    case = manifest["cases"][explicit["id"]]
    changes = {
        "AutoGSU": [-1, explicit["from"]],
        "WorkspaceCheck": [[4, 0, explicit["from"]], [4, 0, explicit["to"]]],
    }
    automatic = canonical(dict(explicit, derived_changes=changes))
    case["key"]["gcnArchName"] = "gfx942:sramecc+:xnack-"
    check_case(case, "gfx942", automatic)
    case["key"].update(gcnArchName=arch, CUs=units)
    check_case(case, arch, explicit)
    with pytest.raises(SchemaError, match="AutoGSU"):
        check_case(case, arch, automatic)


def test_no_bias_defaults_and_loaded_identity():
    proposal, manifest = bench_case()
    case = manifest["cases"][proposal["id"]]
    case["key"].update(gcnArchName="gfx942:sramecc+:xnack-", bias_vector=0, epilogue=1, bias_type=2)
    check_case(case, "gfx942", proposal)
    for uid in ("0uOther", "0u0Example", "0uzzzzzzzzzzz", None):
        with pytest.raises(SchemaError):
            check_case(dict(case, solution_uid=uid), "gfx942", proposal)
    case["key"]["bias_type"] = 0
    with pytest.raises(SchemaError):
        check_case(case, "gfx942", proposal)


def test_complete_listing_normalizes_suffix_but_not_a_different_symbol():
    proposal, manifest = bench_case()
    baseline, changed = bench_argv(proposal, manifest["cases"][proposal["id"]]["key"])
    output = printed(changed, 9)
    assert (
        parse_timing(output, changed, "", "0uExample", solution_name="incumbent with spaces") == 9
    )
    assert (
        parse_timing(
            output,
            changed,
            "",
            "0uExample",
            stage_digests=[sha256(b"kernel"), sha256(b"reduction helper")],
        )
        == 9
    )
    for malformed in (
        output.replace("GSU: 1", "GSU: 2"),
        output.replace(" (Custom tuning: GSU: 1)", ""),
        output.replace("2219", "2218"),
        output.replace("kernel;", "other;"),
        output.replace("; reduction", "; ; reduction"),
        output + "    --Solution index: 2219\n",
        output.replace("GSU:", "GSU?"),
    ):
        with pytest.raises(SchemaError):
            parse_timing(malformed, changed, "kernel", "0uExample")
    with pytest.raises(SchemaError):
        parse_timing(output, baseline, "kernel", "0uExample")
    wgm = dict(proposal, param="WorkGroupMapping", to=2)
    command = bench_argv(wgm, manifest["cases"][proposal["id"]]["key"])[1]
    listing = printed(command, 9)
    assert parse_timing(listing, command, "kernel", "0uExample") == 9
    with pytest.raises(SchemaError, match="custom tuning"):
        parse_timing(
            listing.replace(" (Custom tuning: WGM: 2)", ""), command, "kernel", "0uExample"
        )
    assert (
        parse_timing(
            printed(baseline, 10).replace("; reduction helper", ""), baseline, "kernel", "0uExample"
        )
        == 10
    )


def echo(output, **fields):
    lines = output.splitlines()
    names = lines[0][4:].split(",")
    values = lines[1].strip().split(",")
    for name, value in fields.items():
        values[names.index(name)] = str(value)
    lines[1] = "    " + ",".join(values)
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("output,aux", [("f8_fnuz_r", 1000), ("bf8_fnuz_r", 1001)])
@pytest.mark.parametrize("scaled_bias", [True, False])
def test_fnuz_output_key_and_listing(output, aux, scaled_bias):
    proposal, manifest = bench_case()
    case = manifest["cases"][proposal["id"]]
    key = case["key"]
    scalar = int(scaled_bias)
    key.update(
        b_type="f8_fnuz_r",
        compute_input_type_b=11,
        c_type=output,
        d_type=output,
        aux_type=aux,
        bias_vector=scalar,
        bias_type=0 if scaled_bias else 2,
        epilogue=4 if scaled_bias else 1,
        scaleA_format=scalar,
        scaleB_format=scalar,
        scaleA=scalar,
        scaleB=scalar,
        scaleC=scalar,
        scaleD=scalar,
    )
    check_case(case, "gfx942", proposal)
    for change in (
        {"aux_type": 1001 if aux == 1000 else 1000},
        {"aux_type": 11 if aux == 1000 else 12},
        {"bias_type": 2 if scaled_bias else 0},
        {"bias_type": aux},
        {"scaleA_format": 1 - scalar},
        {"scaleB_format": 2},
        {"scaleC": 2},
        {"compute_input_type_b": 1000},
        {"c_type": "f16_r"},
        {"c_type": "f8_r", "d_type": "f8_r", "aux_type": 28},
        {
            "a_type": "f16_r",
            "b_type": "f16_r",
            "compute_input_type_a": 4,
            "compute_input_type_b": 4,
        },
    ):
        with pytest.raises(SchemaError):
            check_case(dict(case, key={**key, **change}), "gfx942", proposal)
    with pytest.raises(SchemaError):
        check_case(dict(case, key=dict(key, gcnArchName="gfx950")), "gfx950", proposal)

    stages = [sha256(b"kernel"), sha256(b"reduction helper")]
    for command in bench_argv(proposal, key):
        listing = echo(
            printed(command, 9),
            b_type="f8_fnuz_r",
            c_type=output,
            d_type=output,
            aux_type=output,
            bias_vector=scalar,
            bias_type="f32_r" if scaled_bias else "f16_r",
            scaleA=scalar,
            scaleB=scalar,
            scaleC=scalar,
            scaleD=scalar,
        )
        assert parse_timing(listing, command, "kernel", "0uExample", stage_digests=stages) == 9
        for field, wrong in (
            ("aux_type", "f16_r"),
            ("bias_type", output),
            ("bias_vector", 1 - scalar),
            ("scaleA", 1 - scalar),
            ("scaleB", 1 - scalar),
            ("scaleC", 1 - scalar),
            ("scaleD", 1 - scalar),
            ("amaxD", 1),
            ("swizzle_a", 1),
            ("swizzle_b", 1),
        ):
            with pytest.raises(SchemaError, match="bench problem mismatch"):
                parse_timing(
                    echo(listing, **{field: wrong}),
                    command,
                    "kernel",
                    "0uExample",
                    stage_digests=stages,
                )


@pytest.mark.parametrize(
    "field",
    [
        "lda",
        "ldb",
        "ldc",
        "ldd",
        "stride_a",
        "stride_b",
        "stride_c",
        "stride_d",
        "bias_vector",
        "bias_type",
        "aux_type",
        "scaleA",
        "scaleB",
        "scaleC",
        "scaleD",
        "swizzle_a",
        "swizzle_b",
        "amaxD",
    ],
)
def test_wrong_echo_rejected_even_with_correct_identity_and_stages(field):
    proposal, manifest = bench_case()
    key = manifest["cases"][proposal["id"]]["key"]
    stages = [sha256(b"kernel"), sha256(b"reduction helper")]
    for command in bench_argv(proposal, key):
        valid = printed(command, 10)
        wrong = (
            "bf16_r"
            if field.endswith("_type")
            else int(field in ("scaleC", "scaleD", "swizzle_a", "swizzle_b", "amaxD"))
        )
        changed = echo(valid, **{field: wrong})
        assert changed != valid
        with pytest.raises(SchemaError, match="bench problem mismatch"):
            parse_timing(changed, command, "kernel", "0uExample", stage_digests=stages)


def test_transposed_dense_echo_without_bias():
    proposal, manifest = bench_case()
    key = manifest["cases"][proposal["id"]]["key"]
    key.update(
        transA="T",
        transB="T",
        lda=32768,
        ldb=5888,
        bias_vector=0,
        epilogue=1,
        bias_type=2,
        scaleA=0,
        scaleB=0,
        scaleA_format=0,
        scaleB_format=0,
    )
    check_case(manifest["cases"][proposal["id"]], "gfx942", proposal)
    command = bench_argv(proposal, key)[0]
    output = echo(
        printed(command, 10),
        transA="T",
        transB="T",
        lda=32768,
        ldb=5888,
        bias_vector=0,
        bias_type="f16_r",
        scaleA=0,
        scaleB=0,
    )
    assert key["stride_c"] == 0
    assert parse_timing(output, command, "kernel", "0uExample") == 10
    with pytest.raises(SchemaError, match="bench problem mismatch"):
        parse_timing(echo(output, stride_c=0), command, "kernel", "0uExample")


def test_resume_preserves_slots_and_rejects_changed_inputs(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    calls = []
    hold = tmp_path / "hold"

    def run(command, **kwargs):
        calls.append(command)
        if len(calls) == 3:
            hold.touch()
        return SimpleNamespace(stdout=printed(command, 9 if "--splitk" in command else 10))

    monkeypatch.setattr(subprocess, "run", run)
    verifier = BenchVerifier(
        manifest, executable=sys.executable, checkpoint_dir=tmp_path, hold_file=hold
    )
    with pytest.raises(Paused):
        verifier.verify(proposal)
    assert len(calls) == 3
    hold.unlink()
    complete = BenchVerifier(manifest, executable=sys.executable, checkpoint_dir=tmp_path).verify(
        proposal
    )
    assert complete["decision"] == "win" and [call[1:] for call in calls] == [
        call[1:] for call in complete["argv"]
    ]
    assert verifier.verify(proposal) == complete and len(calls) == 10
    with pytest.raises(SchemaError):
        verifier.verify(dict(proposal, to=3))
    assert len(calls) == 10


def test_failed_slot_is_terminal_on_resume(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    calls = []

    def fail(command, **kwargs):
        calls.append(command)
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", fail)
    verifier = BenchVerifier(manifest, executable=sys.executable, checkpoint_dir=tmp_path)
    first = verifier.verify(proposal)
    assert first["decision"] == "error" and verifier.verify(proposal) == first
    assert len(calls) == 1


def test_missing_binary_does_not_start_or_poison_an_edit(tmp_path):
    proposal, manifest = bench_case()
    executable = tmp_path / "absent"
    receipts = tmp_path / "slots"
    with pytest.raises(FileNotFoundError):
        BenchVerifier(manifest, executable=str(executable), checkpoint_dir=receipts)
    assert not receipts.exists()


def test_manifest_bound_to_entire_plan_before_any_launch(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    config = tmp_path / "bench.json"
    config.write_bytes(encode(manifest))
    args = inputs(tmp_path, proposal)
    plan = decode(Path(args[1]).read_bytes())
    plan["equivalence"] = [dict(level="active_signature", members=["first", "second"])]
    Path(args[1]).write_bytes(encode(plan))
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("launched"))
    assert (
        main(
            [
                "run",
                *args,
                "--verifier",
                "bench",
                "--bench-input",
                str(config),
                "--bench",
                sys.executable,
                "--checkpoint-dir",
                str(tmp_path / "slots"),
            ]
        )
        == 5
    )
    assert not (tmp_path / "slots").exists()


def test_interrupted_slot_refuses_without_retry(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    calls = []

    def interrupt(command, **kwargs):
        calls.append(command)
        receipt = decode((tmp_path / (proposal["id"] + ".json")).read_bytes())
        assert receipt["pending"] == len(calls) - 1
        if len(calls) == 2:
            raise KeyboardInterrupt
        return SimpleNamespace(stdout=printed(command, 10))

    monkeypatch.setattr(subprocess, "run", interrupt)
    verifier = BenchVerifier(manifest, executable=sys.executable, checkpoint_dir=tmp_path)
    with pytest.raises(KeyboardInterrupt):
        verifier.verify(proposal)
    refused = verifier.verify(proposal)
    assert refused["decision"] == "error" and "unknown outcome" in refused["detail"]
    assert verifier.verify(proposal) == refused and len(calls) == len(refused["argv"]) == 2


def test_witness_lane_and_ungated_sign(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    case = manifest["cases"][proposal["id"]]
    commands = bench_argv(proposal, case["key"])
    stages = {arm: [sha256(b"kernel"), sha256(b"reduction helper")] for arm in "ST"}
    verifier = BenchVerifier(manifest, executable=sys.executable, checkpoint_dir=tmp_path)
    record = dict(result(proposal, "bench", verifier.device, 1), solution_uid=case["solution_uid"])

    def run(command, **kwargs):
        return SimpleNamespace(stdout=printed(command, 9.99 if "--splitk" in command else 10))

    monkeypatch.setattr(subprocess, "run", run)
    checked = verifier.run_pair(record, commands, lane=3, stage_digests=stages)
    assert checked["lane"] == 3 and checked["stage_digests"] == stages
    assert checked["decision"] == "unresolved" and checked["ln_ratio"] < 0
    assert checked["argv"] == commands * 5
    with pytest.raises(SchemaError, match="inputs changed"):
        verifier.run_pair(record, commands, lane=4, stage_digests=stages)


def test_resume_binds_binary_and_manifest(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    executable = tmp_path / "bench"
    executable.write_bytes(b"first")
    executable.chmod(0o700)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=printed(command, 10))

    monkeypatch.setattr(subprocess, "run", run)

    def resume(config):
        return BenchVerifier(config, executable=str(executable), checkpoint_dir=tmp_path).verify(
            proposal
        )

    assert resume(manifest)["decision"] == "unresolved"
    with pytest.raises(SchemaError, match="inputs changed"):
        resume(dict(manifest, library_manifest_sha256="a" * 64))
    executable.write_bytes(b"second")
    with pytest.raises(SchemaError, match="inputs changed"):
        resume(manifest)
    assert len(calls) == 10


def test_damaged_samples_cannot_turn_a_loss_into_a_win(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=printed(command, 11 if "--splitk" in command else 10))

    monkeypatch.setattr(subprocess, "run", run)
    verifier = BenchVerifier(manifest, executable=sys.executable, checkpoint_dir=tmp_path)
    assert verifier.verify(proposal)["decision"] == "loss"
    path = tmp_path / (proposal["id"] + ".json")
    receipt = decode(path.read_bytes())
    receipt["samples"][1::2] = [9] * 5
    path.write_bytes(encode(receipt))
    with pytest.raises(SchemaError, match="checkpoint checksum"):
        verifier.verify(proposal)
    assert len(calls) == 10


@pytest.mark.parametrize(
    "elapsed,exit_code", [(9, 0), (10, 3), (11, 3), (None, 4), ([9.8, 30, 2, 9.8, 9.8], 3)]
)
def test_only_measured_winners_ship(tmp_path, monkeypatch, elapsed, exit_code):
    proposal, manifest = bench_case()
    config = tmp_path / "bench.json"
    config.write_bytes(encode(manifest))
    overlay = tmp_path / "overlay.csv"
    edited = iter(elapsed if isinstance(elapsed, list) else [elapsed] * 5)

    def run(command, **kwargs):
        if elapsed is None:
            raise subprocess.TimeoutExpired(command, 10)
        return SimpleNamespace(
            stdout=printed(command, next(edited) if "--splitk" in command else 10)
        )

    monkeypatch.setattr(subprocess, "run", run)
    assert (
        main(
            [
                "run",
                *inputs(tmp_path, proposal),
                "--verifier",
                "bench",
                "--bench-input",
                str(config),
                "--bench",
                sys.executable,
                "--checkpoint-dir",
                str(tmp_path / "slots"),
                "--overlay",
                str(overlay),
            ]
        )
        == exit_code
    )
    assert overlay.exists() == (exit_code == 0)


def test_cli_bench_and_cache(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    loaded = manifest["cases"].pop(proposal["id"])
    proposal = canonical(dict(proposal, solution_index=17, kernel_name="file_name"))
    manifest["cases"][proposal["id"]] = loaded
    manifest["plan_sha256"] = sha256(encode(documents(proposal)[0]))
    config = tmp_path / "bench.json"
    config.write_bytes(encode(manifest))
    report_path = tmp_path / "report.json"
    overlay = tmp_path / "synthetic.csv"

    def run(command, **kwargs):
        return SimpleNamespace(stdout=printed(command, 9 if "--splitk" in command else 10))

    monkeypatch.setattr(subprocess, "run", run)
    assert (
        main(
            [
                "run",
                *inputs(tmp_path, proposal),
                "--verifier",
                "bench",
                "--bench-input",
                str(config),
                "--bench",
                sys.executable,
                "--checkpoint-dir",
                str(tmp_path / "slots"),
                "--output",
                str(report_path),
                "--overlay",
                str(overlay),
            ]
        )
        == 0
    )
    report = decode(report_path.read_bytes())
    assert report["candidates"][0]["edit"]["solution_index"] == 17
    assert report["emitted"][0]["solution_index"] == 2219
    assert report["emitted"][0]["solution_uid"] == 849798722102
    assert report["emitted"][0]["kernel_name"] == "kernel"
    assert report["emitted"][0]["solution_name"] == "incumbent with spaces"
    assert report["emitted"][0]["verify_sha256"] == sha256(encode(report["verification"][0]))
    assert cache_bytes(report["emitted"]) == overlay.read_bytes()
    with pytest.raises(SchemaError, match="changed cache row"):
        cache_bytes([dict(report["emitted"][0], gsu=13)])
    replay = tmp_path / "again.csv"
    assert main(["emit", "--report", str(report_path), "--overlay", str(replay)]) == 0
    assert replay.read_bytes() == overlay.read_bytes()
    assert main(["emit", "--report", str(report_path), "--overlay", str(replay)]) == 2
    assert replay.read_bytes() == overlay.read_bytes()
    replay.unlink()
    assert main(["emit", "--dry-run", "--report", str(report_path), "--overlay", str(replay)]) == 0
    assert not replay.exists()
    changed = deepcopy(report)
    deviations = changed["verification"][0]["sd_log"]
    deviations["T"] = math.nextafter(deviations["T"], math.inf)
    changed["proof_sha256"] = proof_digest(changed, context_digest(changed))
    with pytest.raises(SchemaError, match="inconsistent verification result"):
        overlay_rows(changed)
    for path, value in (
        (("candidates", 0, "edit", "kernel_name"), "different"),
        (("source", "logic_file"), "different.yaml"),
        (("inputs", "scores"), "c" * 64),
        (("verification", 0, "provenance", "power_cap_w"), 600),
        (("verification", 0, "key", "CUs"), 2),
        (("verification", 0, "solution_uid"), "0uOther"),
        (("verification", 0, "solution_name"), "another"),
        (("verification", 0, "t_median_us"), 2),
        (("verification", 0, "dispersion_log"), 0.5),
        (("noise_floor_pct",), 0),
    ):
        changed = deepcopy(report)
        parent = changed
        for key in path[:-1]:
            parent = parent[key]
        parent[path[-1]] = value
        report_path.write_bytes(encode(changed))
        assert main(["emit", "--report", str(report_path), "--overlay", str(replay)]) == 5
        assert not replay.exists()


def test_complete_lane_delivery_and_replay(tmp_path, monkeypatch):
    removal, manifest = bench_case()
    mapping = canonical(dict(removal, param="WorkGroupMapping", direction="change", to=2))
    manifest["cases"][mapping["id"]] = manifest["cases"][removal["id"]]
    manifest["plan_sha256"] = sha256(encode(documents(mapping, removal)[0]))
    config = tmp_path / "bench.json"
    config.write_bytes(encode(manifest))
    args = [
        "run",
        *inputs(tmp_path, mapping, removal),
        "--verifier",
        "bench",
        "--bench-input",
        str(config),
        "--bench",
        sys.executable,
        "--checkpoint-dir",
        str(tmp_path / "slots"),
    ]
    paths = [tmp_path / f"worker{idx}.json" for idx in range(3)]
    overlay = tmp_path / "cache.csv"
    merged = tmp_path / "merged.json"
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        elapsed = 8 if "--wgm" in command else (9 if "--splitk" in command else 10)
        return SimpleNamespace(stdout=printed(command, elapsed))

    monkeypatch.setattr(subprocess, "run", run)
    assert main([*args, "--lane", "0/3", "--overlay", str(overlay)]) == 2
    assert not calls and not overlay.exists()
    for index, path in enumerate(paths):
        expected = 3 if index == 2 else 0
        assert main([*args, "--lane", f"{index}/3", "--output", str(path)]) == expected
        assert not decode(path.read_bytes())["emitted"]

    def emit(*reports):
        sources = [item for path in reports for item in ("--report", str(path))]
        return main(["emit", *sources, "--output", str(merged), "--overlay", str(overlay)])

    for selection in (paths[:1], paths[:2], [paths[0], paths[1], paths[0]]):
        assert emit(*selection) == 5 and not overlay.exists()
    assert emit(*reversed(paths)) == 0
    original = merged.read_bytes()
    cache = overlay.read_bytes()
    report = decode(original)
    assert [item["edit_id"] for item in report["verification"]] == report["ranking"]
    assert len(report["emitted"]) == 1
    winner = report["emitted"][0]
    assert winner["gsu"] == 1 and winner["wgm"] is None and winner["us"] == 9
    for selection in (paths, [merged]):
        overlay.unlink()
        assert emit(*selection) == 0
        assert merged.read_bytes() == original and overlay.read_bytes() == cache
    assert len(calls) == 20

    overlay.unlink()
    second = decode(paths[1].read_bytes())
    changed = deepcopy(second)
    changed["noise_floor_pct"] = 2
    paths[1].write_bytes(encode(changed))
    assert emit(*paths) == 5 and not overlay.exists()
    second["verification"][0]["solution_uid"] = "0uOther"
    paths[1].write_bytes(encode(second))
    assert emit(*paths) == 5 and not overlay.exists()


def test_atomic_cache_failure_leaves_no_destination(tmp_path, monkeypatch):
    from ..cache_export import write_overlay

    destination = tmp_path / "new.csv"

    def fail(_):
        assert not destination.exists()
        raise OSError("write failure")

    monkeypatch.setattr("os.fsync", fail)
    with pytest.raises(OSError, match="write failure"):
        write_overlay(destination, [])
    assert not list(tmp_path.iterdir())


def test_logical_id_cannot_reuse_proof_after_evidence_change(tmp_path, monkeypatch):
    proposal, manifest = bench_case()
    loaded = manifest["cases"].pop(proposal["id"])
    plan, scores = logical_documents(proposal)
    manifest["cases"][proposal["id"]] = loaded
    manifest["plan_sha256"] = sha256(encode(plan))
    paths = [tmp_path / name for name in ("plan", "scores", "bench", "report")]
    for path, payload in zip(paths, [plan, scores, manifest]):
        path.write_bytes(encode(payload))
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=printed(command, 9 if "--splitk" in command else 10))

    monkeypatch.setattr(subprocess, "run", run)
    args = [
        "verify",
        "--edits",
        str(paths[0]),
        "--scores",
        str(paths[1]),
        "--bench-input",
        str(paths[2]),
        "--bench",
        sys.executable,
        "--checkpoint-dir",
        str(tmp_path / "slots"),
        "--verifier",
        "bench",
        "--output",
        str(paths[3]),
    ]
    assert main(args) == 0
    assert main(["emit", "--report", str(paths[3])]) == 0
    report = decode(paths[3].read_bytes())
    report["candidates"][0]["edit"]["active_signature"] = "f" * 64
    paths[3].write_bytes(encode(report))
    assert main(["emit", "--report", str(paths[3])]) == 5
    proposal["active_signature"] = "f" * 64
    scores["provenance"]["input_sha256"] = sha256(encode(plan))
    paths[0].write_bytes(encode(plan))
    paths[1].write_bytes(encode(scores))
    assert main(args) == 5
    manifest["plan_sha256"] = sha256(encode(plan))
    paths[2].write_bytes(encode(manifest))
    assert main(args) == 5
    assert len(calls) == 10
