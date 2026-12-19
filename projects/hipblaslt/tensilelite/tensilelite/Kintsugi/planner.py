# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Generate optgraph.edits/1 from exact-size rows on the same incumbent."""

import hashlib
import subprocess
from collections import defaultdict
from collections.abc import Iterator, Mapping
from copy import deepcopy
from pathlib import Path

from ..Common.GlobalParameters import defaultSolution
from ..Contractions import InternalArgsSupport
from ..LibraryIO import LibraryLogic
from ..SolutionStructs.Naming import getKernelNameMin, getSolutionNameMin
from ..SolutionStructs.Solution import Solution
from .auto_gsu import AutoGSU
from .fingerprint import Dominance, Fingerprint, equivalence_groups
from .legality import Oracle, UnsupportedIncumbent, digest
from .logic_loader import _load_with_type, load_logic

_LOGICAL_ID_SCHEME = "logic-row-v1"


def _sha256(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def _source(path: Path) -> dict:
    try:
        root, revision = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel", "HEAD"],
            cwd=Path(__file__).parent,
            text=True,
            stderr=subprocess.PIPE,
        ).splitlines()
        status = subprocess.check_output(
            ["git", "--no-optional-locks", "status", "--porcelain", "--untracked-files=normal"],
            cwd=root,
            stderr=subprocess.PIPE,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError("Kintsugi requires a Git checkout with a committed HEAD") from error
    if not path.is_relative_to(root):
        raise ValueError("Logic file must be inside the TensileLite Git checkout")
    return {
        "logic_file": path.relative_to(root).as_posix(),
        "logic_sha256": _sha256(path),
        "tensilelite_git": revision,
        "tensilelite_dirty": bool(status),
        "legality_scope": "generator_only",
    }


def _logical_id(logic_sha256: str, row: dict) -> str:
    """Identify an edit of one exact-table incumbent, independently of its evidence."""
    fields = ("exact_index", "solution_index", "param", "from", "to")
    return digest({"logic_sha256": logic_sha256, **{field: row[field] for field in fields}})


def _names(solution: Solution) -> tuple[str, str]:
    """Preserve labels, filling gaps as MasterSolutionLibrary.applyNaming does."""
    name = solution.get("SolutionNameMin")
    symbol = solution.get("KernelNameMin")
    if not name or not symbol:
        kernel = deepcopy(solution).getKernels()[0]
        name = name or getSolutionNameMin(kernel, solution.splitGSU)
        symbol = symbol or getKernelNameMin(kernel, solution.splitGSU)
    return name, symbol


def _candidates(
    solution: Solution, wgm: int | None, resolved_gsu: int | None = None
) -> tuple[list[dict], dict[str, str]]:
    """Bounded policy: at most one GSU and one WGM edit."""
    support = InternalArgsSupport.FromOriginalState(solution)
    split = solution["GlobalSplitU"] if resolved_gsu is None else resolved_gsu
    mapping = solution["WorkGroupMapping"]
    requests = []
    unresolved = {}
    if split > 0:
        runtime = support.gsu and not solution["ProblemType"]["GroupedGemm"]
        requests.append(
            {
                "param": "GlobalSplitU",
                "from": split,
                "to": 1 if split > 1 else 2,
                "direction": "removal" if split > 1 else "addition",
                "runtime_expressible": runtime,
            }
        )
    elif split == -1:
        unresolved["GlobalSplitU"] = "Runtime calculateAutoGSU requires launch hardware and problem"
    else:
        unresolved["GlobalSplitU"] = "No positive grid split on this incumbent"

    if support.wgm:
        if not mapping or support.useSFC:
            unresolved["WorkGroupMapping"] = "Automatic or packed mapping, not a fixed WGM"
        else:
            target = wgm
            if target is None:
                target = 1 if mapping != 1 else defaultSolution["WorkGroupMapping"]
            if target != mapping:
                requests.append(
                    {
                        "param": "WorkGroupMapping",
                        "from": mapping,
                        "to": target,
                        "direction": "change",
                        "runtime_expressible": True,
                    }
                )
    return requests, unresolved


def _plan(
    oracle: Oracle, wgm: int | None, resolved_gsu: int | None
) -> tuple[list[dict], dict[str, str]]:
    """Use the effective split in WorkspaceCheck, as ContractionTaskPredicates.hpp:150-153 does."""
    requests, unresolved = _candidates(oracle.base, wgm, resolved_gsu)
    for request in requests:
        verdict = oracle.evaluate(request["param"], request["to"])
        changes = verdict.derived_changes
        if resolved_gsu is not None and request["param"] == "GlobalSplitU":
            changes["AutoGSU"] = [-1, resolved_gsu]
            if "WorkspaceCheck" in changes:
                before, after = changes["WorkspaceCheck"]
                if before[2] == -1:
                    changes["WorkspaceCheck"] = [[*before[:2], resolved_gsu], after]
        request.update(
            legal=verdict.legal,
            reject_reasons=verdict.reject_reasons,
            derived_changes=changes,
        )
    return requests, unresolved


def _inspect(
    logic: LibraryLogic, logic_sha256: str, code_objects: Mapping[int, str | Path] | None
) -> Iterator[tuple[Fingerprint, Oracle | None]]:
    object_hashes = {}
    for index, solution in enumerate(logic.solutions):
        uid = str(solution.get("SolutionUID") or f"{logic_sha256}:{index}")
        object_hash = None
        if code_objects and index in code_objects:
            binary = Path(code_objects[index])
            if binary not in object_hashes:
                object_hashes[binary] = _sha256(binary)
            object_hash = object_hashes[binary]
        try:
            oracle = Oracle(solution)
        except UnsupportedIncumbent as error:
            yield Fingerprint(uid, None, object_hash, str(error)), None
        else:
            yield Fingerprint(uid, oracle.active_signature, object_hash), oracle


def solution_fingerprints(
    logic_file: str | Path, *, code_objects: Mapping[int, str | Path] | None = None
) -> Iterator[Fingerprint]:
    """Visit each solution once, even in libraries without an exact table."""
    path = Path(logic_file)
    for fingerprint, _ in _inspect(load_logic(path), _sha256(path), code_objects):
        yield fingerprint


def enumerate_edits(
    logic_file: str | Path,
    *,
    wgm: int | None = None,
    code_objects: Mapping[int, str | Path] | None = None,
    dominance: Dominance | None = None,
    edit_id_scheme: str | None = _LOGICAL_ID_SCHEME,
) -> dict:
    """Enumerate in file order. Indices and optional object bindings are YAML-local."""
    if wgm is not None and (type(wgm) is not int or not 1 <= wgm <= 255):
        raise ValueError("A bench WGM override must be in 1..255")
    path = Path(logic_file).resolve()
    source = _source(path)
    if edit_id_scheme is not None:
        if edit_id_scheme != _LOGICAL_ID_SCHEME:
            raise ValueError("Unknown edit ID scheme")
        source["edit_id_scheme"] = edit_id_scheme
    logic, source["library_type"] = _load_with_type(path)
    exact = logic.exactLogic or []
    by_slot = defaultdict(list)
    for ordinal, (_, selection) in enumerate(exact):
        by_slot[selection[0]].append(ordinal)
    plans = [None] * len(exact)
    fingerprints = []
    records = _inspect(logic, source["logic_sha256"], code_objects)
    for index, (fingerprint, oracle) in enumerate(records):
        fingerprints.append(fingerprint)
        if index not in by_slot:
            continue
        solution = logic.solutions[index]
        name, symbol = _names(solution)
        identity = {
            "solution_id": fingerprint.solution_id,
            "solution_index": index,
            "solution_name": name,
            "kernel_name": symbol,
            "active_signature": fingerprint.active_signature,
            "code_object_sha256": fingerprint.code_object_sha256,
        }
        if fingerprint.code_object_reason:
            identity["code_object_reason"] = fingerprint.code_object_reason
        auto = None
        if oracle and source["library_type"] in ("Equality", "GridBased", "MeshBased"):
            auto = AutoGSU.bind(oracle.base, logic.architecture)
        variants = {}
        for ordinal in by_slot[index]:
            split = auto.resolve(*exact[ordinal][0][:4]) if auto else None
            if split not in variants:
                if oracle is None:
                    requests, unresolved = [], {"incumbent": fingerprint.unsupported_reason}
                else:
                    requests, unresolved = _plan(oracle, wgm, split)
                variants[split] = identity, requests, unresolved
            plans[ordinal] = variants[split]

    edits = []
    gaps = []
    for ordinal, (sizes, selection) in enumerate(exact):
        if plans[ordinal] is None:
            raise ValueError(
                f"ExactLogic[{ordinal}] references missing SolutionIndex {selection[0]}"
            )
        identity, requests, unresolved = plans[ordinal]
        problem = dict(zip(("m", "n", "batch", "k"), sizes[:4], strict=True))
        entry = dict(identity, exact_index=ordinal, problem=problem)
        if min(problem.values()) <= 0:
            requests = []
            unresolved = dict(unresolved, problem="Problem dimensions must be positive")
        if unresolved:
            gaps.append(dict(entry, reasons=unresolved))
        for request in requests:
            row = {**entry, **request}
            edit_id = _logical_id(source["logic_sha256"], row) if edit_id_scheme else digest(row)
            edits.append({"id": edit_id, **row})

    return {
        "schema": "optgraph.edits/1",
        "arch": logic.architecture,
        "source": source,
        "edits": edits,
        "unresolved": gaps,
        "equivalence": equivalence_groups(fingerprints, dominance),
    }
