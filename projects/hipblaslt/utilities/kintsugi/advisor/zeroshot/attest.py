# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Library-free attestation of a zero-shot job: the session's in-process audit, recorded in the
job, and an external ``strace`` review bound to the job's freeze.

The audit hook sees what Python opens; native code is visible only to an outside trace of the
whole server (``strace -f -e trace=%file,chdir,fchdir,process``). ``session`` records whether
the server ran under a tracer; ``attest`` reviews that trace with the job's recorded deny roots
and writes ``evaluation/external-audit.json`` (outside the frozen set). An unresolvable path
makes the review ``inconclusive``: it never counts as clean.

Usage: ``python -m kintsugi.advisor.zeroshot.attest TRACE --job DIR [--initial-cwd DIR]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA = "kintsugi.external-audit/1"
OUTPUT = Path("evaluation") / "external-audit.json"


def tracer(status_path="/proc/self/status"):
    """``{"traced", "pid", "comm"}`` of this process's tracer (TracerPid), or unavailable."""
    try:
        fields = dict(
            line.split(":", 1) for line in Path(status_path).read_text().splitlines() if ":" in line
        )
        pid = int(fields["TracerPid"].strip())
    except (OSError, KeyError, ValueError) as error:
        return {"status": "unavailable", "reason": f"{type(error).__name__}: {error}"}
    comm = None
    if pid:
        try:
            comm = Path(f"/proc/{pid}/comm").read_text().strip()
        except OSError:
            comm = None
    return {"status": "ok", "traced": bool(pid), "pid": pid or None, "comm": comm}


def session(guard, audit_file=None, status_path="/proc/self/status"):
    """The session's library-free record at job end. Without a session guard, says so."""
    from .provenance import DEVICE_MASKS

    traced = tracer(status_path)
    record = {
        "device_masks": {name: os.environ.get(name) for name in DEVICE_MASKS},
        "tracer": traced,
        "external_trace": {
            "status": "pending" if traced.get("traced") else "not traced",
            "detail": (
                "review the trace with python -m kintsugi.advisor.zeroshot.attest"
                if traced.get("traced")
                else "native file access is unobserved; only the Python audit hook applies"
            ),
        },
    }
    if guard is None:
        return dict(record, status="no session guard", violations=None)
    return dict(
        record,
        status="guarded",
        audit_file=str(audit_file) if audit_file else None,
        violations=len(guard.violations),
        deny_roots=list(guard.denied),
    )


def deny_roots(root, job):
    """Every root denied to the job's synthesis: the session's and each worker audit's."""
    roots = set(((job.get("library_free") or {}).get("session") or {}).get("deny_roots") or [])
    for path in sorted((Path(root) / "audit").glob("*.json")):
        try:
            roots.update(json.loads(path.read_text()).get("denied_roots") or [])
        except (OSError, ValueError):
            continue
    return sorted(roots)


def attest(trace, job_dir, initial_cwd=None):
    """Review an strace of the server against the frozen job's deny roots; write
    ``evaluation/external-audit.json`` bound to the freeze. AttestError if not frozen."""
    from . import freeze
    from .guard import LibraryFree, audit_trace

    root = Path(job_dir).resolve()
    check = freeze.verify(root)
    if check["status"] != "verified":
        raise AttestError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    job = json.loads((root / freeze.JOB).read_text())
    roots = deny_roots(root, job)
    if not roots:
        raise AttestError("the job records no deny roots to check the trace against")
    data = Path(trace).read_bytes()
    review = audit_trace(
        data.decode(errors="replace").splitlines(),
        LibraryFree(denied_roots=roots),
        initial_cwd=initial_cwd,
    )
    document = {
        "schema": SCHEMA,
        "freeze_digest": check["digest"],
        "trace_sha256": hashlib.sha256(data).hexdigest(),
        "initial_cwd": initial_cwd,
        "deny_roots": roots,
        "status": review["status"],
        "lines": review["lines"],
        "violations": review["violations"][:200],
        "unresolved": review["unresolved"][:200],
        "counts": {k: len(review[k]) for k in ("violations", "metadata", "unresolved")},
        "limits": "covers what the trace saw: start it with the server (strace -f) and keep "
        "every process; it is not a sandbox",
    }
    out = root / OUTPUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1) + "\n")
    return document


def load(job_dir, digest):
    """The job's external audit if it is bound to ``digest``, else a status saying why not."""
    path = Path(job_dir) / OUTPUT
    if not path.exists():
        return {"status": "unavailable", "reason": "no external audit (attest the server's trace)"}
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        return {"status": "unavailable", "reason": f"unreadable external audit: {error}"}
    if document.get("freeze_digest") != digest:
        return {"status": "refused", "reason": "the external audit belongs to another freeze"}
    return document


class AttestError(RuntimeError):
    """A trace that cannot be attested for the job."""


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.attest",
        description="Review an strace -f log of a library-free server against a frozen job's "
        "deny roots. Exit 0 if clean, 1 on violations or an inconclusive trace, 2 if refused.",
    )
    parser.add_argument("trace")
    parser.add_argument("--job", required=True, help="the frozen job directory")
    parser.add_argument("--initial-cwd", help="the traced server's starting directory")
    args = parser.parse_args(argv)
    try:
        document = attest(args.trace, args.job, args.initial_cwd)
    except (AttestError, OSError, ValueError) as error:
        print(f"attest: {error}", file=sys.stderr)
        return 2
    print(f"{document['status']}: {document['counts']}")
    return 0 if document["status"] == "clean" else 1


if __name__ == "__main__":
    sys.exit(main())
