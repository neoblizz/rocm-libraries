#!/usr/bin/env python3
"""Usage: python3 -B e3_history.py OUTPUT.json (masked CPU, repo root, no E3 model calls)."""

import argparse
from collections import defaultdict
from functools import cache
from pathlib import Path
import re
import subprocess

from detaxis.packet import uid_number
from eval11 import disjoint, registry
from eval12 import gaps, history, sg2
from graph_origami.evidence import ROOT, git, parse, require, sha
from perfwave9.panel import SMOKE, compact
from sk11 import fresh
from optgraph.contracts import encode

from e3_population import masked


BASE = "e08c461685e"
PRODUCT = "32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab"
PINS = {
    "eval12": ("51fc449bce9", ["sg", "st", "lk", "fb", "k2"]),
    "codex-cov12": ("4b0f1521db4", ["eqf", "eqs"]),
    "codex-cov12b": ("017cfbd206d", ["b1ab", "b6e", "b9g"]),
    "codex-sweep12p": (
        "ba0e25cf448",
        [f"p{index:02d}" for index in range(1, 19)] + ["sg2"],
    ),
    "codex-sweep12s": ("cde917b2e15", [f"s{index:02d}" for index in range(1, 10)]),
}


@cache
def revision(ref):
    return git("rev-parse", ref + "^{commit}")


class Sources:
    """Publish hashes and identity contributions, not private paths or observations."""

    def __init__(self):
        self.items = []

    def read(self, ref, path, role, expected=None):
        path = str(path)
        if not path.startswith(("polymorphic-tensile/", "shared/")):
            path = "polymorphic-tensile/" + path
        pin = revision(ref)
        raw = subprocess.check_output(["git", "show", f"{pin}:{path}"], cwd=ROOT.parent)
        digest = sha(raw)
        require(expected is None or digest == expected, "source drift: " + path)
        self.items.append(dict(ref=pin, path=path, sha256=digest, role=role))
        return raw

    def frame(self, *args):
        return parse(self.read(*args))


def history_sources(sources):
    """Check the transitive receipts used by eval12.history.history, including D and P1."""
    proof = sources.frame(
        fresh.PIN,
        "graph/eval11/history.json",
        "UID, symbol and body through phase 10",
        fresh.HISTORY,
    )
    smoke = {}
    for path, digest in proof["history"]["sha256"].items():
        if path in SMOKE:
            require(SMOKE[path][0] == digest, "different smoke receipt")
            smoke[path] = digest
        else:
            sources.read(
                proof["base"], path, "historical exposure in eval11 registry", digest
            )
    sources.read(
        proof["base"], "tools/perfwave9/panel.py", "SMOKE: two prior four-UID rosters"
    )
    sources.items[-1]["receipts"] = smoke
    rosters, hashes = disjoint.roster()
    for name, _, size in disjoint.CALIBRATION:
        sources.read(
            registry.BASE,
            "graph/" + name + ".json",
            f"calibration: {size} rows",
            hashes[name],
        )
    sources.read(
        disjoint.P3,
        "graph/add11/traffic-jobs.json",
        "P3: 2648 prior additions",
        hashes["P3 exposed"],
    )
    for group in (*fresh.PRIOR, "L15"):
        path = "graph/eval11/" + group.lower() + "-plan.json"
        pin = history.BASE if group == "L15" else fresh.PIN
        frame = sources.frame(
            pin, path, "phase 11 / P1 replay panel; include L12 even though withdrawn"
        )
        sources.items[-1]["rows"] = len(frame["rows"])
        if group == "L14":
            receipt = frame["history"]
            for name, item in receipt["proof_sources"].items():
                sources.read(
                    item["revision"],
                    item["path"],
                    "ABI proof and trimmed bodies",
                    receipt["proof_ledgers"][name],
                )
    directory = sources.frame(
        BASE, "graph/eval12/history.json", "checked post-L15 identity closure"
    )
    sources.items[-1]["receipts"] = {"catalog.json": directory["catalog"]}
    sources.read(
        history.BASE,
        "graph/sk11/exposed.json",
        "SK proof attempts",
        directory["exposed"],
    )
    return {label: len(roster["uid"]) for label, roster in rosters.items()}


def model_sources(sources, blocked):
    for path, role in (
        ("graph/edits/codex-model12-p1.json", "P1 rule provenance, not a second fit"),
        ("tools/model12/replay.py", "PANELS: P1 phase-11 regression roster"),
        (
            "graph/edits/codex-model12-calibration.json",
            "K2 synthetic service calibration",
        ),
        ("graph/fabric12/calibration.json", "fabric probe calibration"),
        ("graph/eval10/c-calibration.json", "C calibration; prior C plan"),
        ("graph/splitcost/plan.json", "split cost controls"),
        ("graph/splitx/plan.json", "split cross-check"),
        ("orchestration/ledger/split8-gfx942.jsonl", "split8 ledger"),
    ):
        raw = sources.read(BASE, path, role)
        ids = {
            str(uid_number(uid.decode()))
            for uid in re.findall(rb'"(0u[0-9a-zA-Z]+)"', raw)
        }
        blocked["uid"].update(ids)
        sources.items[-1]["explicit_uids"] = len(ids)
    prefix = "shared/origami/src/simulator/tensilelite/"
    for name in ("formocast.cpp", "formocast_simulator.cpp"):
        sources.read(
            BASE, prefix + name, "upstream simulator source; no fit roster supplied"
        )
    for ref in ("1c10e07a1b34", "682722c5151f", "54eb303c3aed"):
        sources.read(
            ref,
            prefix + "formocast.cpp",
            "upstream revision, not an exposure certificate",
        )


def panels(sources, blocked, entries):
    ref = PINS["eval12"][0]
    receipt = sources.frame(
        ref, "graph/eval12/reservations.json", "all E4 parents, even unused"
    )
    sources.items[-1]["receipts"] = {
        f"reserve-{name}.json": record["sha256"]
        for name, record in receipt["reserved"].items()
    }
    sg = sources.frame(
        ref, "graph/eval12/sg2-reserve.json", "all SG2 parents including unused"
    )
    sources.items[-1]["receipts"] = {sg2.PRIVATE.name: sg["sha256"]}
    reservations = gaps.close_reservations(blocked, entries, sg)
    pool = {}
    for directory, (pin, groups) in PINS.items():
        prefix = "polymorphic-tensile/graph/" + directory + "/"
        actual = git("ls-tree", "-r", "--name-only", pin, "--", prefix).splitlines()
        paths = {prefix + group + "-plan.json" for group in groups}
        require(
            paths == {name for name in actual if name.endswith("-plan.json")},
            "panel inventory",
        )
        for path in sorted(paths):
            frame = sources.frame(
                pin, path, "full registered panel, including controls and refusals"
            )
            fresh.include(blocked, frame["rows"])
            sources.items[-1]["rows"] = len(frame["rows"])
            if directory == "codex-sweep12p":
                for row in frame["rows"]:
                    require(
                        pool.setdefault(row["id"], row["uid"]) == row["uid"],
                        "ambiguous case",
                    )
    return reservations, pool


def replays(sources, pool):
    prefix = "graph/codex-sweep12p/"
    ref = PINS["codex-sweep12p"][0]
    sample = sources.read(
        ref, prefix + "e1-sample.json", "E1 replay of P01-P16 identities"
    )
    rows = parse(sample)["sample"]
    cases = {row["case"]: row["uid"] for row in rows}
    require(
        len(cases) == len(rows) == 272 and cases.items() <= pool.items(),
        "unbound E1 exposure",
    )
    for name in ("e1", "e1b"):
        raw = sources.read(ref, prefix + name + "-freeze.json", "same 272 E1 cases")
        data = parse(raw)
        require(data["sample"] == sha(sample), "unbound E1 draw")
        require(
            sorted(row["case"] for row in data["rows"]) == sorted(cases),
            "different E1 roster",
        )
    e1c = sources.frame(
        "56fa9f74a38", "graph/claude-steer-12/e1c-freeze.json", "E1b roster replay"
    )
    require(
        e1c["freeze_sha256"] == sha(raw) and e1c["label_source_sha256"] == sha(sample),
        "E1c",
    )
    e2 = sources.frame(
        "d527b172fe9", "sessions/codex-p13-cli/e2-freeze.json", "E2 subset of E1"
    )
    uids = {row["solution_uid"] for row in e2["rows"]}
    require(len(uids) == 8 and uids <= set(cases.values()), "E2 not a replay")


def aliases(sources, entries):
    pin = "69a7fcfa22e"
    prefix = "graph/codex-cov12/"
    joint = sources.frame(
        pin, prefix + "joint.json", "C19 combined catalog and bridge check"
    )
    require(
        sha(compact(entries)) == joint["base"] and not joint["joint"]["bridges"],
        "C19 base",
    )
    for name in ("eq-aliases.json", "b0-aliases.json"):
        entries.extend(
            sources.frame(
                pin, prefix + name, "C19 compiled aliases", joint["inputs"][name]
            )
        )
    require(
        len(entries) == joint["total"] and sha(compact(entries)) == joint["digest"],
        "C19 drift",
    )


def historical_files():
    """Include pre-E3 receipts even outside a registered campaign. Read pinned Git blobs only."""
    prefix = "polymorphic-tensile/"
    roots = [
        prefix + name for name in ("graph", "orchestration/ledger", "notes", "sessions")
    ]
    scans = [(PRODUCT, roots)]
    for name, (pin, _) in PINS.items():
        scans.append((pin, [prefix + "graph/" + name]))
    scans.append(("56fa9f74a38", [prefix + "graph/claude-steer-12"]))
    seen = set()
    with subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=ROOT.parent,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as blobs:
        for pin, paths in scans:
            listing = git("ls-tree", "-r", pin, "--", *paths)
            for line in listing.splitlines():
                info, path = line.split("\t")
                oid = info.split()[2]
                if oid in seen or not path.endswith(
                    (".md", ".json", ".jsonl", ".csv", ".tsv", ".yaml", ".txt")
                ):
                    continue
                seen.add(oid)
                blobs.stdin.write((oid + "\n").encode())
                blobs.stdin.flush()
                identity, kind, size = blobs.stdout.readline().decode().split()
                require(identity == oid and kind == "blob", "not a pinned Git blob")
                data = blobs.stdout.read(int(size))
                require(blobs.stdout.read(1) == b"\n", "broken historical stream")
                yield revision(pin), path, data


def additional_exposures(sources, blocked, entries):
    """Treat even a supply-only mention of a compiled identity as exposure, not as timing."""
    universe = {name: set() for name in fresh.ID}
    for entry in entries:
        for name, value in zip(fresh.ID, entry, strict=True):
            universe[name].add(value)
    tokens = re.compile(rb"\b(?:0u[0-9A-Za-z]{1,11}|[1-9][0-9]{15,19}|[0-9a-f]{64})\b")
    found = {key: set() for key in fresh.ID}
    inventory = []
    for pin, path, raw in historical_files():
        digest = sha(raw)
        inventory.append((pin, path, digest))
        words = {item.decode() for item in tokens.findall(raw)}
        for word in list(words):
            if word.startswith("0u"):
                try:
                    words.add(str(uid_number(word)))
                except ValueError:
                    continue
        hits = {}
        for key, domain in universe.items():
            additional = (domain & words) - blocked[key]
            if additional:
                hits[key] = len(additional)
                found[key].update(additional)
        if hits:
            sources.items.append(
                dict(
                    ref=pin,
                    path=path,
                    sha256=digest,
                    extra=hits,
                    role="supplemental identity match, including unused supply",
                )
            )
    for key, values in found.items():
        blocked[key].update(values)
    return dict(
        blobs=len(inventory),
        inventory_sha256=sha(compact(inventory)),
        additional={name: len(values) for name, values in found.items()},
    )


def closure():
    sources = Sources()
    blocked, entries, _, _ = history.history()
    registrations = history_sources(sources)
    reservations, pool = panels(sources, blocked, entries)
    replays(sources, pool)
    aliases(sources, entries)
    model_sources(sources, blocked)
    fresh.close(blocked, entries)
    registered = {key: len(blocked[key]) for key in fresh.ID}
    extra = additional_exposures(sources, blocked, entries)
    fresh.close(blocked, entries)
    catalog = defaultdict(set)
    for number, symbol, body, code in entries:
        catalog[number].add((symbol, body, code))
    identities = {key: blocked[key] for key in fresh.ID}
    report = dict(
        schema="e3/exclusions/1",
        sources=sources.items,
        calibration_and_controls=registrations,
        reservations=reservations,
        registered=registered,
        supplemental=extra,
        compiled_aliases=len(entries),
        counts={key: len(group) for key, group in identities.items()},
        identity_sha256=history.digest(identities),
        upstream_fit_disjoint=None,
    )
    return identities, catalog, report


if __name__ == "__main__":
    masked()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    _, _, audit = closure()
    args.output.write_bytes(encode(audit))
    print(len(audit["sources"]), audit["counts"], audit["identity_sha256"])
