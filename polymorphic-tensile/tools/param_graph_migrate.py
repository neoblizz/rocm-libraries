#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: param_graph_migrate.py [--check] [--self-test] [--old-rev REV] [--new-rev REV]

Migrate graph/param-graph.json from schema 1 to schema 2 without rebuilding it,
and prove that the migration added metadata only.

Schema 2 gives every edge three fields: `id` (exactly v1:{kind}:{src}->{dst},
the id consumers derived locally from schema 1), `confidence` (high, medium,
low or unrated) and `confidence_basis` (the rule tag and the counts it was
decided on). The rule is param_graph_build.rate_edge(); the builder emits the
same fields, so a rebuild and this migration agree. Rule and counts:
graph/schema-v2.md.

A rebuild needs the TensileLite source and the shipped-logic statistics, and a
rebuild may change any edge. The migration instead reads the committed schema-1
bytes, pinned below by commit and by sha256, and adds only the three fields
and the schema bump. Default: write graph/param-graph.json from the pinned
schema-1 bytes.

--check proves, for the schema-2 file in the working tree (or at --new-rev):
  1. the schema-1 bytes read from git at --old-rev hash to the pinned digest,
     and re-serialize to themselves (so the writer settings are the original's);
  2. every top-level field except `schema` is unchanged, and schema is 1 -> 2;
  3. the edge list has the same length and order, and each edge minus the three
     new fields equals its schema-1 edge exactly (src, dst, kind, directed,
     weight, evidence), with exactly those three fields added;
  4. the ids are unique and each equals the id derived from the schema-1 edge;
  5. each confidence is a known level and equals the rule applied to the
     schema-1 edge, with the same basis string;
  6. the file is byte-identical to migrating the pinned bytes again.
It prints the confidence counts per rule and exits non-zero on any failure.

--self-test tampers with a migrated copy in memory (an evidence value, a weight,
an id, a duplicated id, an unknown confidence, an extra field, a top-level field,
the schema number) and requires --check's verifier to refuse each one.
"""

import argparse
import copy
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
POLY = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import param_graph_build as builder  # noqa: E402

GRAPH_PATH = "graph/param-graph.json"
# The last commit that wrote the schema-1 graph, and the digest of those bytes.
V1_REV = "c477dc8dae153b0329ac6b5432c2cdc4f6e790f1"
V1_SHA256 = "9520120628b7ae4b2192e54b1a81417c6242c192d7e2bb1cfb8be8be58a3fc0b"


class MigrationError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise MigrationError(message)


def serialize(graph):
    """The builder's writer: json.dump(graph, fh, indent=1, sort_keys=True), no newline."""
    return json.dumps(graph, indent=1, sort_keys=True).encode()


def git_bytes(rev, path=GRAPH_PATH):
    out = subprocess.run(["git", "-C", str(POLY), "show", f"{rev}:./{path}"],
                         check=True, capture_output=True)
    return out.stdout


def load_v1(rev=V1_REV):
    """The pinned schema-1 bytes and their parsed graph, after checking the digest."""
    raw = git_bytes(rev)
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == V1_SHA256, f"schema-1 bytes at {rev} hash to {digest}, not {V1_SHA256}")
    graph = json.loads(raw)
    require(graph.get("schema") == 1, "pinned graph is not schema 1")
    require(serialize(graph) == raw, "schema-1 bytes do not re-serialize to themselves")
    return raw, graph


def migrate(v1):
    """A schema-2 copy of a schema-1 graph: the three edge fields and the schema bump."""
    require(v1.get("schema") == 1, f"expected schema 1, found {v1.get('schema')!r}")
    for edge in v1["edges"]:
        present = [f for f in builder.SCHEMA2_EDGE_FIELDS if f in edge]
        require(not present, f"schema-1 edge already has {present}")
    v2 = copy.deepcopy(v1)
    builder.annotate_edges(v2["edges"])
    v2["schema"] = builder.PARAM_GRAPH_SCHEMA
    return v2


def verify(v1, v2):
    """Raise MigrationError unless v2 is v1 plus the schema-2 metadata. Returns rule counts."""
    added = set(builder.SCHEMA2_EDGE_FIELDS)
    require(v1.get("schema") == 1 and v2.get("schema") == 2,
            f"schema must go 1 -> 2, found {v1.get('schema')!r} -> {v2.get('schema')!r}")
    require(set(v1) == set(v2), f"top-level keys differ: {sorted(set(v1) ^ set(v2))}")
    for key in sorted(v1):
        if key not in ("schema", "edges"):
            require(v1[key] == v2[key], f"top-level field {key!r} changed")
    old_edges, new_edges = v1["edges"], v2["edges"]
    require(len(old_edges) == len(new_edges),
            f"edge count {len(old_edges)} -> {len(new_edges)}")
    ids = set()
    counts = Counter()
    for i, (old, new) in enumerate(zip(old_edges, new_edges)):
        require(set(new) - set(old) == added and set(old) <= set(new),
                f"edge {i}: fields {sorted(set(old))} -> {sorted(set(new))}")
        kept = {k: v for k, v in new.items() if k not in added}
        require(kept == old, f"edge {i} ({builder.edge_id(old)}): a schema-1 field changed")
        eid = builder.edge_id(old)
        require(new["id"] == eid, f"edge {i}: id {new['id']!r} is not {eid!r}")
        require(eid not in ids, f"edge {i}: duplicate id {eid}")
        ids.add(eid)
        require(new["confidence"] in builder.CONFIDENCE_LEVELS,
                f"edge {i}: unknown confidence {new['confidence']!r}")
        rated = builder.rate_edge(old)
        require((new["confidence"], new["confidence_basis"]) == rated,
                f"edge {i}: confidence {new['confidence']!r}/{new['confidence_basis']!r} "
                f"is not the rule's {rated!r}")
        counts[(new["confidence"], new["confidence_basis"].split(":", 1)[0])] += 1
    return counts


def check(old_rev, new_rev):
    raw1, v1 = load_v1(old_rev)
    raw2 = git_bytes(new_rev) if new_rev else (POLY / GRAPH_PATH).read_bytes()
    v2 = json.loads(raw2)
    counts = verify(v1, v2)
    require(raw2 == serialize(migrate(v1)),
            "schema-2 bytes differ from a fresh migration of the pinned schema-1 bytes")
    print(f"schema 1 sha256 {hashlib.sha256(raw1).hexdigest()} ({old_rev[:11]})")
    print(f"schema 2 sha256 {hashlib.sha256(raw2).hexdigest()} "
          f"({new_rev[:11] if new_rev else 'working tree'})")
    print(f"{len(v2['edges'])} edges kept with identical src/dst/kind/directed/weight/"
          f"evidence; {len(v2['edges'])} unique ids equal to the derived ids")
    for level in builder.CONFIDENCE_LEVELS:
        total = sum(n for (lvl, _), n in counts.items() if lvl == level)
        rules = ", ".join(f"{rule} {n}" for (lvl, rule), n in sorted(counts.items())
                          if lvl == level)
        print(f"  {level:8s} {total:5d}  ({rules})")
    print("check passed: the only changes are id, confidence, confidence_basis "
          "and schema 1 -> 2")


def self_test(old_rev):
    _, v1 = load_v1(old_rev)
    v2 = migrate(v1)
    verify(v1, v2)

    def first(kind):
        return next(i for i, e in enumerate(v2["edges"]) if e["kind"] == kind)

    def dup_id(g):
        g["edges"][1]["id"] = g["edges"][0]["id"]

    tampers = {
        "evidence value": lambda g: g["edges"][first("derivation")]["evidence"][0]
        .__setitem__("at", "elsewhere:1"),
        "weight": lambda g: g["edges"][0].__setitem__("weight", g["edges"][0]["weight"] + 1),
        "directed flag": lambda g: g["edges"][0].__setitem__("directed",
                                                             not g["edges"][0]["directed"]),
        "id": lambda g: g["edges"][0].__setitem__("id", "v1:x:a->b"),
        "duplicate id": dup_id,
        "missing id": lambda g: g["edges"][0].pop("id"),
        "unknown confidence": lambda g: g["edges"][0].__setitem__("confidence", "certain"),
        "confidence off-rule": lambda g: g["edges"][first("codegen")]
        .__setitem__("confidence", "high"),
        "basis off-rule": lambda g: g["edges"][0].__setitem__("confidence_basis", "trust me"),
        "extra edge field": lambda g: g["edges"][0].__setitem__("note", ""),
        "dropped edge": lambda g: g["edges"].pop(),
        "reordered edges": lambda g: g["edges"].reverse(),
        "top-level field": lambda g: g["thresholds"].__setitem__("min_nmi", 0.0),
        "extra top-level key": lambda g: g.__setitem__("confidence_rule", "x"),
        "schema number": lambda g: g.__setitem__("schema", 3),
        "node changed": lambda g: next(iter(g["nodes"].values()))
        .__setitem__("default", "tampered"),
    }
    failed = []
    for name, tamper in tampers.items():
        bad = copy.deepcopy(v2)
        tamper(bad)
        try:
            verify(v1, bad)
        except MigrationError as exc:
            print(f"  refused {name}: {exc}")
            continue
        failed.append(name)
    require(not failed, f"verifier accepted tampered copies: {failed}")
    print(f"self-test passed: {len(tampers)} tampered copies refused")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true",
                    help="verify the schema-2 file against the pinned schema-1 bytes")
    ap.add_argument("--self-test", action="store_true",
                    help="require the verifier to refuse tampered copies")
    ap.add_argument("--old-rev", default=V1_REV, help="commit holding the schema-1 bytes")
    ap.add_argument("--new-rev", default=None,
                    help="check the schema-2 file at this commit instead of the working tree")
    args = ap.parse_args()
    try:
        if args.self_test:
            self_test(args.old_rev)
        if args.check:
            check(args.old_rev, args.new_rev)
        if not (args.check or args.self_test):
            _, v1 = load_v1(args.old_rev)
            out = POLY / GRAPH_PATH
            out.write_bytes(serialize(migrate(v1)))
            print(f"wrote {out.relative_to(POLY)} (schema 2); run with --check to verify")
    except (MigrationError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"param_graph_migrate: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
