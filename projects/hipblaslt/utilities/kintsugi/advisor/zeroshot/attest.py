# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Library-free attestation of a zero-shot job: the session's in-process audit, recorded in the
job, and an external ``strace`` review bound to the job's freeze.

The audit hook sees what Python opens; native code is visible only to an outside trace of the
whole server (``strace -f -y -e trace=%file,%process,chdir,fchdir -o TRACE``). ``session``
records the server's pid and whether it ran under a tracer. ``attest`` reviews that trace with
the job's recorded deny roots and writes ``evaluation/external-audit.json`` (outside the frozen
set). It refuses a job whose session was not traced and a trace that is not of this job: the
trace must show the recorded server process, a process writing the job record, and each
library's worker (a descendant of the server) writing its record and exiting. A line that cannot
be read or a path that cannot be resolved makes the review ``inconclusive``: it never counts as
clean.

Usage: ``python -m kintsugi.advisor.zeroshot.attest TRACE --job DIR [--initial-cwd DIR]``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SCHEMA = "kintsugi.external-audit/2"
OUTPUT = Path("evaluation") / "external-audit.json"
STATUSES = ("clean", "violations", "inconclusive")
COUNTS = ("violations", "metadata", "unresolved", "unparsed")


class AttestError(RuntimeError):
    """A trace that cannot be attested for the job."""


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
    """The session's library-free record at job end: ``guarded`` only while ``guard`` is the
    one checking this process; otherwise the status says what is missing."""
    from . import guard as guard_module
    from .provenance import DEVICE_MASKS

    traced = tracer(status_path)
    record = {
        "pid": os.getpid(),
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
    if guard_module.active() is not guard:
        return dict(record, status="session guard not active", violations=None)
    return dict(
        record,
        status="guarded",
        audit_file=str(audit_file) if audit_file else None,
        violations=len(guard.violations),
        deny_roots=list(guard.denied),
        allowed_roots=list(guard.allowed),
    )


def _audits(root):
    """``{file name: audit}`` of every worker audit of the job that can be read."""
    found = {}
    for path in sorted((Path(root) / "audit").glob("*.json")):
        try:
            document = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(document, dict):
            found[path.name] = document
    return found


def deny_roots(root, job):
    """Every root denied to the job's synthesis: the session's and each worker audit's."""
    roots = set(((job.get("library_free") or {}).get("session") or {}).get("deny_roots") or [])
    for audit in _audits(root).values():
        roots.update(audit.get("denied_roots") or [])
    return sorted(root for root in roots if isinstance(root, str) and root)


def denied_to_synthesis(path, root, job):
    """``(proven, detail)``: whether the session's guard and every worker's guard, as recorded,
    refused ``path``. An allowed root inside a denied one wins, as it did while they ran."""
    from .guard import LibraryFree

    recorded = (job.get("library_free") or {}).get("session") or {}
    if recorded.get("status") != "guarded":
        return False, "the job records no session guard"
    audits = _audits(root)
    if not audits:
        return False, "the job has no worker audit"
    guards = [("the session", recorded.get("deny_roots"), recorded.get("allowed_roots"))]
    guards += [
        (f"the worker of {name}", audit.get("denied_roots"), audit.get("allowed_roots"))
        for name, audit in audits.items()
    ]
    for owner, denied, allowed in guards:
        if LibraryFree.recorded(denied, allowed or ()).reason(str(path)) is None:
            return False, f"{owner} was allowed to read it"
    return True, f"refused by the session guard and all {len(audits)} worker guards"


def _binding(review, recorded, published, audits, root, job_record):
    """Why the reviewed trace is not a trace of this job (empty: it is). ``published`` are the
    freeze's libraries; each worker pid comes from its frozen audit."""
    processes, watched = review["processes"], review["watched"]
    server = recorded.get("pid")
    problems = []
    if type(server) is not int or server not in processes:
        problems.append(f"the server process (pid {server}) is not in the trace")
    if not watched.get(job_record):
        problems.append("no traced process wrote the job record")

    def descends(pid, ancestor=server):
        seen = set()
        while pid is not None and pid not in seen:
            if pid == ancestor:
                return True
            seen.add(pid)
            pid = (processes.get(pid) or {}).get("parent")
        return False

    for item in published:
        name = f"{item['type']} {item['layout']}"
        pid = (audits.get(Path(item["audit"]).name) or {}).get("pid")
        if type(pid) is not int or pid not in processes:
            problems.append(f"the worker of {name} (pid {pid}) is not in the trace")
        elif pid not in watched.get(str(root / item["record"]), ()):
            problems.append(f"the worker of {name} (pid {pid}) is not seen writing its record")
        elif not descends(pid):
            problems.append(f"the worker of {name} (pid {pid}) does not descend from the server")
        elif pid != server and not processes[pid].get("exited"):
            problems.append(f"the trace ends before the worker of {name} (pid {pid}) exits")
        # The helpers the worker's frozen record lists: native file access in one of them is
        # seen only if the trace followed it from the worker to its exit.
        for helper in _helpers(root / item["record"]):
            file = Path(str((helper.get("audit") or {}).get("file"))).name
            child = (audits.get(file) or {}).get("pid")
            who = f"helper {helper.get('helper')} of {name} (pid {child})"
            if type(child) is not int or child not in processes:
                problems.append(f"{who} is not in the trace")
            elif child not in watched.get(str(root / "audit" / file), ()):
                problems.append(f"{who} is not seen writing its audit")
            elif not descends(child, pid):
                problems.append(f"{who} does not descend from its library's worker")
            elif not processes[child].get("exited"):
                problems.append(f"the trace ends before {who} exits")
    return problems


def _helpers(record):
    """The helper processes a worker record lists in its ``library_free_audit``."""
    try:
        audit = json.loads(Path(record).read_text()).get("library_free_audit") or {}
    except (OSError, ValueError, AttributeError):
        return []
    return [row for row in audit.get("helpers") or [] if isinstance(row, dict)]


def attest(trace, job_dir, initial_cwd=None):
    """Review an strace of the server against the frozen job's deny roots; write
    ``evaluation/external-audit.json`` bound to the freeze. AttestError if the job is not
    frozen, was not traced, records no deny roots, or the trace is not of this job."""
    from . import freeze
    from .guard import LibraryFree, audit_trace
    from .provenance import sha256_file

    root = Path(job_dir).resolve()
    check = freeze.verify(root)
    if check["status"] != "verified":
        raise AttestError(f"the job's freeze is {check['status']}: {check.get('detail', '')}")
    job = json.loads((root / freeze.JOB).read_text())
    recorded = (job.get("library_free") or {}).get("session") or {}
    if (recorded.get("tracer") or {}).get("traced") is not True:
        raise AttestError(
            "the job's session did not run under a tracer: there is no trace of this job"
        )
    roots = deny_roots(root, job)
    if not roots:
        raise AttestError("the job records no deny roots to check the trace against")
    audits = _audits(root)
    allowed = [set(audit.get("allowed_roots") or []) for audit in audits.values()]
    job_record = str(root / freeze.JOB)
    digest = sha256_file(trace)
    with open(trace, errors="replace") as handle:
        lines = handle.readlines()
    # What every worker could read (its own job, the pattern table) is not a violation.
    shared = set.intersection(*allowed) if allowed else set()
    review = audit_trace(
        lines,
        LibraryFree.recorded(roots, [str(root), *sorted(shared)]),
        initial_cwd=initial_cwd,
        watch=[
            job_record,
            *(str(root / item["record"]) for item in check["published"]),
            *(str(root / "audit" / name) for name in audits),
        ],
    )
    unbound = _binding(review, recorded, check["published"], audits, root, job_record)
    if unbound:
        raise AttestError("the trace is not of this job: " + "; ".join(unbound[:8]))
    document = {
        "schema": SCHEMA,
        "freeze_digest": check["digest"],
        "trace_sha256": digest,
        "initial_cwd": initial_cwd,
        "deny_roots": roots,
        "status": review["status"],
        "lines": review["lines"],
        "events": review["events"],
        "binding": {
            "server_pid": recorded.get("pid"),
            "tracer": recorded.get("tracer"),
            "processes": len(review["processes"]),
            "workers": len(check["published"]),
        },
        "violations": review["violations"][:200],
        "unresolved": review["unresolved"][:200],
        "unparsed": review["unparsed"][:200],
        "counts": {name: len(review[name]) for name in COUNTS},
        "limits": "covers what the trace saw: start it with the server (strace -f) and keep "
        "every process; it is not a sandbox",
    }
    out = root / OUTPUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1) + "\n")
    return document


def _malformed(document):
    """Why a stored audit record is not one ``attest`` writes (None: well-formed)."""
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        return f"not a {SCHEMA} record"
    counts = document.get("counts")
    if document.get("status") not in STATUSES or not isinstance(counts, dict):
        return "no status or counts"
    if any(type(counts.get(name)) is not int or counts[name] < 0 for name in COUNTS):
        return "counts are missing"
    digest = document.get("trace_sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        return "no trace digest"
    if any(
        type(document.get(name)) is not int or document[name] <= 0 for name in ("lines", "events")
    ):
        return "no reviewed trace events"
    if type((document.get("binding") or {}).get("server_pid")) is not int:
        return "not bound to the job's server process"
    expected = (
        "violations"
        if counts["violations"]
        else "inconclusive" if counts["unresolved"] or counts["unparsed"] else "clean"
    )
    if document["status"] != expected:
        return f"status {document['status']} contradicts its counts"
    return None


def load(job_dir, digest):
    """The job's external audit if it is well-formed and bound to ``digest``, else a status
    (``unavailable`` or ``refused``) saying why not."""
    path = Path(job_dir) / OUTPUT
    if not path.exists():
        return {"status": "unavailable", "reason": "no external audit (attest the server's trace)"}
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        return {"status": "unavailable", "reason": f"unreadable external audit: {error}"}
    problem = _malformed(document)
    if problem:
        return {"status": "unavailable", "reason": f"malformed external audit: {problem}"}
    if document.get("freeze_digest") != digest:
        return {"status": "refused", "reason": "the external audit belongs to another freeze"}
    return document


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
