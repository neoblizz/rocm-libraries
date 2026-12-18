# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-compile indexed verification. See README.md for the E1b freeze and sources."""

import math
import os
import re
import subprocess

from .contracts import SchemaError, document, fields, require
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


def parse_timing(output, command, kernel_name, uid):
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
            r"\s*--(Solution index|Solution UID|Solution name|kernel name):\s*(\S+)\s*", line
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
        and identities.get("kernel name") == kernel_name
        and identities.get("Solution UID") == uid
        and "Solution name" in identities,
        "solution identity mismatch",
    )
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
    def __init__(self, manifest, noise_floor_pct=1.0, executable="hipblaslt-bench"):
        document(manifest, "bench", "provenance cases")
        validate_provenance(manifest["provenance"])
        self.device = manifest["provenance"]
        self.cases = manifest["cases"]
        require(isinstance(self.cases, dict), "invalid bench cases")
        self.floor = noise_floor_pct
        self.executable = executable

    def verify(self, edit):
        record = result(edit, "bench", self.device, self.floor)
        case = self.cases.get(edit["id"])
        if case is None:
            return dict(record, detail="no bench case for edit")
        fields(case, "key solution_uid")
        if (
            not edit["kernel_name"]
            or not isinstance(case["solution_uid"], str)
            or not re.fullmatch(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}", case["solution_uid"])
        ):
            return dict(record, detail="missing loaded kernel identity")
        commands = bench_argv(edit, case["key"])
        record.update(key=case["key"], solution_uid=case["solution_uid"])
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("HIPBLASLT_TUNING_")
        }
        pairs = []
        try:
            for _ in range(REPEATS):
                pair = {}
                for arm, command in zip("ST", commands):
                    record["argv"].append(command)
                    output = subprocess.run(
                        [self.executable, *command[1:]],
                        env=env,
                        check=True,
                        timeout=10,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                    ).stdout
                    pair[arm] = parse_timing(
                        output, command, edit["kernel_name"], case["solution_uid"]
                    )
                pairs.append(pair)
            return measure(record, pairs)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, OverflowError) as error:
            return dict(
                record, detail=str(error) if isinstance(error, SchemaError) else "bench call failed"
            )
