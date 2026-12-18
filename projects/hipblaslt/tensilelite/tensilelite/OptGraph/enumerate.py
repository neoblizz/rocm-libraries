# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Generate optgraph.edits/1 from exact-size rows on the same incumbent."""

import hashlib
import subprocess
from collections.abc import Mapping
from pathlib import Path

from ..Common.GlobalParameters import defaultSolution
from ..SolutionStructs.Naming import getKernelNameMin, getSolutionNameMin
from ..SolutionStructs.Solution import Solution
from .equivalence import Dominance, Fingerprint, equivalence_groups
from .logic import load_logic
from .oracle import Oracle, digest


def _sha256(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def _source(path: Path) -> dict:
    root, revision = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel", "HEAD"], cwd=Path(__file__).parent, text=True
    ).splitlines()
    return {
        "logic_file": path.relative_to(root).as_posix(),
        "logic_sha256": _sha256(path),
        "tensilelite_git": revision,
    }


def _candidates(solution: Solution, wgm: int | None) -> tuple[list[dict], dict[str, str]]:
    """Bounded policy: at most one GSU and one WGM edit. Never infer an auto value."""
    support = solution["InternalSupportParams"]
    split = solution["GlobalSplitU"]
    mapping = solution["WorkGroupMapping"]
    requests = []
    unresolved = {}
    if split > 0:
        runtime = support["SupportUserGSU"] and not solution["ProblemType"]["GroupedGemm"]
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

    if support["SupportCustomWGM"]:
        if not mapping or support["UseSFC"]:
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


def _plan(solution: Solution, wgm: int | None) -> tuple[str | None, list[dict], dict[str, str]]:
    try:
        oracle = Oracle(solution)
    except ValueError as error:
        return None, [], {"incumbent": str(error)}
    requests, unresolved = _candidates(oracle.base, wgm)
    for request in requests:
        verdict = oracle.evaluate(request["param"], request["to"])
        request.update(
            legal=verdict.legal,
            reject_reasons=verdict.reject_reasons,
            derived_changes=verdict.derived_changes,
        )
    return oracle.active_signature, requests, unresolved


def enumerate_edits(
    logic_file: str | Path,
    *,
    wgm: int | None = None,
    code_objects: Mapping[int, str | Path] | None = None,
    dominance: Dominance | None = None,
) -> dict:
    """Enumerate in file order. Indices and optional object bindings are YAML-local."""
    if wgm is not None and (type(wgm) is not int or not 1 <= wgm <= 255):
        raise ValueError("A bench WGM override must be in 1..255")
    path = Path(logic_file).resolve()
    source = _source(path)
    logic = load_logic(path)
    plans = {}
    fingerprints = []
    object_hashes = {}
    for solution in logic.solutions:
        index = solution["SolutionIndex"]
        if index in plans:
            raise ValueError(f"Ambiguous SolutionIndex {index}")
        uid = str(solution.get("SolutionUID") or f"{source['logic_sha256']}:{index}")
        signature, requests, unresolved = _plan(solution, wgm)
        object_hash = None
        if code_objects and index in code_objects:
            binary = Path(code_objects[index])
            if binary not in object_hashes:
                object_hashes[binary] = _sha256(binary)
            object_hash = object_hashes[binary]
        fingerprints.append(Fingerprint(uid, signature, object_hash))
        identity = {
            "solution_id": uid,
            "solution_index": index,
            "solution_name": solution.get("SolutionNameMin") or getSolutionNameMin(solution, False),
            "kernel_name": solution.get("KernelNameMin") or getKernelNameMin(solution, False),
            "active_signature": signature,
            "code_object_sha256": object_hash,
        }
        if object_hash is None:
            identity["code_object_reason"] = "No compiled code object supplied for this solution"
        plans[index] = identity, requests, unresolved

    edits = []
    gaps = []
    for ordinal, (sizes, selection) in enumerate(logic.exactLogic or []):
        index = selection[0]
        if index not in plans:
            raise ValueError(f"ExactLogic[{ordinal}] references missing SolutionIndex {index}")
        identity, requests, unresolved = plans[index]
        problem = dict(zip(("m", "n", "batch", "k"), sizes[:4], strict=True))
        entry = dict(identity, exact_index=ordinal, problem=problem)
        if unresolved:
            gaps.append(dict(entry, reasons=unresolved))
        for request in requests:
            row = {**entry, **request}
            edits.append({"id": digest(row), **row})

    return {
        "schema": "optgraph.edits/1",
        "arch": logic.architecture,
        "source": source,
        "edits": edits,
        "unresolved": gaps,
        "equivalence": equivalence_groups(fingerprints, dominance),
    }
