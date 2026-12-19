# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Command line for planning, predicting and measuring edits to incumbent kernels."""

import argparse
import contextlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

from tensilelite.Kintsugi.parameters import tunable_parameter

from . import bench_runner, cache_export, scoring
from .queue import prioritize, queued_edits, validate_report
from .schema import (
    SchemaError,
    atomic_write,
    decode,
    encode,
    finite,
    report_digest,
    require,
    sha256,
    validate_candidates,
)


class MeasurementUnavailable(RuntimeError):
    """The benchmark could not start, rather than failing on an individual edit."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _positive(text):
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return value


def _targets(requests):
    targets = {}
    for request in requests:
        name, _, text = request.partition("=")
        if not name or not text:
            raise ValueError("--target expects NAME=VALUE")
        parameter = tunable_parameter(name)
        if name in targets:
            raise ValueError(f"duplicate --target for {name}")
        value = int(text)
        if not parameter.accepts(value):
            raise ValueError(f"{name} must be in {parameter.minimum}..{parameter.maximum}")
        targets[name] = value
    return targets


def _planning_options(parser):
    parser.add_argument("--logic", type=Path, required=True, help="logic YAML to plan")
    parser.add_argument(
        "--compute-units", type=_positive, metavar="N", help="CU count for automatic splits"
    )
    parser.add_argument(
        "--target",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="request one value per parameter (repeatable)",
    )


def _measurement_options(parser):
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="preview timings without running the bench or writing an overlay",
    )
    bench_runner.add_arguments(parser)


def arguments(argv):
    parser = Parser(
        prog="hipblaslt-kintsugi", description="Measure runtime edits without changing kernels."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, description):
        return commands.add_parser(
            name, help=description, description=description, allow_abbrev=False
        )

    candidates = command("candidates", "Plan edits for one TensileLite logic file.")
    predict = command("predict", "Predict the latency change for each edit.")
    priority = command("prioritize", "Build the measurement queue.")
    benchmark = command("benchmark", "Measure the queue or preview fixture timings.")
    export = command("export", "Replay measurements and export measured wins.")
    visualize = command("visualize", "Render a self-contained HTML page.")
    run = command("run", "Plan, predict, prioritize, benchmark and export.")

    for stage in (candidates, predict, priority, benchmark, export, run):
        stage.add_argument("--output", type=Path, help="write the JSON document to this file")
        stage.add_argument("--json", action="store_true", help="print the JSON document to stdout")
    for stage in (candidates, run):
        _planning_options(stage)
    for stage in (predict, priority):
        stage.add_argument("--candidates", type=Path, required=True, help="candidate plan JSON")
    for stage in (predict, run):
        scoring.add_arguments(stage)
    for stage in (priority, run):
        stage.add_argument("--include-additions", action="store_true", help="queue additions last")
    for stage in (priority, benchmark, run):
        stage.add_argument(
            "--limit", type=_positive, metavar="N", help="take the first N queued edits"
        )
    for stage in (export, visualize):
        stage.add_argument(
            "--report", action="append", type=Path, required=True, help="report JSON (repeatable)"
        )
    for stage in (export, run):
        stage.add_argument("--overlay", type=Path, help="write measured wins to a new cache CSV")
    priority.add_argument("--predictions", type=Path, required=True, help="predictions JSON")
    benchmark.add_argument("--report", required=True, type=Path, help="report from prioritize")
    run.add_argument("--html", type=Path, help="also write an HTML page")
    visualize.add_argument("--output", type=Path, required=True, help="HTML file to write")
    visualize.add_argument("--title", help="page title")
    if argv and argv[0] in ("benchmark", "run"):
        _measurement_options(benchmark if argv[0] == "benchmark" else run)
    args = parser.parse_args(argv)
    if args.command in ("benchmark", "run") and args.dry_run and args.fixture is None:
        args.fixture = Path(__file__).parent / "fixtures" / "mock_timings.json"
    return args


def _read(path):
    try:
        return decode(path.read_bytes())
    except SchemaError as error:
        raise SchemaError(f"{path}: {error}") from error
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def _plan(args):
    targets = _targets(args.target)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from tensilelite.Kintsugi import plan_candidates

            plan = plan_candidates(
                args.logic, compute_units=args.compute_units, targets=targets or None
            )
    except ImportError as error:
        raise ValueError(f"Planning requires the TensileLite Python package: {error}") from error
    except (Exception, SystemExit) as error:
        raise ValueError(f"{args.logic}: {error}") from error
    validate_candidates(plan)
    require(
        sha256(args.logic.read_bytes()) == plan["source"]["logic_sha256"], "logic hash mismatch"
    )
    return plan


def _benchmark(args, report, plan):
    require(not report["measurements"] and not report["exported"], "expected an unmeasured queue")
    if args.limit is not None:
        report["limit"] = min(args.limit, report["limit"] or args.limit)
        report["queue"] = report["queue"][: args.limit]
    queue = queued_edits(report)
    report["noise_floor_pct"] = args.noise_floor_pct
    report["verifier"] = "fixture" if args.fixture else "bench"
    if queue or args.fixture:
        try:
            report["measurements"], report["environment"] = bench_runner.run(args, queue, plan=plan)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            if args.fixture or isinstance(error, SchemaError):
                raise
            raise MeasurementUnavailable(str(error)) from error
    if args.command == "run" and not args.fixture:
        return cache_export.prepare_export([report])
    cache_export.checked_measurements(report)
    return 0


def _reports(paths):
    reports = []
    for path in paths:
        data = _read(path)
        for report in data if isinstance(data, list) else [data]:
            validate_report(report)
            reports.append(report)
    require(reports, "expected a report")
    return reports


def _render(reports, path, title=None):
    from .report_html import render_html

    html = render_html(reports, title=title)
    atomic_write(path, html.encode("utf-8"), overwrite=True)


def _check_options(args):
    outputs = [getattr(args, name, None) for name in ("output", "overlay", "html")]
    paths = [path.resolve() for path in outputs if path is not None]
    if len(paths) != len(set(paths)):
        raise ValueError("output, overlay and HTML destinations must be different")
    for name in ("logic", "candidates", "predictions", "report", "fixture"):
        source = getattr(args, name, None)
        for path in source if isinstance(source, list) else [source]:
            if path is not None and path.resolve() in paths:
                raise ValueError(f"cannot overwrite --{name.replace('_', '-')} input {path}")
    if args.command not in ("benchmark", "run"):
        return
    if not finite(args.noise_floor_pct) or not 0 < args.noise_floor_pct < 100:
        raise ValueError("--noise-floor-pct must be in (0, 100)")


def execute(args):
    _check_options(args)
    if args.command == "visualize":
        reports = _reports(args.report)
        for report in reports:
            if report["exported"]:
                cache_export.verified_rows(report)
            elif report["measurements"]:
                cache_export.checked_measurements(report)
        _render(reports, args.output, args.title)
        return None, 0
    if args.command == "candidates":
        return _plan(args), 0
    if args.command == "predict":
        plan = _read(args.candidates)
        validate_candidates(plan)
        return scoring.scorer(args).predict(plan), 0
    if args.command == "export":
        reports = _reports(args.report)
        code = cache_export.prepare_export(reports)
    elif args.command == "benchmark":
        report = _read(args.report)
        plan = validate_report(report)
        reports = [report]
        code = _benchmark(args, report, plan)
    else:
        plan = _plan(args) if args.command == "run" else _read(args.candidates)
        predictions = (
            scoring.scorer(args).predict(plan) if args.command == "run" else _read(args.predictions)
        )
        report = prioritize(
            plan, predictions, include_additions=args.include_additions, limit=args.limit
        )
        reports = [report]
        code = _benchmark(args, report, plan) if args.command == "run" else 0
    for report in reports:
        report["exit_code"] = code
        report["report_sha256"] = report_digest(report)
    if args.command == "run" and args.html:
        _render(reports, args.html)
    return reports[0] if len(reports) == 1 else reports, code


def _count(number, noun, plural=None):
    label = noun if number == 1 else plural or noun + "s"
    return f"{number} {label}"


def _report_summary(report):
    records = report["measurements"]
    counts = Counter(record["decision"] for record in records)
    relaunches = sum(record.get("relaunches", 0) for record in records)
    retries = f"; {_count(relaunches, 'relaunch', 'relaunches')}" if relaunches else ""
    stage = (
        _count(len(records), "fixture preview")
        if report.get("verifier") == "fixture"
        else f"measured {len(records)}"
    )
    return (
        f"{_count(len(report['candidates']), 'candidate')}, {len(report['queue'])} queued; {stage}: "
        f"{_count(counts['win'], 'win')}, {_count(counts['loss'], 'loss', 'losses')}, "
        f"{counts['unresolved']} unresolved, {counts['skipped']} skipped, "
        f"{_count(counts['error'], 'error')}; {_count(len(report['exported']), 'overlay row')}{retries}"
    )


def _summary(payload):
    for document in payload if isinstance(payload, list) else [payload]:
        if "edits" in document:
            print(
                f"{_count(len(document['edits']), 'candidate')}, {len(document['unresolved'])} unresolved"
            )
        elif "predictions" in document:
            print(_count(len(document["predictions"]), "prediction"))
        else:
            print(_report_summary(document))
            for record in document["measurements"]:
                if record["decision"] == "error":
                    print(f"{record['edit_id']}: {record['detail']}", file=sys.stderr)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = arguments(argv)
        payload, code = execute(args)
        if payload is not None:
            data = encode(payload)
            if args.output:
                atomic_write(args.output, data, overwrite=True)
            if code == 0 and getattr(args, "overlay", None):
                reports = payload if isinstance(payload, list) else [payload]
                cache_export.write_overlay(args.overlay, reports)
            if args.json:
                sys.stdout.buffer.write(data)
            else:
                _summary(payload)
        return code
    except (ValueError, OSError, ImportError, RuntimeError, subprocess.SubprocessError) as error:
        if isinstance(error, SchemaError):
            code = 5
        elif isinstance(error, MeasurementUnavailable):
            code = 4
        else:
            code = 2
        if "--json" in argv:
            sys.stdout.buffer.write(
                encode(dict(schema="kintsugi.report/1", exit_code=code, error=str(error)))
            )
        else:
            print(f"hipblaslt-kintsugi: {error}", file=sys.stderr)
        return code
