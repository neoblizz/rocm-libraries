# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Records written with earlier names, read as today's.

A frozen job is never rewritten, so a key or a value that was renamed stays on disk in its
old form. Whatever parses a job record, a library record, a freeze or an evaluation document
passes it through ``current`` and then uses today's names only: no other module tests for an
old name. Writers write today's names.

A renaming is one rule, listed with the names of its subject (``SUBJECTS``) under the kind
of document it is found in (``KINDS``):

- ``(where, old key, new key)`` moves a key; it stays where the new key is already there;
- ``(where, key, {old value: new value})`` replaces a string value.

``where`` is a path from the top of the document: ``""`` the document itself, ``a.b`` nested
mappings, ``a[]`` every item of the list ``a``, ``a{}`` every value of the mapping ``a``; a
tuple of paths stands for each of them. Rules apply in order, subject by subject, so a path
uses the names that are current when its rule runs: rename a section first, then what is
inside it. Free text (reasons, progress lines) is never rewritten.
"""

from __future__ import annotations

import copy

ROWS = ("libraries[]", "mx_libraries[]")  # the summary rows of a job record

# The kinds of document: a job record (zero-shot-job.json, and the result of an MCP job), a
# library's record_<layout>.json, zero-shot-freeze.json, a file-read audit, the evaluation's
# plan, results and criteria, and the evaluation sizes.
KINDS = ("job", "library", "freeze", "audit", "plan", "results", "criteria", "sizes")

# Verdicts, outcomes and job states.
VERDICTS = {}

# What the MCP server reports of itself and of a request.
SERVER = {}

# The end summary and the support table.
SUMMARY = {}

# The statistics of a library and the settings of its search.
_CHECK = ("certificate", "selection_check")  # a library's check, under either name of the section
_TYPES = ("served_types[]", "supported_types[]", "not_served[]", "not_supported[]")
_SIZES = tuple(
    f"rounds[].{name}[]"
    for name in ("worst_sizes", "uncovered_sizes", "unscored_sizes", "feedback_sizes")
)
_LIMITS = (
    ("worst", "worst_loss"),
    ("p95", "p95_loss"),
    ("flat", "min_gain"),
    ("hole_rounds", "extra_rounds"),
)
_SAMPLES = (("heldout", "unseen"), ("adversarial", "worst_case"))
_STRATA = {
    "heldout": "unseen",
    "adversarial": "worst_case",
    "adversarial-refine": "worst_case_local",
}
_ROUND = (
    ("frontier", "shortlist"),
    ("train_regret", "train_loss"),
    ("heldout_regret", "unseen_loss"),
    ("heldout_regimes", "unseen_regimes"),
    ("heldout_regimes_failing", "unseen_regimes_failing"),
    ("heldout_regret_best_member", "unseen_loss_best_member"),
    ("heldout_unserved_by_set", "unseen_unserved_by_set"),
    ("heldout_uncovered", "unseen_uncovered"),
    ("heldout_uncovered_examples", "unseen_uncovered_examples"),
    ("adversarial_unserved_by_set", "worst_case_unserved_by_set"),
    ("adversarial_unique_holes", "worst_case_distinct_sizes_above_limit"),
    ("adversarial_uncovered", "worst_case_uncovered"),
    ("adversarial_searched", "worst_case_searched"),
    ("adversarial_sizes", "worst_case_sizes"),
    ("adversarial_worst_regret", "worst_case_loss"),
    ("holes_above_target", "sizes_above_limit"),
    ("holes", "sizes_above_limit_by_sample"),
    ("worst_holes", "worst_sizes"),
    ("uncovered_holes", "uncovered_sizes"),
    ("unscored_holes", "unscored_sizes"),
    ("new_kernels_from_hole_search", "new_kernels_from_targeted_search"),
)
_CHECKED = (
    ("regret_of", "loss_of"),
    ("regret_reference", "loss_reference"),
    ("worst_target", "worst_loss_limit"),
    ("p95_target", "p95_loss_limit"),
    ("train_worst", "train_worst_loss"),
    ("train_p95", "train_p95_loss"),
    ("heldout_worst", "unseen_worst_loss"),
    ("heldout_p95", "unseen_p95_loss"),
    ("heldout_worst_best_member", "unseen_worst_loss_best_member"),
    ("adversarial_worst", "worst_case_loss"),
    ("residual_holes", "sizes_above_limit"),
    ("holes", "sizes_above_limit_by_sample"),
)


def _below(paths, name):
    return tuple(f"{path}.{name}" for path in paths)


def _moved(where, pairs):
    return [(where, old, new) for old, new in pairs]


def _family(rows):
    """The kernel family of a problem type's row and of each layout's verdict in it."""
    both = (*rows, *_below(rows, "layouts{}"))
    return [(both, "seeding", "kernel_family"), (_below(both, "kernel_family"), "mode", "family")]


SEARCH = {
    "library": [
        ("", "targets", "limits"),
        *_moved("limits", _LIMITS),
        ("", "seeding", "kernel_family"),
        ("kernel_family", "mode", "family"),
        (("sizes", "sizes.splits"), "heldout", "unseen"),
        ("", "genes", "search_space"),
        ("search_space", "genes", "parameters"),
        ("search_space", "mode", "family"),
        (
            "search_space",
            "schema",
            {"kintsugi.zero-shot-genes/1": "kintsugi.zero-shot-search-space/1"},
        ),
        ("search_space.parameters{}", "seeded_at", "starting_values"),
        ("", "seed_legal", "starting_kernels_legal"),
        ("", "seed_refused", "starting_kernels_refused"),
        ("", "feature_seeds", "feature_starting_kernels"),
        ("", "narrow_seeds", "narrow_read_starting_kernels"),
        ("", "train_regret", "train_loss"),
        (("kernels[]", "withdrawn_by_loader[]"), "genome", "searched_parameters"),
        ("refine_trace[].fallback_validation", "worst_regret", "worst_loss"),
        (
            ("refine_trace[].chosen", "refine_trace[].per_band_count[]"),
            "validation_worst_regret",
            "validation_worst_loss",
        ),
        *_moved("rounds[]", _ROUND),
        *_moved("rounds[].missing_scores_by_split", _SAMPLES),
        (_SIZES, "regret", "loss"),
        ((*_SIZES, "train_loss.unservable_examples[]"), "stratum", _STRATA),
        *_moved(_CHECK, _CHECKED),
        *_moved(
            (*_below(_CHECK, "missing_scores_by_split"), *_below(_CHECK, "uncovered")), _SAMPLES
        ),
        *_moved(_below(_CHECK, "final_test"), (("worst", "worst_loss"), ("p95", "p95_loss"))),
    ],
    "job": [
        (ROWS, "mode", "kernel_family"),
        (ROWS, "genes", "search_space"),
        (ROWS, "heldout_worst_regret", "unseen_worst_loss"),
        (ROWS, "heldout_p95_regret", "unseen_p95_loss"),
        (ROWS, "adversarial_worst_regret", "worst_case_loss"),
        (ROWS, "residual_holes", "sizes_above_limit"),
        (_below(ROWS, "search"), "targets", "limits"),
        *_moved(_below(ROWS, "search.limits"), _LIMITS),
        (("provenance", "effective_request"), "certificate_targets", "limits"),
        ("options", "targets", "limits"),
        *_moved(("provenance.limits", "effective_request.limits", "options.limits"), _LIMITS),
        *_family(_TYPES),
    ],
    "freeze": [
        ("provenance", "certificate_targets", "limits"),
        *_moved("provenance.limits", _LIMITS),
    ],
    # The evaluation sizes as ``challenge.draw`` reads them, one document:
    # {"manifest": manifest.json, "sizes": sizes.json}. Manifest schema 3 called the known
    # failing sizes the sample "residual-hole", of stratum "hole".
    "sizes": [
        ("manifest", "schema", {"kintsugi.challenge-manifest/3": "kintsugi.challenge-manifest/4"}),
        ("manifest", "residual_holes", "known_failing_sizes"),
        (("manifest.samples", "manifest.pairs{}"), "residual-hole", "known_failing"),
        (
            "manifest",
            "excluded",
            {
                "every size a search of the job gave its scorer, from each library's record: "
                "the splits, the probes, each round's adversarial sample and feedback, and the "
                "sizes a failed search had scored; a residual hole is never a fresh case": "every "
                "size a search of the job gave its scorer, from each library's record: the "
                "splits, the probes, each round's worst-case search sample and feedback, and "
                "the sizes a failed search had scored; a known failing size is never a fresh case"
            },
        ),
        ("sizes[]", "sample", {"residual-hole": "known_failing"}),
        ("sizes[]", "stratum", {"hole": "known_failing"}),
    ],
    # The sample of a timing case of the known failing sizes.
    "plan": [("steps.timing[]", "sample", {"residual-hole": "known_failing"})],
    # Their summary in results.json, beside the fresh sample's.
    "results": [("bar", "residual_holes", "known_failing_sizes")],
}

# The evaluation's documents.
EVALUATION = {}

SUBJECTS = (VERDICTS, SERVER, SUMMARY, SEARCH, EVALUATION)  # {kind: rules}, applied in this order


def _mappings(node, path):
    """Every mapping at ``path`` below ``node``; none where the document has another shape."""
    if not path:
        if isinstance(node, dict):
            yield node
        return
    head, _, rest = path.partition(".")
    name, each = (head[:-2], head[-2:]) if head[-2:] in ("[]", "{}") else (head, "")
    child = node.get(name) if isinstance(node, dict) else None
    if each == "[]":
        children = child if isinstance(child, list) else ()
    elif each == "{}":
        children = list(child.values()) if isinstance(child, dict) else ()
    else:
        children = (child,)
    for item in children:
        yield from _mappings(item, rest)


def _apply(document, rule):
    where, key, new = rule
    for path in (where,) if isinstance(where, str) else where:
        for mapping in _mappings(document, path):
            if isinstance(new, dict):
                value = mapping.get(key)
                if isinstance(value, str) and value in new:
                    mapping[key] = new[value]
            elif key in mapping and new not in mapping:
                # In place, so that the key keeps its position among the others.
                items = [(new if name == key else name, value) for name, value in mapping.items()]
                mapping.clear()
                mapping.update(items)


def translate(document, rules):
    """A deep copy of ``document`` with ``rules`` applied in order. Anything that is not a
    mapping is returned as it is; a part of the document that has another shape than a rule
    expects is left alone."""
    if not isinstance(document, dict):
        return document
    found = copy.deepcopy(document)
    for rule in rules:
        _apply(found, rule)
    return found


def rules(kind):
    """The rules of ``kind`` (one of ``KINDS``), in the order they apply."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind of record {kind!r}; known: {', '.join(KINDS)}")
    return [rule for subject in SUBJECTS for rule in subject.get(kind, ())]


def current(kind, document):
    """``document``, a parsed record of ``kind`` (one of ``KINDS``), with today's keys and
    values: a deep copy, equal to the document when it already has them."""
    return translate(document, rules(kind))
