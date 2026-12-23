# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The three requests: rank kernels, write a logic file for sizes, build a covering library."""

import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import corpus, library, models, select
from .spec import ALL_TYPE_INPUTS, TYPE_NAMES

SCHEMA = "kintsugi.advisor/1"


class NeedsInput(ValueError):
    """The request cannot be acted on until the person answers these questions."""

    def __init__(self, questions, request=None):
        super().__init__("; ".join(questions))
        self.questions = list(questions)
        self.request = request


class Failed(RuntimeError):
    """A stage failed for a reason the agent can report: ``reason`` is a stable code."""

    def __init__(self, reason, message, result=None):
        super().__init__(message)
        self.reason = reason
        self.result = result


@dataclass
class Context:
    """Where a request lands in the logic corpus, and the kernels it may choose from."""

    request: object
    root: Path
    arch: str
    spec: object
    matches: list
    family: list
    kernels: list
    notes: list
    header: dict
    types: object
    device: object

    def describe(self):
        primary = self.family[0].entry
        return {
            "arch": self.arch,
            "problem_type": {key: value for key, value in asdict(self.spec).items()},
            "problem_type_names": {
                role: TYPE_NAMES.get(getattr(self.spec, role), getattr(self.spec, role))
                for role in ("a", "b", "d", "compute")
            },
            "primary_logic": primary.describe(self.root),
            "pool_sources": [item.entry.describe(self.root)["logic_file"] for item in self.family],
            "pool_kernels": len(self.kernels),
            "pool_stream_k_kernels": sum(1 for kernel in self.kernels if kernel.stream_k),
            "pool_notes": self.notes,
            "unrequested_features": list(self.family[0].extras),
            "hardware": {
                key: getattr(self.device, key)
                for key in ("name", "compute_units", "clock_ghz", "hbm_gbps", "source")
            },
        }


def context(request, logic_root=None, *, hardware_override=None):
    """Resolve the request against the corpus. Raises NeedsInput rather than guessing.

    Raises Failed (``no_checked_kernels``) when every matching family holds only unchecked
    kernels.
    """
    questions = [
        question
        for question in request.questions
        if not question.startswith(("Which mode", "Which problem sizes"))
    ]
    if questions:
        raise NeedsInput(questions, request)
    root = corpus.logic_root(logic_root)
    arch = request.arch
    spec = request.spec.resolved(arch)
    matches = corpus.match(spec, arch, root, compute_units=request.compute_units)
    if not matches:
        archs = sorted({entry.arch for entry in corpus.scan(root)})
        raise NeedsInput(
            [f"No logic file targets {arch}. Architectures with logic: {', '.join(archs)}."],
            request,
        )
    families = corpus.problem_families(matches)
    if not families:
        nearest = [item.describe(root) for item in matches[:5]]
        error = NeedsInput(
            [
                "No shipped logic file of "
                f"{arch} has this problem type. The nearest differ in: "
                + "; ".join(
                    f"{item['logic_file']} ({', '.join(item['differences'])})" for item in nearest
                )
                + ". Change the request to one of them, or tune the new problem type with "
                "TensileLite first."
            ],
            request,
        )
        error.nearest = nearest
        raise error
    # The best family whose files hold generator-checked kernels; handwritten ones stay out.
    skipped = []
    for family in families:
        kernels, notes = corpus.pool([item.entry for item in family])
        if kernels:
            break
        skipped.append(
            f"{family[0].entry.describe(root)['logic_file']}: only handwritten or unchecked "
            "kernels"
        )
    else:
        raise Failed(
            "no_checked_kernels",
            "Every shipped logic family of this problem type holds only handwritten or "
            "unchecked kernels, which the advisor cannot check: " + "; ".join(skipped[:5]),
        )
    notes = skipped + notes
    primary = family[0].entry
    header = corpus.header(primary)
    types = models.Types.of(primary.problem_type)
    units = request.compute_units or primary.compute_units
    device = models.hardware(arch, units, hardware_override)
    return Context(
        request, root, arch, spec, matches, family, kernels, notes, header, types, device
    )


def _backend(ctx, backend):
    """The analytical backend; ``auto`` and ``gpu`` pick Origami, else the roofline."""
    name = None if backend == "gpu" else backend
    return models.resolve(name, ctx.arch, ctx.device.compute_units)


def _matrix(ctx, problems, backend, deadline, progress):
    name = _backend(ctx, backend)
    progress(f"Modeling {len(ctx.kernels)} kernels on {len(problems)} sizes with {name}")
    return select.evaluate(
        ctx.kernels,
        problems,
        ctx.header["ProblemType"],
        ctx.types,
        ctx.device,
        name,
        header=ctx.header,
        deadline=deadline,
        compute_units=ctx.device.compute_units,
    )


def _deadline(request, default=None):
    budget = request.time_budget_s if request.time_budget_s is not None else default
    return (time.monotonic() + budget) if budget else None


def _kernel(ctx, index):
    return ctx.kernels[index].describe(ctx.root)


def rank(request, *, logic_root=None, top=5, hardware_override=None, progress=print):
    """Top kernels per size under an analytical backend. Writes no logic file."""
    if not request.problems:
        raise NeedsInput(["Which problem sizes (M, N, K and batch)?"], request)
    ctx = context(request, logic_root, hardware_override=hardware_override)
    matrix = _matrix(ctx, request.problems, request.backend, _deadline(request), progress)
    ranked = select.per_problem(matrix, top)
    for item in ranked:
        for candidate in item["candidates"]:
            candidate.update(_kernel(ctx, candidate.pop("kernel_index")))
    return {
        "schema": SCHEMA,
        "kind": "rank",
        "context": ctx.describe(),
        "backend": matrix.backend,
        "prefilter": matrix.prefilter,
        "evidence": "analytical",
        "ranking": ranked,
        "unscored": matrix.reasons,
        "assumptions": request.assumptions,
    }


def validated(ctx, compose, target, progress, rounds=3):
    """Compose, load the file with the generator in a scratch directory, and publish it.

    ``compose(refused, refused_cells)`` returns the chosen pool rows and the compose options;
    refused kernels, and (kernel, column) pairs whose size the derived predicates reject, are
    excluded on the next round. The file is published at ``target`` only once the loader
    accepts it (or the loader is not installed: ``unchecked``), and never over another file.
    Returns ``(chosen, uids), verdict``.
    """
    refused, refused_cells = set(), set()
    scratch = Path(tempfile.mkdtemp(prefix="kintsugi-stage-"))
    try:
        for _ in range(rounds):
            chosen, options = compose(refused, refused_cells)
            if not chosen:
                return ([], []), {
                    "status": "not written",
                    "reason": "no_kernel_left" if refused or refused_cells else "no_selection",
                    "detail": (
                        "no kernel left after the loader's refusals"
                        if refused or refused_cells
                        else options.get("empty_reason", "the selection chose no kernel")
                    ),
                    "refused_kernels": [_kernel(ctx, row)["kernel"] for row in sorted(refused)],
                }
            comment = options.pop("comment")
            options.pop("empty_reason", None)
            columns = options.pop("columns", None)
            logic, uids = library.compose(
                ctx.header, [ctx.kernels[row] for row in chosen], **options
            )
            data = library.render(logic, comment).encode("utf-8")
            staged = scratch / target.name
            staged.write_bytes(data)
            progress(f"Loading {target.name} with TensileLite to check every solution")
            pairs = [(problem, slot) for problem, slot, _ in options.get("rows", ())]
            verdict = library.validate(staged, pairs)
            verdict["refused_kernels"] = [_kernel(ctx, row)["kernel"] for row in sorted(refused)]
            if verdict["status"] in ("accepted", "unchecked"):
                verdict["sha256"] = library.publish(target, data)
                return (chosen, uids), verdict
            if verdict.get("invalid_slots"):
                refused |= {chosen[slot] for slot in verdict["invalid_slots"]}
                progress(
                    f"TensileLite refused {len(verdict['invalid_slots'])} kernels; choosing again"
                )
            elif verdict.get("invalid_rows") and columns is not None:
                refused_cells |= {
                    (chosen[item["slot"]], columns[item["row"]]) for item in verdict["invalid_rows"]
                }
                progress(
                    f"{len(verdict['invalid_rows'])} rows break their kernel's size predicates; "
                    "choosing again"
                )
            else:
                break
        verdict["reason"] = "loader_refused"
        return (chosen, uids), verdict
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# Kept for callers of the earlier name.
_validated = validated


def outcome(verdict, *, complete=True):
    """``accepted``, ``unchecked``, ``partial`` or ``failed``, from a validation verdict."""
    if verdict["status"] == "accepted":
        return "accepted" if complete else "partial"
    if verdict["status"] == "unchecked":
        return "unchecked" if complete else "partial"
    return "failed"


def _empty_reason(matrix, coverage=None):
    if not matrix.latency:
        reasons = ", ".join(f"{reason} ({count})" for reason, count in matrix.reasons.items())
        return f"no kernel could be modeled on these sizes: {reasons or 'no scores'}"
    if coverage is not None and coverage.stopped:
        return f"the selection stopped ({coverage.stopped}) before choosing a kernel"
    return "the selection chose no kernel"


def analytical(request, out_dir, *, logic_root=None, hardware_override=None, progress=print):
    """Mode ``analytical``: the best kernel per size on the CPU, written as an Equality file."""
    if not request.problems:
        raise NeedsInput(["Which problem sizes (M, N, K and batch)?"], request)
    ctx = context(request, logic_root, hardware_override=hardware_override)
    deadline = _deadline(request)
    matrix = _matrix(ctx, request.problems, request.backend, deadline, progress)
    out_dir = Path(out_dir)
    name = library.file_name(
        ctx.family[0].entry.path.name, ctx.arch, ctx.header.get("ScheduleName")
    )
    target = out_dir / name
    picks = {}

    def compose(refused, refused_cells):
        rows, chosen, slot_of, columns = [], [], {}, []
        picks.clear()
        for column, size in enumerate(request.problems):
            ranked = sorted(
                (value, row)
                for row, value in matrix.column(column)
                if row not in refused and (row, column) not in refused_cells
            )
            if not ranked:
                continue
            value, row = ranked[0]
            if row not in slot_of:
                slot_of[row] = len(chosen)
                chosen.append(row)
            efficiency = matrix.efficiency(row, column, "roofline") or 0.0
            picks[column] = (row, value, efficiency)
            rows.append((size, slot_of[row], 100 * efficiency))
            columns.append(column)
        comment = library.GENERATED.format(
            how=f"analytical, {matrix.backend['name']}",
            evidence="a model's forecast, not a measurement; the exact-row value is the predicted "
            "percent of each size's roofline",
        )
        return chosen, dict(
            library_type="Equality",
            rows=rows,
            comment=comment,
            taken_uids=_uids(ctx),
            columns=columns,
            empty_reason=_empty_reason(matrix),
        )

    selection, verdict = validated(ctx, compose, target, progress)
    sizes = []
    for column, size in enumerate(request.problems):
        if column not in picks:
            sizes.append(
                {
                    "problem": size,
                    "kernel": None,
                    "reason": "no kernel of the pool serves this size",
                }
            )
            continue
        row, value, efficiency = picks[column]
        sizes.append(
            {
                "problem": size,
                "predicted_us": round(value, 3),
                "roofline_efficiency": round(efficiency, 4),
                "ideal_us": round(matrix.ideal[column], 3),
                **_kernel(ctx, row),
            }
        )
    chosen, uids = selection
    written = verdict["status"] in ("accepted", "unchecked")
    complete = len(picks) == len(request.problems)
    result = {
        "schema": SCHEMA,
        "kind": "analytical",
        "outcome": outcome(verdict, complete=complete),
        "context": ctx.describe(),
        "backend": matrix.backend,
        "prefilter": matrix.prefilter,
        "evidence": "analytical",
        "sizes": sizes,
        "logic_file": str(target) if written else None,
        "validation": verdict,
        "kernels": (
            [dict(_kernel(ctx, row), new_solution_uid=uid) for row, uid in zip(chosen, uids)]
            if written
            else []
        ),
        "assumptions": request.assumptions,
        "unscored": matrix.reasons,
    }
    if written:
        result["install"] = library.install_hint(
            ctx.root, ctx.family[0].entry, "Equality", name, target
        )
        result["next_steps"] = [
            "Rebuild the library with this file and time the sizes with hipblaslt-bench: the "
            "choice is a forecast.",
            "Explore compile-time edits of the chosen kernels once the file is in the logic tree "
            "of a checkout: python3 -m kintsugi structure --logic <path in the tree>",
        ]
    return result


def _uids(ctx):
    return [kernel.solution.get("SolutionUID") for kernel in ctx.kernels]


def build_library(
    request, out_dir, *, logic_root=None, basis=None, hardware_override=None, progress=print
):
    """Mode ``library``: write a greedy covering set of kernels as an Origami logic file.

    The set keeps every size the pool reaches at the target. Without requested sizes it covers
    the sizes of ``select.fit_coverage``. The time budget (600 s by default) is split: modeling
    until 60% of it, choosing until 80%, and the rest for writing and loading the file. A build
    the budget cut short is still written and checked, and says what stopped it.
    """
    started = time.monotonic()
    basis = basis or request.basis or "pool"
    budget = request.time_budget_s if request.time_budget_s is not None else 600.0
    deadline = started + budget
    model_deadline = started + budget * 0.6
    select_deadline = started + budget * 0.8
    ctx = context(request, logic_root, hardware_override=hardware_override)
    notes = []
    if request.problems:
        problems, origin = list(request.problems), "requested sizes"
    else:
        tuned = [row for kernel in ctx.kernels for row in kernel.exact_rows]
        problems, notes = select.fit_coverage(
            len(ctx.kernels), budget, tuned, batch=request.batch or 1
        )
        origin = (
            f"log grid of M, N and K (batch {request.batch or 1}) and the sizes the shipped "
            "logic was tuned for"
        )
    matrix = _matrix(ctx, problems, request.backend, model_deadline, progress)
    progress(
        f"Choosing kernels for {len(problems)} sizes at {request.target_efficiency:.0%} ({basis})"
    )
    out_dir = Path(out_dir)
    source = ctx.family[0].entry
    name = library.file_name(source.path.name, ctx.arch, ctx.header.get("ScheduleName"))
    target = out_dir / name
    coverage_holder = {}

    def compose(refused, refused_cells):
        matrix.drop(refused)
        result = select.cover(
            matrix,
            request.target_efficiency,
            basis=basis,
            max_kernels=request.max_kernels,
            deadline=select_deadline,
        )
        coverage_holder["coverage"] = result
        comment = library.GENERATED.format(
            how=f"Origami library, {matrix.backend['name']}",
            evidence=f"a model's forecast over {len(problems)} sizes, not a measurement",
        )
        return list(result.chosen), dict(
            library_type="Prediction",
            comment=comment,
            taken_uids=_uids(ctx),
            empty_reason=_empty_reason(matrix, result),
        )

    selection, verdict = validated(ctx, compose, target, progress)
    coverage = coverage_holder["coverage"]
    report = coverage.report()
    chosen, uids = selection
    written = verdict["status"] in ("accepted", "unchecked")
    met = report["all_sizes_at_target"] and verdict["status"] == "accepted"
    complete = met and matrix.complete
    if coverage.stopped == "refinement gain below threshold":
        why = (
            f"{len(chosen)} kernels: {coverage.covering} bring every size the pool reaches to "
            f"{request.target_efficiency:.0%} of the {basis} reference (greedy cover, not a "
            f"proven minimum); {len(chosen) - (coverage.covering or 0)} more each raised the "
            "mean efficiency by at least 0.2%"
        )
    else:
        why = (
            f"{len(chosen)} kernels, chosen greedily by the sizes each brings to "
            f"{request.target_efficiency:.0%} of the {basis} reference"
            + (f"; stopped by the {coverage.stopped}" if coverage.stopped else "")
        )
    result = {
        "schema": SCHEMA,
        "kind": "library",
        "outcome": outcome(verdict, complete=complete),
        "context": ctx.describe(),
        "backend": matrix.backend,
        "prefilter": matrix.prefilter,
        "evidence": "analytical",
        "coverage_sizes": {"count": len(problems), "origin": origin, "notes": notes},
        "coverage": report,
        "target_met": met,
        "how_many_kernels": why,
        "logic_file": str(target) if written else None,
        "validation": verdict,
        "kernels": (
            [
                dict(
                    _kernel(ctx, row),
                    new_solution_uid=uid,
                    sizes_won=sum(1 for _, pick, _, _ in coverage.selection() if pick == row),
                )
                for row, uid in zip(chosen, uids)
            ]
            if written
            else []
        ),
        "assumptions": request.assumptions,
        "unscored": matrix.reasons,
    }
    if written:
        result["install"] = library.install_hint(ctx.root, source, "Prediction", name, target)
        result["next_steps"] = [
            "Build the library with this file in the Origami directory and time a sample of the "
            "coverage sizes on a GPU: the coverage is a forecast.",
            "At run time Origami selects among these kernels with its own model; the coverage "
            "assumes it picks the kernel this backend predicts fastest.",
        ]
    elapsed = time.monotonic() - started
    result["budget"] = {
        "seconds": budget,
        "elapsed_s": round(elapsed, 2),
        "within_budget": elapsed <= budget,
        "model_complete": matrix.complete,
        "deadline_s": round(deadline - started, 2),
    }
    return result


def _type_label(spec):
    """``fp16`` for one input type, ``fp8 x bf8`` for mixed inputs."""
    a, b = (TYPE_NAMES.get(char, char) for char in (spec.a, spec.b))
    return a if spec.a == spec.b else f"{a} x {b}"


def served_types(request, logic_root=None, *, hardware_override=None):
    """The input types of ``ALL_TYPE_INPUTS`` the architecture's logic serves, and the rest.

    Each type is resolved exactly as a one-type request would be (``context``), so a type is
    served when a library build for it alone would find a pool of checked kernels. Returns
    ``(served, not_served)``: lists of ``(request, label)`` and of ``{type, reason}``.
    """
    served, not_served, seen = [], [], set()
    for a, b in ALL_TYPE_INPUTS:
        spec = replace(request.spec, a=a, b=b)
        key = (spec.resolved(request.arch).a, spec.resolved(request.arch).b)
        if key in seen:
            continue
        seen.add(key)
        one = replace(
            request,
            spec=spec,
            all_types=False,
            questions=[],
            assumptions=[
                note for note in request.assumptions if not note.startswith("data types:")
            ],
        )
        label = _type_label(spec.resolved(request.arch))
        try:
            context(one, logic_root, hardware_override=hardware_override)
        except (NeedsInput, Failed) as error:
            reason = getattr(error, "questions", None) or [str(error)]
            not_served.append({"type": label, "reason": reason[0].split(". The nearest")[0]})
            continue
        served.append((one, label))
    return served, not_served


def build_libraries(
    request, out_dir, *, logic_root=None, basis=None, hardware_override=None, progress=print
):
    """Mode ``library`` for every data type: one ``build_library`` per served input type.

    Each type is built in its own subdirectory of ``out_dir`` with the same target, basis and
    sizes. A stated time budget is split evenly across the types; without one, each type gets
    the one-type default. With backend ``auto``, a type of whose pool Origami scores no kernel
    (on gfx1201, the FP32 and FP64 kernels use no matrix instruction) is built again with the
    roofline, and its row says so. The outcome is ``accepted`` when every type's is,
    ``failed`` when none wrote a file, else ``partial``.
    """
    started = time.monotonic()
    served, not_served = served_types(request, logic_root, hardware_override=hardware_override)
    if not served:
        raise NeedsInput(
            [f"No data type has a pool of checked kernels on {request.arch}."], request
        )
    share = request.time_budget_s / len(served) if request.time_budget_s is not None else None
    progress(
        f"Building {len(served)} libraries, one per data type: "
        + ", ".join(label for _, label in served)
    )
    libraries, rows = [], []
    for index, (one, label) in enumerate(served, 1):
        one = replace(one, time_budget_s=share)
        directory = Path(out_dir) / re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
        directory.mkdir(parents=True, exist_ok=True)
        progress(f"[{index}/{len(served)}] {label}")
        try:
            result = build_library(
                one,
                directory,
                logic_root=logic_root,
                basis=basis,
                hardware_override=hardware_override,
                progress=lambda message, label=label: progress(f"{label}: {message}"),
            )
        except (NeedsInput, Failed, ValueError) as error:
            result = {
                "schema": SCHEMA,
                "kind": "library",
                "outcome": "failed",
                "error": f"{type(error).__name__}: {error}",
            }
        fallback = None
        if (
            request.backend == "auto"
            and result.get("validation", {}).get("reason") == "no_selection"
            and (result.get("backend") or {}).get("name") not in (None, "roofline")
            and (result.get("coverage") or {}).get("sizes_served") == 0
        ):
            fallback = f"{result['backend']['name']} scored no kernel of this pool: " + result[
                "validation"
            ].get("detail", "")
            progress(f"{label}: {fallback}; building with the roofline instead")
            retry = Path(directory) / "roofline"
            retry.mkdir(exist_ok=True)
            result = build_library(
                replace(one, backend="roofline"),
                retry,
                logic_root=logic_root,
                basis=basis,
                hardware_override=hardware_override,
                progress=lambda message, label=label: progress(f"{label}: {message}"),
            )
            result["backend_fallback"] = fallback
        libraries.append(result)
        rows.append(
            {
                "type": label,
                "problem_type": result.get("context", {}).get("problem_type"),
                "outcome": result["outcome"],
                "backend": result.get("backend", {}).get("name"),
                "backend_fallback": fallback,
                "kernels": len(result.get("kernels", [])),
                "pool_kernels": result.get("context", {}).get("pool_kernels"),
                "sizes_at_target": result.get("coverage", {}).get("sizes_at_target"),
                "coverage_sizes": result.get("coverage", {}).get("sizes"),
                "logic_file": result.get("logic_file"),
                "validation": result.get("validation", {}).get("status"),
                "detail": result.get("error") or result.get("how_many_kernels"),
                "elapsed_s": result.get("budget", {}).get("elapsed_s"),
            }
        )
    outcomes = {row["outcome"] for row in rows}
    if outcomes == {"accepted"}:
        overall = "accepted"
    elif all(row["logic_file"] is None for row in rows):
        overall = "failed"
    else:
        overall = "partial"
    result = {
        "schema": SCHEMA,
        "kind": "library-set",
        "outcome": overall,
        "arch": request.arch,
        "evidence": "analytical",
        "data_types": rows,
        "not_served": not_served,
        "libraries": libraries,
        "assumptions": request.assumptions,
        "budget": {
            "seconds": request.time_budget_s,
            "per_type_s": share if share is not None else 600.0,
            "elapsed_s": round(time.monotonic() - started, 2),
        },
    }
    if overall == "failed":
        result["validation"] = {
            "reason": "failed",
            "detail": "no data type's library was written: "
            + "; ".join(f"{row['type']}: {row['outcome']}" for row in rows),
        }
    return result
