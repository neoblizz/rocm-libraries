# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The ``kintsugi.space/1`` contract: typed values, identities, support and request states.

Nothing here imports the generator. A witness is one complete assignment that a named
generator entry point accepted, and it is the only object that asserts legality. This
module says how its values are written, how it is identified, which witnesses satisfy a
set of pins and which strokes one witness draws. No function here infers a relation
between two values from anything but one whole witness.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence

SCHEMA = "kintsugi.space/1"
SECTIONS = ("catalog", "witnesses", "queries", "evidence")
PROFILES = ("logic-load", "benchmark-config")
SCOPES = ("isolated", "full")
REQUEST_STATES = ("accepted", "refused", "normalized", "indeterminate", "unprobed")
NAMESPACES = (
    "solution",
    "mi",
    "problem",
    "support",
    "target",
    "derived",
    "artifact",
    "launch",
    "record",
    "carried",
    "unclassified",
)
# Where the value a witness requested came from. A field nothing requested is derived.
ORIGINS = ("stored", "file-default", "generator-default", "derived")
# What a lit capability fact says of its origin: it comes from the context, not a request.
CONTEXT_ORIGIN = "context"
# Namespaces whose defaulted fields every slot requests and every accepted slot binds.
REQUEST_NAMESPACES = ("solution", "mi", "problem", "support")
FACETS = ("effective", "requested")
# Names the old optimization graph used for nodes and edges. The space has none of them.
FORBIDDEN = frozenset(
    {"edges", "nodes", "outcome", "outcomes", "guard", "guards", "edit", "edits", "candidates"}
)
SAFE_INTEGER = 2**53 - 1
# One character per slot for a column with few distinct values; code 0 means absent.
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
# Polylines drawn for a set of witnesses before the set is shown as counts only.
DISTINCT_STROKES = 12


class SpaceError(ValueError):
    """A document that breaks the ``kintsugi.space/1`` contract."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise SpaceError(message)


# Typed values -------------------------------------------------------------------------


def typed(value: object) -> object:
    """Write a generator value as JSON that keeps its type in Python and in JavaScript.

    ``True`` stays a boolean and ``1`` an integer. A float is tagged, since a browser
    reads ``1.0`` as ``1``. An integer a browser would round is written as text. A
    version is tagged, a sequence is a list whatever Python type held it, and a mapping
    keeps typed keys in a fixed order. Absence is not a value: a column records it.
    """
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is int:
        return value if abs(value) <= SAFE_INTEGER else {"i": str(value)}
    if type(value) is float:
        require(value == value and abs(value) != float("inf"), "non-finite value")
        return {"f": repr(value)}
    if isinstance(value, tuple) and hasattr(value, "_fields"):
        return {"v": [typed(item) for item in value]}
    if isinstance(value, (list, tuple)):
        return [typed(item) for item in value]
    if isinstance(value, Mapping):
        pairs = [[typed(key), typed(item)] for key, item in value.items()]
        return {"m": sorted(pairs, key=lambda pair: value_key(pair[0]))}
    if isinstance(value, (set, frozenset)):
        return {"s": sorted((typed(item) for item in value), key=value_key)}
    if isinstance(value, int):  # an integer enumeration
        return typed(int(value))
    raise SpaceError(f"{type(value).__name__} has no typed encoding")


def untyped(encoded: object) -> object:
    """The plain value a typed encoding stands for. Versions and sets come back as tuples."""
    if isinstance(encoded, list):
        return [untyped(item) for item in encoded]
    if isinstance(encoded, dict):
        require(len(encoded) == 1, "a typed value has one tag")
        ((tag, body),) = encoded.items()
        if tag == "i":
            return int(body)
        if tag == "f":
            return float(body)
        if tag in ("v", "s"):
            return tuple(untyped(item) for item in body)
        if tag == "m":
            return {_hashable(untyped(key)): untyped(item) for key, item in body}
        raise SpaceError(f"unknown value tag {tag!r}")
    return encoded


def _hashable(value: object) -> object:
    return tuple(_hashable(item) for item in value) if isinstance(value, list) else value


def value_key(encoded: object) -> str:
    """The identity of a typed value: its compact JSON text."""
    return json.dumps(
        encoded, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def compact(document: object) -> str:
    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def identity(kind: str, payload: Mapping) -> str:
    """A 128-bit identifier of typed content. ``kind`` keeps identifiers of two kinds apart."""
    text = compact({"kind": kind, "of": payload})
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def content_hash(document: object) -> str:
    return hashlib.sha256(compact(document).encode("utf-8")).hexdigest()


# Columns ------------------------------------------------------------------------------


def encode_column(indexes: Sequence[int]) -> object:
    """Store one index per slot: a constant, a short text or a list. ``-1`` means absent."""
    distinct = set(indexes)
    if len(distinct) == 1:
        return indexes[0]
    if max(distinct) < len(ALPHABET) - 1:
        return "".join(ALPHABET[index + 1] for index in indexes)
    return list(indexes)


_CODES = {character: code - 1 for code, character in enumerate(ALPHABET)}


def decode_column(column: object, slots: int) -> list[int]:
    if type(column) is int:
        return [column] * slots
    if isinstance(column, str):
        require(len(column) == slots, "a text column has one character per slot")
        require(all(character in _CODES for character in column), "invalid text column")
        return [_CODES[character] for character in column]
    require(isinstance(column, list) and len(column) == slots, "a column has one index per slot")
    require(all(type(index) is int for index in column), "a column holds integer indexes")
    return list(column)


def _zigzag(number: int) -> int:
    return 2 * number if number >= 0 else -2 * number - 1


def pack_integers(numbers: Iterable[int]) -> bytes:
    """Delta-code integers in order as little-endian base-128 varints."""
    packed, before = bytearray(), 0
    for number in numbers:
        code = _zigzag(number - before)
        before = number
        while code >= 128:
            packed.append(code & 127 | 128)
            code >>= 7
        packed.append(code)
    return bytes(packed)


def unpack_integers(data: bytes) -> list[int]:
    numbers, before, code, shift = [], 0, 0, 0
    for byte in data:
        code |= (byte & 127) << shift
        shift += 7
        if byte < 128:
            before += code >> 1 if code % 2 == 0 else -(code + 1) // 2
            numbers.append(before)
            code = shift = 0
    require(shift == 0, "truncated integer column")
    return numbers


# Witnesses ----------------------------------------------------------------------------


def witness_rows(section: Mapping, fields: Mapping[str, Mapping] | None = None) -> list[dict]:
    """Every slot of a witness section as one complete row, expanded from its columns.

    A row names its profile, context, state and the typed-value key each field binds, per
    facet. The capability facts of the context are bound by every row alike. ``fields``,
    the section's fields, adds the facts the generator assumes without a probe.
    ``support`` and ``strokes`` read these rows and nothing else.
    """
    slots = section["slots"]
    rows = [
        {
            "id": section["ids"][slot],
            "slot": slot,
            "profile": section["profile"],
            "context": section["context"]["id"],
            "state": state,
            "effective": {},
            "requested": {},
            "origin": {},
        }
        for slot, state in enumerate(slot_states(section))
    ]
    for name, column in section["columns"].items():
        keys = [value_key(value) for value in column["values"]]
        effective = decode_column(column["e"], slots)
        requested = decode_column(column["r"], slots) if "r" in column else effective
        origins = decode_column(column["o"], slots)
        for slot, row in enumerate(rows):
            if effective[slot] >= 0:
                row["effective"][name] = keys[effective[slot]]
            if requested[slot] >= 0 and origins[slot] != ORIGINS.index("derived"):
                row["requested"][name] = keys[requested[slot]]
            if origins[slot] >= 0:
                row["origin"][name] = ORIGINS[origins[slot]]
    probed = section["context"].get("target") or {}
    facts = {f"target/{name}": value_key(value) for name, value in probed.items()}
    for name, field in (fields or {}).items():
        if field.get("namespace") == "target" and "assumed" in field and name not in facts:
            facts[name] = value_key(field["assumed"])
    origins = dict.fromkeys(facts, CONTEXT_ORIGIN)
    for row in rows:
        row["effective"].update(facts)
        row["origin"].update(origins)
    return rows


def slot_states(section: Mapping) -> list[str]:
    return [REQUEST_STATES[code] for code in decode_column(section["states"], section["slots"])]


def witness_ids(section: Mapping) -> list[str]:
    """The identifier of every slot, computed from the section's own columns.

    A witness is its context, its request with presence and its effective state. The
    bookkeeping of ``record/*`` is an occurrence, not part of it, so two slots that
    differ only there are one witness. A section whose columns were changed or removed
    no longer gives the identifiers it carries.
    """
    slots = section["slots"]
    digests = [hashlib.sha256(section["context"]["id"].encode("ascii")) for _ in range(slots)]
    for name in sorted(section["columns"]):
        if name.startswith("record/"):
            continue
        column = section["columns"][name]
        keys = [value_key(value).encode("utf-8") for value in column["values"]]
        effective = decode_column(column["e"], slots)
        requested = decode_column(column["r"], slots) if "r" in column else effective
        origins = decode_column(column["o"], slots)
        prefix = b"\0" + name.encode("utf-8") + b"\0"
        chunks: dict = {}
        for digest, bound, asked, origin in zip(digests, effective, requested, origins):
            if bound < 0 and asked < 0:
                continue
            chunk = chunks.get((bound, asked, origin))
            if chunk is None:
                chunk = chunks[(bound, asked, origin)] = (
                    prefix
                    + bytes([origin + 1])
                    + (keys[asked] if asked >= 0 else b"\1")
                    + b"\0"
                    + (keys[bound] if bound >= 0 else b"\1")
                )
            digest.update(chunk)
    return [digest.hexdigest()[:32] for digest in digests]


def support(
    rows: Iterable[Mapping], pins: Iterable[Sequence], *, profile: str, context: str
) -> list[Mapping]:
    """The accepted witnesses of one profile and context that bind every pin.

    A pin is ``(field, facet, typed value)``. This scans complete rows: a witness
    supports the pins only if that one witness binds all of them, so a combination whose
    parts come from different witnesses has no support. Witnesses of another profile or
    context never count, whatever values they share.
    """
    require(profile in PROFILES, f"unknown profile {profile!r}")
    wanted = []
    for name, facet, value in pins:
        require(facet in FACETS, f"unknown facet {facet!r}")
        wanted.append((name, facet, value_key(value)))
    return [
        row
        for row in rows
        if row["profile"] == profile
        and row["context"] == context
        and row["state"] == "accepted"
        and all(row[facet].get(name) == key for name, facet, key in wanted)
    ]


def strokes(rows: Iterable[Mapping], selected: Sequence[str], order: Sequence[str]) -> list[dict]:
    """The line segments of the selected witnesses, one polyline per occurrence.

    A selection is a witness identifier or a ``(witness identifier, slot)`` pair. Equal
    payloads are one witness stored in several slots, and the slots differ in their
    bookkeeping: a pair draws that one occurrence, and an identifier alone draws every
    occurrence of the witness. ``order`` is the drawing order of the fields. A segment
    joins two cells that one occurrence binds and carries its witness and slot at both
    ends. Nothing is drawn because two cells are lit: a selection that names no stored
    witness draws nothing, and more than ``DISTINCT_STROKES`` witnesses are shown by
    counts instead.
    """
    chosen = []
    for item in selected:
        entry = (item, None) if isinstance(item, str) else tuple(item)
        require(len(entry) == 2, "a selection is a witness or a (witness, slot) pair")
        if entry not in chosen:
            chosen.append(entry)
    if len({witness for witness, _ in chosen}) > DISTINCT_STROKES:
        return []
    by_id: dict = {}
    for row in rows:
        by_id.setdefault(row["id"], []).append(row)
    segments = []
    for witness, slot in chosen:
        for row in by_id.get(witness, []):
            if slot is not None and row.get("slot") != slot:
                continue
            if row["state"] not in ("accepted", "indeterminate"):
                continue
            cells = [(name, row["effective"][name]) for name in order if name in row["effective"]]
            end_of = lambda cell: {"field": cell[0], "value": cell[1], "witness": witness}
            for start, end in zip(cells, cells[1:]):
                segment = {"witness": witness, "from": end_of(start), "to": end_of(end)}
                if "slot" in row:
                    segment["slot"] = row["slot"]
                segments.append(segment)
    return segments


def _unpacked(text: object) -> list[int]:
    require(isinstance(text, str), "a packed column is base64 text")
    try:
        return unpack_integers(base64.b64decode(text, validate=True))
    except ValueError as error:  # binascii.Error is a ValueError
        raise SpaceError(f"invalid packed column: {error}") from error


def row_index(section: Mapping) -> dict:
    """The exact rows of a section, unpacked and checked.

    ``sizes`` has one list per key position and ``width`` the number of key components
    each row really has: a row shorter than the widest is padded with zeros beyond its
    width, so no component of a longer row is lost. ``slot`` is the kernel each row
    selects.
    """
    rows = section["rows"]
    count = rows.get("count")
    require(type(count) is int and count >= 0, "invalid row count")
    require(isinstance(rows.get("sizes"), list), "the row index has size columns")
    sizes = [_unpacked(column) for column in rows["sizes"]]
    slots = _unpacked(rows.get("slot"))
    require(len(slots) == count, "the row index has one slot per row")
    require(all(len(column) == count for column in sizes), "ragged row index")
    width = rows.get("width", len(sizes))
    widths = [width] * count if type(width) is int else _unpacked(width)
    require(len(widths) == count, "the row index has one width per row")
    require(all(0 <= size <= len(sizes) for size in widths), "a row is wider than its index")
    require(not count or max(widths) == len(sizes), "the row index has an unused size column")
    kernels = section["slots"]
    require(all(0 <= slot < kernels for slot in slots), "a row selects a slot the file lacks")
    for place, column in enumerate(sizes):
        require(
            all(abs(size) <= SAFE_INTEGER for size in column),
            "a row size is beyond the integers a reader can represent",
        )
        require(
            all(size == 0 for size, held in zip(column, widths) if place >= held),
            "a row has a size beyond its width",
        )
    return {
        "sizes": sizes,
        "width": widths,
        "slot": slots,
        "state": rows["state"],
        "cause": rows.get("cause"),
    }


def row_key(index: Mapping, row: int) -> list[int]:
    """The complete raw key of one exact row: every component the file stores for it."""
    return [column[row] for column in index["sizes"][: index["width"][row]]]


def section_fields(document: Mapping, section: Mapping) -> dict:
    """The fields a section's columns refer to: the catalog's and the file's own."""
    fields = {field["id"]: field for field in document["catalog"]["fields"]}
    fields.update({field["id"]: field for field in section.get("fields", [])})
    return fields


LAUNCH_SIZES = ("launch/M", "launch/N", "launch/Batch", "launch/K")


def light(document: Mapping, slot: int, row: int | None = None, section: int = 0) -> dict:
    """What selecting one kernel lights: every value its witness binds, one per field.

    Each field gives the effective value, the requested value, where the request came
    from and whether the two differ. A row adds the launch sizes and never changes the
    kernel. An unchecked kernel is a declaration: it is lit and has no moves.
    """
    part = document["witnesses"][section]
    require(type(slot) is int and 0 <= slot < part["slots"], f"the logic file has no slot {slot}")
    fields = section_fields(document, part)
    state = slot_states(part)[slot]
    cells = []
    for name in sorted(part["columns"], key=lambda name: (fields[name]["at"], name)):
        column = part["columns"][name]
        effective = decode_column(column["e"], part["slots"])[slot]
        requested = decode_column(column["r"], part["slots"])[slot] if "r" in column else effective
        origin = decode_column(column["o"], part["slots"])[slot]
        if effective < 0 and requested < 0:
            continue
        cell = {"field": name, "lane": fields[name]["lane"], "origin": ORIGINS[origin]}
        if effective >= 0:
            cell["effective"] = column["values"][effective]
        if requested >= 0 and ORIGINS[origin] != "derived":
            cell["requested"] = column["values"][requested]
            same = [requested, effective] in column.get("same", [])
            cell["differs"] = requested != effective and not same
        cells.append(cell)
    # The capability facts of the context: the same for every kernel of the section.
    facts = part["context"].get("target") or {}
    for name, field in fields.items():
        if field.get("namespace") != "target":
            continue
        cell = {"field": name, "lane": field["lane"], "origin": CONTEXT_ORIGIN}
        if field["name"] in facts:
            cell["effective"] = facts[field["name"]]
        elif "assumed" in field:  # read with a default and absent from the probed map
            cell.update(effective=field["assumed"], assumed=True)
        else:
            continue
        cells.append(cell)
    cells.sort(key=lambda cell: (fields[cell["field"]]["at"], cell["field"]))
    index = row_index(part)
    ordinals = [ordinal for ordinal, owner in enumerate(index["slot"]) if owner == slot]
    unchecked = part.get("unchecked", {}).get(str(slot))
    record = {
        "schema": SCHEMA,
        "kind": "light",
        "catalog": document["catalog"]["id"],
        "source": part["source"],
        "witness": {
            "id": part["ids"][slot],
            "slot": slot,
            "profile": part["profile"],
            "scope": part["scope"],
            "context": part["context"]["id"],
            "state": state,
            "unchecked": unchecked,
            "refused": part.get("refused", {}).get(str(slot)),
            "movable": state == "accepted",
            "moves": [],
            "rows": len(ordinals),
        },
        "row": None,
        "fields": cells,
    }
    if row is not None:
        require(type(row) is int and 0 <= row < len(index["slot"]), f"no exact row {row}")
        require(index["slot"][row] == slot, f"exact row {row} selects slot {index['slot'][row]}")
        sizes = row_key(index, row)
        record["row"] = {"ordinal": row, "state": index["state"], "sizes": sizes}
        if index["state"] == "accepted" and len(sizes) >= len(LAUNCH_SIZES):
            record["row"]["launch"] = dict(zip(LAUNCH_SIZES, sizes))
        elif index["state"] == "accepted":
            record["row"]["cause"] = "The row has fewer sizes than M, N, batch and K."
        else:
            record["row"]["cause"] = index["cause"]
    return record


# Request states -----------------------------------------------------------------------

RAISED = "TensileLite raised "


def classify(verdict: Mapping | None = None, *, error: BaseException | None = None) -> str:
    """The one state a request ends in, from the oracle's raw verdict or its failure.

    A request that was never evaluated is ``unprobed``. An exception is not a refusal:
    it is ``indeterminate``, like a verdict whose candidate bypassed the generator's
    checks or failed with an error the generator did not attribute to a rule.
    """
    if error is not None:
        return "indeterminate"
    if verdict is None:
        return "unprobed"
    if verdict.get("indeterminate"):
        return "indeterminate"
    if verdict.get("replaced"):
        return "normalized"
    if verdict.get("legal"):
        return "accepted"
    reasons = verdict.get("reject_reasons") or []
    if not reasons or any(str(reason).startswith(RAISED) for reason in reasons):
        return "indeterminate"
    return "refused"


# Document invariants ------------------------------------------------------------------


def _scan(node: object, path: str) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            require(key not in FORBIDDEN, f"{path}: {key!r} is not part of the space")
            _scan(value, f"{path}.{key}")
    elif isinstance(node, list):
        for item in node:
            _scan(item, path)


def _causes(section: Mapping, name: str, states: Sequence[str], state: str) -> None:
    """A map of slot to cause names exactly the slots in ``state``, each with its cause."""
    causes = section.get(name, {})
    require(isinstance(causes, dict), f"{name} maps a slot to its cause")
    slots = {str(slot) for slot, held in enumerate(states) if held == state}
    require(set(causes) == slots, f"{name} names exactly the {state} slots")
    require(all(causes.values()), f"every slot in {name} says why")


def validate_section(section: Mapping, fields: Mapping[str, Mapping]) -> None:
    """Check one witness section against its catalog's fields.

    A witness is a complete assignment. Every slot requests, and every accepted slot
    binds, each field that has a default; the identifiers are those its columns give;
    the attestation agrees with the slot states; and the row index decodes to rows that
    select slots of this section.
    """
    require(section.get("profile") in PROFILES, "a witness section names its profile")
    require(section.get("scope") in SCOPES, "a witness section names its scope")
    context = section.get("context")
    require(isinstance(context, dict) and context.get("id"), "a witness section has a context")
    require(context.get("profile") == section["profile"], "the context names the same profile")
    slots = section.get("slots")
    require(type(slots) is int and slots >= 0, "invalid slot count")
    codes = decode_column(section.get("states"), slots)
    require(all(0 <= code < len(REQUEST_STATES) for code in codes), "unknown slot state")
    states = [REQUEST_STATES[code] for code in codes]
    require(
        all(state in ("accepted", "refused", "indeterminate") for state in states),
        "a stored slot is accepted, refused or indeterminate",
    )
    ids = section.get("ids")
    require(isinstance(ids, list) and len(ids) == slots, "one witness identifier per slot")
    _causes(section, "unchecked", states, "indeterminate")
    _causes(section, "refused", states, "refused")

    attestation = section.get("attestation")
    require(isinstance(attestation, dict), "a witness section has an attestation")
    require(
        attestation.get("derives") == {"profile": section["profile"], "scope": section["scope"]},
        "the attestation names the section's profile and scope",
    )
    mismatches = attestation.get("type_mismatches")
    require(type(mismatches) is int and mismatches >= 0, "invalid type-mismatch count")
    mismatched = section.get("mismatched", {})
    require(isinstance(mismatched, dict), "mismatched maps a slot to its type mismatches")
    require(bool(mismatches) == bool(mismatched), "the type-mismatch count names its slots")
    for slot, found in mismatched.items():
        require(slot.isdigit() and int(slot) < slots and found, "invalid type-mismatch record")
        require(states[int(slot)] != "accepted", "a slot with a type mismatch is never accepted")

    columns = section.get("columns")
    require(isinstance(columns, dict), "a witness section has columns")
    derived = ORIGINS.index("derived")
    decoded = {}
    for name, column in columns.items():
        require(name in fields, f"{name} has no field in the catalog")
        require(isinstance(column, dict), f"{name}: expected a column")
        values = column.get("values")
        require(isinstance(values, list), f"{name}: expected a value list")
        keys = [value_key(value) for value in values]
        require(len(set(keys)) == len(keys), f"{name}: a value is one node")
        require("e" in column and "o" in column, f"{name}: a column has values and origins")
        effective = decode_column(column["e"], slots)
        requested = decode_column(column["r"], slots) if "r" in column else effective
        origins = decode_column(column["o"], slots)
        constant = all(type(column.get(part, 0)) is int for part in ("e", "r", "o"))
        for slot in range(min(slots, 1) if constant else slots):
            bound, asked, origin = effective[slot], requested[slot], origins[slot]
            require(
                -1 <= bound < len(values) and -1 <= asked < len(values),
                f"{name}: value index out of range",
            )
            require(-1 <= origin < len(ORIGINS), f"{name}: unknown origin")
            require(
                (origin < 0) == (bound < 0 and asked < 0),
                f"{name}: a bound value has an origin and an absent one has none",
            )
            require(origin != derived or asked == bound, f"{name}: a derived value has no request")
        for pair in column.get("same", []):
            require(
                isinstance(pair, list)
                and len(pair) == 2
                and all(type(index) is int and 0 <= index < len(values) for index in pair),
                f"{name}: invalid pair of equal values",
            )
        if "d" in column:
            require(len(column["d"]) == len(values), f"{name}: one domain place per value")
        decoded[name] = (effective, requested)

    for name, field in fields.items():
        if "default" not in field or name.partition("/")[0] not in REQUEST_NAMESPACES:
            continue
        require(name in decoded, f"{name}: every witness requests a field that has a default")
        effective, requested = decoded[name]
        for slot, state in enumerate(states):
            require(requested[slot] >= 0, f"{name}: slot {slot} has no request")
            require(
                state != "accepted" or effective[slot] >= 0,
                f"{name}: accepted slot {slot} binds no effective value",
            )
    require(ids == witness_ids(section), "the witness identifiers do not match the columns")

    rows = section.get("rows")
    require(isinstance(rows, dict), "a witness section has a row index")
    require(rows.get("state") in ("accepted", "indeterminate"), "invalid row index state")
    require(rows["state"] == "accepted" or rows.get("cause"), "an unread row index says why")
    row_index(section)


def validate(document: Mapping) -> None:
    """Raise SpaceError unless the document keeps the invariants of the schema."""
    require(isinstance(document, dict) and document.get("schema") == SCHEMA, f"not a {SCHEMA}")
    require(set(document) == {"schema", *SECTIONS}, f"expected the sections {SECTIONS}")
    _scan(document, "space")
    catalog = document["catalog"]
    require(isinstance(catalog, dict) and catalog.get("id"), "the catalog has an identifier")
    fields = {}
    lanes = {lane["id"] for lane in catalog["lanes"]}
    for field in catalog["fields"]:
        namespace, _, name = field["id"].partition("/")
        require(namespace in NAMESPACES and name, f"invalid field {field['id']!r}")
        require(field["id"] not in fields, f"duplicate field {field['id']}")
        require(field["lane"] in lanes, f"{field['id']} has no lane")
        fields[field["id"]] = field
    require(isinstance(document["witnesses"], list), "witnesses is a list of sections")
    for section in document["witnesses"]:
        local = dict(fields)
        for field in section.get("fields", []):
            namespace = field["id"].partition("/")[0]
            require(namespace in ("carried", "unclassified"), "a file adds only carried fields")
            require(field["id"] not in local and field["lane"] in lanes, "invalid file field")
            local[field["id"]] = field
        validate_section(section, local)
    for name in ("queries", "evidence"):
        require(isinstance(document[name], list), f"{name} is a list")
