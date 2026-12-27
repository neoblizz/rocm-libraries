# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Freeze a zero-shot job as its last step, and verify a freeze later.

``freeze`` writes ``libraries.sha256`` (each published logic file), ``freeze.json`` (the list
digest, the sha256 of the job record, the per-library records and audits, provenance, verdict,
gate, time) and ``FROZEN`` (the sha256 of ``freeze.json``), then makes the frozen files and the
library directories read-only in place. Read-only modes are a convenience: the owner can undo
them, so ``verify`` recomputes every hash and reports the first mismatch. The job root stays
writable for ``evaluation/``, which is outside the frozen set.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import stat
import sys
from pathlib import Path

SCHEMA = "kintsugi.zero-shot-freeze/1"
LIST, RECORD, MARK = "libraries.sha256", "freeze.json", "FROZEN"
JOB = "zero-shot-job.json"
UNFROZEN = ("evaluation", "withdrawn-audit")  # evaluation outputs; quarantined, unpublished files
LOGIC = (".yaml", ".yml")


class FreezeError(RuntimeError):
    """A job that cannot be frozen, or a freeze that does not verify."""


def _sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _relative(path, root):
    return Path(path).resolve().relative_to(root).as_posix()


def _logic_files(root):
    """Every logic YAML under ``root`` outside the unfrozen directories, relative and sorted."""
    found = []
    for path in root.rglob("*"):
        parts = path.relative_to(root).parts
        if parts[0] in UNFROZEN or parts[0].startswith(".staging-"):
            continue
        if path.suffix in LOGIC and path.is_file():
            found.append(path.relative_to(root).as_posix())
    return sorted(found)


def _records(root):
    """Per-library records and worker audits: ``{relative path: sha256}``."""
    paths = [*root.glob("*/record_*.json"), *root.glob("audit/*.json")]
    return {_relative(p, root): _sha(p) for p in sorted(paths)}


def _writable(path):
    return bool(path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def _read_only(path):
    mode = path.stat().st_mode
    path.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def freeze(out_dir, result):
    """Freeze the job in ``out_dir``; return ``{status, digest, list_digest, ...}``.

    Raises FreezeError, freezing nothing, if the job is already frozen, has no job record, a
    published file is outside the job or missing, or a logic file is not a published library.
    """
    root = Path(out_dir).resolve()
    if (root / MARK).exists() or (root / RECORD).exists():
        raise FreezeError(f"{root} is already frozen")
    if not (root / JOB).is_file():
        raise FreezeError(f"{root} has no {JOB}")
    published = {}
    for row in result.get("libraries") or []:
        logic = row.get("logic_file")
        if not logic:
            continue
        path = Path(logic).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise FreezeError(f"published file {logic} is missing or outside {root}")
        published[_relative(path, root)] = path
    unlisted = sorted(set(_logic_files(root)) - set(published))
    if unlisted:
        raise FreezeError(f"logic files that are not published libraries: {', '.join(unlisted)}")
    lines = "".join(f"{_sha(published[name])}  {name}\n" for name in sorted(published))
    (root / LIST).write_text(lines)
    list_digest = _sha(root / LIST)
    gate = result.get("coverage") or {}
    document = {
        "schema": SCHEMA,
        "list_digest": list_digest,
        "libraries": len(published),
        "job_record": {"file": JOB, "sha256": _sha(root / JOB)},
        "records": _records(root),
        "arch": result.get("arch"),
        "scope": result.get("scope"),
        "provenance": result.get("provenance"),
        "verdict": result.get("verdict"),
        "gate": {"passes": gate.get("passes"), "reasons": gate.get("reasons")},
        "frozen_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    (root / RECORD).write_text(json.dumps(document, indent=1, sort_keys=True, default=str) + "\n")
    digest = _sha(root / RECORD)
    (root / MARK).write_text(digest + "\n")
    frozen = [root / name for name in (LIST, RECORD, MARK, JOB)]
    frozen += [published[name] for name in published]
    frozen += [root / name for name in document["records"]]
    for path in frozen:
        _read_only(path)
    for directory in sorted({path.parent for path in frozen} - {root}):
        _read_only(directory)
    return {
        "status": "frozen",
        "digest": digest,
        "list_digest": list_digest,
        "libraries": len(published),
        "dir": str(root),
    }


def verify(out_dir):
    """``{status: verified | not frozen | mismatch, ...}``: every hash recomputed."""
    root = Path(out_dir).resolve()
    if not (root / MARK).is_file():
        return {"status": "not frozen", "dir": str(root), "detail": f"no {MARK} in {root}"}

    def mismatch(detail):
        return {"status": "mismatch", "dir": str(root), "detail": detail}

    try:
        digest = (root / MARK).read_text().strip()
        if not (root / RECORD).is_file() or _sha(root / RECORD) != digest:
            return mismatch(f"{RECORD} does not match {MARK}")
        document = json.loads((root / RECORD).read_text())
        if document.get("schema") != SCHEMA:
            return mismatch(f"unknown freeze schema {document.get('schema')!r}")
        if _sha(root / LIST) != document["list_digest"]:
            return mismatch(f"{LIST} does not match its recorded digest")
        listed = {}
        for line in (root / LIST).read_text().splitlines():
            sha, name = line.split("  ", 1)
            listed[name] = sha
        for name, sha in sorted(listed.items()):
            path = root / name
            if not path.is_file():
                return mismatch(f"{name}: missing")
            if _sha(path) != sha:
                return mismatch(f"{name}: content changed")
        added = sorted(set(_logic_files(root)) - set(listed))
        if added:
            return mismatch(f"{added[0]}: not in the frozen list")
        job = document["job_record"]
        if _sha(root / job["file"]) != job["sha256"]:
            return mismatch(f"{job['file']}: content changed")
        now = _records(root)
        for name, sha in sorted(document["records"].items()):
            if now.get(name) != sha:
                return mismatch(f"{name}: {'missing' if name not in now else 'content changed'}")
        extra = sorted(set(now) - set(document["records"]))
        if extra:
            return mismatch(f"{extra[0]}: not in the frozen records")
    except (OSError, ValueError, KeyError, TypeError) as error:
        return mismatch(f"{type(error).__name__}: {error}")
    writable = [name for name in [*listed, LIST, RECORD, MARK] if _writable(root / name)]
    return {
        "status": "verified",
        "dir": str(root),
        "digest": digest,
        "list_digest": document["list_digest"],
        "libraries": len(listed),
        "arch": document.get("arch"),
        "verdict": document.get("verdict"),
        "read_only": {"checked": "reported only; hashes are what verify", "writable": writable},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.freeze",
        description="Verify a frozen zero-shot job: exit 0 if every hash matches, else 1.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("verify", help="recompute every hash of a frozen job")
    check.add_argument("dir")
    args = parser.parse_args(argv)
    result = verify(args.dir)
    print(json.dumps(result, indent=1))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
