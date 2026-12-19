# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build hipblaslt-bench commands and read a single structured result.

The same builders reconstruct saved commands without starting a process.
"""

import csv
import math
import shlex
import subprocess
from contextlib import contextmanager
from dataclasses import asdict, dataclass

from tensilelite.Kintsugi.parameters import tunable_parameters

from .schema import decode, encode, require, sha256

BENCH_TYPES = {
    "S": "f32_r",
    "D": "f64_r",
    "H": "f16_r",
    "B": "bf16_r",
    "I": "i32_r",
    "I8": "i8_r",
    "F8N": "f8_fnuz_r",
    "B8N": "bf8_fnuz_r",
    "F8": "f8_r",
    "B8": "bf8_r",
}
OUTPUT = "result.jsonl"
PROBE_OPTIONS = "--api_method c --algo_method heuristic --requested_solution 1 -j 0 -i 1".split()


@dataclass(frozen=True)
class _LaunchOptions:
    workspace: int
    cold_iters: int
    iters: int
    gpu_timer: bool
    extra: list[str]

    def __post_init__(self):
        require(self.workspace >= 0, "--workspace must be nonnegative")
        require(
            self.cold_iters >= 0 and self.iters > 0,
            "expected --cold-iters >= 0 and --iters > 0",
        )
        _check_extra(self.extra)


def options(args):
    require(args.repeats >= 2, "--repeats must be at least 2")
    require(0 < args.noise_floor_pct < 100, "--noise-floor-pct must be between 0 and 100")
    require(0 < args.timeout < math.inf, "--timeout must be positive and finite")
    require(
        args.max_workers is None or args.max_workers > 0,
        "--max-workers must be positive",
    )
    return _LaunchOptions(
        args.workspace,
        args.cold_iters,
        args.iters,
        args.gpu_timer,
        shlex.split(args.bench_args),
    )


def _check_extra(extra):
    reserved = set(
        "-m -n -k --sizem --sizen --sizek --batch --batch_count --transA --transB "
        "-f --function -r --precision --a_type --b_type --c_type --d_type --compute_type "
        "--alpha --beta --c_equal_d --device --partitions --grouped_gemm --api_method "
        "--algo_method --solution_index --requested_solution --data --yaml --output_json "
        "--workspace --adaptive --use_gpu_timer -i -j --iters --cold_iters".split()
    )
    reserved.update(parameter.bench_option for parameter in tunable_parameters().values())
    for token in extra:
        require(
            token.partition("=")[0] not in reserved,
            f"--bench-args cannot override {token}",
        )


def problem(problem_type, shape):
    """Only describe the plain GEMM; hipBLASLt resolves the full cache key."""

    def data_type(name):
        code = problem_type.get(name, problem_type.get("DataType"))
        require(code in BENCH_TYPES, f"unsupported TensileLite {name}: {code!r}")
        return BENCH_TYPES[code]

    return {
        "m": shape["m"],
        "n": shape["n"],
        "k": shape["k"],
        "batch_count": shape["batch"],
        "transA": "T" if problem_type["TransposeA"] else "N",
        "transB": "T" if problem_type["TransposeB"] else "N",
        "a_type": data_type("DataTypeA"),
        "b_type": data_type("DataTypeB"),
        "c_type": data_type("DestDataType"),
        "d_type": data_type("DestDataType"),
        "compute_type": data_type("ComputeDataType"),
        "alpha": 1,
        "beta": 0,
    }


def common_args(problem, workspace):
    command = []
    for name, value in problem.items():
        command.extend([("-" if len(name) == 1 else "--") + name, str(value)])
    return [
        *command,
        "--c_equal_d",
        "--workspace",
        str(workspace),
        "--output_json",
        OUTPUT,
    ]


def probe_command(common, extra=()):
    return [*common, *PROBE_OPTIONS, *extra]


def timed_commands(common, index, parameter, target, options):
    command = [
        *common,
        "--api_method",
        "cpp",
        "--algo_method",
        "index",
        "--solution_index",
        str(index),
        "-j",
        str(options.cold_iters),
        "-i",
        str(options.iters),
    ]
    if options.gpu_timer:
        command.append("--use_gpu_timer")
    return {
        "baseline": [*command, *options.extra],
        "edited": [*command, parameter.bench_option, str(target), *options.extra],
    }


def _tail(stderr):
    """Keep diagnostics, excluding the HIP shutdown warning also seen on success."""
    lines = (stderr or b"").decode("utf-8", errors="replace").splitlines()
    return "\n".join(
        line
        for line in lines
        if line.strip()
        and not line.lstrip().startswith("Warning: Resource leak detected by SharedSignalPool,")
    )[-2048:]


def _check_validation(checks, command):
    """A check can fail without changing the bench exit status."""
    require(isinstance(checks, dict), "missing validation results")
    relaunch = "--post_bench_verify_iters"
    check_relaunch = relaunch in command and int(command[command.index(relaunch) + 1]) > 0
    if check_relaunch or {"--verify", "-v", "--verify_strict", "--ulp"}.intersection(command):
        require(
            {"atol", "rtol", "norm_error"} <= checks.keys(),
            "missing CPU validation results",
        )
    if "--ulp" in command:
        require({"max_ulp_error", "avg_ulp_error"} <= checks.keys(), "missing ULP results")
    if "--uniform_check" in command:
        mode = command[command.index("--uniform_check") + 1].lower()
        field = {"row": "row_uniform", "column": "col_uniform"}.get(mode)
        require(not field or field in checks, f"missing {field} result")
    require(type(checks["failures"]) is int and checks["failures"] == 0, "validation failed")
    if check_relaunch or "relaunches_match" in checks:
        require(checks["relaunches_match"] == 1, "validation failed: relaunches_match")
    for field in ("row_uniform", "col_uniform"):
        if field in checks:
            require(checks[field] == "pass", f"validation {field}: {checks[field]}")
    for field in ("norm_error", "atol", "rtol", "max_ulp_error", "avg_ulp_error"):
        if field in checks:
            value = checks[field]
            require(
                type(value) in (int, float) and value >= 0,
                f"validation failed: {field}",
            )


def _check_result(result, stage, command, returncode):
    require(
        isinstance(result, dict) and result.get("schema") == "hipblaslt-bench/1",
        "expected one hipblaslt-bench/1 result",
    )
    status = result.get("hipblas_status")
    outcome, message = result.get("status"), result.get("message")
    ok = outcome == "ok" and status == "HIPBLAS_STATUS_SUCCESS"
    refused = (
        stage == "edited"
        and outcome == "rejected"
        and status in ("HIPBLAS_STATUS_INVALID_VALUE", "HIPBLAS_STATUS_NOT_SUPPORTED")
        and isinstance(message, str)
        and message.strip()
        and not {"solution", "timing", "applied", "validation"}.intersection(result)
    )
    require(returncode == 0 and (ok or refused), f"{outcome}: {status}: {message}")
    if ok:
        _check_validation(result["validation"], command)


@contextmanager
def invoke(executable, command, env, directory, stage, timeout):
    """Keep process diagnostics attached to both parsing and identity failures."""
    path = directory / OUTPUT
    path.unlink(missing_ok=True)
    try:
        process = subprocess.run(
            [executable, *command],
            env=env,
            cwd=directory,
            timeout=timeout,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{stage} timed out after {timeout:g}s: {_tail(error.stderr)}") from None
    try:
        require(path.is_file(), "no structured bench result")
        result = decode(path.read_bytes())
        _check_result(result, stage, command, process.returncode)
        yield result
    except (
        ValueError,
        LookupError,
        TypeError,
        OSError,
        csv.Error,
        OverflowError,
    ) as error:
        detail = f"{stage} exited {process.returncode}: {error}"
        if tail := _tail(process.stderr):
            detail += f"; stderr: {tail}"
        raise ValueError(detail) from None


def saved_options(commands, problem):
    """Read only operator-controlled settings. Regenerate every argument before use."""
    require(
        isinstance(commands, dict) and commands.keys() == {"probe", "baseline", "edited"},
        "expected three benchmark commands",
    )
    for command in commands.values():
        require(
            isinstance(command, list)
            and all(isinstance(token, str) and "\0" not in token for token in command),
            "expected benchmark argument lists",
        )

    def number(command, flag):
        return int(command[command.index(flag) + 1])

    probe, baseline = commands["probe"], commands["baseline"]
    workspace = number(probe, "--workspace")
    prefix = probe_command(common_args(problem, workspace))
    return _LaunchOptions(
        workspace,
        number(baseline, "-j"),
        number(baseline, "-i"),
        "--use_gpu_timer" in baseline,
        probe[len(prefix) :],
    )


def inputs_hash(plan, binary_hash, args, options):
    """Changing the plan, executable or measurement controls invalidates receipts."""
    settings = dict(
        plan=sha256(encode(plan)),
        bench=binary_hash,
        launch=asdict(options),
        repeats=args.repeats,
        floor=args.noise_floor_pct,
        timeout=args.timeout,
    )
    return sha256(encode(settings))
