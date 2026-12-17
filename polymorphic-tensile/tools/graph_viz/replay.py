"""Python-only ledger replay and historical joins for generate.py."""

import csv
from fnmatch import fnmatch
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_core as core
from graph_core_ingest import row_cell
from graph_core_records import touched
import p3_record

RECORD = "polymorphic-tensile/graph-v2-edit-record/1"
P3 = "edits/graph-core-p3-frozen.json"
ADDITIONS = "graph-additions.json"
ADDITIONS_SCHEMA = "polymorphic-tensile/graph-additions/1"
RECORDS = "graph/edits/graph-core-retro-*.json"
OVERLAY = "graph/graph-v2.json"
LEDGER_KEYS = {"schema", "doc", "records", "historical", "additions"}
HISTORICAL_KEYS = {"commit", "path", "sha256", "nodes", "edges", "topology_sha256"}
ENTRY_KEYS = {"commit", "what", "nodes", "edges"}
COMMIT = re.compile(r"[0-9a-f]{7,40}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def p3_scores(inputs, rows, held, folds):
    """The P3 freeze wrote no schema; one metadata-only commit added the key. Accept only the
    pinned freeze bytes, alone or plus exactly that key (p3_record.frozen_bytes)."""
    frozen = inputs.read(P3, {None, p3_record.SCHEMA})
    scores = inputs.read("eval/p3_heldout.json")
    pin = scores["trusted_snapshot"]["pins"]["graph/" + P3]
    original = p3_record.frozen_bytes(inputs.raw[P3])
    require(
        pin["sha256"] in (p3_record.digest(original), inputs.hashes[P3])
        and {key: value for key, value in frozen.items() if key != "schema"}
        == json.loads(original),
        "P3 frozen record digest mismatch",
    )
    keyed = {
        (row["shape"], row["edit_id"]): row
        for row in rows
        if row["edit_id"].startswith("p3_")
    }
    planned = {
        (item["arch"], item["cell"], item["arm"]): item
        for item in frozen["predictions"]
    }
    require(len(planned) == len(frozen["predictions"]), "duplicate P3 prediction")
    for item in scores["rows"]:
        arch, cell, arm = item["arch"], item["cell"], item["arm"]
        pred = planned.pop((arch, cell, arm))
        row = keyed.pop((f"{arch}-cell{cell}", "p3_" + arm.replace("/", "")))
        require(
            all(item[key] == value for key, value in pred.items())
            and row["arch"] == arch
            and item["measured_src"] in row["source"]
            and math.isclose(item["meas_pct"], float(row["meas_pct"]), abs_tol=1e-9)
            and item["intent_miss"] == (item["priced_grid"] != item["launched_grid"]),
            f"P3 action or measurement mismatch: {row['mid']}",
        )
        label = f"P3: {arm} / matched grid"
        metrics = scores["by"][f"{arm} / matched grid"]["metrics"]["floor_pct"]
        folds[label] = {
            "anchored": metrics["graph anchored"],
            "structure": metrics["graph structure-only"],
        }
        held[row["mid"]] = {
            "fold": label,
            "source": scores["frozen_record"],
            "status": scores["label"],
            "edit": pred["edit"],
            "base_edit": pred["base_edit"],
            "anchor": pred["anchor"],
            "anchored": pred["pred_anchored_pct"],
            "structure": pred["pred_structure_only_pct"],
            "priced_grid": item["priced_grid"],
            "launched_grid": item["launched_grid"],
            "matched": item["valid"] and not item["intent_miss"],
            "coherent_sq_pct": item["coherent_sq_pct"],
        }
    require(
        not keyed and {":".join(key) for key in planned} == set(scores["absent"]),
        "incomplete P3 scores",
    )


def topology(overlay):
    """An overlay's topology as canonical text: one JSON array per line, ["node", id] for every
    node, then ["edge", id, type, source, target] for every edge, each sorted by id. These are
    the fields touched() reads, plus the edge target."""
    nodes = sorted(["node", node["id"]] for node in overlay["nodes"])
    edges = sorted(
        ["edge", edge["id"], edge["type"], edge["source"], edge["target"]]
        for edge in overlay["edges"]
    )
    return "".join(json.dumps(item) + "\n" for item in nodes + edges)


def topology_sha256(overlay):
    return hashlib.sha256(topology(overlay).encode()).hexdigest()


def without(overlay, nodes, edges):
    """The overlay minus the listed node and edge ids (only the fields topology() reads)."""
    return {
        "nodes": [node for node in overlay["nodes"] if node["id"] not in nodes],
        "edges": [edge for edge in overlay["edges"] if edge["id"] not in edges],
    }


def _count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def additions(inputs, overlay):
    """The graph additions ledger (graph/schema-v2.md, "Graph additions ledger").

    The retrodiction records are evidence-pinned and never re-minted. Each stores the ids that
    touched() returned against the overlay at the ledger's historical commit. The ledger lists
    every overlay node and edge added since, by commit. Each record is checked against today's
    overlay minus those ids. Offline, that overlay may not have more nodes or edges than the
    historical one (an addition missing from the ledger), and with the same counts it must have
    the historical topology_sha256; fewer is a live what-if cut, and the records still decide.
    tools/graph_viz/additions.py --check (rebuild.sh step 2) requires the committed overlay to
    be exactly the historical topology plus the additions, and derives the historical values
    and each id's commit from git. Fails closed on a missing or malformed ledger, a duplicate
    commit or id, and an id that the overlay lacks.

    Returns (added node ids, added edge ids, the historical overlay = today's minus the additions).
    """
    require((inputs.directory / ADDITIONS).is_file(), f"missing {ADDITIONS}")
    data = inputs.read(ADDITIONS, ADDITIONS_SCHEMA)
    require(
        set(data) == LEDGER_KEYS
        and data["records"] == RECORDS
        and isinstance(data["doc"], str)
        and isinstance(data["historical"], dict)
        and isinstance(data["additions"], list),
        f"malformed {ADDITIONS}",
    )
    history = data["historical"]
    require(
        set(history) == HISTORICAL_KEYS
        and all(
            isinstance(history[key], str)
            for key in ("commit", "path", "sha256", "topology_sha256")
        )
        and COMMIT.fullmatch(history["commit"])
        and history["path"] == OVERLAY
        and DIGEST.fullmatch(history["sha256"])
        and DIGEST.fullmatch(history["topology_sha256"])
        and _count(history["nodes"])
        and _count(history["edges"]),
        f"malformed {ADDITIONS} historical overlay",
    )
    known = {
        "nodes": {node["id"] for node in overlay["nodes"]},
        "edges": {edge["id"] for edge in overlay["edges"]},
    }
    added = {"nodes": set(), "edges": set()}
    commits = {history["commit"]}
    for entry in data["additions"]:
        require(
            isinstance(entry, dict)
            and set(entry) == ENTRY_KEYS
            and isinstance(entry["commit"], str)
            and COMMIT.fullmatch(entry["commit"])
            and isinstance(entry["what"], str)
            and entry["what"].strip()
            and all(
                isinstance(entry[kind], list)
                and all(isinstance(item, str) and item for item in entry[kind])
                for kind in known
            )
            and (entry["nodes"] or entry["edges"]),
            f"malformed {ADDITIONS} entry",
        )
        require(entry["commit"] not in commits, f"{ADDITIONS}: duplicate commit")
        commits.add(entry["commit"])
        for kind in known:
            for item in entry[kind]:
                require(item not in added[kind], f"{ADDITIONS}: duplicate id {item}")
                require(
                    item in known[kind],
                    f"{ADDITIONS}: {item} is absent from graph-v2.json",
                )
                added[kind].add(item)
    past = without(overlay, added["nodes"], added["edges"])
    counts = (len(past["nodes"]), len(past["edges"]))
    recorded = (history["nodes"], history["edges"])
    require(
        counts[0] <= recorded[0] and counts[1] <= recorded[1],
        f"stale graph references: graph-v2.json minus {ADDITIONS} has {counts[0]} nodes and "
        f"{counts[1]} edges, more than the {recorded[0]} and {recorded[1]} of the overlay at "
        f"{history['commit']}: an addition is missing from {ADDITIONS}",
    )
    require(
        counts != recorded or topology_sha256(past) == history["topology_sha256"],
        f"stale graph references: graph-v2.json minus {ADDITIONS} has the counts of the "
        f"overlay at {history['commit']} but not its topology",
    )
    return added["nodes"], added["edges"], past


def evidence(inputs, overlay, patterns):
    """Bind a retrodiction to its concrete control and action, never the first shape or label."""
    rows = list(csv.DictReader(io.StringIO(inputs.text("measurements.csv"))))
    ledger = {row["mid"]: row for row in rows}
    require(len(ledger) == len(rows) and rows, "missing or duplicate measurement id")
    for pattern in patterns:
        if pattern["schema"] == core.PATTERN_SCHEMA:
            for group in pattern.get("measured_recovery", []):
                for pair in group.get("pairs", []):
                    require(
                        pair["compensation_mid"] in ledger
                        and (
                            pair["trigger_mid"] is None or pair["trigger_mid"] in ledger
                        ),
                        f"dangling pair in {pattern['id']}",
                    )

    scores = {entry["fold"]: entry for entry in inputs.read("eval/folds.json")}
    added_nodes, added_edges, past = additions(inputs, overlay)
    held, folds = {}, {}
    for path in sorted((inputs.directory / "edits").glob("graph-core-*.json")):
        name = f"edits/{path.name}"
        if name == P3:
            continue
        require(fnmatch("graph/" + name, RECORDS), f"{name}: not a {RECORDS} record")
        record = inputs.read(name, RECORD)
        label = record["fold"]
        fold = scores[label]
        require(
            label not in folds
            and label.startswith("LOCO:")
            and fold["n_test"] == record["n_test"]
            and all(
                fold["arms"][arm]["constants"] == record["constants"][arm]
                for arm in ("structure", "anchored")
            ),
            f"mismatched fold {label}",
        )
        folds[label] = {arm: data["model"] for arm, data in fold["arms"].items()}
        for action in record["edits"]:
            for prefix in ("", "base_"):
                stored = (action[prefix + "node_ids"], action[prefix + "edge_ids"])
                require(
                    not set(stored[0]) & added_nodes
                    and not set(stored[1]) & added_edges,
                    f"{ADDITIONS}: lists an id that {name} stores",
                )
                # Checked against the topology the record was written against.
                require(
                    touched(action[prefix + "edit"], past) == stored,
                    f"stale graph references: {name}",
                )
            for pred in action["predictions"]:
                mid = pred["mid"]
                row = ledger[mid]
                require(
                    mid not in held
                    and row["edit_id"] == action["edit_id"]
                    and all(
                        row[key] == action[key] == pred[key]
                        for key in ("base_edit", "edit")
                    )
                    and all(row[key] == pred[key] for key in ("shape", "N", "dtype"))
                    and float(row["meas_pct"]) == pred["meas_pct"],
                    f"mismatched forecast {mid}",
                )
                held[mid] = {
                    "fold": label,
                    "source": "graph/" + name,
                    "status": record["status"],
                    "anchored": pred["pred_anchored_pct"],
                    "structure": pred["pred_structure_pct"],
                    "noise_is_floor": pred["noise_is_floor"],
                    "matched": True,
                }
    require(
        set(held)
        == {row["mid"] for row in rows if row["valid"] == "yes" and not row["exclude"]},
        "held-out records do not cover the eligible ledger",
    )
    p3_scores(inputs, rows, held, folds)
    inputs.verify_evidence()
    for mid, item in held.items():
        for arm in ("anchored", "structure"):
            if item["matched"] and item[arm] is not None:
                item[arm + "_error_pp"] = abs(
                    item[arm] - float(ledger[mid]["meas_pct"])
                )
    return rows, held, folds


def requirements(row):
    if row["case"] in ("streamk", "work_stealing"):
        return ("none",)
    if row["edit"] in ("remove_node(StaggerU)", "add_node(USO,mode=1)"):
        return ("both", "col", "row")
    if row["edit"] == "rewire_edge(StaggerUMapping,wg1)":
        return ("row",)
    if row["case"] in ("column_mode", "col_stagger_cap", "codegen_kring"):
        return ("col",)
    return ("both",)


def offers(base, edit, requirement, constants, graph, pattern_dir):
    """Keep graph-core's order, exclusions and signs. Do not replicate the pattern catalogue per MID."""
    options = dict(requirement=requirement, k=constants, graph=graph)
    ranked = core.compensate(base, edit, **options)
    matches = core.pattern_lookup(base, edit, pdir=str(pattern_dir), **options)
    for item in matches:
        for field in ("measured", "costs", "path"):
            item.pop(field, None)
    for entry in ranked["ranked"] + ranked["excluded"]:
        entry.pop("paths", None)
    ranked.pop("trigger_paths")
    return {**ranked, "patterns": matches}


def export_cases(rows, graph, constants, pattern_dir, overlay):
    """Replay the ledger plus an explicitly unmeasured anchored transition illustrating refusal."""
    queue = next(row for row in rows if row["edit_id"] == "ws_SQ" and row["base_us"])
    example = dict(
        queue,
        mid="example:remove-streamk",
        edit_id="remove_streamk",
        edit="remove_node(StreamK)",
        meas_pct="",
        meas_min_pct="",
        n="",
        coverage="",
        mid_a5dd3377f7b="",
        noise_pct="",
        noise_kind="",
        note="Illustration only. Control from "
        + queue["mid"]
        + "; no measured removal.",
        valid="example",
        tags="",
        exclude="",
        case="streamk",
        control_mid=queue["mid"],
    )
    impacts, cases = {}, []
    known = {edge["id"] for edge in overlay["edges"]}
    for row in [*rows, example]:
        edit = row["edit"]
        if edit not in impacts:
            roots, edges = touched(edit, overlay)
            impacts[edit] = {
                "op": core.parse_edit(edit)[0][0],
                "roots": roots,
                "edges": edges,
                "reach": sorted(graph.reach(roots)),
            }
        base, trace, refusals = core.apply_edit(
            row_cell(row), core.parse_edit(row["base_edit"]), graph
        )
        pred = core.predict(base, core.parse_edit(edit), k=constants, graph=graph)
        structured = pred["structured"]
        require(
            structured["schema"] == core.PREDICT_SCHEMA,
            f"unknown predict schema {structured['schema']!r}",
        )
        missing = sorted(set(structured["mechanism_edge_ids"]) - known)
        require(
            not missing, f"predict names edges absent from graph-v2.json: {missing}"
        )
        flags = []
        if row["case"] == "kernel_substitution":
            flags.append("Historical baseline only · different kernel")
        if row["valid"] not in ("yes", "example"):
            flags.append("Validation: " + row["valid"])
        if "null_failed" in row["tags"]:
            flags.append("Failed null control")
        if row["exclude"] and not row["edit_id"].startswith("p3_"):
            flags.append(row["exclude"])
        if "intent_miss" in row["tags"]:
            flags.append("Launched grid differs from frozen plan")
        abstain = pred.get("error")
        if structured["unpriced_nodes"]:
            abstain = "Unpriced path · the partial model sum is not an end-to-end price"
        if refusals or pred["refusals"]:
            abstain = "Gate refused: " + ", ".join(refusals + pred["refusals"])
        if pred["delta_pct"] is None and not abstain:
            abstain = "No price from graph-core"
        menus = {}
        if not flags and not abstain:
            for requirement in requirements(row):
                menus[requirement] = offers(
                    base, edit, requirement, constants, graph, pattern_dir
                )
        cases.append(
            {
                "row": row,
                "base": base,
                "base_closure": trace,
                "base_refusals": refusals,
                "occupancy": core.regime(base)["occupancy"],
                "prediction": pred,
                "flags": flags,
                "abstain": abstain,
                "menus": menus,
            }
        )
    return cases, impacts
