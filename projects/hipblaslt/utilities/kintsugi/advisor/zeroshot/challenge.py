# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A sealed challenge set for the post-hoc evaluation of a frozen zero-shot job.

Kintsugi draws after freeze verification. The architecture and the library list determine the
seed (``kintsugi.challenge/2 | arch | list digest``). Identical inputs and draw settings
reproduce the sizes. Per frozen (type, layout) there are two samples, kept
apart. ``fresh`` draws come from the library's recorded sampling domain inside the caps
(log-uniform Sobol and the boundary strata of ``shapes``), without any size a search of the
job gave its scorer. ``residual-hole`` diagnostics are the holes the library's last round left
and did not train on. A library whose synthesis sizes are not in the freeze cannot show a draw
independent, and a pair without a fresh case has nothing to measure: both refuse the draw and
nothing is written.

The set and its manifest are published once, atomically, to ``evaluation/challenge/``; a later
call recomputes both from the freeze and returns the stored set only if it is identical.

Usage: ``python -m kintsugi.advisor.zeroshot.challenge DIR [--draws N] [--per-stratum N]
[--max-mnk N] [--max-elements N]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import freeze as freeze_module
from . import shapes as shape_module

DOMAIN = "kintsugi.challenge/2"
SCHEMA = "kintsugi.challenge-manifest/3"
DIRECTORY = Path("evaluation") / "challenge"
DEFAULTS = {"draws": 64, "per_stratum": 4, "max_mnk": 1 << 40, "max_elements": 1 << 30}
MINIMUM = {"draws": 1, "per_stratum": 0, "max_mnk": 1, "max_elements": 1}
FRESH, HOLE = "fresh", "residual-hole"
HOLE_KINDS = ("worst_holes", "uncovered_holes", "unscored_holes")


class ChallengeError(RuntimeError):
    """A job that may not get a challenge set, or a set that does not verify."""


def seed(arch, list_digest):
    text = f"{DOMAIN}|{arch}|{list_digest}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:15], 16)


def _pair_seed(base, label, layout):
    return int(hashlib.sha256(f"{base}|{label}|{layout}".encode()).hexdigest()[:15], 16)


def synthesis_sizes(record):
    """Every size a library's search gave its scorer, read from its record.

    The splits, the probes outside them, and each round's adversarial sample and feedback; for
    a search that stopped on an error, the sizes it had observed. ValueError if the record is
    incomplete or a sampled size lies outside the recorded domain.
    """
    sizes = record["sizes"]
    if sizes["axes"] != list(shape_module.AXES):
        raise ValueError("unknown synthesis size order")

    def points(name, rows, count, sampled=True):
        if len(rows) != count:
            raise ValueError(f"{name} has {len(rows)} recorded sizes, expected {count}")
        for row in rows:
            problem = row if isinstance(row, dict) else dict(zip(sizes["axes"], row, strict=True))
            if sampled:
                reason = shape_module.outside_reason(problem, sizes)
                if reason:
                    raise ValueError(f"{name}: {reason}")
            elif not all(type(problem[axis]) is int for axis in shape_module.AXES):
                raise ValueError(f"{name}: not a size")
            yield problem

    if "observed" in sizes:
        yield from points("observed", sizes["observed"], len(sizes["observed"]), sampled=False)
        return
    for name in ("train", "heldout", "validation", "final_test"):
        yield from points(name, sizes["splits"][name], sizes[name])
    yield from points("probes", sizes["probes"], len(sizes["probes"]), sampled=False)
    if record.get("outcome") == "failed" and not record.get("rounds"):
        return  # No legal seed kernel: the search stopped after recording its splits.
    feedback = 0
    for step in record["rounds"]:
        yield from points("adversarial", step["adversarial_sizes"], step["adversarial_searched"])
        yield from points("feedback", step["feedback_sizes"], len(step["feedback_sizes"]))
        feedback += len(step["feedback_sizes"])
    if feedback != sizes["feedback"]:
        raise ValueError(f"feedback has {feedback} recorded sizes, expected {sizes['feedback']}")


def _residual_holes(record, domain):
    """Holes the last round recorded (over target, unadmitted or without a score) that the
    search did not train on."""
    trained = {tuple(size) for size in record["sizes"]["splits"]["train"]}
    trained.update(shape_module.key(h) for step in record["rounds"] for h in step["feedback_sizes"])
    last = record["rounds"][-1]
    found = shape_module.dedupe([hole for kind in HOLE_KINDS for hole in last.get(kind) or []])
    for hole in found:
        reason = shape_module.outside_reason(hole, domain)
        if reason:
            raise ValueError(reason)
    return [hole for hole in found if shape_module.key(hole) not in trained]


def floor_failures(record):
    """Why a library's certificate found the floor of its size domain not to hold, by the
    test and in the words of the job's row (``driver._summary``); empty when it holds. A
    certificate that cannot be read verifies nothing, and that is the reason then."""
    from .driver import _summary

    try:
        return list(_summary(record).get("floor_failures") or [])
    except Exception as error:  # noqa: BLE001 - whatever is wrong with it, it verifies nothing
        return [f"size domain: the certificate cannot be read ({type(error).__name__})"]


def _evidence(root, check):
    """``(domains, reserved, holes, doubted)`` from the records the verified freeze covers.

    ``reserved`` holds every size a search of the job gave its scorer, and every residual
    hole. A split is never rebuilt from a seed. ``doubted``: the libraries whose certificate
    found the floor of the domain not to hold, each with the reasons (``floor_failures``).
    """
    from .driver import slug

    document = json.loads((root / freeze_module.RECORD).read_text())
    job = json.loads((root / freeze_module.JOB).read_text())
    published = {(item["type"], item["layout"]): item for item in check["published"]}
    domains, reserved, holes, doubted = {}, set(), {}, {}
    for row in job.get("libraries") or []:
        label, layout = row["type"], row["layout"]
        item = published.get((label, layout))
        name = item["record"] if item else f"{slug(label)}/record_{layout}.json"
        try:
            if name not in document["records"]:
                raise ValueError(f"no frozen {name}")
            record = json.loads((root / name).read_text())
            if (record["type"], record["layout"]) != (label, layout):
                raise ValueError("the library record belongs to another type or layout")
            reserved.update(shape_module.key(problem) for problem in synthesis_sizes(record))
            if not item:
                continue
            domain = record["certificate"]["domain"]
            fields = {"box", "index", "memory", "compute_units", "compute_units_source", *domain}
            if any(record["sizes"][field] != domain[field] for field in fields):
                raise ValueError("the certificate and sampling domains differ")
            # The floor from both sides: a domain without it would draw sizes no kernel serves.
            # By its JSON: the predicates read ``true``, which ``==`` takes a 1 for.
            floor = shape_module.FLOOR
            both = [side[floor] for side in (record["sizes"], domain) if floor in side]
            if len(both) == 1 or len({json.dumps(found, sort_keys=True) for found in both}) > 1:
                raise ValueError("the certificate and sampling domains differ in their floor")
            domains[label, layout] = domain
            holes[label, layout] = _residual_holes(record, domain)
            reserved.update(map(shape_module.key, holes[label, layout]))
            failed = floor_failures(record)
            if failed:
                doubted[label, layout] = failed
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
            raise ChallengeError(
                f"{label} {layout}: incomplete or invalid recorded synthesis sizes ({error}); "
                "without them no size can be shown independent of the job's searches"
            ) from None
    if not domains:
        raise ChallengeError("no frozen libraries to challenge")
    return domains, reserved, holes, doubted


def _digest(sizes):
    return hashlib.sha256(json.dumps(sizes, sort_keys=True).encode()).hexdigest()


def _parameters(given):
    unknown = set(given) - set(DEFAULTS)
    if unknown:
        raise ChallengeError(f"unknown parameters {sorted(unknown)}")
    parameters = {}
    for name, default in DEFAULTS.items():
        value = default if given.get(name) is None else given[name]
        if type(value) is not int or value < MINIMUM[name]:
            raise ChallengeError(f"{name} must be an integer of at least {MINIMUM[name]}")
        parameters[name] = value
    return parameters


def _compute(root, check, parameters):
    """``(manifest, sizes)`` this freeze draws with ``parameters``; ChallengeError if a library
    has no size history or a frozen pair would be left without a fresh case."""
    base = seed(check["arch"], check["list_digest"])
    domains, reserved, holes, doubted = _evidence(root, check)
    caps = {name: parameters[name] for name in ("max_mnk", "max_elements")}
    requested = {"challenge": parameters["draws"]}
    if parameters["per_stratum"]:
        requested.update(dict.fromkeys(shape_module.STRATA, parameters["per_stratum"]))
    sizes, counts, strata, hole_counts, empty = [], {}, {}, {}, []
    for (label, layout), domain in domains.items():
        pair = f"{label} {layout}"
        own = _pair_seed(base, label, layout)
        infeasible = {}
        try:
            limits = shape_module.capped(domain, **caps)
        except ValueError:  # the caps hold no GEMM at all
            empty.append(pair)
            continue
        try:
            drawn = shape_module.sobol(parameters["draws"], own, limits, stratum="challenge")
            drawn += shape_module.boundary_strata(
                own, parameters["per_stratum"], limits, excluded=infeasible
            )
        except ValueError as error:
            raise ChallengeError(f"{pair}: {error}") from None
        report = {
            name: {"requested": count, "drawn": 0, "duplicates": 0, "reserved": 0, "kept": 0}
            for name, count in requested.items()
        }
        for name, reason in infeasible.items():  # a tiny stratum can lose only its upper values
            if (label, layout) in doubted and reason.startswith(shape_module.NO_KERNEL):
                # By a floor the certificate found not to hold: the sizes may have a kernel.
                reason = shape_module.UNVERIFIED + reason
            report[name.split(" ")[0]].setdefault("infeasible", {})[name] = reason
        fresh, seen = [], set()
        for shape in drawn:
            size, entry = shape_module.key(shape), report[shape["stratum"]]
            entry["drawn"] += 1
            if size in seen:
                entry["duplicates"] += 1
            elif size in reserved:
                entry["reserved"] += 1
            else:
                entry["kept"] += 1
                fresh.append(dict(shape, type=label, layout=layout, sample=FRESH))
            seen.add(size)
        left = [
            dict(shape_module.to_problems([hole])[0], stratum="hole")
            for hole in holes[label, layout]
            if shape_module.outside_reason(hole, limits) is None
        ]
        counts[pair] = {FRESH: len(fresh), HOLE: len(left)}
        strata[pair] = report
        hole_counts[pair] = {"recorded": len(holes[label, layout]), "kept": len(left)}
        if not fresh:
            empty.append(pair)
        sizes += fresh + [dict(hole, type=label, layout=layout, sample=HOLE) for hole in left]
    if empty:
        raise ChallengeError(
            f"the caps leave no fresh case for {', '.join(empty)}: nothing was drawn; raise "
            "max_mnk, max_elements or draws"
        )
    manifest = {
        "schema": SCHEMA,
        "arch": check["arch"],
        "domain": DOMAIN,
        "seed": base,
        "freeze_digest": check["digest"],
        "list_digest": check["list_digest"],
        "parameters": parameters,
        "pairs": counts,
        "sizes": len(sizes),
        "samples": {
            sample: sum(pair[sample] for pair in counts.values()) for sample in (FRESH, HOLE)
        },
        "sizes_sha256": _digest(sizes),
        "reserved_sizes": len(reserved),
        "strata": strata,
        "residual_holes": hole_counts,
        "excluded": "every size a search of the job gave its scorer, from each library's "
        "record: the splits, the probes, each round's adversarial sample and feedback, and "
        "the sizes a failed search had scored; a residual hole is never a fresh case",
    }
    if doubted:
        # Only of a job with such a library. Its draws are of a domain whose floor did not
        # hold: the sizes that floor leaves out were not drawn, and may have a kernel.
        manifest["unverified_floors"] = {
            f"{label} {layout}": reasons for (label, layout), reasons in doubted.items()
        }
    return manifest, sizes


def _stored(out):
    if not (out / "manifest.json").exists():
        return None
    try:
        manifest = json.loads((out / "manifest.json").read_text())
        sizes = json.loads((out / "sizes.json").read_text())
    except (OSError, ValueError) as error:
        raise ChallengeError(f"the existing challenge set is unreadable: {error}") from None
    if not isinstance(manifest, dict) or not isinstance(sizes, list):
        raise ChallengeError("the existing challenge set is unreadable: not a manifest and sizes")
    return manifest, sizes


def _publish(out, manifest, sizes):
    """Publish the set as one directory rename; False if a set is already there."""
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".challenge-", dir=out.parent))
    try:
        (staging / "sizes.json").write_text(json.dumps(sizes, indent=0) + "\n")
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
        try:
            os.rename(staging, out)  # fails on an existing, non-empty directory
        except OSError:
            return False
        return True
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def draw(job_dir, freeze_digest=None, **parameters):
    """Publish (or verify and return) the job's challenge set: ``{status, manifest, sizes}``.

    Raises ChallengeError if the freeze does not verify or is not the one issued under
    ``freeze_digest`` (when the caller kept it), a library's synthesis sizes are not on
    record, the caps leave a pair without a fresh case, or an existing set is not the one
    this freeze draws with these parameters.
    """
    parameters = _parameters(parameters)
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise ChallengeError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    if freeze_digest not in (None, check["digest"]):
        raise ChallengeError(
            "the job directory holds another freeze, not the one issued under this freeze_digest"
        )
    out = root / DIRECTORY
    stored = _stored(out)
    if stored is not None:
        _same_request(stored[0], check, parameters)
    manifest, sizes = _compute(root, check, parameters)
    if stored is None and _publish(out, manifest, sizes):
        return {"status": "drawn", "manifest": manifest, "sizes": sizes, "dir": str(out)}
    stored = stored or _stored(out)  # a concurrent call published first
    if stored is None:
        raise ChallengeError("the challenge set could not be published")
    _same_request(stored[0], check, parameters)
    if _digest(stored[1]) != stored[0].get("sizes_sha256"):
        raise ChallengeError("the existing challenge set was edited: sizes.json does not match")
    if stored[0] != manifest or stored[1] != sizes:
        raise ChallengeError("the existing challenge set was edited: not the set this freeze draws")
    return {"status": "existing", "manifest": manifest, "sizes": stored[1], "dir": str(out)}


def _same_request(manifest, check, parameters):
    if manifest.get("schema") != SCHEMA or manifest.get("domain") != DOMAIN:
        raise ChallengeError("the existing challenge uses a different sampling protocol")
    if manifest.get("freeze_digest") != check["digest"]:
        raise ChallengeError("the existing challenge set belongs to another freeze")
    if manifest.get("parameters") != parameters:
        raise ChallengeError(
            f"a challenge set exists with parameters {manifest.get('parameters')}; it is never "
            "redrawn"
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.challenge",
        description="Draw (or verify) the sealed challenge set of a frozen zero-shot job.",
    )
    parser.add_argument("dir")
    for name, value in DEFAULTS.items():
        parser.add_argument(f"--{name.replace('_', '-')}", type=int, default=value)
    args = parser.parse_args(argv)
    try:
        result = draw(args.dir, **{name: getattr(args, name) for name in DEFAULTS})
    except ChallengeError as error:
        print(f"challenge: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result["manifest"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
