# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-compile indexed verification. See README.md for the E1b freeze and sources."""

import hashlib
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from .checkpoint import Paused, checkpoint
from .contracts import SchemaError, document, edit_id, encode, fields, is_hex, require, sha256
from .verify import REPEATS, measure, result, validate_provenance

WORKSPACE = 256 * 1024 * 1024
TIMING = ["-j", "4", "-i", "48", "--use_gpu_timer"]
TYPES = ("a_type", "b_type", "c_type", "d_type", "compute_type")
SCALES = ("scaleA", "scaleB", "scaleC", "scaleD")
COMPUTE_INPUT = {"f32_r": 0, "f16_r": 4, "bf16_r": 7, "f8_fnuz_r": 11, "bf8_fnuz_r": 12}
HIP_TYPE = {"f32_r": 0, "f16_r": 2, "bf16_r": 14, "f8_fnuz_r": 1000, "bf8_fnuz_r": 1001}
FNUZ = {"f8_fnuz_r", "bf8_fnuz_r"}

KEY_COLUMNS = """transA transB m n k batch_count a_type b_type c_type d_type compute_type
compute_input_type_a compute_input_type_b lda ldb ldc ldd stride_a stride_b stride_c stride_d
lde stride_e batch_mode epilogue gradient bias_type bias_stride bias_vector aux_type scaleA_format
scaleB_format scaleA scaleB scaleC scaleD scaleE scaleAlphaVec amaxD peerD swizzle_a swizzle_b
streamk_tile_scheduling sm_count_target uniform_summation_order gcnArchName CUs""".split()


def dense_layout(rows, cols, depth, trans_a, trans_b):
    return dict(
        lda=rows if trans_a == "N" else depth,
        ldb=depth if trans_b == "N" else cols,
        ldc=rows,
        ldd=rows,
        stride_a=rows * depth,
        stride_b=depth * cols,
        stride_c=rows * cols,
        stride_d=rows * cols,
    )


def default_bias(input_type, output_type):
    if input_type in FNUZ:
        return "bf16_r" if output_type in ("f32_r", "bf16_r") else "f16_r"
    return output_type


def check_key(key, arch, edit):
    """Only admit keys expressible by the dense, strided E1b call profile."""
    require(
        isinstance(key, dict) and set(key) == set(KEY_COLUMNS), "expected the full tuning cache key"
    )
    for name in set(KEY_COLUMNS) - {"transA", "transB", *TYPES, "gcnArchName"}:
        require(type(key[name]) is int, "non-integer tuning cache field")
    shape = edit["problem"]
    device = key["gcnArchName"]
    require(
        isinstance(device, str)
        and re.fullmatch(r"gfx[0-9a-f]+(?::sramecc[+-])?(?::xnack[+-])?", device)
        and device.split(":")[0] == arch
        and 0 < key["CUs"] < 2**31,
        "device mismatch",
    )
    if "AutoGSU" in edit.get("derived_changes", {}):
        require(arch == "gfx942" and key["CUs"] == 304, "AutoGSU requires gfx942 with 304 CUs")
    require(
        all(key[name] == shape[name] for name in ("m", "n", "k"))
        and key["batch_count"] == shape["batch"],
        "shape mismatch",
    )
    require(key["transA"] in ("N", "T") and key["transB"] in ("N", "T"), "unsupported transpose")
    layout = dense_layout(key["m"], key["n"], key["k"], key["transA"], key["transB"])
    for name, value in layout.items():
        if shape["batch"] == 1 and name.startswith("stride_"):
            value = 0
        require(key[name] == value, "unsupported layout")
    require(
        all(isinstance(key[name], str) and key[name] in COMPUTE_INPUT for name in TYPES)
        and (key["a_type"] == key["b_type"] or {key["a_type"], key["b_type"]} == FNUZ)
        and key["c_type"] == key["d_type"]
        and key["d_type"] in HIP_TYPE
        and (
            key["d_type"] not in FNUZ
            or (arch == "gfx942" and key["a_type"] in FNUZ and key["b_type"] in FNUZ)
        )
        and key["compute_type"] == "f32_r",
        "unsupported precision",
    )
    for tensor in ("a", "b"):
        require(
            key["compute_input_type_" + tensor] == COMPUTE_INPUT[key[tensor + "_type"]],
            "unsupported compute input type",
        )
    output = HIP_TYPE[key["d_type"]]
    require(key["aux_type"] == output, "unsupported aux type")
    bias = HIP_TYPE[default_bias(key["a_type"], key["d_type"])]
    require(key["uniform_summation_order"] in (0, 1, 2), "invalid summation order")
    require(all(key[name] in (0, 1) for name in SCALES), "unsupported scale")
    scalar = int(bool(key["scaleA"] or key["scaleB"]))
    require(key["scaleA_format"] == key["scaleB_format"] == scalar, "unsupported scale format")
    require(
        (key["bias_vector"] == 1 and key["bias_type"] == 0 and key["epilogue"] == 4)
        or (key["bias_vector"] == 0 and key["bias_type"] == bias and key["epilogue"] == 1),
        "unsupported epilogue",
    )
    for name in (
        "batch_mode",
        "bias_stride",
        "gradient",
        "lde",
        "stride_e",
        "scaleE",
        "scaleAlphaVec",
        "amaxD",
        "peerD",
        "swizzle_a",
        "swizzle_b",
        "streamk_tile_scheduling",
        "sm_count_target",
    ):
        require(key[name] == 0, f"unsupported {name}")


def check_case(case, arch, edit, source=None):
    """A loaded identity is not the file-local solution index or a guessed symbol."""
    fields(case, "key solution_uid solution_index kernel_name solution_name")
    require(edit["id"] == edit_id(edit, source), "noncanonical edit")
    require(valid_uid(case["solution_uid"]), "invalid loaded solution UID")
    index = case["solution_index"]
    require(type(index) is int and 0 <= index < 2**31, "invalid loaded solution index")
    for field in ("kernel_name", "solution_name"):
        name = case[field]
        require(
            isinstance(name, str)
            and name == name.strip()
            and re.fullmatch(r"[A-Za-z0-9_.+ -]+", name),
            f"invalid loaded {field}",
        )
    if "solution_id" in edit:
        require(edit["solution_id"] == case["solution_uid"], "incumbent UID mismatch")
    else:
        require(
            all(case[field] == edit[field] for field in ("kernel_name", "solution_name")),
            "unbound incumbent identity",
        )
    check_key(case["key"], arch, edit)


def bench_argv(edit, key, *, solution_index=None):
    """Two arms. S uses the solution defaults; T changes exactly one argument."""
    shape = edit["problem"]
    require(
        edit["legal"] and edit["runtime_expressible"] and not edit["reject_reasons"],
        "not a legal runtime edit",
    )
    require(1 <= edit["to"] <= 255, "override outside bench range")
    base = [
        "hipblaslt-bench",
        "-m",
        str(shape["m"]),
        "-n",
        str(shape["n"]),
        "-k",
        str(shape["k"]),
        "--batch_count",
        str(shape["batch"]),
    ]
    for name in ("transA", "transB", *TYPES):
        base.extend(["--" + name, key[name]])
    base.extend(
        [
            "--alpha",
            "1",
            "--beta",
            "0",
            "--c_equal_d",
            "--api_method",
            "cpp",
            "--algo_method",
            "index",
            "--solution_index",
            str(edit["solution_index"] if solution_index is None else solution_index),
            "--print_kernel_info",
            "--uniform_summation_order",
            str(key["uniform_summation_order"]),
            "--workspace",
            str(WORKSPACE),
        ]
    )
    if key["bias_vector"]:
        base.extend(["--bias_vector", "--bias_type", "f32_r"])
    for name in SCALES:
        if key[name]:
            base.extend(["--" + name, "1"])
    override = (
        ["--splitk", str(edit["to"])]
        if edit["param"] == "GlobalSplitU"
        else ["--splitk", "0", "--wgm", str(edit["to"])]
    )
    return [base + TIMING, base + override + TIMING]


def uid_number(uid):
    if not isinstance(uid, str) or not re.fullmatch(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}", uid):
        return 0
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    number = 0
    for digit in uid[2:]:
        number = number * 62 + alphabet.index(digit)
    return number if number < 2**64 else 0


def valid_uid(uid):
    return uid_number(uid) != 0


def solution_identity(listing, splitk, wgm):
    """Remove only getSolutionNameFromData's terminal, argument-consistent annotation."""
    name, marker, suffix = listing.partition(" (Custom tuning: ")
    expected = []
    if splitk != "0":
        expected.append(f"GSU: {splitk}")
    if wgm != "0":
        expected.append(f"WGM: {wgm}")
    require(bool(marker) == bool(expected), "missing or unexpected custom tuning")
    if marker:
        require(suffix == ", ".join(expected) + ")", "custom tuning mismatch")
    require(name.strip() and "Custom tuning:" not in name, "invalid solution name")
    return name.strip()


def parse_timing(output, command, kernel_name, uid, *, solution_name="", stage_digests=None):
    """Reject ambiguous, failed, wrong-kernel and wrong-problem output, even at exit 0."""

    def option(flag, default=None):
        return command[command.index(flag) + 1] if flag in command else default

    lines = output.splitlines()
    headers = [index for index, line in enumerate(lines) if re.match(r"\s*\[\d+\]:", line)]
    require(len(headers) == 1 and headers[0] + 1 < len(lines), "ambiguous result")
    index = headers[0]
    header = lines[index].strip()
    require(header.startswith("[0]:"), "unexpected result ordinal")
    names = [name.strip() for name in header[4:].split(",")]
    values = [value.strip() for value in lines[index + 1].split(",")]
    require(len(set(names)) == len(names) == len(values), "invalid result columns")
    row = dict(zip(names, values))
    identities = {}
    for position, line in enumerate(lines):
        if position in (index, index + 1):
            continue
        match = re.fullmatch(
            r"\s*--(Solution index|Solution UID|Solution name|kernel name):\s*(\S.*?)\s*", line
        )
        if match:
            name, value = match.groups()
            require(name not in identities, "duplicate solution identity")
            identities[name] = value
        else:
            require(
                line.count(",") < 8
                and not re.search(
                    r"--\s*(?:solution|kernel)\b|\b(?:fail\w*|error\w*|exception\w*|abort\w*|invalid|unsupported|not supported|nan)\b",
                    line,
                    re.I,
                ),
                "failed or ambiguous bench output",
            )
    require(
        identities.get("Solution index") == option("--solution_index")
        and valid_uid(uid)
        and identities.get("Solution UID") == uid
        and "Solution name" in identities
        and "kernel name" in identities,
        "solution identity mismatch",
    )
    name = solution_identity(
        identities["Solution name"], option("--splitk", "0"), option("--wgm", "0")
    )
    stages = [stage.strip() for stage in identities["kernel name"].split(";")]
    require(all(stages), "invalid kernel listing")
    require(stage_digests or kernel_name or solution_name, "missing launch identity")
    if stage_digests is not None:
        require(
            [sha256(stage.encode()) for stage in stages] == stage_digests, "launch symbol mismatch"
        )
    if kernel_name:
        require(stages[0] == kernel_name, "kernel name mismatch")
    if solution_name:
        require(name == solution_name, "solution name mismatch")
    expected = {name: option("--" + name) for name in ("transA", "transB", "batch_count", *TYPES)}
    expected.update({name: option("-" + name) for name in ("m", "n", "k")})
    layout = dense_layout(
        int(expected["m"]),
        int(expected["n"]),
        int(expected["k"]),
        expected["transA"],
        expected["transB"],
    )
    expected.update({name: str(value) for name, value in layout.items()})
    expected.update({name: option("--" + name, "0") for name in SCALES})
    expected.update(
        grouped_gemm="0",
        activation_type="none",
        use_gpu_timer="1",
        rotating_buffer="0",
        flush="0",
        bias_vector="1" if "--bias_vector" in command else "0",
        bias_type=option("--bias_type", default_bias(expected["a_type"], expected["d_type"])),
        aux_type=expected["d_type"],
        amaxD="0",
        swizzle_a="0",
        swizzle_b="0",
    )
    require(
        all(row.get(name) == value for name, value in expected.items()), "bench problem mismatch"
    )
    require(
        row.get("splitK", "0") == option("--splitk", "0")
        and row.get("wgm", "0") == option("--wgm", "0"),
        "runtime override mismatch",
    )
    require(float(row["alpha"]) == 1 and float(row["beta"]) == 0, "scalar mismatch")
    elapsed = float(row["us"])
    require(0 < elapsed < math.inf, "invalid time")
    rate = (
        2 * math.prod(int(row[name]) for name in ("m", "n", "k", "batch_count")) / (elapsed * 1000)
    )
    require(math.isclose(float(row["hipblaslt-Gflops"]), rate, rel_tol=0.01), "inconsistent rate")
    return elapsed


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def capture_slot(argv, env, directory, evidence):
    """Keep exact stdout only for a private fixed-pair audit, never in a public record."""
    path = directory / f"{evidence['slot']}-{evidence['arm']}.log"
    with path.open("xb") as stream:
        try:
            process = subprocess.run(
                argv, env=env, timeout=10, stdout=stream, stderr=subprocess.PIPE
            )
            evidence["code"] = process.returncode
        finally:
            stream.flush()
            os.fsync(stream.fileno())
            raw = path.read_bytes()
            evidence["sha256"] = sha256(raw)
    require(process.returncode == 0, "bench call failed")
    require(
        not re.search(
            rb"\b(error|failed|exception|abort|unsupported|invalid)\b", process.stderr, re.I
        ),
        "bench stderr failure",
    )
    return raw.decode("utf-8")


class BenchVerifier:
    def __init__(
        self,
        manifest,
        noise_floor_pct=1.0,
        executable="hipblaslt-bench",
        *,
        arch=None,
        source=None,
        context_sha256=None,
        checkpoint_dir=None,
        hold_file=None,
    ):
        document(manifest, "bench", "provenance cases library_manifest_sha256")
        validate_provenance(manifest["provenance"])
        self.library_sha256 = manifest["library_manifest_sha256"]
        require(is_hex(self.library_sha256), "invalid loaded-library manifest digest")
        self.device = manifest["provenance"]
        self.cases = manifest["cases"]
        require(isinstance(self.cases, dict), "invalid bench cases")
        self.arch = arch
        self.source = source
        self.context_sha256 = context_sha256
        self.manifest_sha256 = sha256(encode(manifest))
        self.floor = noise_floor_pct
        resolved = shutil.which(executable)
        if not resolved:
            raise FileNotFoundError("missing bench executable")
        self.executable = str(Path(resolved).resolve(strict=True))
        self.binary_sha256 = file_sha256(self.executable)
        self.checkpoint_dir = checkpoint_dir
        self.hold_file = hold_file

    def check(self, edit):
        case = self.cases.get(edit["id"])
        if case is not None:
            fields(case, "key")
            fields(case["key"], "gcnArchName")
            arch = self.arch or str(case["key"]["gcnArchName"]).partition(":")[0]
            check_case(case, arch, edit, self.source)
        return case

    def verify(self, edit):
        record = result(edit, "bench", self.device, self.floor)
        case = self.check(edit)
        if case is None:
            return dict(record, detail="no bench case for edit")
        commands = bench_argv(edit, case["key"], solution_index=case["solution_index"])
        record.update(
            {
                name: case[name]
                for name in (
                    "key",
                    "solution_uid",
                    "solution_index",
                    "kernel_name",
                    "solution_name",
                )
            }
        )
        return self.run_pair(
            record, commands, kernel_name=case["kernel_name"], solution_name=case["solution_name"]
        )

    def run_pair(
        self,
        record,
        commands,
        *,
        kernel_name="",
        solution_name="",
        stage_digests=None,
        lane=None,
        environment=None,
        log_dir=None,
    ):
        """Run a fixed pair, optionally checking every symbol against untimed launch witnesses."""
        require(
            len(commands) == 2 and valid_uid(record["solution_uid"]), "invalid paired benchmark"
        )
        require(kernel_name or stage_digests, "missing launch identity")
        if not os.access(self.executable, os.X_OK):
            raise FileNotFoundError("missing bench executable")
        if stage_digests is not None:
            require(self.checkpoint_dir is not None, "frozen pairs require a checkpoint directory")
            require(type(lane) is int and lane >= 0, "missing witness lane")
            fields(stage_digests, "S T")
            for arm in "ST":
                stages = stage_digests[arm]
                require(
                    isinstance(stages, list) and stages and all(is_hex(stage) for stage in stages),
                    "invalid launch witness",
                )
            record = dict(record, lane=lane, stage_digests=stage_digests)
        record = dict(
            record,
            binary_sha256=self.binary_sha256,
            manifest_sha256=self.manifest_sha256,
            library_manifest_sha256=self.library_sha256,
        )
        if self.context_sha256 is not None:
            record["context_sha256"] = self.context_sha256
        binding = dict(
            record=record,
            commands=commands,
            kernel_name=kernel_name,
            solution_name=solution_name,
            stages=stage_digests,
            retain_stdout=log_dir is not None,
        )
        env = {
            name: value
            for name, value in (os.environ if environment is None else environment).items()
            if not name.startswith("HIPBLASLT_TUNING_")
        }
        whole_pair = stage_digests is not None
        with checkpoint(self.checkpoint_dir, record["edit_id"], binding, whole_pair=whole_pair) as (
            state,
            save,
        ):
            samples = state["samples"]
            if log_dir is not None:
                require(whole_pair, "private audit logs require a launch witness")
                log_dir.mkdir(parents=True, exist_ok=True)
                record["slots"] = state.setdefault("slots", [])
            for slot in range(len(samples), 2 * REPEATS):
                if state["failure"]:
                    break
                if (
                    (not whole_pair or slot == 0)
                    and self.hold_file is not None
                    and self.hold_file.exists()
                ):
                    raise Paused("benchmark on hold")
                command = commands[slot % 2]
                argv = [self.executable, *command[1:]]
                if log_dir is not None:
                    evidence = dict(slot=slot, arm="ST"[slot % 2], code=None, sha256=None, us=None)
                    record["slots"].append(evidence)
                state.update(pending=slot, attempted=slot + 1)
                save()
                try:
                    if log_dir is not None:
                        output = capture_slot(argv, env, log_dir, evidence)
                    else:
                        output = subprocess.run(
                            argv,
                            env=env,
                            check=True,
                            timeout=10,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                        ).stdout
                    samples.append(
                        parse_timing(
                            output,
                            command,
                            kernel_name,
                            record["solution_uid"],
                            solution_name=solution_name,
                            stage_digests=(
                                None if stage_digests is None else stage_digests["ST"[slot % 2]]
                            ),
                        )
                    )
                    if log_dir is not None:
                        evidence["us"] = samples[-1]
                except (
                    OSError,
                    subprocess.SubprocessError,
                    ValueError,
                    KeyError,
                    OverflowError,
                ) as error:
                    state["failure"] = (
                        str(error) if isinstance(error, SchemaError) else "bench call failed"
                    )
                state["pending"] = None
                save()
            record = dict(record, argv=(commands * REPEATS)[: state["attempted"]])
            if state["failure"]:
                return dict(record, detail=state["failure"], completed_us=samples)
            return measure(
                record,
                [dict(S=base, T=edited) for base, edited in zip(samples[::2], samples[1::2])],
            )
