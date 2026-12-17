"""Python-only ledger replay and historical joins for generate.py."""

import csv
import io
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_core as core
from graph_core_ingest import row_cell
from graph_core_records import touched
import p3_record

RECORD = "polymorphic-tensile/graph-v2-edit-record/1"
P3 = "edits/graph-core-p3-frozen.json"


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
    held, folds = {}, {}
    for path in sorted((inputs.directory / "edits").glob("graph-core-*.json")):
        name = f"edits/{path.name}"
        if name == P3:
            continue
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
                expected = touched(action[prefix + "edit"], overlay)
                require(
                    expected
                    == (action[prefix + "node_ids"], action[prefix + "edge_ids"]),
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
