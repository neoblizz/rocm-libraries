# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build zero-shot Origami libraries for every data type of an architecture, library-free.

``served_types`` finds the data types from first principles: TensileLite's generator must
accept the type's problem type and certify a kernel for it on the target, and Origami's
profile of the target says whether it can rank those kernels. No logic file is consulted.

``build_all`` synthesizes one library per (type, layout) in a pool of worker processes. Each
worker runs under its own ``guard.LibraryFree`` and writes its access audit next to its result,
so the job's audit covers every process that touched a file.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from . import guard as guard_module
from . import oracle as oracle_module

SCHEMA = "kintsugi.zero-shot-job/1"
LAYOUTS = tuple(oracle_module.LAYOUTS)
_SERVED_CACHE = {}
VECTOR_FMA_TYPES = ("s", "d")  # input types with a native vector fused multiply-add


def slug(label):
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def _probe_type(arch, label):
    """One type's verdict: served as ``mi``, served as ``mac`` (Origami-unscoreable), or not."""
    from . import synth

    try:
        synthesis = synth.Synthesis(arch, label, "NN", progress=lambda _m: None)
    except Exception as error:  # TensileLite refused the problem type itself
        return {
            "type": label,
            "served": False,
            "reason": f"TensileLite refused the problem type: {error}"[:600],
        }
    seeding = synthesis.choose_mode()
    verdict = {
        "type": label,
        "problem_type": synthesis.oracle.problem_name,
        "epilogue": synthesis.epilogue,
        "notes": synthesis.notes,
        "seeding": seeding,
    }
    if synthesis.mode == "mi":
        return dict(verdict, served=True, origami_scoreable=True)
    # No matrix instruction the model knows. A MAC kernel computes on the vector ALU, which has
    # a native fused multiply-add for fp32 and fp64 only (v_fma_f32, v_fma_f64). tf32 is fp32
    # input computed with XF32 matrix instructions: without them it is the fp32 library again.
    # The packed sub-byte types have no vector arithmetic, and the generator's acceptance of a
    # MAC configuration for them is not evidence that such a kernel computes them.
    fields = oracle_module.FIRST_PRINCIPLES_TYPES[label]
    if fields.get("F32XdlMathOp"):
        return dict(
            verdict,
            served=False,
            reason=f"{arch} has no XF32 matrix instruction (Origami's profile lists none); "
            "without one, tf32 is computed as fp32, which the fp32 library already serves",
        )
    if fields["DataType"] not in VECTOR_FMA_TYPES:
        return dict(
            verdict,
            served=False,
            reason=f"{arch} has no matrix instruction for {label} that Origami models, and the "
            "vector ALU has no arithmetic for this packed type, so no kernel computes it natively",
        )
    # The type is served only if the generator certifies a MAC kernel for it.
    for genome in synth.seed_genomes("mac")[:96]:
        certificate = synthesis.oracle.derive(synth.mac_params(genome))
        if certificate.legal:
            return dict(
                verdict,
                served=True,
                origami_scoreable=False,
                reason="no matrix instruction on the target that Origami models for this type; "
                "MAC kernels, chosen under the runtime's fallback order",
            )
    return dict(
        verdict,
        served=False,
        reason=f"TensileLite certified neither a matrix-instruction kernel nor a MAC kernel "
        f"({len(synthesis.refusals)} distinct refusals)",
        refusals_top=dict(sorted(synthesis.refusals.items(), key=lambda kv: -kv[1])[:4]),
    )


def served_types(arch, progress=None):
    """``(served, not_served)`` verdict lists for every type of ``FIRST_PRINCIPLES_TYPES``."""
    if arch in _SERVED_CACHE:
        return _SERVED_CACHE[arch]
    served, not_served = [], []
    for label in oracle_module.FIRST_PRINCIPLES_TYPES:
        if progress:
            progress(f"probing {label} on {arch}")
        verdict = _probe_type(arch, label)
        (served if verdict["served"] else not_served).append(verdict)
    _SERVED_CACHE[arch] = (served, not_served)
    return served, not_served


def _worker(arch, label, layout, out_dir, deny, options):
    """Synthesize one library in this process under its own guard; return its record."""
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    from . import synth

    directory = Path(out_dir) / slug(label)
    directory.mkdir(parents=True, exist_ok=True)
    audit_path = Path(out_dir) / "audit" / f"{slug(label)}_{layout}.json"
    log = []
    started = time.time()
    # Earlier jobs beside this one are denied: the worker reads back only its own job.
    siblings = [
        path
        for path in guard_module.existing_children(Path(out_dir).parent, keep=[out_dir])
        if Path(path).is_dir()
    ]
    guard = guard_module.LibraryFree(
        denied_roots=[*deny, *siblings], allowed_roots=[out_dir], log_path=audit_path
    )
    with guard:
        try:
            record = synth.synthesize(
                arch,
                label,
                layout,
                directory,
                progress=lambda message: log.append(f"{time.time() - started:8.1f}s {message}"),
                **options,
            )
        except Exception as error:  # one failed type must not stop the others
            record = {
                "type": label,
                "layout": layout,
                "outcome": "failed",
                "error": f"{type(error).__name__}: {error}"[:2000],
            }
    record["library_free_audit"] = {
        "file": str(audit_path),
        "violations": len(guard.violations),
        "distinct_paths": len(guard.accessed),
        "library_free": not guard.violations,
    }
    record["log"] = log
    (directory / f"record_{layout}.json").write_text(
        json.dumps(record, indent=1, default=str) + "\n"
    )
    return record


def _summary(record):
    certificate = record.get("certificate") or {}
    return {
        "type": record.get("type"),
        "layout": record.get("layout"),
        "outcome": record.get("outcome"),
        "kernels": record.get("kernel_count", 0),
        "mode": (record.get("seeding") or {}).get("mode"),
        "origami_scoreable": (
            (record.get("seeding") or {}).get("mode") == "mi" if record.get("seeding") else None
        ),
        "certificate_passes": certificate.get("passes"),
        "heldout_worst_regret": certificate.get("heldout_worst"),
        "heldout_p95_regret": certificate.get("heldout_p95"),
        "adversarial_worst_regret": certificate.get("adversarial_worst"),
        "residual_holes": certificate.get("residual_holes"),
        "logic_file": record.get("logic_file"),
        "library_free": (record.get("library_free_audit") or {}).get("library_free"),
        "elapsed_s": record.get("elapsed_s"),
        "error": record.get("error"),
    }


def build_all(arch, out_dir, *, deny=(), workers=None, progress=print, options=None, types=None):
    """Synthesize every served (type, layout) of ``arch`` into ``out_dir``; return the job record.

    No kernel budget and no time budget: each library stops on its regret certificate or when
    the hole search stalls or its rounds run out, and says which.
    """
    started = time.monotonic()
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    options = dict(options or {})
    served, not_served = served_types(arch, progress)
    if types:
        served = [verdict for verdict in served if verdict["type"] in types]
    tasks = [(verdict["type"], layout) for verdict in served for layout in LAYOUTS]
    workers = workers or max(1, min(len(tasks), (os.cpu_count() or 2) // 3))
    progress(
        f"zero-shot: {len(served)} data types x {len(LAYOUTS)} layouts = {len(tasks)} libraries "
        f"on {workers} worker processes: " + ", ".join(v["type"] for v in served)
    )
    records = []
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
        futures = {
            pool.submit(_worker, arch, label, layout, str(out_dir), list(deny), options): (
                label,
                layout,
            )
            for label, layout in tasks
        }
        for done, future in enumerate(as_completed(futures), 1):
            label, layout = futures[future]
            try:
                record = future.result()
            except Exception as error:  # a worker died
                record = {
                    "type": label,
                    "layout": layout,
                    "outcome": "failed",
                    "error": f"worker: {type(error).__name__}: {error}",
                }
            records.append(record)
            row = _summary(record)
            progress(
                f"[{done}/{len(tasks)}] {label} {layout}: {row['outcome']}, {row['kernels']} kernels, "
                f"held-out worst regret {row['heldout_worst_regret']}, holes {row['residual_holes']}"
            )
    order = {task: index for index, task in enumerate(tasks)}
    rows = sorted(
        (_summary(r) for r in records), key=lambda r: order.get((r["type"], r["layout"]), 1 << 30)
    )
    per_type = {}
    for row in rows:
        entry = per_type.setdefault(
            row["type"],
            {"kernels": 0, "libraries": 0, "accepted": 0, "certified": 0, "layouts": {}},
        )
        entry["kernels"] += row["kernels"] or 0
        entry["libraries"] += 1
        entry["accepted"] += row["outcome"] == "accepted"
        entry["certified"] += bool(row["certificate_passes"])
        entry["layouts"][row["layout"]] = row["kernels"]
        if row["origami_scoreable"] is not None:
            entry["origami_scoreable"] = row["origami_scoreable"]
    audits = [r.get("library_free_audit") or {} for r in records]
    audited = len(audits) == len(tasks) and all(
        a.get("library_free") is True and Path(a.get("file", "")).is_file() for a in audits
    )
    if not audited:
        # A missing or failed audit withdraws every library of the job: nothing is published
        # whose synthesis cannot be shown library-free.
        quarantine = out_dir / "withdrawn-audit"
        quarantine.mkdir(exist_ok=True)
        for record in records:
            logic = record.get("logic_file")
            if logic and Path(logic).is_file():
                Path(logic).rename(quarantine / Path(logic).name)
                record["logic_file"] = None
                record["outcome"] = "withdrawn: library-free audit missing or failed"
        rows = sorted(
            (_summary(r) for r in records),
            key=lambda r: order.get((r["type"], r["layout"]), 1 << 30),
        )
    outcome = (
        "accepted"
        if rows and all(r["outcome"] == "accepted" for r in rows)
        else "failed" if not any(r["logic_file"] for r in rows) else "partial"
    )
    result = {
        "schema": SCHEMA,
        "kind": "library",
        "source": "zero-shot",
        "arch": arch,
        "outcome": outcome,
        "selection_family": "Origami (Prediction) libraries only",
        "served_types": served,
        "not_served": not_served,
        "per_type": per_type,
        "libraries": rows,
        "library_free": {
            "worker_audits": len(audits),
            "violations": sum(a.get("violations", 0) for a in audits),
            "all_library_free": audited,
            "audit_dir": str(out_dir / "audit"),
        },
        "options": options,
        "workers": workers,
        "elapsed_s": round(time.monotonic() - started, 2),
    }
    (out_dir / "zero-shot-job.json").write_text(json.dumps(result, indent=1, default=str) + "\n")
    return result


_LABELS = {
    ("S", "S"): "fp32",
    ("D", "D"): "fp64",
    ("X", "X"): "tf32",
    ("H", "H"): "fp16",
    ("B", "B"): "bf16",
    ("I8", "I8"): "int8",
    ("F8", "F8"): "fp8",
    ("B8", "B8"): "bf8",
    ("F8", "B8"): "fp8 x bf8",
    ("B8", "F8"): "bf8 x fp8",
    ("F6", "F6"): "fp6",
    ("B6", "B6"): "bf6",
    ("F4", "F4"): "fp4",
}


def label_of(a, b=None):
    """The ``FIRST_PRINCIPLES_TYPES`` label of a request's input types, or None."""
    return _LABELS.get((a, b or a))
