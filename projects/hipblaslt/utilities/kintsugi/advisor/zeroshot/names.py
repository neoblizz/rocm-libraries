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
# plan, results and criteria, the evaluation sizes, and the required settings of a request or
# a record (what ``always_on.parse`` takes).
KINDS = (
    "job",
    "library",
    "freeze",
    "audit",
    "plan",
    "results",
    "criteria",
    "sizes",
    "required_settings",
)

# Verdicts, outcomes and job states.
VERDICTS = {}

# What the MCP server reports of itself and of a request.
SERVER = {}

# The end summary and the support table.
SUMMARY = {}

# The statistics of a library and the settings of its search.
SEARCH = {}

# The evaluation's documents.
EVALUATION = {}

# What a request requires of every kernel of a build (``always_on``): the section, and the
# keys of the settings wherever a record holds them. The copies the MCP server writes of a
# request (``scope`` and ``effective_request``) are found under its name for the section,
# the earlier one and today's.
_SETTINGS = (("", "in_process", "kernel_parameters"), ("", "post_selection", "epilogue"))
_STATED = tuple(
    f"{section}.{name}"
    for section in ("effective_request", "effective_request.constraints", "scope.constraints")
    for name in ("always_on", "required_settings")
)


def _settings(*where):
    """The rules of the settings' keys, for the settings at each path of ``where``."""
    return tuple((where, old, new) for _, old, new in _SETTINGS)


REQUIRED = {
    "required_settings": _SETTINGS,
    "library": (
        ("", "always_on", "required_settings"),
        *_settings("required_settings"),
        ("required_settings", "post", "attachment"),
        ("required_settings", "pins_verified", "kernel_parameters_verified"),
    ),
    "job": (
        (("", "options", "provenance", *ROWS), "always_on", "required_settings"),
        *_settings(
            "required_settings",
            "options.required_settings",
            "provenance.required_settings",
            *_STATED,
        ),
        (
            tuple(f"{rows}.required_settings" for rows in ROWS),
            "pins_verified",
            "kernel_parameters_verified",
        ),
    ),
    "freeze": (
        ("provenance", "always_on", "required_settings"),
        *_settings("provenance.required_settings", *_STATED),
    ),
}

# {kind: rules}, applied in this order
SUBJECTS = (VERDICTS, SERVER, SUMMARY, SEARCH, REQUIRED, EVALUATION)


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
