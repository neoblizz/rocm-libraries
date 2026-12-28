# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Library-free attestation of a zero-shot job: the session's in-process audit, recorded in the
job, and an external ``strace`` review bound to the job's freeze.

The audit hook sees what Python opens; native code is visible only to an outside trace of the
whole server (``strace -f -y -e trace=%file,%process,chdir,fchdir -o TRACE``). ``session``
records the server's pid and whether it ran under a tracer. ``attest`` reviews that trace with
the job's recorded deny roots and writes ``evaluation/external-audit.json`` and a gzip copy of
the trace beside it (both outside the frozen set). It refuses a job whose session was not traced
and a trace that is not of this job: the trace must show the recorded server process, a process
writing the job record, and each library's worker (a descendant of the server) writing its
record and exiting. A line that cannot be read or a path that cannot be resolved makes the
review ``inconclusive``: it never counts as clean.

``load`` takes nothing in the stored record on trust: it reviews the kept trace against the
frozen job again and accepts the record only if that gives the same record.

Usage: ``python -m kintsugi.advisor.zeroshot.attest TRACE --job DIR [--initial-cwd DIR]``.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import zlib
from pathlib import Path

SCHEMA = "kintsugi.external-audit/2"
OUTPUT = Path("evaluation") / "external-audit.json"
TRACE = Path("evaluation") / "external-audit.trace.gz"  # the reviewed trace, kept for ``load``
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

    def descends(pid):
        seen = set()
        while pid is not None and pid not in seen:
            if pid == server:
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
    return problems


def _read(path):
    """The bytes of a trace file; a ``.gz`` one (the copy kept in a job) is decompressed."""
    with (gzip.open if Path(path).suffix == ".gz" else open)(path, "rb") as handle:
        return handle.read()


def _review(root, data, initial_cwd):
    """The audit record of the trace ``data`` for the frozen job in ``root``, from the trace and
    the job's frozen evidence alone. AttestError if the job is not frozen, was not traced,
    records no deny roots, or the trace is not of this job."""
    from . import freeze
    from .guard import LibraryFree, audit_trace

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
    # The trace names the directory the job was built in, wherever the job is now.
    built = Path(job["out_dir"]) if isinstance(job.get("out_dir"), str) else root
    job_record = str(built / freeze.JOB)
    lines = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8", errors="replace").readlines()
    # What every worker could read (its own job, the pattern table) is not a violation.
    shared = set.intersection(*allowed) if allowed else set()
    review = audit_trace(
        lines,
        LibraryFree.recorded(roots, [str(built), *sorted(shared)]),
        initial_cwd=initial_cwd,
        watch=[job_record, *(str(built / item["record"]) for item in check["published"])],
    )
    unbound = _binding(review, recorded, check["published"], audits, built, job_record)
    if unbound:
        raise AttestError("the trace is not of this job: " + "; ".join(unbound[:8]))
    return {
        "schema": SCHEMA,
        "freeze_digest": check["digest"],
        "trace_sha256": hashlib.sha256(data).hexdigest(),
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


def attest(trace, job_dir, initial_cwd=None):
    """Review an strace of the server against the frozen job's deny roots; write
    ``evaluation/external-audit.json`` bound to the freeze and keep the reviewed bytes beside
    it, where ``load`` reviews them again. AttestError as ``_review`` raises it."""
    root = Path(job_dir).resolve()
    data = _read(trace)
    # Absolute, so that a later review does not depend on where it runs.
    document = _review(root, data, os.path.abspath(initial_cwd) if initial_cwd else None)
    out, kept = root / OUTPUT, root / TRACE
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = kept.with_name(kept.name + ".partial")
    try:
        with gzip.open(partial, "wb", compresslevel=6) as handle:
            handle.write(data)
        os.replace(partial, kept)
    finally:
        partial.unlink(missing_ok=True)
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
    start = document.get("initial_cwd")
    if start is not None and not (isinstance(start, str) and os.path.isabs(start)):
        return "the initial working directory is not an absolute path"
    expected = (
        "violations"
        if counts["violations"]
        else "inconclusive" if counts["unresolved"] or counts["unparsed"] else "clean"
    )
    if document["status"] != expected:
        return f"status {document['status']} contradicts its counts"
    return None


def _unreconciled(root, document):
    """Why a stored audit record is not the one a new review of the kept trace against the
    frozen job gives (None: it is). The job's tracer, server pid, workers and deny roots come
    from the frozen records; the status, counts and listed lines from the trace."""
    try:
        derived = _review(root, _read(root / TRACE), document.get("initial_cwd"))
        derived = json.loads(json.dumps(derived))
    except AttestError as error:
        return str(error)
    except (OSError, ValueError, EOFError, zlib.error) as error:
        return f"the kept trace cannot be reviewed: {type(error).__name__}: {error}"
    differing = sorted(
        name for name in derived.keys() | document.keys() if derived.get(name) != document.get(name)
    )
    if differing:
        return f"{', '.join(differing)}: not what the kept trace and the frozen job give"
    return None


def load(job_dir, digest):
    """The job's external audit if it is well-formed, bound to ``digest`` and what its kept
    trace and the frozen job give when reviewed again; else a status (``unavailable`` or
    ``refused``) saying why not."""
    root = Path(job_dir).resolve()
    path = root / OUTPUT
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
    if not (root / TRACE).is_file():
        return {
            "status": "unavailable",
            "reason": f"the reviewed trace is not kept in the job ({TRACE}): attest it again",
        }
    problem = _unreconciled(root, document)
    if problem:
        return {"status": "refused", "reason": f"the external audit does not hold: {problem}"}
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.attest",
        description="Review an strace -f log of a library-free server against a frozen job's "
        "deny roots and keep a gzip copy of it in the job. Exit 0 if clean, 1 on violations or "
        "an inconclusive trace, 2 if refused.",
    )
    parser.add_argument("trace", help="the strace -o file, as written or gzip (.gz)")
    parser.add_argument("--job", required=True, help="the frozen job directory")
    parser.add_argument("--initial-cwd", help="the traced server's starting directory")
    args = parser.parse_args(argv)
    try:
        document = attest(args.trace, args.job, args.initial_cwd)
    except (AttestError, OSError, ValueError, EOFError, zlib.error) as error:
        print(f"attest: {error}", file=sys.stderr)
        return 2
    print(f"{document['status']}: {document['counts']}")
    return 0 if document["status"] == "clean" else 1


if __name__ == "__main__":
    sys.exit(main())
