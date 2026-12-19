# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Order measurements independently of the sign or availability of predictions."""

from collections import defaultdict

from tensilelite.Kintsugi.parameters import tunable_parameter


def _priority(edit):
    """Measure removals first, starting with the smallest incumbent setting."""
    shape = edit["problem"]
    order = {"removal": 0, "change": 1, "addition": 2}
    setting = edit["from"] if edit["direction"] == "removal" else 0
    return order[edit["direction"]], setting, shape["m"] * shape["n"], edit["id"]


def _exclusion(edit, include_additions):
    if not edit["legal"] or edit["reject_reasons"]:
        return "illegal"
    parameter = tunable_parameter(edit["param"])
    if not edit["runtime_expressible"] or not parameter.accepts(edit["to"]):
        return "not a runtime bench edit"
    if edit["direction"] == "addition" and not include_additions:
        return "addition excluded by default"
    return None


def _forecast(predictions):
    """Prefer simulation. A zero from the analytical projection is not a forecast."""
    available = {
        row["backend"]: row["predicted_delta_pct"] for row in predictions if row["status"] == "ok"
    }
    if "formocast" in available:
        return "formocast", available["formocast"]
    if available.get("origami-analytical"):
        return "origami-analytical", available["origami-analytical"]
    return None, None


def rank(edits, scores, include_additions=False):
    """Return every candidate with its scores, and the eligible edit IDs in queue order."""
    by_edit = defaultdict(list)
    for score in scores:
        by_edit[score["edit_id"]].append(score)

    candidates, queue = [], []
    for edit in edits:
        identifier = edit["id"]
        predictions = sorted(by_edit[identifier], key=lambda row: row["backend"])
        backend, delta = _forecast(predictions)
        reason = _exclusion(edit, include_additions)
        if reason is None:
            queue.append(edit)
        candidates.append(
            dict(
                edit=edit,
                scores=predictions,
                expected_delta_pct=delta,
                expected_backend=backend,
                expected_validation="unvalidated" if backend else "unavailable",
                excluded=reason,
            )
        )
    return candidates, [edit["id"] for edit in sorted(queue, key=_priority)]
