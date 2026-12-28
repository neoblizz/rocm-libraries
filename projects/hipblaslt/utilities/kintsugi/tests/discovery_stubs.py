# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Stand-ins for ``coverage``'s probes that a spawned probe process can import. No generator.

Each verdict depends on (arch, label, layout) and on the preflight's scorer answer alone, as a
real probe's does. ``DISCOVERY_STUB_LOG`` names a file every call appends to (pid, label,
layout, guard rules), which is how a test sees where and in what order the probes ran.
"""

import json
import os
import time

from kintsugi.advisor.zeroshot import coverage, discovery, guard

LOG = "DISCOVERY_STUB_LOG"
OPEN = "DISCOVERY_STUB_OPEN"  # a file each probe opens: a denied one is a guard violation
# A label's behaviour is its first word; NN probes of earlier labels take longer, so probes
# finish out of table order.
NAMES = (
    "slow-served",
    "excluded",
    "served",
    "mixed",
    "gap",
    "inconclusive",
    "error",
    "served-2",
    "served-3",
)
FAILING = ("raises", "dies", "sleeps", "sleeps-2")  # for a test's own candidate table
KEYS = {name: {"key": [name.split("-")[0].upper()] * 4} for name in NAMES + FAILING}
LABELS = {name: KEYS[name] for name in NAMES}
LAYOUTS = ("NN", "NT", "TN", "TT")
NN_SECONDS = {"slow-served": 0.6, "served": 0.2, "mixed": 0.1}


def candidates():
    return LABELS


def layouts(label):
    return LAYOUTS


def _log(label, layout):
    active = guard.active()
    if os.environ.get(OPEN):
        try:
            with open(os.environ[OPEN]):
                pass
        except OSError:  # a real probe turns its own failures into a verdict, as here
            pass
    if os.environ.get(LOG):
        entry = {
            "pid": os.getpid(),
            "label": label,
            "layout": layout,
            "guarded": active is not None,
            "denied": active.denied if active else None,
            "allowed": active.allowed if active else None,
        }
        with open(os.environ[LOG], "a") as handle:
            handle.write(json.dumps(entry) + "\n")


def probe(arch, label, layout="NN"):
    """A verdict shaped like ``coverage.probe``'s, refusal tuples included."""
    _log(label, layout)
    if layout == "NN":
        time.sleep(NN_SECONDS.get(label, 0.0))
    kind = label.split("-")[0]
    verdict = {"type": label, "layout": layout, "key": KEYS[label]["key"]}

    def out(status, reason, **extra):
        return dict(verdict, status=status, served=status == "served", reason=reason, **extra)

    if kind == "excluded":
        refusals = {"[16, 16, 4, 1]": ("isa", "invalid instruction"), "MAC": ("tensilelite", "no")}
        return out("excluded", "a capability rule", refusals=refusals, layout_independent=True)
    if kind == "error":
        return out("error", "toolchain: the assembler could not run")
    if kind == "inconclusive":
        return out("inconclusive", f"no kernel assembled in {layout}", refusals={"MAC": ("?", "?")})
    if kind == "raises":
        raise ValueError(f"no verdict for {label} {layout}")
    if kind == "dies":
        os._exit(3)
    if kind == "sleeps":
        time.sleep(600)
    scorer = coverage._SCORER.get(arch) or {"available": True}
    if kind == "gap" or not scorer["available"]:
        return out("gap", f"legal on {arch}, unscored: {scorer.get('detail')}")
    return out(
        "served" if layout == "NN" or kind != "mixed" else "gap",
        "" if layout == "NN" else f"probed in {layout}",
        origami_scoreable=True,
        seeding={"mode": "mi", "matrix_instruction": [16, 16, 4, 1]},
    )


def same_kernel(arch, label, layout, nn):
    """NN's verdict for ``layout``, as ``coverage._same_kernel`` gives it; None (a full probe
    follows) for a type that is not served, a ``mixed`` type and every TT layout."""
    _log(label, f"{layout}:same-kernel")
    if nn["status"] != "served" or label.startswith("mixed") or layout == "TT":
        return None
    return dict(nn, layout=layout, reason=nn["reason"] or f"NN's kernel assembles in {layout}")


def variants(arch, rows, workers=1):
    """Two variant rows per served type, split over processes as ``coverage.variants`` does."""
    if workers and workers > 1 and len(rows) > 1:
        chunks = discovery.each(workers, variants, [(arch, [row]) for row in rows])
        return [entry for chunk in chunks for entry in chunk]
    found = []
    for row in rows:
        _log(row["type"], "variants")
        time.sleep(NN_SECONDS.get(row["type"], 0.0))
        if row["served"]:
            found += [
                {
                    "type": row["type"],
                    "variant": name,
                    "layout": "NN",
                    "status": status,
                    "reason": "",
                }
                for name, status in (("scaleCD", "scoped"), ("A stored as x", "refused"))
            ]
    return found


def square(value, seconds=0.0):
    time.sleep(seconds)
    return value * value


def meet(directory, count, patience=60.0):
    """This process's pid, returned once ``count`` processes are in this call together."""
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, str(os.getpid())), "w"):
        pass
    deadline = time.monotonic() + patience
    while len(os.listdir(directory)) < count and time.monotonic() < deadline:
        time.sleep(0.01)
    return os.getpid()
