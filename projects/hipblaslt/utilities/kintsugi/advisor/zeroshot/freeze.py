# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Freeze a zero-shot job as its last step, and verify a freeze later.

``freeze`` first reconciles every published library with what its worker validated: the bytes
on disk have the sha256 the loader accepted, the worker record and its audit exist, and the
record's kernel list is the file's. It then writes ``libraries.sha256`` (each published logic
file), ``freeze.json`` (the list digest, the sha256 of the job record, the per-library records
and audits, the gate's form rows, the published libraries with their solution UIDs,
provenance, verdict, gate, time)
and ``FROZEN`` (the sha256 of ``freeze.json``), and makes the frozen files and the library
directories read-only in place. Read-only modes are a convenience: the owner can undo them, so
``verify`` recomputes every hash and reports the first mismatch. The job root stays writable
for ``evaluation/``, which is outside the frozen set.
"""

from __future__ import annotations

import argparse
import datetime
import json
import stat
import sys
from pathlib import Path

from . import helpers
from .provenance import sha256_file as _sha

SCHEMA = "kintsugi.zero-shot-freeze/1"
LIST, RECORD, MARK = "libraries.sha256", "freeze.json", "FROZEN"
JOB = "zero-shot-job.json"
UNFROZEN = ("evaluation", "withdrawn-audit")  # evaluation outputs; quarantined, unpublished files
FORMS = "coverage-forms.json"  # the probed form rows the job's gate was computed from
LOGIC = (".yaml", ".yml")


class FreezeError(RuntimeError):
    """A job that cannot be frozen, or a freeze that does not verify."""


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
    """Per-library records, worker audits and the gate's form rows: ``{relative path: sha256}``."""
    paths = [*root.glob("*/record_*.json"), *root.glob("audit/*.json"), *root.glob(FORMS)]
    return {_relative(p, root): _sha(p) for p in sorted(paths)}


def is_uid(value):
    """Whether ``value`` can be a SolutionUID: TensileLite writes text, older files integers."""
    return (isinstance(value, str) and bool(value)) or type(value) is int


def _solution_uids(path):
    """The SolutionUID of every solution a logic file holds, in file order."""
    import yaml

    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    with open(path, "rb") as handle:
        library = yaml.load(handle, Loader=loader)  # nosec B506 - a safe loader either way
    solutions = library.get("Solutions") if isinstance(library, dict) else None
    if not isinstance(solutions, list):
        raise ValueError("no Solutions list")
    return [item.get("SolutionUID") if isinstance(item, dict) else None for item in solutions]


def _reconcile(root, row):
    """The published library of a job row, checked against the worker's record, its audit and
    the bytes on disk. FreezeError names the first thing that does not agree."""
    from . import mx

    name = row.get("mx") or f"{row.get('type')} {row.get('layout')}"
    path = Path(row["logic_file"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise FreezeError(f"published file {row['logic_file']} is missing or outside {root}")
    tag = mx.tag(row.get("layout"), row.get("mx"))
    record_path = path.parent / f"record_{tag}.json"
    audit_path = root / "audit" / f"{path.parent.name}_{tag}.json"
    try:
        record = json.loads(record_path.read_text())
        audit = json.loads(audit_path.read_text())
        in_file = _solution_uids(path)
    except (OSError, ValueError, TypeError) as error:
        raise FreezeError(f"{name}: unreadable record, audit or logic file: {error}") from None
    sha = _sha(path)
    uids = [kernel.get("solution_uid") for kernel in record.get("kernels") or []]
    checks = (
        (
            record.get("type") == row.get("type")
            and record.get("layout") == row.get("layout")
            and (not row.get("mx") or (record.get("mx") or {}).get("case") == row.get("mx"))
        )
        or "the worker record is of another library",
        Path(str(record.get("logic_file"))).resolve() == path
        or "the worker record names another logic file",
        (record.get("validation") or {}).get("sha256") == sha
        or "the file's bytes are not the ones the worker validated and published",
        (bool(uids) and all(is_uid(uid) for uid in uids) and len(set(uids)) == len(uids))
        or "the worker record lists no kernels, or kernels without distinct solution UIDs",
        len(uids) == record.get("kernel_count") == row.get("kernels")
        or "the kernel counts of the row, the worker record and its kernel list differ",
        sorted(in_file, key=repr) == sorted(uids, key=repr)
        or "the logic file's solutions are not the worker record's kernels",
        (audit.get("library_free") is True and not audit.get("violations"))
        or "the worker's library-free audit is not clean",
        helpers.unaccounted(record.get("library_free_audit") or {}, audit_path) is None
        or "a helper's library-free audit is missing or not clean",
    )
    for problem in checks:
        if problem is not True:
            raise FreezeError(f"{name}: {problem}")
    return {
        "type": row["type"],
        "layout": row["layout"],
        **({"mx": row["mx"]} if row.get("mx") else {}),
        "file": _relative(path, root),
        "sha256": sha,
        "record": _relative(record_path, root),
        "audit": _relative(audit_path, root),
        "solution_uids": uids,
    }


def _writable(path):
    return bool(path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def _read_only(path):
    mode = path.stat().st_mode
    path.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def freeze(out_dir, result):
    """Freeze the job in ``out_dir``; return ``{status, digest, list_digest, ...}``.

    Raises FreezeError, freezing nothing, if the job is already frozen, has no job record, a
    published file is outside the job, missing or not what its worker validated and recorded
    (``_reconcile``), two rows publish one file, a logic file is not a published library, or
    the gate's form rows are not the file it recorded.
    """
    root = Path(out_dir).resolve()
    if (root / MARK).exists() or (root / RECORD).exists():
        raise FreezeError(f"{root} is already frozen")
    if not (root / JOB).is_file():
        raise FreezeError(f"{root} has no {JOB}")
    libraries, mx_libraries = (
        [_reconcile(root, row) for row in result.get(name) or [] if row.get("logic_file")]
        for name in ("libraries", "mx_libraries")
    )
    every = libraries + mx_libraries
    published = {item["file"]: root / item["file"] for item in every}
    if len(published) != len(every):
        raise FreezeError("two libraries of the job publish the same logic file")
    unlisted = sorted(set(_logic_files(root)) - set(published))
    if unlisted:
        raise FreezeError(f"logic files that are not published libraries: {', '.join(unlisted)}")
    lines = "".join(
        f"{item['sha256']}  {item['file']}\n"
        for item in sorted(every, key=lambda item: item["file"])
    )
    gate = result.get("coverage") or {}
    forms = gate.get("variants") or {}
    if forms.get("rows_file") and (
        forms["rows_file"] != FORMS
        or not (root / FORMS).is_file()
        or _sha(root / FORMS) != forms.get("rows_sha256")
    ):
        raise FreezeError(f"{forms['rows_file']} is not the form rows the gate recorded")
    (root / LIST).write_text(lines)
    list_digest = _sha(root / LIST)
    document = {
        "schema": SCHEMA,
        "list_digest": list_digest,
        "libraries": len(published),
        "job_record": {"file": JOB, "sha256": _sha(root / JOB)},
        "records": _records(root),
        "published": libraries,
        # MX libraries apart: the evaluation tools read ``published`` by (type, layout).
        "mx_published": mx_libraries,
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
        published, mx_published = document["published"], document.get("mx_published") or []
        if {item["file"]: item["sha256"] for item in published + mx_published} != listed:
            return mismatch("the published libraries are not the frozen list")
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
        "published": published,
        "mx_published": mx_published,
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
