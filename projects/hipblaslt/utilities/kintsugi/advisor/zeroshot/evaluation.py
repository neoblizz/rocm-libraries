# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Post-hoc evaluation of a frozen zero-shot job: a plan from a declared methodology, and the
ingest of the results a GPU run outside the MCP produced. Nothing here runs a GPU.

``plan`` builds no bench flag in: every command comes from a methodology file
(``kintsugi.eval-methodology/1``) whose steps and settings each name a ``source`` and a
``status`` (documented, owner-instruction or inferred). The plan enforces what the runbook
asked: a per-kernel sweep entry for every frozen kernel, strict verify of every challenge case
of every covered (type, layout), two initializations (``rand_int`` and ``hpl`` or
``trig_float``) for 8-bit types, identical timing options on both sides, and a UID capture.
An incomplete freeze yields only a ``diagnostic`` plan, and only when its verdict reasons are
acknowledged verbatim. A promotion bar can be attached to the plan, never after results.

``record`` checks the results against the plan and the freeze and writes
``evaluation/results.json`` (``evaluation_only``); any gap is a named reason. ``parity`` replays
the runtime's Origami dispatch on the CPU for every timed case.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import string
import sys
from pathlib import Path

from . import attest
from . import challenge as challenge_module
from . import freeze as freeze_module

METHODOLOGY = "kintsugi.eval-methodology/1"
PLAN_SCHEMA = "kintsugi.eval-plan/1"
RESULTS_SCHEMA = "kintsugi.eval-results/1"
STATUSES = ("documented", "owner-instruction", "inferred")
STEPS = ("per_kernel_sweep", "strict_verify", "timing", "library_load_proof")
SETTINGS = (
    "initialization",
    "cache_flush",
    "warmup_iterations",
    "cold_iterations",
    "iteration_rule",
    "uid_capture",
)
SIDES = ("zero-shot", "baseline")
PLACEHOLDERS = {
    "m",
    "n",
    "k",
    "batch",
    "type",
    "layout",
    "trans_a",
    "trans_b",
    "initialization",
    "solution_uid",
    "library_dir",
    "side",
    "output",
    "cache_flush",
    "warmup_iterations",
    "cold_iterations",
}
EIGHT_BIT = re.compile(r"(?<![a-z0-9])(f8n?|b8n?|i8)(?![0-9])")
SECOND_INIT = ("hpl", "trig_float")
DIRECTORY = Path("evaluation")


class EvaluationError(RuntimeError):
    """A plan or a results ingest that is refused."""


def _sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def eight_bit(label):
    """Whether a problem-type label has an 8-bit input or output (``f8->b8/f32``, ``i8->...``)."""
    return bool(EIGHT_BIT.search(label.split("/")[0]))


def _fields(template):
    try:
        return {name for _, name, _, _ in string.Formatter().parse(template) if name}
    except ValueError as error:
        raise EvaluationError(f"malformed template {template!r}: {error}") from None


def _flags(template):
    text = re.sub(r"\{[^}]*\}", " ", template)
    return sorted({token.split("=")[0] for token in text.split() if token.startswith("-")})


def check_methodology(document, help_text=None):
    """``(steps, settings, flags_validated)`` of a methodology; EvaluationError if incomplete."""
    if not isinstance(document, dict) or document.get("schema") != METHODOLOGY:
        raise EvaluationError(f"the methodology must be a {METHODOLOGY} document")
    problems = []

    def declared(kind, name, item, needs):
        if not isinstance(item, dict):
            problems.append(f"{kind} {name}: missing")
            return
        if item.get("status") not in STATUSES:
            problems.append(f"{kind} {name}: status must be one of {', '.join(STATUSES)}")
        if not str(item.get("source") or "").strip():
            problems.append(f"{kind} {name}: no source for its {item.get('status')} status")
        if needs not in item or item[needs] in (None, "", []):
            problems.append(f"{kind} {name}: no {needs}")

    steps, settings = document.get("steps") or {}, document.get("settings") or {}
    for name in STEPS:
        declared("step", name, steps.get(name), "command")
    for name in SETTINGS:
        declared("setting", name, settings.get(name), "value")
    flags = set()
    for name in STEPS:
        command = (steps.get(name) or {}).get("command")
        if isinstance(command, str):
            unknown = _fields(command) - PLACEHOLDERS
            if unknown:
                problems.append(f"step {name}: unknown placeholders {sorted(unknown)}")
            flags.update(_flags(command))
    if problems:
        raise EvaluationError("methodology refused: " + "; ".join(problems))
    inits = settings["initialization"]["value"]
    if not isinstance(inits, list) or not all(isinstance(i, str) for i in inits):
        raise EvaluationError("setting initialization: value must be a list of names")
    validated = False
    if help_text is not None:
        absent = sorted(
            flag
            for flag in flags
            if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_text)
        )
        if absent:
            raise EvaluationError(f"flags absent from the bench --help capture: {absent}")
        validated = True
    return steps, settings, validated


def _kernels(root, job):
    """Every kernel of every frozen library: ``(type, layout, logic_file, solution_uid)``."""
    from .driver import slug

    found = []
    for row in job.get("libraries") or []:
        if not row.get("logic_file"):
            continue
        record = json.loads((root / slug(row["type"]) / f"record_{row['layout']}.json").read_text())
        for kernel in record.get("kernels") or []:
            found.append((row["type"], row["layout"], row["logic_file"], kernel["solution_uid"]))
    return found


def _dataset(path, root, job):
    path = Path(path).resolve()
    data = path.read_bytes()
    under = [r for r in attest.deny_roots(root, job) if path.is_relative_to(Path(r))]
    return {
        "path": str(path),
        "sha256": _sha(data),
        "registered": "after the freeze",
        "isolation": "proven" if under else "unproven",
        "detail": (
            f"under the synthesis deny root {under[0]}"
            if under
            else "not under a recorded synthesis deny root: synthesis could have read it"
        ),
    }


def _render(template, values):
    return template.format(**values)


def plan(job_dir, methodology, *, help_text=None, dataset=None, acknowledge=None, gates=None):
    """Write ``evaluation/plan.json`` for a frozen job and return it. EvaluationError if refused."""
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise EvaluationError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    out = root / DIRECTORY
    if (out / "results.json").exists():
        raise EvaluationError("results exist: no plan or promotion bar can be attached now")
    if (out / "plan.json").exists():
        raise EvaluationError("a plan exists for this freeze; it is never replaced")
    steps, settings, validated = check_methodology(methodology, help_text)
    verdict = check.get("verdict") or {}
    label = "promotion"
    if verdict.get("status") != "complete":
        if acknowledge != verdict.get("reasons"):
            raise EvaluationError(
                f"the freeze is {verdict.get('status')}: acknowledge must equal its verdict "
                f"reasons exactly, {verdict.get('reasons')}"
            )
        label = "diagnostic"
    try:
        drawn = challenge_module.draw(root, **_challenge_parameters(root))
    except challenge_module.ChallengeError as error:
        raise EvaluationError(f"challenge set: {error}") from None
    job = json.loads((root / freeze_module.JOB).read_text())
    covered = {tuple(pair) for pair in (job.get("coverage") or {}).get("covered") or []}
    inits = list(settings["initialization"]["value"])
    types = sorted({t for t, _ in covered})
    short = [t for t in types if eight_bit(t)]
    if short and not ("rand_int" in inits and any(i in inits for i in SECOND_INIT)):
        raise EvaluationError(
            f"8-bit types {short} need two initializations, rand_int and one of "
            f"{', '.join(SECOND_INIT)}; the methodology gives {inits}"
        )
    fixed = {
        name: settings[name]["value"]
        for name in ("cache_flush", "warmup_iterations", "cold_iterations")
    }
    sweep = []
    for label_, layout, logic, uid in _kernels(root, job):
        values = _values(label_, layout, uid=uid, library=Path(logic).parent, **fixed)
        sweep.append(
            {
                "id": f"sweep:{label_}:{layout}:{uid}",
                "type": label_,
                "layout": layout,
                "solution_uid": uid,
                "command": _render(steps["per_kernel_sweep"]["command"], values),
            }
        )
    verify, timing = [], []
    for size in drawn["sizes"]:
        pair = (size["type"], size["layout"])
        if pair not in covered:
            continue
        shape = f"{size['m']}x{size['n']}x{size['k']}x{size.get('batch', 1)}"
        case = f"{pair[0]}:{pair[1]}:{shape}"
        library = Path(_logic(job, pair)).parent
        needed = inits if eight_bit(pair[0]) else inits[:1]
        for init in needed:
            values = _values(*pair, size=size, init=init, library=library, **fixed)
            verify.append(
                {
                    "id": f"verify:{case}:{init}",
                    "case": case,
                    "type": pair[0],
                    "initialization": init,
                    "command": _render(steps["strict_verify"]["command"], values),
                }
            )
        options = None
        for side in SIDES:
            values = _values(
                *pair, size=size, init=inits[0], side=side, library="{library_dir}", **fixed
            )
            command = _render(steps["timing"]["command"], values)
            options = options or command
            if command != options:
                raise EvaluationError("the timing template differs between sides")
            timing.append(
                {"id": f"timing:{case}:{side}", "case": case, "side": side, "options": command}
            )
    document = {
        "schema": PLAN_SCHEMA,
        "label": label,
        "freeze_digest": check["digest"],
        "list_digest": check["list_digest"],
        "arch": check.get("arch"),
        "acknowledged": acknowledge if label == "diagnostic" else None,
        "challenge_sha256": drawn["manifest"]["sizes_sha256"],
        "methodology": {
            "sha256": _sha(json.dumps(methodology, sort_keys=True)),
            "document": methodology,
        },
        "flags_validated": validated,
        "covered": sorted([list(pair) for pair in covered]),
        "initializations": {t: inits if eight_bit(t) else inits[:1] for t in types},
        "uid_capture": settings["uid_capture"]["value"],
        "steps": {
            "per_kernel_sweep": sweep,
            "strict_verify": verify,
            "timing": timing,
            "library_load_proof": {
                "id": "load-proof",
                "command": _render(
                    steps["library_load_proof"]["command"],
                    _values("", "", library=root, **fixed),
                ),
                "libraries": (root / freeze_module.LIST).read_text().splitlines(),
            },
        },
        "dataset": _dataset(dataset, root, job) if dataset else None,
        "gates": (
            {"sha256": _sha(json.dumps(gates, sort_keys=True)), "document": gates}
            if gates is not None
            else None
        ),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(json.dumps(document, indent=1) + "\n")
    return document


def _challenge_parameters(root):
    manifest = root / challenge_module.DIRECTORY / "manifest.json"
    if not manifest.exists():
        raise EvaluationError("draw the challenge set first (kintsugi_challenge_sizes)")
    return json.loads(manifest.read_text())["parameters"]


def _logic(job, pair):
    for row in job.get("libraries") or []:
        if (row["type"], row["layout"]) == pair and row.get("logic_file"):
            return row["logic_file"]
    raise EvaluationError(f"no frozen library for {pair}")


def _values(label, layout, *, size=None, init="", uid="", side="zero-shot", library="", **fixed):
    size = size or {}
    return {
        "m": size.get("m", ""),
        "n": size.get("n", ""),
        "k": size.get("k", ""),
        "batch": size.get("batch", 1),
        "type": label,
        "layout": layout,
        "trans_a": layout[:1] or "",
        "trans_b": layout[1:2] or "",
        "initialization": init,
        "solution_uid": uid,
        "library_dir": str(library),
        "side": side,
        "output": "{output}",
        **fixed,
    }


# --- results ---------------------------------------------------------------------------------


def _results(directory):
    records = []
    for path in sorted(Path(directory).glob("*.json")):
        data = json.loads(path.read_text())
        records += data if isinstance(data, list) else [data]
    return records


def record(job_dir, results_dir, *, replay=None):
    """Check the results of a GPU run against the plan; write ``evaluation/results.json``."""
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise EvaluationError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    path = root / DIRECTORY / "plan.json"
    if not path.exists():
        raise EvaluationError("no evaluation plan (kintsugi_evaluation_plan)")
    planned = json.loads(path.read_text())
    if planned["freeze_digest"] != check["digest"]:
        raise EvaluationError("the plan belongs to another freeze")
    try:
        results = _results(results_dir)
    except (OSError, ValueError) as error:
        raise EvaluationError(f"unreadable results: {error}") from None
    foreign = {r.get("freeze_digest") for r in results} - {check["digest"]}
    if foreign:
        raise EvaluationError(f"results for another freeze: {sorted(map(str, foreign))}")
    by_id = {r.get("id"): r for r in results}
    job = json.loads((root / freeze_module.JOB).read_text())
    frozen = {uid for *_, uid in _kernels(root, job)}
    reasons = []
    steps = planned["steps"]
    for step in ("per_kernel_sweep", "strict_verify", "timing"):
        for entry in steps[step]:
            got = by_id.get(entry["id"])
            if got is None:
                reasons.append(f"missing: {entry['id']}")
            elif step != "timing" and got.get("passed") is not True:
                reasons.append(
                    f"{'sweep' if step == 'per_kernel_sweep' else 'verify'} failed: {entry['id']}"
                )
            elif step == "timing" and got.get("options") != entry["options"]:
                reasons.append(f"option mismatch: {entry['id']}")
    proof = by_id.get(steps["library_load_proof"]["id"])
    listed = {line.split("  ")[0] for line in steps["library_load_proof"]["libraries"]}
    if (
        not proof
        or proof.get("passed") is not True
        or not listed <= set(proof.get("loaded_sha256") or [])
    ):
        reasons.append("library-load proof: missing, failed or not every frozen library loaded")
    verify_uid = {}
    for entry in steps["strict_verify"]:
        got = by_id.get(entry["id"]) or {}
        if got.get("solution_uid") is not None:
            verify_uid.setdefault(entry["case"], set()).add(got["solution_uid"])
            if got["solution_uid"] not in frozen:
                reasons.append(f"foreign uid {got['solution_uid']}: {entry['id']}")
    for entry in steps["timing"]:
        got = by_id.get(entry["id"]) or {}
        if entry["side"] != "zero-shot" or "solution_uid" not in got:
            continue
        uid = got["solution_uid"]
        if uid not in frozen:
            reasons.append(f"foreign uid {uid}: {entry['id']}")
        elif verify_uid.get(entry["case"]) != {uid}:
            reasons.append(
                f"uid mismatch: {entry['id']} timed {uid}, verified {sorted(verify_uid.get(entry['case'], []))}"
            )
    for label, inits in planned["initializations"].items():
        if eight_bit(label):
            seen = {
                by_id[e["id"]].get("initialization")
                for e in steps["strict_verify"]
                if e["type"] == label and e["id"] in by_id
            }
            if not ("rand_int" in seen and seen & set(SECOND_INIT)):
                reasons.append(
                    f"8-bit {label}: verified under {sorted(map(str, seen))}, not two initializations"
                )
    parity_result = parity(root, job, steps["timing"], by_id, replay=replay)
    if parity_result["status"] != "ok":
        reasons.append(f"parity: {parity_result['status']}")
    document = {
        "schema": RESULTS_SCHEMA,
        "evaluation_only": True,
        "freeze_digest": check["digest"],
        "plan_sha256": _sha(path.read_bytes()),
        "label": planned["label"],
        "status": "complete" if not reasons else "incomplete",
        "reasons": reasons,
        "results": len(results),
        "parity": parity_result,
    }
    (root / DIRECTORY / "results.json").write_text(json.dumps(document, indent=1) + "\n")
    return document


# --- parity ----------------------------------------------------------------------------------


def predict(arch, logic_file, shapes):
    """UIDs the runtime's Origami dispatch picks from a frozen library at ``shapes`` (CPU)."""
    import yaml

    from . import oracle, scoring

    library = yaml.load(Path(logic_file).read_bytes(), Loader=yaml.CSafeLoader)
    problem = library["ProblemType"]
    solutions = [oracle.stored_solution(library, i) for i in range(len(library["Solutions"]))]
    scorer = scoring.RuntimeScorer(arch, problem)
    latency, _ = scorer.matrix(solutions, shapes)
    picks = scoring.runtime_pick(
        latency,
        scoring.admits(solutions, shapes, problem),
        [scoring.tile_intensity(s) for s in solutions],
        [0] * len(solutions),
        [(s["MacroTile0"], s["MacroTile1"], s["DepthU"]) for s in solutions],
        shapes,
        list(range(len(solutions))),
        occupancy=[s.get("CUOccupancy", 1) for s in solutions],
    )
    return [solutions[p]["SolutionUID"] if p >= 0 else None for p in picks]


def parity(root, job, timing, by_id, *, replay=None):
    """Agreement of the launched UID with the CPU replay, per (type, layout); fail closed."""
    replay = replay or predict
    cases = {}
    for entry in timing:
        got = by_id.get(entry["id"]) or {}
        if entry["side"] == "zero-shot" and "solution_uid" in got:
            label, layout, shape = entry["case"].split(":")
            m, n, k, batch = (int(v) for v in shape.split("x"))
            cases.setdefault((label, layout), []).append(
                ({"m": m, "n": n, "k": k, "batch": batch}, got["solution_uid"])
            )
    agree, mismatches = 0, []
    try:
        for pair, items in sorted(cases.items()):
            predicted = replay(job["arch"], _logic(job, pair), [shape for shape, _ in items])
            for (shape, launched), guess in zip(items, predicted):
                if guess == launched:
                    agree += 1
                else:
                    mismatches.append(
                        {"pair": list(pair), **shape, "launched": launched, "predicted": guess}
                    )
    except Exception as error:  # noqa: BLE001 - an unavailable scorer is a failed check
        return {"status": "unavailable", "reason": f"{type(error).__name__}: {error}"[:400]}
    if not cases:
        return {"status": "unavailable", "reason": "no timed zero-shot case with a UID"}
    return {
        "status": "ok" if not mismatches else "mismatch",
        "agree": agree,
        "cases": agree + len(mismatches),
        "mismatches": mismatches[:200],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.evaluation",
        description="Plan the post-hoc evaluation of a frozen zero-shot job, or record results.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("plan")
    make.add_argument("dir")
    make.add_argument("--methodology", required=True)
    make.add_argument("--bench-help", help="a capture of hipblaslt-bench --help")
    make.add_argument("--dataset")
    make.add_argument("--gates", help="a pre-registered promotion bar (JSON)")
    make.add_argument("--acknowledge", help="JSON list: the freeze's verdict reasons, verbatim")
    ingest = sub.add_parser("record")
    ingest.add_argument("dir")
    ingest.add_argument("results")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            document = plan(
                args.dir,
                json.loads(Path(args.methodology).read_text()),
                help_text=Path(args.bench_help).read_text() if args.bench_help else None,
                dataset=args.dataset,
                acknowledge=json.loads(args.acknowledge) if args.acknowledge else None,
                gates=json.loads(Path(args.gates).read_text()) if args.gates else None,
            )
            print(
                f"{document['label']} plan: {len(document['steps']['strict_verify'])} verify cases"
            )
            return 0
        document = record(args.dir, args.results)
    except (EvaluationError, OSError, ValueError) as error:
        print(f"evaluation: {error}", file=sys.stderr)
        return 1
    print(f"{document['status']}: " + "; ".join(document["reasons"][:20]))
    return 0 if document["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
