# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Bind each edit to hipBLASLt's incumbent before timing the same index twice."""

import argparse
import csv
import math
import os
import shlex
import shutil
import subprocess
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from tensilelite.Kintsugi.parameters import tunable_parameter, tunable_parameters
from tensilelite.SolutionIdGen import decode_solution_uid

from .decision import decide
from .schema import SchemaError, decode, edit_id, encode, require, sha256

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
PROBE_ENV = {
    "HIPBLASLT_TUNING_MODE": "tune",
    "HIPBLASLT_TUNING_ALL_KERNELS": "0",
    "HIPBLASLT_TUNING_MAX_CANDIDATES": "1",
    "HIPBLASLT_TUNING_COLD_ITERS": "0",
    "HIPBLASLT_TUNING_HOT_ITERS": "1",
    "HIPBLASLT_TUNING_ROTATING_MB": "0",
    "HIPBLASLT_TUNING_FLUSH_ICACHE": "0",
}
OUTPUT = "result.jsonl"
PROBE_OPTIONS = (
    "--api_method c --algo_method heuristic --requested_solution 1 -j 0 -i 1".split()
)


def add_arguments(parser):
    """Options shared by the benchmark and run commands."""
    group = parser.add_argument_group("measurement")
    group.add_argument(
        "--bench", default="hipblaslt-bench", help="path to hipblaslt-bench"
    )
    group.add_argument(
        "--bench-args", default="", help="extra problem options for every launch"
    )
    group.add_argument(
        "--fixture",
        type=Path,
        help="replay recorded timings instead of launching hipblaslt-bench; previews can never be exported",
    )
    group.add_argument(
        "--receipts", type=Path, help="resume measurements from this directory"
    )
    group.add_argument(
        "--retry-interrupted",
        action="store_true",
        help="restart interrupted edits from the probe",
    )
    group.add_argument(
        "--devices",
        help="visible GPU indices, comma-separated (default: all idle GPUs)",
    )
    group.add_argument("--max-workers", type=int, help="maximum number of GPU workers")
    group.add_argument(
        "--repeats",
        type=int,
        default=5,
        help="timing pairs per edit (default: 5, minimum: 2)",
    )
    group.add_argument(
        "--noise-floor-pct",
        type=float,
        default=1.0,
        help="minimum median change in percent (default: 1)",
    )
    group.add_argument(
        "--cold-iters",
        type=int,
        default=4,
        help="warmup launches per sample (default: 4)",
    )
    group.add_argument(
        "--iters", type=int, default=48, help="timed launches per sample (default: 48)"
    )
    group.add_argument(
        "--gpu-timer",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="use HIP event timing (default: enabled)",
    )
    group.add_argument(
        "--workspace",
        type=int,
        default=256 * 1024 * 1024,
        help="workspace bytes (default: 268435456)",
    )
    group.add_argument(
        "--timeout",
        type=float,
        default=10,
        help="seconds per bench process (default: 10)",
    )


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


def _options(args):
    require(args.repeats >= 2, "--repeats must be at least 2")
    require(
        0 < args.noise_floor_pct < 100, "--noise-floor-pct must be between 0 and 100"
    )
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
    reserved.update(
        parameter.bench_option for parameter in tunable_parameters().values()
    )
    for token in extra:
        require(
            token.partition("=")[0] not in reserved,
            f"--bench-args cannot override {token}",
        )


def _problem(problem_type, shape):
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


def _common(problem, workspace):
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


def _probe_command(common, extra=()):
    return [*common, *PROBE_OPTIONS, *extra]


def _timed_commands(common, index, parameter, target, options):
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
        and not line.lstrip().startswith(
            "Warning: Resource leak detected by SharedSignalPool,"
        )
    )[-2048:]


def _check_validation(checks, command):
    """A check can fail without changing the bench exit status."""
    require(isinstance(checks, dict), "missing validation results")
    relaunch = "--post_bench_verify_iters"
    check_relaunch = (
        relaunch in command and int(command[command.index(relaunch) + 1]) > 0
    )
    if check_relaunch or {"--verify", "-v", "--verify_strict", "--ulp"}.intersection(
        command
    ):
        require(
            {"atol", "rtol", "norm_error"} <= checks.keys(),
            "missing CPU validation results",
        )
    if "--ulp" in command:
        require(
            {"max_ulp_error", "avg_ulp_error"} <= checks.keys(), "missing ULP results"
        )
    if "--uniform_check" in command:
        mode = command[command.index("--uniform_check") + 1].lower()
        field = {"row": "row_uniform", "column": "col_uniform"}.get(mode)
        require(not field or field in checks, f"missing {field} result")
    require(
        type(checks["failures"]) is int and checks["failures"] == 0, "validation failed"
    )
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
def _launch(executable, command, env, directory, stage, timeout):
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
        raise ValueError(
            f"{stage} timed out after {timeout:g}s: {_tail(error.stderr)}"
        ) from None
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


def _cache_row(path):
    """Preserve the probe's own header order and values, including unknown columns."""
    require(path.is_file(), "hipBLASLt did not write an incumbent cache row")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream, strict=True))
    stamp = None
    if rows and len(rows[0]) == 1 and rows[0][0].startswith("Git Version:"):
        stamp = rows.pop(0)[0].partition(":")[2].strip()
    require(len(rows) == 2, "expected exactly one incumbent cache row and header")
    columns, values = rows
    require(columns, "missing incumbent cache header")
    columns[0] = columns[0].lstrip()
    row = _probe_row(columns, values)
    require(stamp in (None, row["git_version"]), "inconsistent build stamp")
    return row


def _probe_row(columns, values):
    require(
        isinstance(columns, list)
        and isinstance(values, list)
        and len(columns) == len(values)
        and all(isinstance(value, str) for value in columns + values),
        "incomplete incumbent cache row",
    )
    require(
        columns[:2] == ["schema_version", "git_version"]
        and all(columns)
        and len(set(columns)) == len(columns),
        "ambiguous cache header",
    )
    row = dict(zip(columns, values))
    require(row["git_version"].strip(), "missing build stamp")
    require(
        row["schema_version"] == "2"
        and row["complete"] == "1"
        and row["tuning_mode"] == "tune"
        and row["search_all_kernels"] == "0"
        and row["search_max_candidates"] == "1",
        "expected a complete one-candidate tune probe",
    )
    return row


def _check_overrides(result, overrides):
    expected = {
        entry.bench_option.removeprefix("--"): overrides.get(entry.name, 0)
        for entry in tunable_parameters().values()
    }
    requested = {name: [value] for name, value in expected.items()}
    require(
        encode(result["requested"]) == encode(requested), "requested tuning mismatch"
    )
    if result["status"] == "ok":
        require(
            encode(result["applied"]) == encode(expected), "applied tuning mismatch"
        )


def _incumbent(row, probe, problem, workspace):
    solution = probe["solution"]
    device = probe["device"]
    require(
        type(device["CUs"]) is int
        and device["CUs"] > 0
        and row["gcnArchName"]
        and row["gcnArchName"] == device["gcnArchName"]
        and str(device["CUs"]) == row["CUs"],
        "cache and probe disagree on the device",
    )
    require(
        row["kernel_name"]
        and row["kernel_name"] == solution["kernel_name"]
        and solution["kernel_names"] == [row["kernel_name"]],
        "cache and probe disagree on the kernel",
    )
    expected = dict(problem, c_equal_d=1, workspace=workspace)
    observed = {name: probe["problem"][name] for name in expected}
    require(encode(observed) == encode(expected), "probe problem mismatch")
    _check_overrides(probe, {})
    incumbent = {
        "columns": list(row),
        "values": list(row.values()),
        "solution_uid": solution["uid"],
        "solution_index": solution["index"],
        "solution_name": solution["name"],
        "kernel_names": solution["kernel_names"],
    }
    _check_incumbent(incumbent, row, problem, workspace)
    return incumbent


def _check_incumbent(incumbent, row, problem, workspace):
    require(row["gcnArchName"].strip(), "missing device architecture")
    require(
        decode_solution_uid(incumbent["solution_uid"]) != 0, "probe has no solution UID"
    )
    index = incumbent["solution_index"]
    require(
        type(index) is int
        and 0 <= index < 2**31
        and str(index) == row["solution_index"],
        "cache and probe disagree on the solution index",
    )
    name = incumbent["solution_name"]
    require(
        isinstance(name, str) and name.strip() and row["solution_name"] in ("", name),
        "cache and probe disagree on the solution name",
    )
    _check_kernels(incumbent["kernel_names"], row["kernel_name"])
    require(row["CUs"].isdecimal() and int(row["CUs"]) > 0, "missing device CU count")
    required = row["required_workspace"]
    require(
        required.isdecimal() and int(required) <= workspace,
        "insufficient workspace for incumbent",
    )
    require(
        all(
            row[field] == str(value)
            for field, value in problem.items()
            if field not in ("alpha", "beta")
        ),
        "cache problem mismatch",
    )


def _check_kernels(names, main):
    require(
        isinstance(names, list)
        and main in names
        and all(isinstance(name, str) and name.strip() for name in names),
        "kernel launch mismatch",
    )


def _check_request(result, probe, overrides):
    for name in ("device", "problem"):
        require(
            encode(result[name]) == encode(probe[name]),
            f"bench {name} changed after binding",
        )
    _check_overrides(result, overrides)


def _elapsed(result, probe, args, launches):
    solution = result["solution"]
    for name in ("index", "uid", "name", "kernel_name"):
        require(
            encode(solution[name]) == encode(probe["solution"][name]),
            f"solution {name} mismatch",
        )
    names = solution["kernel_names"]
    _check_kernels(names, solution["kernel_name"])
    require(
        launches is None or names == launches,
        "kernel launch sequence changed between repeats",
    )
    timing = result["timing"]
    options = dict(
        iters=args.iters, cold_iters=args.cold_iters, use_gpu_timer=int(args.gpu_timer)
    )
    require(
        all(
            type(timing[key]) is int and timing[key] == value
            for key, value in options.items()
        ),
        "bench timing options mismatch",
    )
    elapsed = timing["us"]
    require(
        type(elapsed) in (int, float) and 0 < elapsed < math.inf,
        "invalid per-call time",
    )
    problem = result["problem"]
    if problem["activation_type"] == "none":
        operations = 2 * math.prod(
            problem[key] for key in ("m", "n", "k", "batch_count")
        )
        require(
            math.isclose(timing["gflops"], operations / (elapsed * 1000), rel_tol=0.01),
            "inconsistent throughput",
        )
    return elapsed


def _record(edit, args, verifier):
    return dict(
        schema="kintsugi.measurement/1",
        edit_id=edit["id"],
        verifier=verifier,
        decision="error",
        detail=None,
        noise_floor_pct=args.noise_floor_pct,
        repeats=args.repeats,
        bitwise_ok=None,
    )


def _binding_issue(plan, edit, row, uid):
    """A selected solution can be valid for this device but not for this edit."""
    if uid != edit["solution_id"]:
        return f"planned UID {edit['solution_id']}, selected UID {uid}"
    if row["gcnArchName"].partition(":")[0] != plan["arch"].partition(":")[0]:
        return f"planned architecture {plan['arch']}, device {row['gcnArchName']}"
    if "AutoGSU" in edit["derived_changes"] and plan["compute_units"] != int(
        row["CUs"]
    ):
        return f"AutoGSU used {plan['compute_units']} CUs, device has {row['CUs']}"
    return None


def _parameter(edit):
    require(
        edit["legal"] and edit["runtime_expressible"] and not edit["reject_reasons"],
        "not a legal runtime edit",
    )
    parameter = tunable_parameter(edit["param"])
    require(
        parameter.accepts(edit["to"]) and edit["from"] != edit["to"],
        f"invalid {parameter.name} edit",
    )
    return parameter


def _saved_options(commands, problem):
    """Read only operator-controlled settings. Regenerate every argument before use."""
    require(
        isinstance(commands, dict)
        and commands.keys() == {"probe", "baseline", "edited"},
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
    prefix = _probe_command(_common(problem, workspace))
    return _LaunchOptions(
        workspace,
        number(baseline, "-j"),
        number(baseline, "-i"),
        "--use_gpu_timer" in baseline,
        probe[len(prefix) :],
    )


def validate_record(record, edit, plan):
    """Rebuild the exact launch sequence for export without accessing the GPU."""
    try:
        require(
            record["schema"] == "kintsugi.measurement/1"
            and record["verifier"] == "bench",
            "expected a benchmark measurement",
        )
        require(
            record["edit_id"] == edit["id"] == edit_id(edit, plan["source"]),
            "noncanonical edit ID",
        )
        parameter = _parameter(edit)
        problem = _problem(plan["problem_type"], edit["problem"])
        commands = record["commands"]
        options = _saved_options(commands, problem)
        incumbent = record["incumbent"]
        row = _probe_row(incumbent["columns"], incumbent["values"])
        _check_incumbent(incumbent, row, problem, options.workspace)
        mismatch = _binding_issue(plan, edit, row, incumbent["solution_uid"])
        require(mismatch is None, mismatch)

        common = _common(problem, options.workspace)
        expected = _timed_commands(
            common, incumbent["solution_index"], parameter, edit["to"], options
        )
        expected["probe"] = _probe_command(common, options.extra)
        require(commands == expected, "commands do not match the bound edit")
    except SchemaError:
        raise
    except (LookupError, ValueError, TypeError, AttributeError) as error:
        raise SchemaError(f"malformed benchmark record: {error}") from None


def _measure(record, edit, plan, executable, args, options, directory):
    parameter = _parameter(edit)
    problem = _problem(plan["problem_type"], edit["problem"])
    common = _common(problem, options.workspace)
    commands = record["commands"]
    commands["probe"] = _probe_command(common, options.extra)
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("HIPBLASLT_TUNING_")
    }
    env["HIP_VISIBLE_DEVICES"] = record["device"]["id"]
    cache = directory / "incumbent.csv"
    probe_env = dict(env, **PROBE_ENV, HIPBLASLT_TUNING_CACHE_PATH=str(cache))
    with _launch(
        executable, commands["probe"], probe_env, directory, "probe", args.timeout
    ) as probe:
        name = probe["device"]["name"]
        require(name is None or isinstance(name, str), "invalid probe device name")
        if name:
            record["device"]["name"] = name
        row = _cache_row(cache)
        record["incumbent"] = _incumbent(row, probe, problem, options.workspace)
    incumbent = record["incumbent"]
    mismatch = _binding_issue(plan, edit, row, incumbent["solution_uid"])
    if mismatch:
        return dict(record, decision="skipped", detail=mismatch)

    commands.update(
        _timed_commands(
            common, incumbent["solution_index"], parameter, edit["to"], options
        )
    )
    pairs, launches = [], {}
    for _ in range(args.repeats):
        pair = {}
        for stage in ("baseline", "edited"):
            overrides = {parameter.name: edit["to"]} if stage == "edited" else {}
            with _launch(
                executable, commands[stage], env, directory, stage, args.timeout
            ) as result:
                _check_request(result, probe, overrides)
                if result["status"] == "rejected":
                    reason = f"{result['hipblas_status']}: {result['message']}"
                    return dict(record, decision="skipped", detail=reason)
                pair[stage] = _elapsed(result, probe, options, launches.get(stage))
                launches[stage] = result["solution"]["kernel_names"]
        pairs.append(pair)
    incumbent["kernel_names"] = launches["baseline"]
    return dict(record, pairs_us=pairs, **decide(pairs, args.noise_floor_pct))


def _fixtures(args, edits):
    fixture = decode(args.fixture.read_bytes())
    require(
        isinstance(fixture, dict)
        and fixture.get("schema") == "kintsugi.fixture/1"
        and isinstance(fixture.get("cases"), dict),
        "expected a kintsugi.fixture/1 document",
    )
    results = []
    for edit in edits:
        record = _record(edit, args, "fixture")
        case = fixture["cases"].get(edit["id"], fixture.get("default"))
        try:
            require(isinstance(case, dict), "no fixture timings for this edit")
            pairs = case["pairs_us"]
            bitwise_ok = case.get("bitwise_ok")
            fields = decide(pairs, args.noise_floor_pct, bitwise_ok)
            record.update(
                fields, pairs_us=pairs, bitwise_ok=bitwise_ok, repeats=len(pairs)
            )
        except (ValueError, KeyError, TypeError, OverflowError) as error:
            record["detail"] = str(error)
        results.append(record)
    return results


def _environment(records, binary_hash):
    """List all devices, but use timed launches for the shared export identity.

    A skipped probe can belong to a different GPU. A pre-launch error can
    carry a discovery name different from HIP's name for the same GPU.
    Conflicting timed values remain unset for the exporter.
    """
    devices = {}
    timed = []
    for record in records:
        device = record["device"]
        if record["decision"] in ("win", "loss", "unresolved"):
            timed.append(record)
            devices[device["id"]] = device
        else:
            devices.setdefault(device["id"], device)
    rows = [
        dict(zip(incumbent["columns"], incumbent["values"]))
        for record in timed or records
        if (incumbent := record.get("incumbent"))
    ]

    def shared(name):
        values = {row[name] for row in rows}
        return values.pop() if len(values) == 1 else None

    units = shared("CUs")
    return dict(
        bench_sha256=binary_hash,
        hipblaslt_build=shared("git_version"),
        gcn_arch_name=shared("gcnArchName"),
        compute_units=int(units) if units else None,
        devices=list(devices.values()),
    )


def _inputs_hash(plan, binary_hash, args, options):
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


def _attempt(record, edit, plan, executable, args, options):
    try:
        with TemporaryDirectory() as directory:
            return _measure(
                record, edit, plan, executable, args, options, Path(directory)
            )
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        return dict(record, detail=str(error))


def _check_probe_only(record, edit, plan, options):
    """Errors may precede binding; skips require a real, mismatched incumbent."""
    skipped = record["decision"] == "skipped"
    commands = record["commands"]
    if not skipped and commands == {}:
        return
    problem = _problem(plan["problem_type"], edit["problem"])
    probe = _probe_command(_common(problem, options.workspace), options.extra)
    require(commands == {"probe": probe}, "probe commands do not match the edit")
    if skipped:
        incumbent = record["incumbent"]
        row = _probe_row(incumbent["columns"], incumbent["values"])
        _check_incumbent(incumbent, row, problem, options.workspace)
        reason = _binding_issue(plan, edit, row, incumbent["solution_uid"])
        require(reason and reason == record["detail"], "inconsistent skip reason")


def _check_receipt(record, edit, plan, args, options):
    """Check the payload under the edit lock, before any shared report state uses it."""
    device = record["device"]
    require(
        isinstance(device, dict)
        and isinstance(device.get("id"), str)
        and device["id"].isdecimal()
        and (device["name"] is None or isinstance(device["name"], str)),
        "invalid device",
    )
    require(
        type(record["repeats"]) is int
        and record["repeats"] == args.repeats
        and type(record["noise_floor_pct"]) in (int, float)
        and record["noise_floor_pct"] == args.noise_floor_pct,
        "measurement controls changed",
    )
    require(record["bitwise_ok"] is None, "unexpected cross-edit bitwise result")
    if record["decision"] in ("skipped", "error"):
        detail = record["detail"]
        require(
            isinstance(detail, str) and detail.strip(), "missing measurement detail"
        )
        require(
            not {
                "pairs_us",
                "baseline_median_us",
                "edited_median_us",
                "ln_ratio",
                "sd_log",
                "dispersion_log",
            }.intersection(record),
            "unexpected timings on an untimed edit",
        )
        if record["incumbent"] is None or (
            record["decision"] == "skipped" and "edited" not in record["commands"]
        ):
            _check_probe_only(record, edit, plan, options)
            return
    else:
        require(record["detail"] is None, "unexpected measurement detail")
        pairs = record["pairs_us"]
        require(
            isinstance(pairs, list) and len(pairs) == args.repeats,
            "incomplete timing pairs",
        )
        replay = decide(pairs, args.noise_floor_pct, record["bitwise_ok"])
        require(
            encode({key: record[key] for key in replay}) == encode(replay),
            "decision does not match timing pairs",
        )

    validate_record(record, edit, plan)
    problem = _problem(plan["problem_type"], edit["problem"])
    require(
        _saved_options(record["commands"], problem) == options,
        "launch controls changed",
    )


def run(args, edits, *, plan):
    """Measure queued edits in order. Only setup failures abort the whole run."""
    options = _options(args)
    if args.fixture:
        return _fixtures(args, edits), None

    from . import scheduler
    from .receipts import ReceiptError, Receipts

    resolved = shutil.which(args.bench)
    if not resolved:
        raise FileNotFoundError(f"bench executable not found: {args.bench}")
    executable = Path(resolved).resolve(strict=True)
    binary_hash = sha256(executable.read_bytes())
    inputs = _inputs_hash(plan, binary_hash, args, options)
    devices = scheduler.detect_devices(args.devices)
    receipts = Receipts(args.receipts)

    def measure(edit, device):
        record = _record(edit, args, "bench")
        record.update(
            device=dict(id=device.id, name=device.name), commands={}, incumbent=None
        )
        try:
            require(edit["id"] == edit_id(edit, plan["source"]), "noncanonical edit ID")
            with receipts.claim(
                edit["id"], inputs, retry_interrupted=args.retry_interrupted
            ) as receipt:
                if receipt.status == "complete":
                    try:
                        _check_receipt(receipt.record, edit, plan, args, options)
                    except (
                        LookupError,
                        ValueError,
                        TypeError,
                        AttributeError,
                        OverflowError,
                    ) as error:
                        return dict(
                            record, detail=f"invalid completed receipt: {error}"
                        )
                    return receipt.record
                if receipt.status == "interrupted" and not args.retry_interrupted:
                    return dict(
                        record,
                        detail="interrupted edit; use --retry-interrupted to restart",
                    )
                receipt.begin()
                result = _attempt(record, edit, plan, executable, args, options)
                receipt.finish(result)
                return result
        except (ReceiptError, OSError, ValueError) as error:
            return dict(record, detail=str(error))

    results = scheduler.run_tasks(edits, measure, devices, max_workers=args.max_workers)
    return results, _environment(results, binary_hash)
