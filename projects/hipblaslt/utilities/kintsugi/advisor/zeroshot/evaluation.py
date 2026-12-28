# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Post-hoc evaluation of a frozen zero-shot job: a plan from a declared methodology, and the
ingest of the results a GPU run outside the MCP produced. Nothing here runs a GPU.

``plan`` builds no bench flag in: every command comes from a methodology document
(``kintsugi.eval-methodology/1``) whose steps and settings each name a ``source`` and a
``status`` (documented, owner-instruction or inferred). A step's template must bind what the
step is about (the kernel, the case, the initialization, the library, and for timing every
execution setting), so a plan cannot claim a check its commands do not select. The plan holds a
per-kernel sweep entry for every frozen kernel, strict verify of every challenge case of every
covered (type, layout), two initializations (``rand_int`` and ``hpl`` or ``trig_float``) for
8-bit types, identical timing options on both sides, and a UID capture. An incomplete freeze
yields only a ``diagnostic`` plan, and only when its verdict reasons are acknowledged verbatim.
A promotion bar (``kintsugi.promotion-bar/1``) can be attached to the plan, never afterwards.

The plan is published once, and its sha256 is the pre-registration receipt: ``record`` needs
it, and so does every result row. Each ``record`` call stores its rows as an ingest; the
evaluation is always re-derived from the plan, the freeze and every ingest (``review``), so a
failure a run reported stays a failure whatever is recorded later. Result rows are JSON
objects ``{id, freeze_digest, plan_sha256, passed, ...}`` with, per step: sweep
``solution_uid`` and ``command``; verify ``solution_uid``, ``initialization`` and ``command``;
timing ``options``, ``time_us`` and, on the zero-shot side, ``solution_uid``; the load proof
``loaded_sha256``. ``parity`` replays the runtime's Origami dispatch on the CPU for every timed
case. Library paths in commands are relative to the job directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import string
import sys
from pathlib import Path

from ...schema import atomic_write
from . import attest
from . import challenge as challenge_module
from . import freeze as freeze_module

METHODOLOGY = "kintsugi.eval-methodology/1"
BAR = "kintsugi.promotion-bar/1"
PLAN_SCHEMA = "kintsugi.eval-plan/2"
INGEST_SCHEMA = "kintsugi.eval-ingest/1"
RESULTS_SCHEMA = "kintsugi.eval-results/2"
STATUSES = ("documented", "owner-instruction", "inferred")
STEPS = ("per_kernel_sweep", "strict_verify", "timing", "library_load_proof")
STEP_NAMES = {"per_kernel_sweep": "sweep", "strict_verify": "verify", "timing": "timing"}
# Settings a timing run executes with: each must appear in the timing template.
EXECUTION = ("cache_flush", "warmup_iterations", "cold_iterations", "iteration_rule")
SETTINGS = ("initialization", *EXECUTION, "uid_capture")
SIDES = ("zero-shot", "baseline")
TYPE_FIELDS = ({"type"},)
LAYOUT_FIELDS = ({"layout"}, {"trans_a", "trans_b"})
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
    *EXECUTION,
}
# What a step's template must reference, and what has no value in that step.
REQUIRED = {
    "per_kernel_sweep": {"solution_uid", "library_dir"},
    "strict_verify": {"m", "n", "k", "initialization", "library_dir"},
    "timing": {"m", "n", "k", "initialization", "library_dir", *EXECUTION},
    "library_load_proof": {"library_dir"},
}
_CASE = {"m", "n", "k", "batch", "initialization"}
_PROBLEM = {"type", "layout", "trans_a", "trans_b"}
UNAVAILABLE = {
    "per_kernel_sweep": _CASE | {"side"},
    "strict_verify": {"solution_uid"},
    "timing": {"solution_uid"},
    "library_load_proof": _CASE | _PROBLEM | {"solution_uid", "side"},
}
# Storage types whose strict verify needs two initializations (TensileLite type chars).
EIGHT_BIT = frozenset({"F8", "B8", "F8N", "B8N", "I8"})
SECOND_INIT = ("hpl", "trig_float")
CRITERIA = {
    "min_speedup": "baseline time over zero-shot time of the slowest fresh case",
    "min_geomean_speedup": "geometric mean of that ratio over the fresh cases",
    "max_slower_fraction": "fraction of the fresh cases whose ratio is below 1",
}
DIRECTORY = Path("evaluation")
INGESTS = DIRECTORY / "ingests"
LOAD_PROOF = "library-load-proof"
MAX_RESULT_FILES = 512
MAX_RESULT_BYTES = 64 << 20
MAX_DATASET_BYTES = 1 << 34
MAX_REASONS = 2000
_ROW_FIELDS = {
    "id": str,
    "freeze_digest": str,
    "plan_sha256": str,
    "passed": bool,
    "solution_uid": (int, str),
    "initialization": str,
    "command": str,
    "options": str,
    "time_us": (int, float),
    "loaded_sha256": list,
}


class EvaluationError(RuntimeError):
    """A plan or a results ingest that is refused."""


def _sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def _canonical(document):
    return _sha(json.dumps(document, sort_keys=True))


def eight_bit(key):
    """Whether a typed key ``[A, B, D, compute, ...]`` stores an input or the output in 8 bits."""
    return any(char in EIGHT_BIT for char in list(key)[:3])


def _keys(job):
    """``{label: typed key}`` of the job's served types."""
    return {
        row["type"]: row["key"]
        for row in job.get("served_types") or []
        if isinstance(row, dict) and row.get("key")
    }


def _eight_bit(label, keys):
    key = keys.get(label)
    if not key:
        from . import coverage

        try:
            key = coverage.candidates()[label]["key"]
        except Exception:  # noqa: BLE001 - no table here, or not a table label
            raise EvaluationError(
                f"no typed key for {label}: cannot tell whether it needs two initializations"
            ) from None
    return eight_bit(key)


def _fields(template):
    try:
        return {name for _, name, _, _ in string.Formatter().parse(template) if name}
    except ValueError as error:
        raise EvaluationError(f"malformed template {template!r}: {error}") from None


def _flags(template):
    text = re.sub(r"\{[^}]*\}", " ", template)
    return sorted({token.split("=")[0] for token in text.split() if token.startswith("-")})


def _count(value, minimum=0):
    return type(value) is int and value >= minimum


def _text(value):
    return isinstance(value, str) and bool(value.strip())


_VALUES = {
    "initialization": (
        lambda v: isinstance(v, list) and v and all(_text(i) for i in v) and len(set(v)) == len(v),
        "a list of distinct names",
    ),
    "cache_flush": (lambda v: _text(v) or _count(v), "text or a non-negative integer"),
    "warmup_iterations": (_count, "a non-negative integer"),
    "cold_iterations": (_count, "a non-negative integer"),
    "iteration_rule": (lambda v: _text(v) or _count(v, 1), "text or a positive integer"),
    "uid_capture": (lambda v: _text(v) or v is True, "true or a description of the capture"),
}


def check_methodology(document, help_text=None):
    """``(steps, settings, validation)`` of a methodology; EvaluationError if it is incomplete
    or a step does not bind what it is about. ``validation`` is ``{"validated", "detail"}``:
    true only when a bench ``--help`` capture holds every flag of every step."""
    if not isinstance(document, dict) or document.get("schema") != METHODOLOGY:
        raise EvaluationError(f"the methodology must be a {METHODOLOGY} document")
    problems = []

    def declared(kind, name, item, needs):
        if not isinstance(item, dict):
            problems.append(f"{kind} {name}: missing")
            return False
        if item.get("status") not in STATUSES:
            problems.append(f"{kind} {name}: status must be one of {', '.join(STATUSES)}")
        if not str(item.get("source") or "").strip():
            problems.append(f"{kind} {name}: no source for its {item.get('status')} status")
        if needs not in item or item[needs] in (None, "", []):
            problems.append(f"{kind} {name}: no {needs}")
            return False
        return True

    steps, settings = document.get("steps") or {}, document.get("settings") or {}
    if not isinstance(steps, dict) or not isinstance(settings, dict):
        raise EvaluationError("methodology refused: steps and settings must be objects")
    flags = {}
    for name in STEPS:
        if not declared("step", name, steps.get(name), "command"):
            continue
        command = steps[name]["command"]
        if not isinstance(command, str):
            problems.append(f"step {name}: the command must be text")
            continue
        used = _fields(command)
        unknown = used - PLACEHOLDERS
        if unknown:
            problems.append(f"step {name}: unknown placeholders {sorted(unknown)}")
        unset = used & UNAVAILABLE[name]
        if unset:
            problems.append(f"step {name}: placeholders with no value in this step {sorted(unset)}")
        unbound = sorted(REQUIRED[name] - used)
        if name != "library_load_proof":
            for what, choices in (("type", TYPE_FIELDS), ("layout", LAYOUT_FIELDS)):
                if not any(choice <= used for choice in choices):
                    unbound.append(what)
        if unbound:
            problems.append(f"step {name}: the command does not bind {', '.join(unbound)}")
        flags[name] = _flags(command)
    for name in SETTINGS:
        if declared("setting", name, settings.get(name), "value"):
            valid, wanted = _VALUES[name]
            if not valid(settings[name]["value"]):
                problems.append(f"setting {name}: value must be {wanted}")
    if problems:
        raise EvaluationError("methodology refused: " + "; ".join(problems))
    if help_text is None or not help_text.strip():
        return steps, settings, {"validated": False, "detail": "no bench --help capture"}
    absent = sorted(
        flag
        for flag in {flag for found in flags.values() for flag in found}
        if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_text)
    )
    if absent:
        raise EvaluationError(f"flags absent from the bench --help capture: {absent}")
    bare = [name for name in STEPS if not flags[name]]
    if bare:
        return (
            steps,
            settings,
            {
                "validated": False,
                "detail": f"no flag to check in {', '.join(bare)}",
            },
        )
    return steps, settings, {"validated": True, "detail": "every flag is in the capture"}


def check_bar(document):
    """The criteria of a promotion bar; EvaluationError unless every one can be evaluated."""
    if not isinstance(document, dict) or document.get("schema") != BAR:
        raise EvaluationError(f"the promotion bar must be a {BAR} document")
    unknown = sorted(set(document) - {"schema", "criteria", "source"})
    criteria = document.get("criteria")
    if unknown or not isinstance(criteria, dict) or not criteria:
        raise EvaluationError(
            "promotion bar refused: it holds schema, criteria (at least one) and an optional "
            f"source{'; unknown ' + ', '.join(unknown) if unknown else ''}"
        )
    for name, value in criteria.items():
        if name not in CRITERIA:
            raise EvaluationError(
                f"promotion bar refused: unknown criterion {name!r}; supported: "
                + "; ".join(f"{k} ({v})" for k, v in CRITERIA.items())
            )
        number = type(value) in (int, float) and math.isfinite(value)
        if not number or value < 0 or (name == "max_slower_fraction" and value > 1):
            raise EvaluationError(f"promotion bar refused: {name} must be a finite number in range")
        if name != "max_slower_fraction" and value <= 0:
            raise EvaluationError(f"promotion bar refused: {name} must be positive")
    return criteria


def register_dataset(path, root, job):
    """The registration record of an external dataset: its sha256 and whether every recorded
    guard of the job's synthesis refused it. Nothing of it is planned or checked."""
    resolved = Path(path).resolve()
    try:
        info = os.stat(resolved)
        if not stat.S_ISREG(info.st_mode):
            raise EvaluationError("the dataset is not a regular file")
        if info.st_size > MAX_DATASET_BYTES:
            raise EvaluationError(f"the dataset is larger than {MAX_DATASET_BYTES} bytes")
        digest = hashlib.sha256()
        with open(resolved, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    except OSError as error:
        raise EvaluationError(f"the dataset cannot be read: {type(error).__name__}") from None
    proven, detail = attest.denied_to_synthesis(resolved, root, job)
    return {
        "path": str(resolved),
        "sha256": digest.hexdigest(),
        "bytes": info.st_size,
        "registered": "after the freeze",
        "isolation": "proven" if proven else "unproven",
        "detail": detail,
        "use": "registered only: no case of it is planned, checked or part of any result",
    }


def _render(template, values):
    return template.format(**values)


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


def _challenge_parameters(root):
    manifest = root / challenge_module.DIRECTORY / "manifest.json"
    if not manifest.exists():
        raise EvaluationError("draw the challenge set first (kintsugi_challenge_sizes)")
    try:
        return json.loads(manifest.read_text())["parameters"]
    except (OSError, ValueError, KeyError, TypeError):
        raise EvaluationError("the challenge manifest is unreadable") from None


def _distinct(entries, field, what):
    seen = {}
    for entry in entries:
        other = seen.setdefault(entry[field], entry["id"])
        if other != entry["id"]:
            raise EvaluationError(
                f"the {what} command does not tell {other} from {entry['id']}: it must select "
                "each one"
            )


def _build(root, check, job, methodology, *, help_text, acknowledge, gates, dataset):
    """The plan document of a verified freeze; the one derivation ``plan`` and ``check_plan``
    share, so a stored plan can be compared with what its inputs produce."""
    steps, settings, validation = check_methodology(methodology, help_text)
    if gates is not None:
        check_bar(gates)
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
    published = {(item["type"], item["layout"]): item for item in check["published"]}
    covered = sorted(tuple(pair) for pair in (job.get("coverage") or {}).get("covered") or [])
    unfrozen = [pair for pair in covered if pair not in published]
    if unfrozen:
        raise EvaluationError(f"covered without a frozen library: {unfrozen}")
    keys = _keys(job)
    inits = list(settings["initialization"]["value"])
    types = sorted({label_ for label_, _ in covered})
    short = [label_ for label_ in types if _eight_bit(label_, keys)]
    if short and not ("rand_int" in inits and any(i in inits for i in SECOND_INIT)):
        raise EvaluationError(
            f"8-bit types {short} need two initializations, rand_int and one of "
            f"{', '.join(SECOND_INIT)}; the methodology gives {inits}"
        )
    fixed = {name: settings[name]["value"] for name in EXECUTION}

    def library(pair):
        return Path(published[pair]["file"]).parent.as_posix()

    sweep = [
        {
            "id": f"sweep:{pair[0]}:{pair[1]}:{uid}",
            "type": pair[0],
            "layout": pair[1],
            "solution_uid": uid,
            "command": _render(
                steps["per_kernel_sweep"]["command"],
                _values(*pair, uid=uid, library=library(pair), **fixed),
            ),
        }
        for pair, item in sorted(published.items())
        for uid in item["solution_uids"]
    ]
    verify, timing, cases = [], [], {}
    for size in drawn["sizes"]:
        pair = (size["type"], size["layout"])
        if pair not in covered:
            continue
        sample = size.get("sample", challenge_module.FRESH)
        cases[pair] = cases.get(pair, 0) + (sample == challenge_module.FRESH)
        shape = f"{size['m']}x{size['n']}x{size['k']}x{size.get('batch', 1)}"
        case = f"{pair[0]}:{pair[1]}:{shape}"
        common = {"case": case, "type": pair[0], "layout": pair[1], "sample": sample}
        for init in inits if pair[0] in short else inits[:1]:
            values = _values(*pair, size=size, init=init, library=library(pair), **fixed)
            verify.append(
                {
                    "id": f"verify:{case}:{init}",
                    **common,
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
                {
                    "id": f"timing:{case}:{side}",
                    **common,
                    "side": side,
                    "initialization": inits[0],
                    "options": command,
                }
            )
    empty = [f"{pair[0]} {pair[1]}" for pair in covered if not cases.get(pair)]
    if empty:
        raise EvaluationError(f"the challenge set has no fresh case for covered {empty}")
    _distinct(sweep, "command", "per-kernel sweep")
    _distinct(verify, "command", "strict verify")
    _distinct([entry for entry in timing if entry["side"] == SIDES[0]], "options", "timing")
    return {
        "schema": PLAN_SCHEMA,
        "label": label,
        "freeze_digest": check["digest"],
        "list_digest": check["list_digest"],
        "arch": check.get("arch"),
        "acknowledged": acknowledge if label == "diagnostic" else None,
        "challenge_sha256": drawn["manifest"]["sizes_sha256"],
        "methodology": {"sha256": _canonical(methodology), "document": methodology},
        "bench_help": (
            {"sha256": _sha(help_text), "text": help_text} if help_text is not None else None
        ),
        "flags_validated": validation["validated"],
        "flags_detail": validation["detail"],
        "working_directory": "the job directory: library paths in the commands are relative to it",
        "covered": [list(pair) for pair in covered],
        "initializations": {t: inits if t in short else inits[:1] for t in types},
        "uid_capture": settings["uid_capture"]["value"],
        "steps": {
            "per_kernel_sweep": sweep,
            "strict_verify": verify,
            "timing": timing,
            "library_load_proof": {
                "id": LOAD_PROOF,
                "command": _render(
                    steps["library_load_proof"]["command"], _values("", "", library=".", **fixed)
                ),
                "libraries": (root / freeze_module.LIST).read_text().splitlines(),
            },
        },
        "dataset": dataset,
        "gates": {"sha256": _canonical(gates), "document": gates} if gates is not None else None,
    }


def _verified(job_dir):
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise EvaluationError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    return root, check


def plan(job_dir, methodology, *, help_text=None, dataset=None, acknowledge=None, gates=None):
    """Publish ``evaluation/plan.json`` for a frozen job, once, and return it with its
    ``plan_sha256``: the receipt ``record`` and every result row must carry. EvaluationError if
    refused."""
    root, check = _verified(job_dir)
    out = root / DIRECTORY
    if (out / "results.json").exists() or any((root / INGESTS).glob("*.json")):
        raise EvaluationError("results exist: no plan or promotion bar can be attached now")
    if (out / "plan.json").exists():
        raise EvaluationError("a plan exists for this freeze; it is never replaced")
    job = json.loads((root / freeze_module.JOB).read_text())
    document = _build(
        root,
        check,
        job,
        methodology,
        help_text=help_text,
        acknowledge=acknowledge,
        gates=gates,
        dataset=register_dataset(dataset, root, job) if dataset else None,
    )
    data = (json.dumps(document, indent=1) + "\n").encode()
    out.mkdir(parents=True, exist_ok=True)
    try:
        atomic_write(out / "plan.json", data, overwrite=False)
    except FileExistsError:
        raise EvaluationError("a plan exists for this freeze; it is never replaced") from None
    (out / "plan.json").chmod(0o444)
    return dict(document, plan_sha256=_sha(data))


def check_plan(root, check):
    """``(plan, sha256)`` of the stored plan, only if it is exactly what its own methodology,
    bar and help capture, the challenge set and the freeze produce. EvaluationError otherwise:
    a plan edited after it was issued is never read."""
    path = root / DIRECTORY / "plan.json"
    if not path.exists():
        raise EvaluationError("no evaluation plan (kintsugi_evaluation_plan)")
    try:
        data = path.read_bytes()
        planned = json.loads(data)
        if planned["freeze_digest"] != check["digest"]:
            raise EvaluationError("the plan belongs to another freeze")
        job = json.loads((root / freeze_module.JOB).read_text())
        rebuilt = _build(
            root,
            check,
            job,
            planned["methodology"]["document"],
            help_text=(planned.get("bench_help") or {}).get("text"),
            acknowledge=planned.get("acknowledged"),
            gates=(planned.get("gates") or {}).get("document"),
            dataset=planned.get("dataset"),
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise EvaluationError(f"the plan is unreadable: {type(error).__name__}") from None
    except EvaluationError as error:
        raise EvaluationError(f"the plan does not hold: {error}") from None
    differing = sorted(
        key for key in set(rebuilt) | set(planned) if rebuilt.get(key) != planned.get(key)
    )
    if differing:
        raise EvaluationError(
            "the plan is not what its methodology, bar, challenge set and freeze produce "
            f"(differs in {', '.join(differing)}): it was changed after it was issued"
        )
    return planned, _sha(data)


# --- results ---------------------------------------------------------------------------------


def _row(item):
    """A result row reduced to the fields the checks read, or None if one is of a wrong type."""
    row = {}
    for name, kind in _ROW_FIELDS.items():
        if name not in item:
            continue
        value = item[name]
        if not isinstance(value, kind) or (kind is not bool and type(value) is bool):
            return None
        if isinstance(value, str) and len(value) > 1 << 16:
            return None
        if name == "loaded_sha256" and not all(isinstance(v, str) and len(v) <= 128 for v in value):
            return None
        row[name] = value
    return row if "id" in row else None


def _read_results(directory):
    """``(files, rows, malformed)`` of the ``*.json`` files of a results directory, bounded:
    regular files only, at most ``MAX_RESULT_FILES`` files and ``MAX_RESULT_BYTES`` bytes."""
    directory = Path(directory)
    try:
        if directory.is_symlink() or not directory.is_dir():
            raise EvaluationError("the results must be a directory, not a link or a file")
        names = sorted(e.name for e in os.scandir(directory) if e.name.endswith(".json"))
    except OSError as error:
        raise EvaluationError(f"unreadable results: {type(error).__name__}") from None
    if not names or len(names) > MAX_RESULT_FILES:
        raise EvaluationError(
            f"the results directory holds {len(names)} .json files; 1 to {MAX_RESULT_FILES} are read"
        )
    files, rows, malformed, total = [], [], 0, 0
    for name in names:
        path = directory / name
        try:
            info = os.lstat(path)
            if not stat.S_ISREG(info.st_mode):
                raise EvaluationError(f"results file {name} is not a regular file")
            total += info.st_size
            if total > MAX_RESULT_BYTES:
                raise EvaluationError(f"the results exceed {MAX_RESULT_BYTES} bytes")
            with open(path, "rb") as handle:
                data = handle.read(info.st_size + 1)
            if len(data) != info.st_size:
                raise EvaluationError(f"results file {name} changed while it was read")
            parsed = json.loads(data)
        except OSError as error:
            raise EvaluationError(
                f"unreadable results file {name}: {type(error).__name__}"
            ) from None
        except ValueError:
            raise EvaluationError(f"results file {name} is not JSON") from None
        items = parsed if isinstance(parsed, list) else [parsed]
        if not all(isinstance(item, dict) for item in items):
            raise EvaluationError(f"results file {name} is not a JSON object or a list of them")
        found = [_row(item) for item in items]
        malformed += sum(row is None for row in found)
        rows += [row for row in found if row is not None]
        files.append({"name": name, "sha256": _sha(data), "rows": len(items)})
    return files, rows, malformed


def _ingests(root, check, plan_sha256):
    """Every stored ingest of the job, in order; EvaluationError if one is unreadable, renamed
    or of another freeze or plan."""
    found = []
    for index, path in enumerate(sorted((root / INGESTS).glob("*.json")), 1):
        try:
            document = json.loads(path.read_text())
            valid = (
                document["schema"] == INGEST_SCHEMA
                and path.name == f"{index:04d}.json"
                and isinstance(document["rows"], list)
            )
        except (OSError, ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise EvaluationError(f"stored ingest {path.name} is unreadable or out of sequence")
        if document.get("freeze_digest") != check["digest"]:
            raise EvaluationError(f"stored ingest {path.name} belongs to another freeze")
        if document.get("plan_sha256") != plan_sha256:
            raise EvaluationError(
                f"stored ingest {path.name} was recorded under another plan: the plan changed "
                "after results were recorded"
            )
        found.append(document)
    return found


def _evaluate(planned, check, rows):
    """``{reasons, failures, by_id}`` of one ingest against the plan. ``failures`` are what a
    run reported as not passed; ``reasons`` adds every gap in the evidence. Every record of an
    id counts: nothing is replaced by a later one."""
    steps = planned["steps"]
    expected = {e["id"]: (step, e) for step in STEP_NAMES for e in steps[step]}
    proof = steps["library_load_proof"]
    grouped = {}
    for row in rows:
        grouped.setdefault(row["id"], []).append(row)
    reasons, failures, by_id = [], [], {}
    for identifier in sorted(set(grouped) - set(expected) - {proof["id"]}):
        reasons.append(f"unexpected result: {identifier[:200]}")
    names = {identifier: STEP_NAMES[step] for identifier, (step, _) in expected.items()}
    names[proof["id"]] = "library-load proof"
    for identifier, name in names.items():
        got = grouped.get(identifier) or []
        if not got:
            reasons.append(f"missing: {identifier}")
        if len(got) > 1:
            reasons.append(f"duplicate result: {identifier} ({len(got)} records)")
        if any(row.get("passed") is not True for row in got):
            failures.append(f"{name} failed: {identifier}")
        if len(got) == 1:
            by_id[identifier] = got[0]
    frozen = {(i["type"], i["layout"]): set(i["solution_uids"]) for i in check["published"]}

    def launched(entry, row):
        uid = row.get("solution_uid")
        if not freeze_module.is_uid(uid):
            reasons.append(f"no launched uid: {entry['id']}")
            return None
        if uid not in frozen.get((entry["type"], entry["layout"]), ()):
            reasons.append(f"foreign uid {uid}: {entry['id']}")
            return None
        return uid

    for entry in steps["per_kernel_sweep"]:
        row = by_id.get(entry["id"])
        if row is None:
            continue
        if row.get("solution_uid") != entry["solution_uid"]:
            reasons.append(f"sweep ran another kernel: {entry['id']}")
        if row.get("command") != entry["command"]:
            reasons.append(f"command mismatch: {entry['id']}")
    verified, unverified = {}, {}
    for entry in steps["strict_verify"]:
        row = by_id.get(entry["id"])
        ok = row is not None and row.get("passed") is True
        if row is not None:
            if row.get("command") != entry["command"]:
                reasons.append(f"command mismatch: {entry['id']}")
                ok = False
            if row.get("initialization") != entry["initialization"]:
                reasons.append(f"initialization mismatch: {entry['id']}")
                ok = False
            uid = launched(entry, row)
            verified.setdefault(entry["case"], set()).add(uid)
            ok = ok and uid is not None
        if not ok and len(planned["initializations"].get(entry["type"], [])) > 1:
            unverified.setdefault(entry["type"], set()).add(entry["case"])
    for label, cases in sorted(unverified.items()):
        reasons.append(f"8-bit {label}: {len(cases)} cases not verified under two initializations")
    for entry in steps["timing"]:
        row = by_id.get(entry["id"])
        if row is None:
            continue
        if row.get("options") != entry["options"]:
            reasons.append(f"option mismatch: {entry['id']}")
        if _time(row) is None:
            reasons.append(f"no measurement: {entry['id']}")
        if entry["side"] != SIDES[0]:
            continue
        uid = launched(entry, row)
        if uid is not None and verified.get(entry["case"]) != {uid}:
            seen = sorted(map(str, verified.get(entry["case"], ())))
            reasons.append(f"uid mismatch: {entry['id']} timed {uid}, verified {seen}")
    row = by_id.get(proof["id"])
    listed = {line.split("  ")[0] for line in proof["libraries"]}
    if row is not None and not listed <= set(row.get("loaded_sha256") or []):
        reasons.append("library-load proof: not every frozen library was loaded")
    return {"reasons": reasons + failures, "failures": failures, "by_id": by_id}


def _time(row):
    value = (row or {}).get("time_us")
    return value if type(value) in (int, float) and math.isfinite(value) and value > 0 else None


def _speedups(planned, by_id, sample):
    """``(cases, ratios)``: the planned cases of a sample and baseline/zero-shot time of those
    measured on both sides."""
    sides = {}
    for entry in planned["steps"]["timing"]:
        if entry["sample"] == sample:
            sides.setdefault(entry["case"], {})[entry["side"]] = _time(by_id.get(entry["id"]))
    ratios = [
        found[SIDES[1]] / found[SIDES[0]]
        for found in sides.values()
        if found.get(SIDES[0]) and found.get(SIDES[1])
    ]
    return len(sides), ratios


def _summary(cases, ratios):
    if not ratios:
        return {"cases": cases, "measured": 0}
    return {
        "cases": cases,
        "measured": len(ratios),
        "min_speedup": min(ratios),
        "min_geomean_speedup": math.exp(sum(math.log(r) for r in ratios) / len(ratios)),
        "max_slower_fraction": sum(r < 1 for r in ratios) / len(ratios),
    }


def evaluate_bar(planned, by_id):
    """Each criterion of the plan's bar against the paired measurements of the fresh cases:
    ``pass``, ``fail``, or ``unavailable`` while a fresh case lacks a measurement on a side.
    Residual-hole cases are summarized apart and never enter a criterion."""
    measured = _summary(*_speedups(planned, by_id, challenge_module.FRESH))
    result = {
        "fresh": measured,
        "residual_holes": _summary(*_speedups(planned, by_id, challenge_module.HOLE)),
        "criteria": None,
        "passes": None,
    }
    if not planned.get("gates"):
        return result
    complete = measured["cases"] > 0 and measured["measured"] == measured["cases"]
    criteria = {}
    for name, required in planned["gates"]["document"]["criteria"].items():
        if not complete:
            status = "unavailable"
        elif name == "max_slower_fraction":
            status = "pass" if measured[name] <= required else "fail"
        else:
            status = "pass" if measured[name] >= required else "fail"
        criteria[name] = {
            "required": required,
            "measured": measured.get(name),
            "status": status,
            "over": CRITERIA[name],
        }
    result["criteria"] = criteria
    result["passes"] = all(item["status"] == "pass" for item in criteria.values())
    return result


def review(job_dir, *, plan_sha256=None, replay=None, identity=None):
    """The evaluation of a frozen job, re-derived from its plan and every stored ingest; what
    ``record`` writes and the promotion check reads. EvaluationError if the freeze, the plan or
    an ingest does not hold, or ``plan_sha256`` (the receipt) is not the plan's."""
    root, check = _verified(job_dir)
    planned, digest = check_plan(root, check)
    if plan_sha256 is not None and plan_sha256 != digest:
        raise EvaluationError("the plan is not the one issued under this plan_sha256")
    ingests = _ingests(root, check, digest)
    if not ingests:
        raise EvaluationError("no recorded results (kintsugi_record_evaluation)")
    job = json.loads((root / freeze_module.JOB).read_text())
    evaluated = [_evaluate(planned, check, ingest["rows"]) for ingest in ingests]
    latest = evaluated[-1]
    reasons = list(latest["reasons"])
    if ingests[-1].get("malformed"):
        reasons.append(f"{ingests[-1]['malformed']} malformed result rows were not read")
    earlier = [
        f"ingest {index}: {failure}"
        for index, found in enumerate(evaluated[:-1], 1)
        for failure in found["failures"]
    ]
    reasons += [f"an earlier run failed and is never replaced: {failure}" for failure in earlier]
    parity_result = parity(
        root, check, job, planned, latest["by_id"], replay=replay, identity=identity
    )
    if parity_result["status"] != "ok":
        reasons.append(f"parity: {parity_result['status']}")
    return {
        "schema": RESULTS_SCHEMA,
        "evaluation_only": True,
        "freeze_digest": check["digest"],
        "plan_sha256": digest,
        "label": planned["label"],
        "status": "complete" if not reasons else "incomplete",
        "reasons": reasons[:MAX_REASONS],
        "reason_count": len(reasons),
        "failures": (latest["failures"] + earlier)[:MAX_REASONS],
        "ingests": [
            {
                "ingest": index,
                "rows": len(ingest["rows"]),
                "files": ingest["files"],
                "failures": len(found["failures"]),
                "reasons": len(found["reasons"]),
            }
            for index, (ingest, found) in enumerate(zip(ingests, evaluated), 1)
        ],
        "results": len(ingests[-1]["rows"]),
        "parity": parity_result,
        "bar": evaluate_bar(planned, latest["by_id"]),
    }


def record(job_dir, results_dir, *, plan_sha256, replay=None, identity=None):
    """Store the results of a GPU run as the job's next ingest and write
    ``evaluation/results.json`` (``review``). ``plan_sha256`` is the receipt ``plan`` returned;
    every row must carry it and the freeze digest. EvaluationError if refused: nothing is
    stored."""
    root, check = _verified(job_dir)
    _, digest = check_plan(root, check)
    if plan_sha256 != digest:
        raise EvaluationError("the plan is not the one issued under this plan_sha256")
    earlier = _ingests(root, check, digest)
    files, rows, malformed = _read_results(results_dir)
    foreign = sum(row.get("freeze_digest") != check["digest"] for row in rows)
    if foreign:
        raise EvaluationError(f"results for another freeze: {foreign} of {len(rows)} rows")
    unbound = sum(row.get("plan_sha256") != digest for row in rows)
    if unbound:
        raise EvaluationError(
            f"results not produced under this plan: {unbound} of {len(rows)} rows carry no or "
            "another plan_sha256"
        )
    document = {
        "schema": INGEST_SCHEMA,
        "freeze_digest": check["digest"],
        "plan_sha256": digest,
        "files": files,
        "malformed": malformed,
        "rows": rows,
    }
    (root / INGESTS).mkdir(parents=True, exist_ok=True)
    target = root / INGESTS / f"{len(earlier) + 1:04d}.json"
    try:
        atomic_write(target, (json.dumps(document, indent=1) + "\n").encode(), overwrite=False)
    except FileExistsError:
        raise EvaluationError(
            "another ingest was recorded at the same time: record again"
        ) from None
    target.chmod(0o444)
    result = review(root, plan_sha256=digest, replay=replay, identity=identity)
    atomic_write(
        root / DIRECTORY / "results.json",
        (json.dumps(result, indent=1) + "\n").encode(),
        overwrite=True,
    )
    return result


# --- parity ----------------------------------------------------------------------------------


def scorer_identity():
    """sha256 of the scorer module a replay in this process ranks with."""
    from . import provenance, scoring

    _, path = scoring.native_module()
    return provenance.sha256_file(path)


def predict(arch, logic_file, shapes):
    """UIDs the runtime's Origami dispatch picks from a frozen library at ``shapes`` (CPU):
    the first kernel of ``origami::rank_configs``' own order whose predicates admit the size."""
    import yaml

    from . import oracle, scoring

    library = yaml.load(Path(logic_file).read_bytes(), Loader=yaml.CSafeLoader)
    problem = library["ProblemType"]
    solutions = [oracle.stored_solution(library, i) for i in range(len(library["Solutions"]))]
    scorer = scoring.RuntimeScorer(arch, problem)
    admitted = scoring.admits(solutions, shapes, problem)
    picks = []
    for column, shape in enumerate(shapes):
        order = scorer.native_order(solutions, shape)
        pick = next((index for index in order if admitted[index, column]), None)
        picks.append(None if pick is None else solutions[pick]["SolutionUID"])
    return picks


def parity(root, check, job, planned, by_id, *, replay=None, identity=None):
    """Agreement of the launched UID with the CPU replay over every planned zero-shot timing
    case; fail closed. A case without a launched UID is not an agreement; a replay by another
    scorer module than the frozen job's, or one that returns too few predictions, is
    ``unavailable``."""
    replay, identity = replay or predict, identity or scorer_identity
    files = {(item["type"], item["layout"]): root / item["file"] for item in check["published"]}
    cases, total = {}, 0
    for entry in planned["steps"]["timing"]:
        if entry["side"] != SIDES[0]:
            continue
        total += 1
        m, n, k, batch = (int(v) for v in entry["case"].split(":")[2].split("x"))
        uid = (by_id.get(entry["id"]) or {}).get("solution_uid")
        cases.setdefault((entry["type"], entry["layout"]), []).append(
            ({"m": m, "n": n, "k": k, "batch": batch}, uid if freeze_module.is_uid(uid) else None)
        )
    if not total:
        return {"status": "unavailable", "reason": "no planned zero-shot timing case"}
    agree, unlaunched, mismatches = 0, 0, []
    try:
        module = identity()
        frozen = ((job.get("provenance") or {}).get("scorer") or {}).get("module_sha256")
        if module != frozen:
            return {
                "status": "unavailable",
                "reason": "the replay's scorer module is not the one the frozen job recorded",
            }
        for pair, items in sorted(cases.items()):
            predicted = list(replay(job["arch"], files[pair], [shape for shape, _ in items]))
            if len(predicted) != len(items):
                return {
                    "status": "unavailable",
                    "reason": f"the replay returned {len(predicted)} of {len(items)} predictions",
                }
            for (shape, launched), guess in zip(items, predicted):
                if launched is None:
                    unlaunched += 1
                elif guess == launched:
                    agree += 1
                else:
                    mismatches.append(
                        {"pair": list(pair), **shape, "launched": launched, "predicted": guess}
                    )
    except Exception as error:  # noqa: BLE001 - an unavailable scorer is a failed check
        return {"status": "unavailable", "reason": f"{type(error).__name__}: {error}"[:400]}
    return {
        "status": "ok" if agree == total else "mismatch",
        "agree": agree,
        "cases": total,
        "unlaunched": unlaunched,
        "mismatches": mismatches[:200],
        "scorer_module_sha256": module,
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
    ingest.add_argument("--plan-sha256", required=True, help="the receipt the plan command printed")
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
            print(f"plan_sha256 {document['plan_sha256']}")
            return 0
        document = record(args.dir, args.results, plan_sha256=args.plan_sha256)
    except (EvaluationError, OSError, ValueError) as error:
        print(f"evaluation: {error}", file=sys.stderr)
        return 1
    print(f"{document['status']}: " + "; ".join(document["reasons"][:20]))
    return 0 if document["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
