# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Order verification work without selecting solutions or using predicted sign as a gate."""

from collections import defaultdict


def rank(edits, scores, include_additions=False):
    """Return every candidate with its scores, and the eligible edit IDs in queue order."""
    by_edit = defaultdict(list)
    for score in scores:
        by_edit[score["edit_id"]].append(score)

    candidates, queue = [], []
    for edit in edits:
        identifier = edit["id"]
        predictions = sorted(
            by_edit[identifier],
            key=lambda row: (row["backend"] != "origami-analytical", row["backend"]),
        )
        expected = next(
            (row["predicted_delta_pct"] for row in predictions if row["status"] == "ok"), None
        )
        reason = None
        if not edit["legal"] or edit["reject_reasons"]:
            reason = "illegal"
        elif not edit["runtime_expressible"] or not 1 <= edit["to"] <= 255:
            reason = "not a runtime bench edit"
        elif edit["direction"] == "addition" and not include_additions:
            reason = "addition excluded by default"
        elif expected is None:
            reason = "no prediction"
        else:
            shape = edit["problem"]
            area = shape["m"] * shape["n"]
            if edit["direction"] == "removal":
                queue.append((0, edit["from"], area, identifier))
            else:
                queue.append(
                    (1 if edit["direction"] == "change" else 2, area, expected, identifier)
                )
        candidates.append(
            dict(edit=edit, scores=predictions, expected_delta_pct=expected, excluded=reason)
        )
    return candidates, [row[-1] for row in sorted(queue)]
