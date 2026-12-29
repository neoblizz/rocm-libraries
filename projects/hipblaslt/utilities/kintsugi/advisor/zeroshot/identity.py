# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Whether two finished zero-shot jobs are the same build.

No two builds of one request give the same bytes: TensileLite's SolutionUIDs hold the time and
random bits, and the records hold times, process ids and CPU counts. ``view`` is what must
agree between two builds whatever their worker, helper, CPU and host counts were: the job
record, every library record, the scope, the gate's form rows, the freeze record and every
published logic file, parsed. Each SolutionUID is replaced by its order of first appearance in
the job's planned library order, so which row names which kernel is compared, and only what
``RUN_DEPENDENT`` lists is normalized: counters, stage names, provenance and everything else
stay. ``digest`` is the sha256 of a view and ``compare`` names what differs between two jobs.

A job is viewed only if its freeze verifies, from the bytes that check hashed, and only if
every library has one record, a sealed clean audit and the SolutionUIDs of its logic file.
The audits' contents, ``evaluation/``, ``withdrawn-audit/`` and ``shards/`` are not part of a
view. Nothing is written.

Usage: ``python -m kintsugi.advisor.zeroshot.identity JOB_A [JOB_B] [--json]``. With two jobs:
exit 0 if they are identical, 1 if they differ; with one, its digest. Exit 2 for a job that
cannot be viewed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

from . import freeze, helpers

# The documents of a view, by the name each has in the job.
JOB, FROZEN, SCOPE, FORMS = freeze.JOB, freeze.RECORD, "scope.json", freeze.FORMS
LIBRARY, LOGIC = "*/record_*.json", "*.yaml"
ANY = "*"  # in a key path: any key or index
RUN, ABSENT, HERE = "<run-dependent>", "<absent>", "<job>"
MASKED, DROPPED, ORDINAL = "masked", "dropped", "order of first appearance"
TIMELESS, UNBESIDE, UNHELPED = "time prefix removed", "siblings removed", "helper rows removed"
BESIDE, LISTED = "relative to the job", "masked where the roots are listed"
ROOTED = "job path replaced"
LIMIT = 50  # differences ``compare`` lists


class Rule(NamedTuple):
    """One thing a view normalizes: the documents it is in, its key path there (``ANY``, or a
    tuple of keys for any of them), how, and why two builds of one request may differ in it."""

    where: tuple
    path: tuple
    how: str
    reason: str


_BUILT = (JOB, LIBRARY)
_PUBLISHED = ("published", "mx_published")
_MEASURED = (
    "wall_s",
    "cpu_s",
    "thread_cpu_s",
    "children_cpu_s",
    "peak_rss_mb",
    "children_peak_rss_mb",
    "processes_started",
)
_HASHES = ("sha256", "record_sha256", "audit_sha256")

RUN_DEPENDENT = (
    # Times, memory and processes. Stage names, their order, facts and counters stay.
    Rule(_BUILT, ("timing", "stages", ANY, _MEASURED), MASKED, "what a stage took"),
    Rule(_BUILT, ("timing", "total", _MEASURED), MASKED, "what the whole run took"),
    Rule(_BUILT, ("timing", "stages", ANY, "workers"), MASKED, "processes a stage may run at once"),
    Rule(_BUILT, ("timing", "cpus"), MASKED, "CPUs of the machine and of the process"),
    Rule((JOB,), ("timing", "discovery"), MASKED, "what discovery cost, here or in a cache"),
    Rule(_BUILT, ("elapsed_s",), MASKED, "wall time"),
    Rule(
        (JOB,), (("libraries", "mx_libraries"), ANY, "elapsed_s"), MASKED, "a library's wall time"
    ),
    Rule((LIBRARY,), ("log", ANY), TIMELESS, "a progress line starts with its time"),
    Rule((LIBRARY,), ("build_check", "tail"), MASKED, "output lines with a timed progress bar"),
    Rule((JOB,), ("workers",), MASKED, "library processes the build ran at once"),
    Rule((JOB,), ("cpu_budget",), MASKED, "the CPU slots the build was given"),
    Rule((JOB,), ("shards",), DROPPED, "hosts and attempts of a multi-host build"),
    # The session and the workers as processes.
    Rule((JOB,), ("library_free", "session", "pid"), MASKED, "the session's process id"),
    Rule((JOB,), ("library_free", "session", "tracer", "pid"), MASKED, "its tracer's process id"),
    Rule(
        (JOB,),
        ("library_free", "session", "deny_roots"),
        UNBESIDE,
        "every directory beside the job is denied: which ones stood there is the run's layout",
    ),
    Rule(
        (JOB,),
        ("library_free", "session", ("deny_roots", "allowed_roots"), ANY),
        BESIDE,
        "a root of the session's guard at or under the job's parent: where the job stands",
    ),
    Rule(
        (JOB,),
        ("library_free", "session", "audit_file"),
        BESIDE,
        "the session's audit: a server keeps it beside its jobs",
    ),
    Rule(
        (JOB, FROZEN),
        ("provenance", "server", "deny_roots"),
        LISTED,
        "a count that includes the job's neighbours; the session record lists the roots",
    ),
    Rule((JOB, FROZEN), ("provenance", "cwd"), MASKED, "where the session's process started"),
    Rule((LIBRARY,), ("library_free_audit", "pid"), MASKED, "the worker's process id"),
    Rule(
        (LIBRARY,),
        ("library_free_audit", "distinct_paths"),
        MASKED,
        "files the worker opened: they follow its process layout",
    ),
    Rule(
        (LIBRARY,),
        ("library_free_audit",),
        UNHELPED,
        "how many helpers ran is not part of the result; each listed one is checked clean first",
    ),
    # SolutionUIDs, and the hashes of files that hold them.
    Rule((LOGIC,), ("Solutions", ANY, "SolutionUID"), ORDINAL, "the time and random bits"),
    Rule((LIBRARY,), ("kernels", ANY, "solution_uid"), ORDINAL, "a SolutionUID"),
    Rule((FROZEN,), (_PUBLISHED, ANY, "solution_uids", ANY), ORDINAL, "a SolutionUID"),
    Rule((LIBRARY,), ("validation", "sha256"), MASKED, "of the logic file, which holds UIDs"),
    Rule(
        (JOB,),
        ("written",),
        MASKED,
        "sha256 of each record, audit (one per helper too) and logic file: UIDs, times, pids",
    ),
    Rule((FROZEN,), ("records",), MASKED, "the same hashes, as sealed"),
    Rule((FROZEN,), (_PUBLISHED, ANY, _HASHES), MASKED, "of a logic file, its record and audit"),
    Rule((FROZEN,), ("job_record", "sha256"), MASKED, "of the job record, which holds times"),
    Rule((FROZEN,), ("list_digest",), MASKED, "of the list of logic file hashes"),
    Rule((FROZEN,), ("frozen_at",), MASKED, "when the job was frozen"),
    # In any text of any document.
    Rule((ANY,), (), ROOTED, "the job directory's own path"),
)

_FINAL = (MASKED, DROPPED, ORDINAL, LISTED)  # nothing under these is walked
_GONE = object()
_STAMP = re.compile(r"\s*\d+(?:\.\d+)?s ")  # "    12.3s " before a worker's progress message
_PLAIN = re.compile(r"[A-Za-z_][\w-]*\Z")


def _indexed():
    """``{(document, first key): rules}`` for the rules that have a key path."""
    index = {}
    for rule in RUN_DEPENDENT:
        heads = rule.path[:1]
        for head in heads[0] if heads and isinstance(heads[0], tuple) else heads:
            for where in rule.where:
                index.setdefault((where, head), []).append(rule)
    return index


_RULES = _indexed()


def _rule(kind, path):
    for rule in _RULES.get((kind, path[0]), ()):
        if len(rule.path) == len(path) and all(
            want == ANY or (have in want if isinstance(want, tuple) else have == want)
            for have, want in zip(path, rule.path)
        ):
            return rule
    return None


def normalized():
    """``RUN_DEPENDENT`` as JSON rows: ``{"in", "path", "how", "reason"}``."""

    def text(part):
        return "|".join(part) if isinstance(part, tuple) else part

    return [
        {
            "in": list(rule.where),
            "path": ".".join(text(part) for part in rule.path) or "(any text)",
            "how": rule.how,
            "reason": rule.reason,
        }
        for rule in RUN_DEPENDENT
    ]


class _Job:
    """What normalizing a job's documents needs: its directory as the records name it, and
    its SolutionUIDs in their order of first appearance."""

    def __init__(self, given, job, sealed):
        # As recorded by the build, as given here and as resolved here: a job may be read
        # through a symbolic link, or after it was moved.
        roots = {os.path.abspath(given), os.path.realpath(given)}
        if isinstance(job.get("out_dir"), str) and job["out_dir"]:
            roots.add(job["out_dir"])
        self.root = Path(os.path.realpath(given))
        self.sealed = sealed  # {name: bytes} as the freeze check hashed them
        self.parents = sorted({os.path.dirname(root) for root in roots}, key=len, reverse=True)
        longest = sorted(roots, key=len, reverse=True)
        self._roots = re.compile("(?:" + "|".join(map(re.escape, longest)) + r")(?![\w-])")
        session = (job.get("library_free") or {}).get("session") or {}
        self.lists_roots = isinstance(session.get("deny_roots"), list)
        self.order = {}
        self.name = None  # the document being normalized

    def rooted(self, text):
        return self._roots.sub(HERE, text)

    def add(self, uid, name):
        if not freeze.is_uid(uid):
            raise ValueError(f"{name}: {uid!r} is not a SolutionUID")
        self.order.setdefault((type(uid).__name__, uid), len(self.order))

    def ordinal(self, uid):
        if uid is None:
            return None
        try:
            return f"uid {self.order[type(uid).__name__, uid]}"
        except (KeyError, TypeError):
            raise ValueError(
                f"{self.name}: SolutionUID {uid!r} is in no logic file or record of the job"
            ) from None

    def timeless(self, line):
        found = _STAMP.match(line) if isinstance(line, str) else None
        return line[found.end() :] if found else line

    def unbeside(self, roots):
        if not isinstance(roots, list):
            return roots
        return [
            root
            for root in roots
            if not (isinstance(root, str) and os.path.dirname(root) in self.parents)
        ]

    def beside(self, path):
        """A path at or under the job's parent directory, outside the job, from the job."""
        if isinstance(path, str) and self.rooted(path) == path:
            for parent in self.parents:
                if len(parent) > 1 and (path == parent or path.startswith(parent + "/")):
                    return f"{HERE}/..{path[len(parent):]}"
        return path

    def listed(self, count):
        return RUN if self.lists_roots else count

    def unhelped(self, audit):
        """A ``library_free_audit`` without its helper rows, once each is accounted for."""
        if not isinstance(audit, dict):
            return audit
        owner = self.root / "audit" / Path(str(audit.get("file"))).name
        problem = helpers.unaccounted(audit, owner)
        if problem:
            raise ValueError(f"{self.name}: {problem}")
        for row in audit.get("helpers") or []:  # read from the job again: still the sealed bytes
            name = f"audit/{helpers.audit_path(owner, row['helper']).name}"
            if (self.root / name).read_bytes() != self.sealed.get(name):
                raise ValueError(f"{self.name}: {name} is not the audit that was verified")
        kept = {k: v for k, v in audit.items() if k not in ("helpers", "helpers_expected")}
        if kept.get("helpers_failed") is None:  # set only when a helper failed
            kept.pop("helpers_failed", None)
        return kept

    def normalize(self, name, kind, document):
        self.name = name
        return self._walk(document, kind, ())

    def _walk(self, value, kind, path):
        rule = _rule(kind, path) if path else None
        if rule is not None:
            value = _HOW[rule.how](self, value)
            if rule.how in _FINAL:
                return value
        if isinstance(value, dict):
            found = {}
            for key, item in value.items():
                item = self._walk(item, kind, (*path, key))
                if item is _GONE:
                    continue
                key = key if isinstance(key, str) else str(key)  # YAML keys need not be text
                if key in found:
                    raise ValueError(f"{self.name}: two keys read {key!r} at {_text(path)}")
                found[key] = item
            return found
        if isinstance(value, list):
            return [self._walk(item, kind, (*path, index)) for index, item in enumerate(value)]
        if isinstance(value, str):
            return self.rooted(value)
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return str(value)  # a YAML date, say: a view holds JSON values only


_HOW = {
    MASKED: lambda job, value: RUN,
    DROPPED: lambda job, value: _GONE,
    ORDINAL: _Job.ordinal,
    TIMELESS: _Job.timeless,
    UNBESIDE: _Job.unbeside,
    BESIDE: _Job.beside,
    LISTED: _Job.listed,
    UNHELPED: _Job.unhelped,
}


def _json(name, data):
    try:
        return json.loads(data)
    except ValueError as error:
        raise ValueError(f"{name}: not JSON: {error}") from None


def _logic(name, data):
    import yaml

    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    try:
        document = yaml.load(data, Loader=loader)  # nosec B506 - a safe loader either way
    except yaml.YAMLError as error:
        raise ValueError(f"{name}: not YAML: {error}") from None
    if not isinstance(document, dict) or not isinstance(document.get("Solutions"), list):
        raise ValueError(f"{name}: a logic file without a Solutions list")
    return document


def _library(document, row=False):
    """``(type, layout, MX case or None)`` of a library record, or of a job row."""
    if row:
        case = document.get("mx")
    else:
        case = (document.get("mx") or {}).get("case") if document.get("mx_library") else None
    return document.get("type"), document.get("layout"), case


def _named(key):
    return key[2] or f"{key[0]} {key[1]}"


def _is_record(name):
    """Whether ``name`` is a library record's: ``<library directory>/record_<tag>.json``."""
    directory, _, base = name.partition("/")
    return directory != "audit" and base.startswith("record_") and base.endswith(".json")


def view(job_dir):
    """The canonical view of the finished job in ``job_dir``: ``{name in the job: document}``.

    ValueError, with the reason, for a directory without a job record, a freeze that does not
    verify, a file that cannot be parsed, a ``scope.json`` that is not the job record's scope,
    a library row without exactly one record, a record whose audit is not sealed and clean
    (its helpers' too), and a published library whose record, logic file and freeze entry do
    not list the same SolutionUIDs.
    """
    given = Path(job_dir)
    if not (given / JOB).is_file():
        raise ValueError(f"{given} has no {JOB}")
    try:
        return _view(given)
    except (OSError, LookupError, TypeError, AttributeError) as error:
        # A file that cannot be read, or a record of another shape: never a comparison.
        raise ValueError(f"{given}: {type(error).__name__}: {error}") from None


def _view(given):
    check, files = freeze.verified(given)
    if check["status"] != "verified":
        why = check.get("detail") or check["status"]
        raise ValueError(f"{given}: the freeze does not verify: {why}")
    root = Path(check["dir"])
    sealed = (root / FROZEN).read_bytes()
    if hashlib.sha256(sealed).hexdigest() != check["digest"]:
        raise ValueError(f"{given}: {FROZEN} is not the record that was verified")
    documents = {name: _json(name, data) for name, data in files.items()}
    job = documents[JOB]
    records = {name: found for name, found in documents.items() if _is_record(name)}
    if not isinstance(job, dict) or not all(isinstance(r, dict) for r in records.values()):
        raise ValueError(f"{given}: a record that is not a JSON object")
    context = _Job(given, job, files)
    # One record per row, in the planned order of the job's rows.
    by_library = {}
    for name, record in sorted(records.items()):
        if by_library.setdefault(_library(record), name) != name:
            raise ValueError(f"{name}: a second record of {_named(_library(record))}")
    rows = [*(job.get("libraries") or []), *(job.get("mx_libraries") or [])]
    planned = []
    for row in rows:
        key = _library(row, row=True)
        if key not in by_library:
            raise ValueError(f"{given}: no record, or two rows, of {_named(key)}")
        planned.append(by_library.pop(key))
    if by_library:
        raise ValueError(f"{sorted(by_library.values())[0]}: a record of no row of the job")
    published = {item["record"]: item for item in check["published"] + check["mx_published"]}
    if set(published) - set(planned):
        raise ValueError(f"{given}: a published library without a record")
    logic = {}
    for name in planned:
        record = records[name]
        # The audit the record names is sealed and clean; its contents are not compared.
        audit = record.get("library_free_audit") or {}
        sealed_audit = documents.get(f"audit/{Path(str(audit.get('file'))).name}")
        if (
            not isinstance(sealed_audit, dict)
            or sealed_audit.get("library_free") is not True
            or sealed_audit.get("violations")
        ):
            raise ValueError(f"{name}: its library-free audit is not sealed and clean")
        kernels = record.get("kernels") or []
        listed = [k.get("solution_uid") if isinstance(k, dict) else None for k in kernels]
        item = published.get(name)
        if item is not None:
            data = (root / item["file"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"{item['file']}: not the file that was verified")
            logic[item["file"]] = _logic(item["file"], data)
            in_file = [
                solution.get("SolutionUID") if isinstance(solution, dict) else None
                for solution in logic[item["file"]]["Solutions"]
            ]
            for uid in in_file:
                context.add(uid, item["file"])
            # The freeze's own binding: the file's solutions are the record's kernels.
            if sorted(map(repr, in_file)) != sorted(map(repr, listed)) or len(set(in_file)) != len(
                in_file
            ):
                raise ValueError(f"{item['file']}: its solutions are not the kernels of {name}")
            if item.get("solution_uids", listed) != listed:  # freezes list them since late 2026
                raise ValueError(f"{name}: the freeze lists other SolutionUIDs")
        for uid in listed:
            if uid is not None:
                context.add(uid, name)
    if not (root / SCOPE).is_file():
        raise ValueError(f"{given} has no {SCOPE}")
    scope = _json(SCOPE, (root / SCOPE).read_bytes())
    if scope != job.get("scope"):  # the one file of a view that the freeze does not seal
        raise ValueError(f"{given}: {SCOPE} is not the scope the job record holds")
    found = {
        JOB: context.normalize(JOB, JOB, job),
        FROZEN: context.normalize(FROZEN, FROZEN, _json(FROZEN, sealed)),
        SCOPE: context.normalize(SCOPE, SCOPE, scope),
    }
    if FORMS in documents:
        found[FORMS] = context.normalize(FORMS, FORMS, documents[FORMS])
    for name, record in records.items():
        found[name] = context.normalize(name, LIBRARY, record)
    for name, document in logic.items():
        found[name] = context.normalize(name, LOGIC, document)
    return found


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(view):
    """The sha256 of the canonical JSON of a view."""
    return hashlib.sha256(_canonical(view).encode()).hexdigest()


def time_limited(view):
    """``[{"library", "file", "integer_status"}]``: the libraries of a view whose minimum-cover
    solve stopped on its time limit. What such a solve reports depends on the load of the
    machine in any build."""
    found = []
    for name, record in sorted(view.items()):
        cover = record.get("minimum_cover") if _is_record(name) else None
        status = cover.get("integer_status") if isinstance(cover, dict) else None
        if isinstance(status, str) and status.startswith("time limit"):
            library = _named(_library(record))
            found.append({"library": library, "file": name, "integer_status": status})
    return found


def _owners(view):
    """``{place: library}`` of a view: the file of each record and logic file, each row of the
    job record and each entry of the freeze record."""
    found = {(name,): _named(_library(doc)) for name, doc in view.items() if _is_record(name)}
    for group in _PUBLISHED:
        for index, item in enumerate(view[FROZEN].get(group) or []):
            library = _named(_library(item, row=True))
            found[(item["file"],)] = found[FROZEN, group, index] = library
    for group in ("libraries", "mx_libraries"):
        for index, row in enumerate(view[JOB].get(group) or []):
            found[JOB, group, index] = _named(_library(row, row=True))
    return found


def _text(path):
    """A key path as text: ``kernels[2].genome.a``."""
    text = ""
    for part in path:
        if isinstance(part, int):
            text += f"[{part}]"
        elif _PLAIN.match(part):
            text += f".{part}" if text else part
        else:
            text += f"[{json.dumps(part)}]"
    return text


def _brief(value, length=160):
    """A value as a difference shows it: whole if short, else its start, length and sha256, so
    that two long values never read the same."""
    if not isinstance(value, (str, dict, list)):
        return value
    text = value if isinstance(value, str) else _canonical(value)
    if len(text) <= length:
        return text
    sha = hashlib.sha256(text.encode()).hexdigest()[:12]
    return f"{text[:length]}... ({len(text)} characters, sha256 {sha})"


def _same(a, b):
    return type(a) is type(b) and (a == b or (a != a and b != b))  # NaN is NaN


def _differences(a, b, path=()):
    """``(path, a's value, b's value)`` wherever two documents differ, depth first."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            if key in a and key in b:
                yield from _differences(a[key], b[key], (*path, key))
            else:
                yield (*path, key), a.get(key, ABSENT), b.get(key, ABSENT)
    elif isinstance(a, list) and isinstance(b, list):
        for index in range(max(len(a), len(b))):
            if index < len(a) and index < len(b):
                yield from _differences(a[index], b[index], (*path, index))
            else:
                yield (
                    (*path, index),
                    a[index] if index < len(a) else ABSENT,
                    b[index] if index < len(b) else ABSENT,
                )
    elif isinstance(a, (dict, list)) or isinstance(b, (dict, list)) or not _same(a, b):
        yield path, a, b


def compare(job_a, job_b, limit=LIMIT):
    """Whether two finished jobs are the same build: ``{"identical", "digests", "verdicts",
    "differences", "difference_count", "time_limited", "normalized"}``.

    ``differences`` holds the first ``limit`` places the two views differ in, each with its
    file, library if it is one's, key path and both values. ``time_limited`` lists the libraries
    of either job whose minimum-cover solve stopped on its time limit (``time_limited``): they
    are compared like everything else, and a difference there has this cause. ``normalized``
    is ``RUN_DEPENDENT``. ValueError if either job cannot be viewed (``view``).
    """
    views = [view(job_a), view(job_b)]
    digests = [digest(found) for found in views]
    owners = {**_owners(views[1]), **_owners(views[0])}
    found = []
    for path, a, b in _differences(*views):
        library = owners.get(path[:1]) or owners.get(path[:3])
        found.append(
            {
                "file": path[0],
                **({"library": library} if library else {}),
                "path": _text(path[1:]),
                "a": _brief(a),
                "b": _brief(b),
            }
        )
    if not found and digests[0] != digests[1]:  # never identical by an oversight of the walk
        found = [{"file": None, "path": "", "a": digests[0], "b": digests[1]}]
    return {
        "identical": digests[0] == digests[1],
        "digests": digests,
        "verdicts": [(each[JOB].get("verdict") or {}).get("status") for each in views],
        "differences": found[:limit],
        "difference_count": len(found),
        "time_limited": [
            {"job": side, **item} for side, each in zip("ab", views) for item in time_limited(each)
        ],
        "normalized": normalized(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.identity",
        description="Compare two frozen zero-shot jobs (exit 0: the same build, 1: they "
        "differ), or print the digest of one. Exit 2: a job cannot be viewed.",
    )
    parser.add_argument("job_a", metavar="JOB_A", help="a frozen job directory")
    parser.add_argument("job_b", metavar="JOB_B", nargs="?", help="the job to compare it with")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument(
        "--limit", type=int, default=LIMIT, metavar="N", help=f"differences listed ({LIMIT})"
    )
    parser.add_argument(
        "--view", action="store_true", help="with one job: print its canonical view as JSON"
    )
    args = parser.parse_args(argv)
    if args.view and args.job_b is not None:
        parser.error("--view takes one job")
    try:
        if args.job_b is None:
            found = view(args.job_a)
            result = {"digest": digest(found), "time_limited": time_limited(found)}
            text = result["digest"]
            if args.view:
                text = json.dumps(found, indent=1, sort_keys=True)
        else:
            result = compare(args.job_a, args.job_b, max(0, args.limit))
            text = _report(result)
        if args.json and not args.view:
            text = json.dumps(result, indent=1)
    except Exception as error:  # noqa: BLE001 - exit 1 must only ever mean that two jobs differ
        why = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
        print(f"identity: {why}", file=sys.stderr)
        return 2
    print(text)
    for item in result["time_limited"] if not args.json else ():
        where = f"job {item['job']}, " if "job" in item else ""
        print(
            f"time-limited minimum cover ({where}{item['library']}): {item['integer_status']}",
            file=sys.stderr,
        )
    return 0 if args.job_b is None or result["identical"] else 1


def _report(result):
    """The lines a comparison prints: the verdict with the digests, then each difference."""
    if result["identical"]:
        return f"identical: {result['digests'][0]}"
    lines = [f"different: {result['digests'][0]} {result['digests'][1]}"]
    for item in result["differences"]:
        library = f" ({item['library']})" if "library" in item else ""
        lines.append(f"  {item['file']}{library}: {item['path']}: {item['a']!r} | {item['b']!r}")
    more = result["difference_count"] - len(result["differences"])
    if more > 0:
        lines.append(f"  and {more} more")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
