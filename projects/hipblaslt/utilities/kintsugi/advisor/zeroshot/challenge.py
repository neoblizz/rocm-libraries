# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A sealed challenge set for the post-hoc evaluation of a frozen zero-shot job.

The sizes are drawn only after the freeze verifies, from a seed that is the hash of the freeze
(``kintsugi.challenge/1 | arch | list digest``), so they cannot be known while synthesizing and
a new freeze always gets a new set. Per frozen (type, layout) there are two samples, kept
apart: ``fresh`` draws (log-uniform Sobol and the boundary strata of ``shapes``), without any
size of the synthesis splits of the recorded search seed (``synth.split_sizes``, the builder
synthesis itself uses) or of the library's recorded hole feedback; and ``residual-hole``
diagnostics, the holes the library's last round left, without any fresh or reserved size.
Adversarial search samples are not recorded by synthesis, so only the sizes they fed back are
excluded. A pair the caps leave without a fresh case refuses the draw: nothing is written.

The set and its manifest are published once, atomically, to ``evaluation/challenge/``; a later
call recomputes the set from the freeze and returns the stored one only if it is identical.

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

DOMAIN = "kintsugi.challenge/1"
SCHEMA = "kintsugi.challenge-manifest/2"
DIRECTORY = Path("evaluation") / "challenge"
DEFAULTS = {"draws": 64, "per_stratum": 4, "max_mnk": 1 << 40, "max_elements": 1 << 30}
MINIMUM = {"draws": 1, "per_stratum": 0, "max_mnk": 1, "max_elements": 1}
FRESH, HOLE = "fresh", "residual-hole"


class ChallengeError(RuntimeError):
    """A job that may not get a challenge set, or a set that does not verify."""


def seed(arch, list_digest):
    text = f"{DOMAIN}|{arch}|{list_digest}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:15], 16)


def _pair_seed(base, label, layout):
    return int(hashlib.sha256(f"{base}|{label}|{layout}".encode()).hexdigest()[:15], 16)


def synthesis_sizes(search_seed):
    """Every size of the synthesis splits of ``search_seed`` (``synth.split_sizes``)."""
    from . import synth

    return [shape for split in synth.split_sizes(search_seed).values() for shape in split]


def _rounds(root, label, layout):
    from .driver import slug

    path = root / slug(label) / f"record_{layout}.json"
    try:
        return json.loads(path.read_text()).get("rounds") or []
    except (OSError, ValueError):
        return []


def _shapes(found, stratum):
    return [shape_module._shape(h["m"], h["n"], h["k"], stratum) for h in found if "m" in h]


def _feedback(rounds):
    """Hole sizes the rounds fed back into the library's training sizes."""
    return _shapes([h for r in rounds for h in r.get("feedback_sizes") or []], "feedback")


def _holes(rounds):
    """Residual holes the last round recorded: over target, unadmitted or without a score."""
    last = rounds[-1] if rounds else {}
    kinds = ("worst_holes", "uncovered_holes", "unscored_holes")
    return _shapes([hole for kind in kinds for hole in last.get(kind) or []], "hole")


def _within(shape, parameters):
    m, n, k = shape["m"], shape["n"], shape["k"]
    return (
        m * n * k <= parameters["max_mnk"] and m * k + k * n + m * n <= parameters["max_elements"]
    )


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
    """``(manifest, sizes)`` this freeze draws with ``parameters``; ChallengeError if a frozen
    pair would be left without a fresh case."""
    document = json.loads((root / freeze_module.RECORD).read_text())
    arch = document.get("arch")
    base = seed(arch, check["list_digest"])
    search_seed = ((document.get("provenance") or {}).get("search") or {}).get("seed")
    if type(search_seed) is not int:
        raise ChallengeError("the freeze records no search seed: cannot exclude synthesis sizes")
    splits = synthesis_sizes(search_seed)
    sizes, counts, empty = [], {}, []
    for label, layout in [(item["type"], item["layout"]) for item in check["published"]]:
        own = _pair_seed(base, label, layout)
        rounds = _rounds(root, label, layout)
        reserved = splits + _feedback(rounds)
        fresh = shape_module.sobol(parameters["draws"], own, stratum="challenge")
        fresh += shape_module.boundary_strata(own, parameters["per_stratum"])
        fresh = shape_module.exclude(shape_module.dedupe(fresh), reserved)
        holes = shape_module.exclude(shape_module.dedupe(_holes(rounds)), fresh + reserved)
        kept = {
            FRESH: [s for s in fresh if _within(s, parameters)],
            HOLE: [s for s in holes if _within(s, parameters)],
        }
        counts[f"{label} {layout}"] = {sample: len(found) for sample, found in kept.items()}
        if not kept[FRESH]:
            empty.append(f"{label} {layout}")
        for sample, found in kept.items():
            sizes += [dict(s, type=label, layout=layout, sample=sample) for s in found]
    if empty:
        raise ChallengeError(
            f"the caps leave no fresh case for {', '.join(empty)}: nothing was drawn; raise "
            "max_mnk, max_elements or draws"
        )
    manifest = {
        "schema": SCHEMA,
        "arch": arch,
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
        "excluded": "every synthesis split of the recorded search seed and each library's "
        "recorded hole feedback; adversarial search samples are not recorded, so only the "
        "sizes they fed back are excluded",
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


def draw(job_dir, **parameters):
    """Publish (or verify and return) the job's challenge set: ``{status, manifest, sizes}``.

    Raises ChallengeError if the freeze does not verify, the caps leave a pair without a fresh
    case, or an existing set is not the one this freeze draws with these parameters.
    """
    parameters = _parameters(parameters)
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise ChallengeError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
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
    if stored[0] != manifest:
        raise ChallengeError("the existing challenge set was edited: not the set this freeze draws")
    return {"status": "existing", "manifest": manifest, "sizes": stored[1], "dir": str(out)}


def _same_request(manifest, check, parameters):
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
