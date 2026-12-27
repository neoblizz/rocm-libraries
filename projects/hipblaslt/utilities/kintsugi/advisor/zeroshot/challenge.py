# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A sealed challenge set for the post-hoc evaluation of a frozen zero-shot job.

The sizes are drawn only after the freeze verifies, from a seed that is the hash of the freeze
(``kintsugi.challenge/1 | arch | list digest``), so they cannot be known while synthesizing and
a new freeze always gets a new set. Per frozen (type, layout): log-uniform Sobol draws, the
boundary strata of ``shapes`` and the job's own residual holes; the synthesis splits of the
recorded search seed are excluded. The set and its manifest are written once to
``evaluation/challenge/``; a later call verifies and returns the same set, never another one.

Usage: ``python -m kintsugi.advisor.zeroshot.challenge DIR [--draws N] [--per-stratum N]
[--max-mnk N] [--max-elements N]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import freeze as freeze_module
from . import shapes as shape_module

DOMAIN = "kintsugi.challenge/1"
SCHEMA = "kintsugi.challenge-manifest/1"
DIRECTORY = Path("evaluation") / "challenge"
DEFAULTS = {"draws": 64, "per_stratum": 4, "max_mnk": 1 << 40, "max_elements": 1 << 30}


class ChallengeError(RuntimeError):
    """A job that may not get a challenge set, or a set that does not verify."""


def seed(arch, list_digest):
    text = f"{DOMAIN}|{arch}|{list_digest}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:15], 16)


def _pair_seed(base, label, layout):
    return int(hashlib.sha256(f"{base}|{label}|{layout}".encode()).hexdigest()[:15], 16)


def synthesis_sizes(search_seed):
    """Every size a library of the job was chosen, stopped or tested on (``Synthesis.make_sizes``)."""
    from . import synth

    s = search_seed
    return (
        shape_module.sobol(512, s)
        + shape_module.boundary_strata(s, 32)
        + shape_module.sobol(1024, s + 7919)
        + shape_module.sobol(512, s + 31337)
        + shape_module.sobol(1024, s + synth.FINAL_TEST_SEED)
    )


def _holes(root, label, layout):
    """Residual holes recorded by the frozen library's last round."""
    from .driver import slug

    path = root / slug(label) / f"record_{layout}.json"
    try:
        rounds = json.loads(path.read_text()).get("rounds") or []
    except (OSError, ValueError):
        return []
    last = rounds[-1] if rounds else {}
    found = (last.get("worst_holes") or []) + (last.get("uncovered_holes") or [])
    return [shape_module._shape(h["m"], h["n"], h["k"], "hole") for h in found if "m" in h]


def _within(shape, parameters):
    m, n, k = shape["m"], shape["n"], shape["k"]
    return (
        m * n * k <= parameters["max_mnk"] and m * k + k * n + m * n <= parameters["max_elements"]
    )


def _digest(sizes):
    return hashlib.sha256(json.dumps(sizes, sort_keys=True).encode()).hexdigest()


def draw(job_dir, **parameters):
    """Write (or verify and return) the job's challenge set: ``{manifest, sizes}``.

    Raises ChallengeError if the freeze does not verify, or an existing set does not match its
    manifest, the freeze or the parameters.
    """
    unknown = set(parameters) - set(DEFAULTS)
    if unknown:
        raise ChallengeError(f"unknown parameters {sorted(unknown)}")
    parameters = {k: int(parameters.get(k) or v) for k, v in DEFAULTS.items()}
    root = Path(job_dir).resolve()
    check = freeze_module.verify(root)
    if check["status"] != "verified":
        raise ChallengeError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    out = root / DIRECTORY
    if (out / "manifest.json").exists():
        return _existing(out, check, parameters)
    document = json.loads((root / freeze_module.RECORD).read_text())
    job = json.loads((root / freeze_module.JOB).read_text())
    arch = document.get("arch") or job.get("arch")
    base = seed(arch, check["list_digest"])
    search_seed = ((document.get("provenance") or {}).get("search") or {}).get("seed")
    if search_seed is None:
        raise ChallengeError("the freeze records no search seed: cannot exclude synthesis sizes")
    reserved = synthesis_sizes(search_seed)
    pairs = [(r["type"], r["layout"]) for r in job.get("libraries") or [] if r.get("logic_file")]
    sizes, counts = [], {}
    for label, layout in pairs:
        own = _pair_seed(base, label, layout)
        drawn = shape_module.sobol(parameters["draws"], own, stratum="challenge")
        drawn += shape_module.boundary_strata(own, parameters["per_stratum"])
        drawn = shape_module.exclude(shape_module.dedupe(drawn), reserved)
        drawn += shape_module.exclude(_holes(root, label, layout), drawn)
        kept = [dict(s, type=label, layout=layout) for s in drawn if _within(s, parameters)]
        counts[f"{label} {layout}"] = len(kept)
        sizes += kept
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
        "sizes_sha256": _digest(sizes),
        "excluded": "every synthesis split of the recorded search seed",
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "sizes.json").write_text(json.dumps(sizes, indent=0) + "\n")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return {"status": "drawn", "manifest": manifest, "sizes": sizes, "dir": str(out)}


def _existing(out, check, parameters):
    try:
        manifest = json.loads((out / "manifest.json").read_text())
        sizes = json.loads((out / "sizes.json").read_text())
    except (OSError, ValueError) as error:
        raise ChallengeError(f"the existing challenge set is unreadable: {error}") from None
    if manifest.get("freeze_digest") != check["digest"]:
        raise ChallengeError("the existing challenge set belongs to another freeze")
    if _digest(sizes) != manifest.get("sizes_sha256"):
        raise ChallengeError("the existing challenge set was edited: sizes.json does not match")
    if manifest.get("parameters") != parameters:
        raise ChallengeError(
            f"a challenge set exists with parameters {manifest.get('parameters')}; it is never "
            "redrawn"
        )
    return {"status": "existing", "manifest": manifest, "sizes": sizes, "dir": str(out)}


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
