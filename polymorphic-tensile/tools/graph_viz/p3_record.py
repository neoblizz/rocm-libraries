#!/usr/bin/env python3
"""Usage: python3 -B tools/graph_viz/p3_record.py [--check | --add-schema]

The one verifier for graph/edits/graph-core-p3-frozen.json, the P3 forecast frozen at
880050e8a71 before its measurements were read. The freeze wrote no schema key. A later
metadata-only commit added one key, "schema", as the record's first key, and changed no
other byte. Every reader (graph_core_freeze.py score-p3, the viewer, the codex audit
tools) goes through frozen_bytes(): it returns the freeze-commit bytes, and refuses
anything other than those bytes, or those bytes plus exactly the schema line.

--check       verify the working file and the bytes of every commit that touched the
              record since the freeze, and print the digests of the frozen and current bytes
--add-schema  the one-time migration: write the schema key into the working file
              (refuses unless the working file is the frozen bytes)
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PATH = "graph/edits/graph-core-p3-frozen.json"
SCHEMA = "polymorphic-tensile/graph-core-p3-frozen/1"
FREEZE_COMMIT = "880050e8a711630a38af5279de837ebac33709a7"
FREEZE_SHA256 = "6b3f88e1293e75a8db6192a0b83ebe207a0f00dbabf9c2afa6739c947bb97f40"
SCHEMA_SHA256 = "cc632cc5c168cb996ee009825e79325de9a307fda4170ba3da58d71e768d42fb"
SCHEMA_COMMIT = "3a01f1bedde000380de5627a50876b4d1048b3a7"  # the metadata-only commit (graph-mag-2 D0)
# The freeze wrote json.dump(record, indent=1) plus a newline, so the key is one line
# inserted after the opening brace.
SCHEMA_LINE = ('\n "schema": ' + json.dumps(SCHEMA) + ",").encode()
POLY = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "P3 frozen record: duplicate JSON key")
    return result


def add_schema(frozen):
    """The record with its schema key: the frozen bytes plus one line, nothing else."""
    require(digest(frozen) == FREEZE_SHA256, "P3 frozen record: not the frozen bytes")
    require(frozen.startswith(b"{\n"), "P3 frozen record: unexpected layout")
    return b"{" + SCHEMA_LINE + frozen[1:]


def frozen_bytes(data):
    """The freeze-commit bytes of a P3 record: `data` itself, or `data` minus the schema line.

    Accepts the schema key only as the exact first line with the exact value, so a record
    with any other change, a different schema value, or the key elsewhere is refused. The
    canonical compare repeats the byte compare on parsed JSON: the record minus its schema
    key equals the frozen record, with the same key order and no duplicate key.
    """
    if digest(data) == FREEZE_SHA256:
        return data
    prefix = b"{" + SCHEMA_LINE
    require(
        data.startswith(prefix),
        "P3 frozen record: neither the frozen bytes nor the frozen bytes plus the schema key",
    )
    frozen = b"{" + data[len(prefix) :]
    require(
        digest(frozen) == FREEZE_SHA256,
        "P3 frozen record: bytes other than the schema key differ from the freeze",
    )
    record = json.loads(data, object_pairs_hook=_unique)
    original = json.loads(frozen, object_pairs_hook=_unique)
    require(
        list(record) == ["schema", *original]
        and record["schema"] == SCHEMA
        and {key: value for key, value in record.items() if key != "schema"} == original
        and (json.dumps(record, indent=1) + "\n").encode() == data,
        "P3 frozen record: canonical JSON differs beyond the schema key",
    )
    return frozen


def same_record(frozen_text, text):
    """True when `text` is the record `frozen_text`, or that record plus the schema key."""
    try:
        return frozen_bytes(text.encode()) == frozen_text.encode()
    except ValueError:
        return False


def _git(*args):
    return subprocess.run(
        ["git", "-C", str(POLY), *args], check=True, capture_output=True
    ).stdout


def check():
    frozen = _git("show", f"{FREEZE_COMMIT}:./{PATH}")
    require(
        digest(frozen) == FREEZE_SHA256,
        f"bytes at {FREEZE_COMMIT[:11]} are not the pin",
    )
    current = (POLY / PATH).read_bytes()
    require(
        frozen_bytes(current) == frozen,
        "working file does not reduce to the frozen bytes",
    )
    commits = _git("log", "--format=%H", "--", PATH).decode().split()
    require(
        commits and commits[-1] == FREEZE_COMMIT,
        f"the oldest commit touching {PATH} is not the freeze commit",
    )
    for commit in commits[:-1]:
        data = _git("show", f"{commit}:./{PATH}")
        require(
            frozen_bytes(data) == frozen and data != frozen,
            f"{commit[:11]} changed more than the schema key",
        )
        print(
            f"{commit[:11]} metadata only: sha256 {digest(data)} = frozen bytes + schema key"
        )
    if SCHEMA_COMMIT:
        require(
            commits == [SCHEMA_COMMIT, FREEZE_COMMIT],
            f"touched by {[c[:11] for c in commits]}, not only the freeze and "
            f"{SCHEMA_COMMIT[:11]}",
        )
    require(digest(current) in (FREEZE_SHA256, SCHEMA_SHA256), "unpinned record bytes")
    print(f"frozen  sha256 {FREEZE_SHA256} ({FREEZE_COMMIT[:11]})")
    print(
        f"current sha256 {digest(current)} "
        f"({'frozen bytes' if current == frozen else 'frozen bytes + schema key'})"
    )
    print(
        "check passed: the record is the frozen forecast; the only change is the schema key"
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--add-schema", action="store_true")
    args = parser.parse_args()
    try:
        if args.add_schema:
            target = POLY / PATH
            data = add_schema(target.read_bytes())
            require(digest(data) == SCHEMA_SHA256, f"new bytes hash to {digest(data)}")
            target.write_bytes(data)
            print(f"wrote {PATH}: sha256 {digest(data)}")
        check()
    except (ValueError, subprocess.CalledProcessError, OSError) as error:
        print(f"p3_record: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
