#!/usr/bin/env python3
"""Usage: python3 tools/graph_viz/generate.py -o graph.html [--graph-dir graph]"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import sys

from replay import core, evidence, export_cases, require

HERE = Path(__file__).resolve().parent
GRAPH_DIR = HERE.parents[1] / "graph"
EVIDENCE = HERE / "evidence.sha256"
PIN = re.compile(r"([0-9a-f]{64})  (graph/[A-Za-z0-9_.\-/]+)")
V2 = "polymorphic-tensile/graph-v2/3"
# param-graph.json: schema 1 derives edge ids here; schema 2 stores them with a rating
# (graph/schema-v2.md, tools/param_graph_migrate.py).
PARAM_GRAPH = {1, 2}
CONFIDENCE = ("high", "medium", "low", "unrated")
RATING = ("id", "confidence", "confidence_basis")
CODEX = "codex.delta/1"
NATIVE_PATTERN = "polymorphic-tensile/graph-v2-pattern/1"
CATALOGUE = {"recovery-pattern/1", "polymorphic-tensile/graph-recovery-pattern/1"}
EXTERNAL = re.compile(
    r"[a-z][a-z0-9+.\-]*://|(?:^|[=\s\"'`(,:])//[\w\[]|\b(?:file|mailto|javascript):",
    re.I,
)


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


class Inputs:
    """Read a snapshot, never invoke graph_core's missing-file builders or prior fallback."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.hashes = {}
        self.raw = {}

    def verify_evidence(self):
        """Historical observations and forecasts are immutable; v2 topology is live.

        Exactly one well-formed line per file: a malformed line, or a second line for the same
        file (even with the same digest), is refused, never resolved to one of them."""
        pins = {}
        for line in EVIDENCE.read_text(encoding="utf-8").splitlines():
            match = PIN.fullmatch(line)
            require(match, f"malformed evidence pin: {line!r}")
            digest, name = match.groups()
            require(name not in pins, f"duplicate evidence pin: {name}")
            pins[name] = digest
        actual = {
            "graph/" + name: digest
            for name, digest in self.hashes.items()
            if name not in ("param-graph.json", "graph-v2.json")
        }
        for name in sorted(pins.keys() | actual.keys()):
            require(pins.get(name) == actual.get(name), f"unverified evidence: {name}")

    def text(self, name):
        content = (self.directory / name).read_bytes()
        self.raw[name] = content
        self.hashes[name] = hashlib.sha256(content).hexdigest()
        return content.decode("utf-8")

    def read(self, name, schema=None, version=None):
        data = json.loads(self.text(name), object_pairs_hook=unique_keys)
        if isinstance(data, dict):
            for field, expected in (("schema", schema), ("schema_version", version)):
                actual = data.get(field)
                allowed = expected if isinstance(expected, set) else {expected}
                require(
                    actual in allowed
                    and (expected is not None or field not in data)
                    and not isinstance(actual, bool),
                    f"{name}: unsupported {field} {actual!r}",
                )
        else:
            require(
                name == "eval/folds.json" and isinstance(data, list), f"invalid {name}"
            )
        return data


def ids(items, label):
    keys = {item["id"] for item in items}
    require(
        all(isinstance(key, str) and key.strip() for key in keys), f"empty {label} id"
    )
    require(len(keys) == len(items), f"duplicate {label} id")
    return keys


def check_graph(data, base_nodes=()):
    nodes = ids(data["nodes"], "node") | set(base_nodes)
    edges = ids(data["edges"], "edge")
    for node in data["nodes"]:
        require(node["kind"] and node["label"], f"incomplete node {node['id']}")
    for edge in data["edges"]:
        require(
            edge["source"] in nodes
            and edge["target"] in nodes
            and edge["type"]
            and not {"src", "dst", "kind"}.intersection(edge),
            f"dangling edge {edge['id']}",
        )
        if edge["type"] in ("perf", "performance", "substitution"):
            require(
                all(
                    edge.get(key)
                    for key in ("sign", "magnitude", "regime", "provenance")
                ),
                f"incomplete performance edge {edge['id']}",
            )
    return nodes, edges


def check_links(item, nodes, edges, name):
    require(
        set(item["node_ids"]) <= nodes and set(item["edge_ids"]) <= edges,
        f"{name}: unresolved graph reference",
    )


def read_base(inputs, overlay):
    """Schema 1: derive each edge id. Schema 2: use the stored id and rating, fail closed."""
    base = inputs.read("param-graph.json", PARAM_GRAPH)
    binding = overlay["overlay_of"]
    require(
        binding["sha256_16"] == inputs.hashes["param-graph.json"][:16]
        and binding["nodes"] == len(base["nodes"])
        and binding["edges"] == len(base["edges"]),
        "param-graph.json does not match overlay_of",
    )
    for key, node in base["nodes"].items():
        require(key == node["id"], f"v1 node key mismatch: {key}")
    seen = set()
    for edge in base["edges"]:
        require(
            edge["src"] in base["nodes"] and edge["dst"] in base["nodes"],
            "dangling v1 edge",
        )
        derived = f"v1:{edge['kind']}:{edge['src']}->{edge['dst']}"
        if base["schema"] == 1:
            require(
                not set(RATING) & set(edge),
                f"schema-1 edge with schema-2 fields: {derived}",
            )
            edge["id"] = derived
        else:
            require("id" in edge, f"missing v1 edge id: {derived}")
            require(
                edge["id"] == derived, f"v1 edge id {edge['id']!r} is not {derived!r}"
            )
            basis = edge.get("confidence_basis")
            require(
                edge.get("confidence") in CONFIDENCE
                and isinstance(basis, str)
                and basis.strip(),
                f"invalid confidence on {derived}: {edge.get('confidence')!r}",
            )
        require(edge["id"] not in seen, f"duplicate v1 edge id: {edge['id']}")
        seen.add(edge["id"])
    return base


def read_codex(inputs, nodes, edges):
    """Concept links from graph/codex/schema.md, never an equality of prices or formulas."""
    data = inputs.read(
        "edits/codex-graph-recovery.json", "graph/codex/schema.md", CODEX
    )
    require(data["definition_revision"] == 2, "unknown codex definition revision")
    data["evidence"]["join"] = data["evidence"]["join"].replace(
        "raw file:lines", "raw paths and line numbers"
    )
    local_nodes, local_edges = check_graph(data)
    edits = ids(data["edits"], "codex edit")
    ids(data["patterns"], "codex pattern")
    for item in data["edits"] + data["patterns"]:
        check_links(item, local_nodes, local_edges, item["id"])
    for pattern in data["patterns"]:
        require(
            pattern["trigger_edge_id"] in local_edges
            and pattern["compensation_edit_id"] in edits,
            f"unresolved codex pattern {pattern['id']}",
        )
    concepts = {
        "PitchB": ["PanelPitchB"],
        "Pack": ["PACKING_COST", "PREPACKED_WEIGHTS"],
        "DynamicWorkQueue": ["WorkAssignment"],
        "Extent": ["N_out", "tokens"],
        "K": ["Ksize"],
        "Dtype": ["dtype_bpe"],
        "CU": ["cu_count"],
        "TileGrid": ["tiles0", "tiles1"],
        "Coincidence": ["CHANNEL_DIVERSITY", "CHANNEL_CAMPING"],
        "Reuse": ["SHARED_OPERAND_REUSE"],
        "Locality": ["WG_CHANNEL_SPAN", "WG_SPAN_PENALTY"],
        "Traffic": ["PACKING_COST", "REDUCTION_TRAFFIC"],
        "Critical": ["TAIL_WAVE_FILL", "PARTIAL_TILE_FIXUP"],
        "Tickets": ["QUEUE_ATOMIC"],
        "Latency": ["TIME"],
    }
    for key in sorted(local_nodes & nodes):
        concepts.setdefault(key, [key])
    links = {
        "clamp": "clamp:USO1->StaggerU",
        "driver": "sub:StaggerUMapping(free0)~StaggerU",
        "pitchA": "sub:PanelPitchA~StaggerU",
        "strip": "sub:StripA~StaggerU",
        "split": "sub:SummationSplit~StaggerU",
        "tail": "sub:StreamK~GlobalSplitU",
        "steal": "sub:WorkQueueStealing~StaticGrid",
    }
    require(
        concepts.keys() <= local_nodes
        and all(set(targets) <= nodes for targets in concepts.values())
        and links.keys() <= local_edges
        and set(links.values()) <= edges,
        "unresolved codex crosswalk",
    )
    return data, {"nodes": concepts, "edges": links}


def build_payload(directory=GRAPH_DIR):
    inputs = Inputs(directory)
    overlay = inputs.read("graph-v2.json", V2)
    base = read_base(inputs, overlay)
    nodes, edges = check_graph(overlay, base["nodes"])
    require(not edges & ids(base["edges"], "v1 edge"), "overlapping v1 and v2 edge ids")
    codex, crosswalk = read_codex(inputs, nodes, edges)
    patterns = []
    for path in sorted((inputs.directory / "patterns").glob("*.json")):
        pattern = inputs.read(f"patterns/{path.name}", CATALOGUE | {NATIVE_PATTERN})
        if pattern["schema"] == NATIVE_PATTERN:
            for role in ("trigger", "compensation"):
                check_links(pattern[role], nodes, edges, path.name)
        patterns.append(pattern)
    ids(patterns, "pattern")
    native = {item["id"] for item in patterns if item["schema"] == NATIVE_PATTERN}
    require(native, "no graph-core patterns")
    for pattern in patterns:
        if "native_pattern" in pattern:
            require(pattern["schema"] in CATALOGUE and pattern["native_pattern"] in native,
                    f"unresolved native pattern: {pattern['id']}")
    inputs.read("constants-v2.json", "polymorphic-tensile/graph-v2-constants/2")
    constants = core.load_constants(inputs.directory / "constants-v2.json")
    graph = core.Graph(
        inputs.directory / "graph-v2.json", inputs.directory / "param-graph.json"
    )
    rows, held, folds = evidence(inputs, overlay, patterns)
    cases, impacts = export_cases(
        rows, graph, constants, inputs.directory / "patterns", overlay
    )
    return {
        "graph": overlay,
        "base": base,
        "codex": codex,
        "crosswalk": crosswalk,
        "patterns": patterns,
        "constants": constants,
        "cases": cases,
        "impacts": impacts,
        "held": held,
        "folds": folds,
        "sha256": inputs.hashes,
        "evaluator": hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest(),
    }


def render(payload):
    data = json.dumps(
        payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    script = "\n".join(
        (HERE / name).read_text(encoding="utf-8")
        for name in ("diagram.js", "details.js", "viewer.js")
    )
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    page = (HERE / "viewer.html").read_text(encoding="utf-8")
    page = page.replace("@HASH@", digest).replace(
        "@STYLE@", (HERE / "viewer.css").read_text(encoding="utf-8")
    )
    page = page.replace("@SCRIPT@", script).replace(
        "@DATA@", data.replace("<", "\\u003c")
    )
    require(not EXTERNAL.search(page), "external URL in viewer or graph data")
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--graph-dir", type=Path, default=GRAPH_DIR, help="complete graph snapshot"
    )
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="local HTML file"
    )
    args = parser.parse_args()
    try:
        require(args.output.suffix.lower() == ".html", "output must be an .html file")
        payload = build_payload(args.graph_dir)
        page = render(payload)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(page, encoding="utf-8")
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))
    print(
        f"{args.output.name}: {len(payload['cases'])} replays, {len(page.encode()):,} bytes"
    )


if __name__ == "__main__":
    sys.exit(main())
