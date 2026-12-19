# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Canonical documents shared by planning, scoring and measurement."""

import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile


class SchemaError(ValueError):
    """A well-formed JSON document doesn't satisfy its versioned contract."""


def require(condition, message):
    if not condition:
        raise SchemaError(message)


def _unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def decode(data):
    """Read UTF-8 JSON without accepting duplicate fields or non-finite numbers."""
    return json.loads(
        data.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_float, parse_float=_float
    )


def _float(text):
    value = float(text)
    require(math.isfinite(value), "non-finite number")
    return value


def encode(value):
    """Use the same canonical bytes as TensileLite, including the final newline."""
    text = json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True, indent=2)
    return (text + "\n").encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data, *, overwrite):
    """Flush before publishing. Link new files so competing writers cannot overwrite them."""
    path = Path(path)
    output = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(output.name)
    try:
        with output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        if overwrite:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    if hasattr(os, "O_DIRECTORY"):
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def edit_id(edit, source=None):
    """Match TensileLite's explicitly marked logical ID or the legacy full-edit ID."""
    if source is not None and "edit_id_scheme" in source:
        require(source["edit_id_scheme"] == "logic-row-v1", "unknown edit ID scheme")
        names = "exact_index solution_index param from to"
        fields(edit, names)
        fields(source, "logic_sha256")
        require(
            type(edit["exact_index"]) is int and edit["exact_index"] >= 0, "invalid exact_index"
        )
        identity = {name: edit[name] for name in names.split()}
        return sha256(encode(dict(identity, logic_sha256=source["logic_sha256"])))
    return sha256(encode({key: value for key, value in edit.items() if key != "id"}))


def fields(obj, names):
    require(isinstance(obj, dict), "expected JSON object")
    for name in names.split():
        require(name in obj, f"missing field {name}")


def document(obj, kind, names):
    schema = f"optgraph.{kind}/1"
    fields(obj, "schema")
    require(obj["schema"] == schema, f"expected {schema}")
    fields(obj, names)


def is_hex(value, length=64):
    return isinstance(value, str) and len(value) == length and re.fullmatch("[0-9a-f]+", value)


def finite(value):
    return type(value) in (int, float) and abs(value) <= sys.float_info.max


def validate_edits(plan):
    document(plan, "edits", "arch source edits equivalence")
    require(isinstance(plan["arch"], str) and plan["arch"], "missing architecture")
    source = plan["source"]
    fields(source, "logic_file logic_sha256 tensilelite_git")
    if "edit_id_scheme" in source:
        require(source["edit_id_scheme"] == "logic-row-v1", "unknown edit ID scheme")
    if "tensilelite_dirty" in source:
        require(type(source["tensilelite_dirty"]) is bool, "invalid planner dirty flag")
    path = source["logic_file"]
    require(
        isinstance(path, str)
        and path
        and not path.startswith("/")
        and ".." not in PurePosixPath(path).parts,
        "expected relative logic_file",
    )
    require(
        is_hex(source["logic_sha256"]) and is_hex(source["tensilelite_git"], 40),
        "invalid source hash",
    )
    require(isinstance(plan["edits"], list), "expected edits array")
    seen = set()
    for edit in plan["edits"]:
        fields(
            edit,
            "id solution_index solution_name kernel_name problem param from to direction legal "
            "reject_reasons derived_changes runtime_expressible code_object_sha256 active_signature",
        )
        require(is_hex(edit["id"]) and edit["id"] not in seen, "invalid or duplicate edit id")
        require(edit["id"] == edit_id(edit, source), "edit id does not match canonical edit")
        seen.add(edit["id"])
        index = edit["solution_index"]
        require(type(index) is int and 0 <= index < 2**31, "invalid solution_index")
        require(
            all(isinstance(edit[name], str) for name in ("solution_name", "kernel_name")),
            "invalid name",
        )
        shape = edit["problem"]
        fields(shape, "m n k batch")
        for dim in ("m", "n", "k", "batch"):
            require(type(shape[dim]) is int and 0 < shape[dim] < 2**63, f"invalid problem.{dim}")
        require(edit["param"] in ("GlobalSplitU", "WorkGroupMapping"), "invalid edit parameter")
        require(
            type(edit["legal"]) is bool and type(edit["runtime_expressible"]) is bool,
            "invalid legality",
        )
        before, after = edit["from"], edit["to"]
        require(
            type(before) is int and type(after) is int and before != after, "invalid edit values"
        )
        direction = "change"
        if edit["param"] == "GlobalSplitU":
            if before > 1 and after == 1:
                direction = "removal"
            elif before == 1 and after > 1:
                direction = "addition"
        require(edit["direction"] == direction, "inconsistent edit direction")
        reasons = edit["reject_reasons"]
        require(
            isinstance(reasons, list) and all(isinstance(reason, str) for reason in reasons),
            "invalid reject_reasons",
        )
        changes = edit["derived_changes"]
        require(
            isinstance(changes, dict)
            and all(isinstance(pair, list) and len(pair) == 2 for pair in changes.values()),
            "invalid derived_changes",
        )
        require(
            edit["code_object_sha256"] is None or is_hex(edit["code_object_sha256"]),
            "invalid code object digest",
        )
        require(is_hex(edit["active_signature"]), "invalid active signature")
    require(isinstance(plan["equivalence"], list), "expected equivalence array")
    for group in plan["equivalence"]:
        fields(group, "level members")
        require(
            group["level"] in ("code_object", "active_signature", "dominance"),
            "invalid equivalence level",
        )
        require(isinstance(group["members"], list), "invalid equivalence members")
    return seen


def validate_scores(result, edit_ids):
    document(result, "scores", "backends scores")
    backends = result["backends"]
    require(isinstance(backends, dict), "invalid backends")
    for backend in backends.values():
        fields(backend, "kind eval_ms_median accuracy_ref")
        require(backend["kind"] in ("analytical", "simulation"), "invalid backend kind")
        latency = backend["eval_ms_median"]
        require(finite(latency) and latency >= 0, "invalid backend latency")
        require(isinstance(backend["accuracy_ref"], str), "invalid accuracy reference")
    require(isinstance(result["scores"], list), "expected scores array")
    seen = set()
    for score in result["scores"]:
        fields(score, "edit_id backend base_us edit_us predicted_delta_pct status detail")
        identifier, backend = score["edit_id"], score["backend"]
        require(isinstance(identifier, str) and identifier in edit_ids, "unknown edit_id")
        require(isinstance(backend, str) and backend in backends, "unknown backend")
        require((identifier, backend) not in seen, "duplicate backend score")
        seen.add((identifier, backend))
        require(score["status"] in ("ok", "unsupported", "error"), "invalid score status")
        require(isinstance(score["detail"], str), "invalid score detail")
        for name in ("base_us", "edit_us", "predicted_delta_pct"):
            value = score[name]
            if score["status"] == "ok":
                require(
                    finite(value) and (name == "predicted_delta_pct" or value > 0),
                    f"invalid score {name}",
                )
            else:
                require(value is None or finite(value), f"invalid score {name}")
        if score["status"] == "ok":
            expected = 100 * ((score["edit_us"] - score["base_us"]) / score["base_us"])
            require(
                math.isclose(expected, score["predicted_delta_pct"], rel_tol=1e-10, abs_tol=1e-10),
                "score delta does not match endpoints",
            )
    present = {backend for _, backend in seen}
    require(
        not edit_ids or (present and len(seen) == len(edit_ids) * len(present)),
        "incomplete score coverage",
    )


def validate_score_context(result, plan, hashes):
    """A logical edit can have multiple evidence variants, never interchangeable scores."""
    source = plan["source"]
    if "provenance" not in result:
        require("edit_id_scheme" not in source, "logical IDs require scorer provenance")
        return
    provenance = result["provenance"]
    fields(
        provenance,
        "input_sha256 logic_sha256 tensilelite_git origami_source_hash "
        "scorer_source_hash hardware requested_backends",
    )
    fields(hashes, "plan edits")
    require(
        provenance["input_sha256"] in (hashes["plan"], hashes["edits"]),
        "scores belong to another plan",
    )
    require(
        provenance["logic_sha256"] == source["logic_sha256"]
        and provenance["tensilelite_git"] == source["tensilelite_git"],
        "different scorer logic or planner revision",
    )
    require(
        ("edit_id_scheme" in provenance) == ("edit_id_scheme" in source)
        and provenance.get("edit_id_scheme") == source.get("edit_id_scheme"),
        "different scorer edit ID scheme",
    )
    for name in ("origami_source_hash", "scorer_source_hash"):
        stamp = provenance[name]
        require(
            isinstance(stamp, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", stamp),
            "invalid scorer source stamp",
        )
    hardware = provenance["hardware"]
    fields(hardware, "arch")
    require(hardware["arch"] == plan["arch"], "different scorer architecture")
    requested = provenance["requested_backends"]
    require(
        isinstance(requested, list)
        and requested
        and all(isinstance(name, str) and name in result["backends"] for name in requested)
        and len(requested) == len(set(requested)),
        "invalid requested backends",
    )
    require(
        not plan["edits"] or set(requested) == {score["backend"] for score in result["scores"]},
        "incomplete requested backend coverage",
    )
