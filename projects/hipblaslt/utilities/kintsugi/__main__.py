# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Usage: python -m kintsugi {plan,score,rank,verify,emit,run} --help"""

import argparse
import contextlib
import json
import subprocess
import sys
from pathlib import Path

from .bench_runner import BenchVerifier
from .cache_export import context_digest, merge_reports, overlay_rows, proof_digest, write_overlay
from .decision import CompileBenchVerifier, MockVerifier
from .queue import rank
from .receipts import Paused
from .schema import (
    SchemaError,
    decode,
    document,
    encode,
    fields,
    finite,
    require,
    sha256,
    validate_edits,
    validate_score_context,
    validate_scores,
)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def arguments(argv):
    parser = Parser(
        prog="python -m kintsugi",
        description="Verify edits to the same incumbent, never select substitutes.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "score", "rank", "verify", "emit", "run"):
        stage = commands.add_parser(name)
        stage.add_argument("--json", action="store_true", help="print optgraph.report/1 to stdout")
        stage.add_argument("--explain", action="store_true", help="explain ranking and decisions")
        stage.add_argument(
            "--dry-run", action="store_true", help="mock only; never write a tuning cache"
        )
        stage.add_argument(
            "--output", type=Path, help="write edits (plan), scores (score) or a report"
        )
        if name in ("emit", "run"):
            stage.add_argument(
                "--overlay", type=Path, help="write verified bench winners to a new CSV file"
            )
        if name == "emit":
            stage.add_argument(
                "--report",
                required=True,
                action="append",
                type=Path,
                help="report from verify or run; repeat once per lane",
            )
            continue
        source = stage.add_mutually_exclusive_group(required=True)
        source.add_argument("--logic", type=Path, help="enumerate a logic file with TensileLite")
        source.add_argument("--edits", type=Path, help="read an optgraph.edits/1 plan")
        stage.add_argument(
            "--edit-id-scheme",
            choices=("logic-row-v1",),
            help="request logical row IDs from a compatible --logic planner",
        )
        if name == "plan":
            continue
        scoring = stage.add_mutually_exclusive_group()
        scoring.add_argument("--scores", type=Path, help="read precomputed optgraph.scores/1")
        scoring.add_argument(
            "--scorer", default="origami-score", help="Origami JSON adapter executable"
        )
        stage.add_argument(
            "--backend", choices=("all", "origami-analytical", "formocast"), default="all"
        )
        if name == "score":
            continue
        stage.add_argument("--include-additions", action="store_true")
        if name == "rank":
            continue
        stage.add_argument("--limit", type=int, help="verify only the first N queued edits")
        stage.add_argument("--lane", default="0/1", help="zero-based queue partition, e.g. 2/8")
        stage.add_argument(
            "--checkpoint-dir", type=Path, help="persistent bench receipts (required for bench)"
        )
        stage.add_argument(
            "--hold-file", type=Path, help="pause before the next bench slot while present"
        )
        stage.add_argument("--verifier", choices=("bench", "mock", "compile-bench"))
        stage.add_argument(
            "--mock-fixture", type=Path, default=Path(__file__).parent / "fixtures" / "mock_timings.json"
        )
        stage.add_argument(
            "--bench-input", type=Path, help="optgraph.bench/1 identities, keys and provenance"
        )
        stage.add_argument(
            "--bench", default="hipblaslt-bench", help="path to the bench executable"
        )
        stage.add_argument("--noise-floor-pct", type=float, default=1.0)
    return parser.parse_args(argv)


def read_input(path, hashes, name):
    raw = path.read_bytes()
    hashes[name] = sha256(raw)
    return decode(raw)


def plan_edits(args, hashes):
    if args.edits:
        if args.edit_id_scheme:
            raise ValueError("--edit-id-scheme is only valid with --logic")
        plan = read_input(args.edits, hashes, "edits")
    else:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                from tensilelite.Kintsugi import enumerate_edits

                options = dict(edit_id_scheme=args.edit_id_scheme) if args.edit_id_scheme else {}
                plan = enumerate_edits(args.logic, **options)
        except (SystemExit, Exception) as error:
            raise ValueError(f"logic adapter failure: {type(error).__name__}") from None
        hashes["edits"] = sha256(encode(plan))
    validate_edits(plan)
    hashes["plan"] = sha256(encode(plan))
    hashes["logic"] = plan["source"]["logic_sha256"]
    if args.logic:
        require(sha256(args.logic.read_bytes()) == hashes["logic"], "logic hash mismatch")
    return plan


def score_edits(args, hashes, plan):
    if args.scores:
        scores = read_input(args.scores, hashes, "scores")
    else:
        root = Path(__file__).resolve().parents[4]
        command = [args.scorer, "--backend", args.backend, "--repo-root", str(root)]
        raw = subprocess.run(command, input=encode(plan), capture_output=True, check=True).stdout
        hashes["scores"] = sha256(raw)
        scores = decode(raw)
    validate_scores(scores, {edit["id"] for edit in plan["edits"]})
    validate_score_context(scores, plan, hashes)
    return scores


def verify(args, report):
    if args.limit is not None and args.limit < 1:
        raise ValueError("--limit must be positive")
    if not finite(args.noise_floor_pct) or not 0 < args.noise_floor_pct < 100:
        raise ValueError("--noise-floor-pct must be in (0, 100)")
    if args.dry_run and args.verifier not in (None, "mock"):
        raise ValueError("--dry-run requires the mock verifier")
    edits = {row["edit"]["id"]: row["edit"] for row in report["candidates"]}
    try:
        lane, count = map(int, args.lane.split("/"))
        if not 0 <= lane < count:
            raise ValueError
    except ValueError:
        raise ValueError("--lane must be a zero-based index/count") from None
    if count != 1 and getattr(args, "overlay", None):
        raise ValueError("use emit with all lane reports to write an overlay")
    report["lane"] = dict(index=lane, count=count)
    report["limit"] = args.limit
    report["noise_floor_pct"] = args.noise_floor_pct
    report["verifier"] = args.verifier or "mock"
    queued = [edits[identifier] for identifier in report["ranking"][: args.limit][lane::count]]
    if args.verifier == "bench":
        if not args.bench_input or not args.checkpoint_dir:
            raise ValueError("bench requires --bench-input and --checkpoint-dir")
        manifest = read_input(args.bench_input, report["inputs"], "bench")
        document(manifest, "bench", "plan_sha256")
        require(
            manifest["plan_sha256"] == report["inputs"]["plan"],
            "bench manifest belongs to another plan",
        )
        verifier = BenchVerifier(
            manifest,
            args.noise_floor_pct,
            args.bench,
            arch=report["arch"],
            source=report["source"],
            checkpoint_dir=args.checkpoint_dir,
            hold_file=args.hold_file,
        )
        report["inputs"].update(
            device=sha256(encode(verifier.device)),
            bench_binary=verifier.binary_sha256,
            manifest=verifier.manifest_sha256,
            library_manifest=verifier.library_sha256,
        )
        verifier.context_sha256 = context_digest(report)
        for edit in queued:
            verifier.check(edit)
    elif args.verifier == "compile-bench":
        verifier = CompileBenchVerifier()
    elif args.dry_run or args.verifier == "mock":
        fixture = read_input(args.mock_fixture, report["inputs"], "mock")
        verifier = MockVerifier(fixture, args.noise_floor_pct)
    else:
        raise ValueError("choose --dry-run or an explicit --verifier")
    target = "previews" if isinstance(verifier, MockVerifier) else "verification"
    report[target] = [verifier.verify(edit) for edit in queued]
    report["proof_sha256"] = proof_digest(report, context_digest(report))


def load_report(path):
    report = decode(path.read_bytes())
    document(
        report,
        "report",
        "inputs arch source equivalence backends candidates ranking include_additions verification previews lane proof_sha256 exit_code",
    )
    fields(report["lane"], "count")
    require(
        type(report["include_additions"]) is bool
        and isinstance(report["candidates"], list)
        and isinstance(report["verification"], list)
        and isinstance(report["previews"], list),
        "invalid report",
    )
    edits, scores = [], []
    for candidate in report["candidates"]:
        fields(candidate, "edit scores")
        require(isinstance(candidate["scores"], list), "invalid candidate scores")
        edits.append(candidate["edit"])
        scores.extend(candidate["scores"])
    plan = dict(
        schema="optgraph.edits/1",
        edits=edits,
        arch=report["arch"],
        source=report["source"],
        equivalence=report["equivalence"],
    )
    if "unresolved" in report:
        plan["unresolved"] = report["unresolved"]
    ids = validate_edits(plan)
    fields(report["inputs"], "plan")
    require(sha256(encode(plan)) == report["inputs"]["plan"], "report plan changed")
    scored = dict(schema="optgraph.scores/1", scores=scores, backends=report["backends"])
    if "score_provenance" in report:
        scored["provenance"] = report["score_provenance"]
    validate_scores(scored, ids)
    validate_score_context(scored, plan, report["inputs"])
    candidates, ranking = rank(edits, scores, report["include_additions"])
    require(
        candidates == report["candidates"] and ranking == report["ranking"], "inconsistent ranking"
    )
    return report


def execute(args):
    if (
        getattr(args, "overlay", None)
        and args.output
        and args.overlay.resolve() == args.output.resolve()
    ):
        raise ValueError("report and overlay must have different destinations")
    if args.command == "emit":
        report = merge_reports([load_report(path) for path in args.report])
    else:
        hashes = {}
        plan = plan_edits(args, hashes)
        report = dict(
            schema="optgraph.report/1",
            inputs=hashes,
            arch=plan["arch"],
            source=plan["source"],
            equivalence=plan["equivalence"],
            candidates=[],
            backends={},
            ranking=[],
            verification=[],
            previews=[],
            emitted=[],
            exit_code=0,
            include_additions=getattr(args, "include_additions", False),
        )
        if "unresolved" in plan:
            report["unresolved"] = plan["unresolved"]
        if args.command == "plan":
            report["candidates"] = [dict(edit=edit, scores=[]) for edit in plan["edits"]]
            return report, plan
        scores = score_edits(args, hashes, plan)
        report["backends"] = scores["backends"]
        if "provenance" in scores:
            report["score_provenance"] = scores["provenance"]
        report["candidates"], report["ranking"] = rank(
            plan["edits"], scores["scores"], report["include_additions"]
        )
        if args.command in ("score", "rank"):
            return report, scores if args.command == "score" else report
        verify(args, report)

    winners = overlay_rows(report)
    failures = any(
        record["decision"] == "error" for record in report["verification"] or report["previews"]
    )
    success = winners or (args.dry_run and report["previews"])
    report["exit_code"] = 4 if failures else (0 if success else 3)
    report["emitted"] = []
    complete = report["lane"]["count"] == 1 or "proofs" in report["lane"]
    if complete and not failures and not args.dry_run and args.command in ("run", "emit"):
        report["emitted"] = winners
        if args.overlay and winners:
            write_overlay(args.overlay, winners)
    return report, report


def display(report, explain):
    if "error" in report:
        print(report["error"], file=sys.stderr)
        return
    print(
        f"{len(report['candidates'])} candidates, {len(report['ranking'])} queued, "
        f"{len(report['verification'])} checked, {len(report['previews'])} previews, "
        f"{len(report['emitted'])} overlay rows"
    )
    if explain:
        print(
            "Removals: natural GSU, then M*N, then edit ID. Scores are predictions, not approval."
        )
        decisions = {row["edit_id"]: row["decision"] for row in report["verification"]}
        decisions.update(
            {row["edit_id"]: "preview: " + row["decision"] for row in report["previews"]}
        )
        for candidate in report["candidates"]:
            edit = candidate["edit"]
            reason = candidate.get("excluded") or decisions.get(edit["id"], "not verified")
            forecast = "no forecast"
            if candidate.get("expected_backend"):
                forecast = f"{candidate['expected_delta_pct']:+.4g}% from {candidate['expected_backend']} (unvalidated)"
            print(
                f"{edit['id']} {edit['param']} {edit['from']} -> {edit['to']}: {reason}; {forecast}"
            )


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = arguments(argv)
        report, payload = execute(args)
        if args.output:
            args.output.write_bytes(encode(payload))
    except Paused as error:
        report = dict(schema="optgraph.report/1", exit_code=4, error=str(error))
    except SchemaError as error:
        report = dict(schema="optgraph.report/1", exit_code=5, error=str(error))
    except (OSError, ImportError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        report = dict(
            schema="optgraph.report/1",
            exit_code=2,
            error=f"input or adapter failure: {type(error).__name__}",
        )
    except ValueError as error:
        report = dict(schema="optgraph.report/1", exit_code=2, error=str(error))
    if "--json" in argv:
        print(encode(report).decode("utf-8"), end="")
    else:
        display(report, "--explain" in argv)
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
