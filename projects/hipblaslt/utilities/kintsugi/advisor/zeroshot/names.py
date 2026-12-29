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

A record that already has today's names must read as itself, however often it is read. So at
one place no rule may give a name that another rule takes away: such a chain (``a`` to ``b``,
``b`` to ``c``) is refused, for keys and for the values of one key alike.
"""

from __future__ import annotations

import copy
from pathlib import Path

ROWS = ("libraries[]", "mx_libraries[]")  # the summary rows of a job record

# The kinds of document: the record of a zero-shot job (zero-shot-job.json, which is also
# the result its MCP job returns), a library's record_<layout>.json, zero-shot-freeze.json, a
# file-read audit, the evaluation's plan, results, criteria and one stored result set, the
# evaluation sizes, and ``build``: the result of a build from the logic tree (one library, or
# a set with its ``data_types`` rows and ``libraries``). Nothing in the package reads a
# ``build`` back; the kind is for a caller that kept one.
KINDS = (
    "job",
    "library",
    "freeze",
    "audit",
    "plan",
    "results",
    "criteria",
    "result_set",
    "sizes",
    "build",
)

# Verdicts, outcomes and job states.
_STATUS = {"complete": "checks_passed", "incomplete": "checks_failed"}
_OUTCOME = {
    "accepted": "built",
    "unchecked": "written_not_loaded",
    "withdrawn: library-free audit missing or failed": "withdrawn: file-read audit missing or failed",
}
_STOP = {"certificate passes": "round check passed"}
# Where a build from the logic tree states an outcome and the loader's verdict: the result,
# each library and each row of a set, and the attempts of each.
_BUILDS = (
    "",
    "attempts[]",
    "libraries[]",
    "libraries[].attempts[]",
    "data_types[]",
    "data_types[].attempts[]",
)
VERDICTS = {
    "job": (
        ("verdict", "status", _STATUS),
        ("", "outcome", {"accepted": "built"}),
        (ROWS, "outcome", _OUTCOME),
        (ROWS, "certificate_passes", "selection_check_passed"),
        (ROWS, "validation", "loader_check"),
        ("per_type{}", "accepted", "built"),
        ("per_type{}", "certified", "selection_checks_passed"),
        ("per_type{}", "mx_accepted", "mx_built"),
        # the outcome of a library, as the coverage check repeats it for what it misses
        (
            ("coverage.uncovered[]", "coverage.forms.uncovered[]", "coverage.mx.uncovered[]"),
            "outcome",
            _OUTCOME,
        ),
    ),
    "library": (
        ("", "outcome", _OUTCOME),
        ("", "certificate", "selection_check"),
        ("", "validation", "loader_check"),
        ("selection_check", "stop", _STOP),
        ("rounds[]", "stop", _STOP),
        ("rounds[]", "certificate_reasons", "selection_check_reasons"),
    ),
    "freeze": (("verdict", "status", _STATUS),),
    "build": (
        (_BUILDS, "outcome", _OUTCOME),
        (_BUILDS, "validation", "loader_check"),  # of a row or an attempt: its status alone
    ),
}

# What the MCP server reports of itself and of a request.
SERVER = {}

# The end summary and the support table.
SUMMARY = {}

# The statistics of a library and the settings of its search.
SEARCH = {}

# The evaluation's documents. A plan or a summary holds sentences too, which no rule rewrites:
# ``evaluation`` compares one that a rule changed without them (``evaluation.check_plan``).
_CRITERIA = ("schema", {"kintsugi.promotion-bar/1": "kintsugi.acceptance-criteria/1"})
_LABEL = ("label", {"promotion": "acceptance"})
EVALUATION = {
    "criteria": [("", *_CRITERIA)],
    "plan": [
        ("", "schema", {"kintsugi.eval-plan/3": "kintsugi.eval-plan/4"}),
        ("", *_LABEL),
        # The criteria document stays as it was registered: the plan holds its sha256.
        ("", "gates", "acceptance_criteria"),
        ("", "challenge_sha256", "evaluation_sizes_sha256"),
        ("dataset", "isolation", "withheld_from_build"),
        ("conditions.libraries[].conditions[]", "unstated", "not_timed_because"),
    ],
    "results": [
        ("", "schema", {"kintsugi.eval-results/3": "kintsugi.eval-results/4"}),
        ("", *_LABEL),
        ("", "ingests", "result_sets"),
        (("", "result_sets[]"), "ingest", "result_set"),
        ("", "ingest_sha256", "result_set_sha256"),
        (("", "result_sets[]"), "parity", "kernel_match"),
        ("", "baseline_parity", "baseline_kernel_match"),
        ("", "bar", "speedup"),
        ("speedup", "residual_holes", "known_failing_sizes"),
        (("", "result_sets[]"), "status", _STATUS),
    ],
    "result_set": [
        ("", "schema", {"kintsugi.eval-ingest/2": "kintsugi.eval-result-set/1"}),
        ("", "ingest", "result_set"),
    ],
}

# A directory of a job that took another name: {today's path below the job directory: the
# earlier one}. A job that holds the earlier one keeps it (``stored``).
PATHS = {"evaluation/result-sets": "evaluation/ingests"}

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
    for path in _places(where):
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


_ATOMS = (str, int, float, bool, type(None))


def _copy(document):
    """A copy of a parsed JSON document, made without recursion: a record nested deeper than
    the interpreter's stack is copied like any other. A container met twice is copied once.
    What JSON does not have is copied by ``copy.deepcopy``."""
    top, copies = [None], {}
    pending = [(document, top, 0)]
    while pending:
        value, holder, at = pending.pop()
        if isinstance(value, _ATOMS):
            holder[at] = value
        elif id(value) in copies:
            holder[at] = copies[id(value)]
        elif isinstance(value, dict):
            holder[at] = copies[id(value)] = found = dict.fromkeys(value)
            pending.extend((item, found, key) for key, item in value.items())
        elif isinstance(value, list):
            holder[at] = copies[id(value)] = found = [None] * len(value)
            pending.extend((item, found, index) for index, item in enumerate(value))
        else:
            holder[at] = copy.deepcopy(value)
    return top[0]


def _places(where):
    return (where,) if isinstance(where, str) else tuple(where)


def check(rules):
    """ValueError for rules that could change a record on a second reading: at one place, a
    key that one rule gives and another takes away, or a value of one key that one rule
    gives and another replaces."""
    taken, given = {}, {}
    for where, key, new in rules:
        for path in _places(where):
            if isinstance(new, dict):
                place, old_names, new_names = (path, key), set(new), set(new.values())
            else:
                place, old_names, new_names = path, {key}, {new}
            taken.setdefault(place, set()).update(old_names)
            given.setdefault(place, set()).update(new_names)
    for place, names_ in taken.items():
        chained = sorted(names_ & given[place])
        if chained:
            at = repr(place) if isinstance(place, str) else f"{place[0]!r}, values of {place[1]!r}"
            raise ValueError(
                f"the rules at {at} both give and take away {', '.join(chained)}: a second "
                "reading of a record would change it"
            )


def translate(document, rules):
    """A copy of ``document``, a mapping, with ``rules`` applied in order; nothing of the
    document is shared with it. Anything that is not a mapping is returned as it is, the
    same object; a part of the document that has another shape than a rule expects is left
    alone. ValueError for rules that ``check`` refuses."""
    check(rules)
    if not isinstance(document, dict):
        return document
    found = _copy(document)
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
    values (``translate`` with the rules of the kind): a copy that shares nothing with the
    document and is equal to it when it already has today's names."""
    return translate(document, rules(kind))


def earlier(kind, document):
    """Whether ``document`` states a schema id that a rule of ``kind`` replaces: it was written
    under earlier names. A reader that holds a record of today's schema to today's names
    translates only a record this is true of."""
    if not isinstance(document, dict):
        return False
    stated = {"schema": document.get("schema")}
    return current(kind, stated) != stated


def stored(root, relative):
    """The path of ``relative`` (a path of ``PATHS`` under today's name) in the job directory
    ``root``: where the job holds the path of the earlier name and not today's, that one.
    ValueError if it holds both: one of them would be passed over."""
    path = Path(root) / relative
    earlier = Path(root) / PATHS[Path(relative).as_posix()]
    if not earlier.exists():
        return path
    if path.exists():
        raise ValueError(f"the job holds both {PATHS[Path(relative).as_posix()]} and {relative}")
    return earlier
