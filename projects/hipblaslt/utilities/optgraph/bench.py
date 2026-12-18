# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-compile indexed verification. See README.md for the E1b freeze and sources."""

import math
import os
import re
import subprocess

from .checkpoint import Paused, checkpoint
from .contracts import SchemaError, document, fields, require, sha256
from .verify import REPEATS, measure, result, validate_provenance

WORKSPACE = 256 * 1024 * 1024
TIMING = ["-j", "4", "-i", "48", "--use_gpu_timer"]
TYPES = ("a_type", "b_type", "c_type", "d_type", "compute_type")
SCALES = ("scaleA", "scaleB", "scaleC", "scaleD")


def bench_argv(edit, key):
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
            str(edit["solution_index"]),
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


def valid_uid(uid):
    if not isinstance(uid, str) or not re.fullmatch(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}", uid):
        return False
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    number = 0
    for digit in uid[2:]:
        number = number * 62 + alphabet.index(digit)
    return number < 2**64


def solution_identity(listing, splitk, wgm):
    """Remove only getSolutionNameFromData's terminal, argument-consistent annotation."""
    name, marker, suffix = listing.partition(" (Custom tuning: ")
    if marker:
        expected = []
        if splitk != "0":
            expected.append(f"GSU: {splitk}")
        if wgm != "0":
            expected.append(f"WGM: {wgm}")
        require(expected and suffix == ", ".join(expected) + ")", "custom tuning mismatch")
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
    if stage_digests is not None:
        require(
            [sha256(stage.encode()) for stage in stages] == stage_digests, "launch symbol mismatch"
        )
    elif kernel_name:
        require(stages[0] == kernel_name, "kernel name mismatch")
    else:
        require(solution_name and name == solution_name, "solution name mismatch")
    expected = {name: option("--" + name) for name in ("transA", "transB", "batch_count", *TYPES)}
    expected.update({name: option("-" + name) for name in ("m", "n", "k")})
    expected.update(
        grouped_gemm="0", activation_type="none", use_gpu_timer="1", rotating_buffer="0", flush="0"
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


class BenchVerifier:
    def __init__(
        self,
        manifest,
        noise_floor_pct=1.0,
        executable="hipblaslt-bench",
        *,
        checkpoint_dir=None,
        hold_file=None,
    ):
        document(manifest, "bench", "provenance cases")
        validate_provenance(manifest["provenance"])
        self.device = manifest["provenance"]
        self.cases = manifest["cases"]
        require(isinstance(self.cases, dict), "invalid bench cases")
        self.floor = noise_floor_pct
        self.executable = executable
        self.checkpoint_dir = checkpoint_dir
        self.hold_file = hold_file

    def verify(self, edit):
        record = result(edit, "bench", self.device, self.floor)
        case = self.cases.get(edit["id"])
        if case is None:
            return dict(record, detail="no bench case for edit")
        fields(case, "key solution_uid")
        if not edit["kernel_name"] or not valid_uid(case["solution_uid"]):
            return dict(record, detail="missing loaded kernel identity")
        commands = bench_argv(edit, case["key"])
        record.update(key=case["key"], solution_uid=case["solution_uid"])
        return self.run_pair(record, commands, kernel_name=edit["kernel_name"])

    def run_pair(self, record, commands, *, kernel_name="", stage_digests=None, environment=None):
        """Run a fixed pair, optionally checking every symbol against untimed launch witnesses."""
        require(
            len(commands) == 2 and valid_uid(record["solution_uid"]), "invalid paired benchmark"
        )
        require(kernel_name or stage_digests, "missing launch identity")
        binding = dict(
            record=record, commands=commands, kernel_name=kernel_name, stages=stage_digests
        )
        env = {
            name: value
            for name, value in (os.environ if environment is None else environment).items()
            if not name.startswith("HIPBLASLT_TUNING_")
        }
        with checkpoint(self.checkpoint_dir, record["edit_id"], binding) as (state, save):
            samples = state["samples"]
            for slot in range(len(samples), 2 * REPEATS):
                if state["failure"]:
                    break
                if self.hold_file is not None and self.hold_file.exists():
                    raise Paused("benchmark on hold")
                command = commands[slot % 2]
                try:
                    output = subprocess.run(
                        [self.executable, *command[1:]],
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
                            stage_digests=(
                                None if stage_digests is None else stage_digests["ST"[slot % 2]]
                            ),
                        )
                    )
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
                save()
            attempted = len(samples) + int(bool(state["failure"]))
            record = dict(record, argv=(commands * REPEATS)[:attempted])
            if state["failure"]:
                return dict(record, detail=state["failure"])
            return measure(
                record,
                [dict(S=base, T=edited) for base, edited in zip(samples[::2], samples[1::2])],
            )
