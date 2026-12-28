# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Markers for what a Kintsugi test needs beyond Python.

Both Kintsugi suites skip a test when the generator, the scorer, a browser or the shipped
logic tree is missing. Each of those skips becomes a marker on the tests that can reach it, so
a run selects by prerequisite (``-m "not generator"``) instead of skipping. No test is listed
by hand. A test carries the marker of every skip reason found on its ``skip`` and ``skipif``
marks, at the top of its module, or in the source of the test, of its fixtures and of the
functions of its test directory that they call by name.

``KINTSUGI_TEST_NO_SKIP=1`` fails a selected test that skips for one of these reasons, so a
run that deselects what it lacks cannot pass by skipping.

Standard library and pytest only: the utility's suite imports this module without the
generator.
"""

import ast
import importlib.util
import os
import sys
from pathlib import Path

MARKERS = {
    "generator": "needs the TensileLite generator: an importable, built rocisa",
    "origami": "needs the origami-score executable (KINTSUGI_SCORER)",
    "gpu": "needs a GPU",
    "browser": "needs Chromium and Playwright (KINTSUGI_CHROMIUM)",
    "shipped_logic": "needs the shipped logic tree of a hipBLASLt checkout",
}
# What a skip reason contains when that prerequisite is the missing one. No test needs a GPU.
REASONS = {
    "generator": ("TensileLite", "rocisa", "could not import 'tensilelite"),
    "origami": ("origami-score",),
    "browser": ("optional browser test", "Playwright"),
    "shipped_logic": ("requires the shipped",),
}
NO_SKIP = "KINTSUGI_TEST_NO_SKIP"


def missing(reason: str) -> list[str]:
    """The markers of the prerequisites a skip reason reports missing."""
    return [name for name, texts in REASONS.items() if any(text in reason for text in texts)]


def _literal(node) -> str | None:
    """The fixed text of a string or f-string expression."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part for part in map(_literal, node.values) if part)
    return None


def _reason(call: ast.Call) -> str | None:
    """What a ``pytest.skip`` or ``pytest.importorskip`` call reports; None for any other call.

    A ``pytest.mark.skip`` is not a call that skips: marks are read from the collected test.
    """
    function = call.func
    name = getattr(function, "attr", getattr(function, "id", None))
    if name not in ("skip", "importorskip"):
        return None
    if getattr(getattr(function, "value", None), "attr", None) == "mark":
        return None
    reason = next((keyword.value for keyword in call.keywords if keyword.arg == "reason"), None)
    if reason is None and name == "skip" and call.args:
        reason = call.args[0]
    text = _literal(reason)
    if text is None and name == "importorskip" and call.args:
        text = f"could not import {_literal(call.args[0])!r}"  # as pytest words it
    return text or ""


class _Source:
    """One file of a test directory: its functions, its skips and what it takes from siblings."""

    def __init__(self, path: Path):
        self.path = path
        self.functions = {}  # name -> definition, at module level or in a class
        self.imports = {}  # local name -> (sibling file, name there)
        self.reasons = set()  # skips outside every function: they skip the whole module
        self._calls = {}
        self._scan(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))

    def _scan(self, node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions.setdefault(child.name, child)
                continue
            if isinstance(child, ast.ImportFrom):
                self.imports.update(self._siblings(child))
            elif isinstance(child, ast.Call) and (reason := _reason(child)) is not None:
                self.reasons.add(reason)
            self._scan(child)

    def _siblings(self, node: ast.ImportFrom) -> dict:
        """``from .module import name``: the names bound from a file beside this one."""
        if node.level != 1 or not node.module:
            return {}
        sibling = self.path.with_name(node.module.split(".")[0] + ".py")
        return {alias.asname or alias.name: (sibling, alias.name) for alias in node.names}

    def calls(self, name: str) -> tuple[set, set]:
        """The skip reasons in one function, and the (file, name) pairs it refers to by name."""
        if name not in self._calls:
            definition = self.functions.get(name)
            if definition is None:
                self._calls[name] = (set(), {self.imports[name]} if name in self.imports else set())
                return self._calls[name]
            found, imported, used, bound = set(), {}, set(), set()
            for node in ast.walk(definition):
                if isinstance(node, ast.Call) and (reason := _reason(node)) is not None:
                    found.add(reason)
                elif isinstance(node, ast.ImportFrom):
                    imported.update(self._siblings(node))
                elif isinstance(node, ast.arg):
                    bound.add(node.arg)
                elif isinstance(node, ast.Name):
                    (used if isinstance(node.ctx, ast.Load) else bound).add(node.id)
            # A parameter or a local variable hides the function of the same name.
            used -= bound
            self._calls[name] = (
                found,
                {imported.get(callee, (self.path, callee)) for callee in used},
            )
        return self._calls[name]


class Sources:
    """The parsed files of the test directories, each read once."""

    def __init__(self):
        self._files = {}

    def of(self, path: Path) -> _Source | None:
        if path not in self._files:
            self._files[path] = _Source(path) if path.is_file() else None
        return self._files[path]

    def reach(self, path: Path, name: str) -> set[str]:
        """The skip reasons a function can reach through calls by name, across files."""
        found, seen, pending = set(), set(), [(path, name)]
        while pending:
            target = pending.pop()
            source = self.of(target[0])
            if target in seen or source is None:
                continue
            seen.add(target)
            reasons, callees = source.calls(target[1])
            found |= reasons
            pending.extend(callees)
        return found


def reasons(item, sources: Sources) -> set[str]:
    """Every skip reason a collected test can meet."""
    found = set()
    for mark in item.iter_markers():
        if mark.name in ("skip", "skipif"):
            reason = mark.kwargs.get("reason")
            if reason is None and mark.name == "skip" and mark.args:
                reason = mark.args[0]
            if isinstance(reason, str):
                found.add(reason)
    source = sources.of(item.path)
    found |= source.reasons
    conftest = item.path.with_name("conftest.py")
    names = [getattr(item, "originalname", None) or item.name, *getattr(item, "fixturenames", ())]
    for name in names:
        here = name in source.functions or name in source.imports
        found |= sources.reach(item.path if here else conftest, name)
    return found


def needs(item, sources: Sources) -> list[str]:
    """The markers of the prerequisites a collected test can skip for."""
    return sorted({name for reason in reasons(item, sources) for name in missing(reason)})


def register(config):
    """Declare the markers, leaving alone a name the configuration already describes."""
    declared = {line.split(":")[0].strip() for line in config.getini("markers")}
    for name, text in MARKERS.items():
        if name not in declared:
            config.addinivalue_line("markers", f"{name}: {text}")


def mark(items, directory: Path, spared=None):
    """Mark the tests collected from ``directory`` with what each needs.

    A parametrized test carries the markers of all its cases. ``spared`` names the cases that
    need less, as ``file::test[case]``, with the markers each does not take.
    """
    sources = Sources()
    for item in items:
        if item.path.parent == directory:
            unneeded = (spared or {}).get(f"{item.path.name}::{item.name}", ())
            for name in needs(item, sources):
                if name not in unneeded:
                    item.add_marker(name)


def require(report):
    """Under ``KINTSUGI_TEST_NO_SKIP``, turn a skip for a missing prerequisite into a failure."""
    if os.environ.get(NO_SKIP, "").strip().lower() not in {"1", "true", "yes"}:
        return
    if not report.skipped or hasattr(report, "wasxfail") or not isinstance(report.longrepr, tuple):
        return
    reason = report.longrepr[2]
    if names := missing(reason):
        report.outcome = "failed"
        report.longrepr = f"{reason}\n{NO_SKIP} is set: provide {', '.join(names)} or deselect it"


def generator_available() -> bool:
    """Whether rocisa is built, not merely present as sources."""
    try:
        from rocisa import rocIsa  # noqa: F401
    except ImportError:
        return False
    return True


def hide_unbuilt_rocisa():
    """Report a rocisa that was never built as absent.

    A checkout holds rocisa's sources beside TensileLite, so without a build the name imports
    as an empty namespace package and the generator fails on first use. Tests ask whether
    rocisa is missing, not whether it is empty.
    """
    spec = importlib.util.find_spec("rocisa")
    if spec is not None and spec.origin is None:
        sys.modules["rocisa"] = None
