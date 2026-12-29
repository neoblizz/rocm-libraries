# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Whether two finished zero-shot jobs are the same build.

No two builds of one request give the same bytes: TensileLite's SolutionUIDs hold the time and
random bits, and the records hold times, process ids and CPU counts. ``view`` is what must
agree between two builds whatever their worker, helper, CPU and host counts were: the job
record, every library record, the scope, the gate's form rows, the freeze record and every
published logic file. Each SolutionUID is replaced by its order of first appearance in the
job's planned library order, so which row names which kernel is compared, and only what
``RUN_DEPENDENT`` lists is normalized: counters, stage names, provenance and everything else
stay. ``digest`` is the sha256 of a view and ``compare`` names what differs between two jobs.

A logic file is compared as text, line by line, once its SolutionUIDs are replaced: nothing
in it is read as a number or a string, since TensileLite's loader and PyYAML read some
scalars differently.

The module compares what two verified freezes seal; it does not attest either job. A job is
viewed only if its freeze verifies, from the bytes that check hashed, and only if its rows,
records, published files and audits account for each other: one record and one sealed clean
audit per row, one per helper a record lists, no other audit, and the same SolutionUIDs in a
library's record, logic file and freeze entry. The audits' contents, ``evaluation/``,
``withdrawn-audit/`` and ``shards/`` are not part of a view. Nothing is written.

Usage: ``python -m kintsugi.advisor.zeroshot.identity JOB_A [JOB_B] [--json]``. With two jobs:
exit 0 if they are identical, 1 if they differ; with one, its digest. Exit 2 for a job that
cannot be viewed, and for any other error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath
from typing import NamedTuple

from . import freeze, helpers

# The documents of a view, by the name each has in the job.
JOB, FROZEN, SCOPE, FORMS = freeze.JOB, freeze.RECORD, "scope.json", freeze.FORMS
LIBRARY, LOGIC = "*/record_*.json", "*.yaml"
ANY = "*"  # in a key path: any key or index
RUN, ABSENT, HERE = "<run-dependent>", "<absent>", "<job>"
MASKED, DROPPED, ORDINAL = "masked", "dropped", "order of first appearance"
TIMELESS, TAIL = "time prefix removed", "progress bars removed, the last three other lines kept"
UNHELPED, LISTED = "helper rows removed", "masked where the roots are listed"
UNBESIDE, BESIDE = "neighbours removed, the rest from the job, sorted", "from the job, sorted"
ROOTED, STAGED, UNNAMED = "job path replaced", "staging name removed", "helper identity removed"
LIMIT = 50  # differences ``compare`` lists
VERDICTS = ("complete", "incomplete")  # of a job that was frozen


class Rule(NamedTuple):
    """One thing a view normalizes: the documents it is in, its key path there (``ANY``, or a
    tuple of keys for any of them; ``()`` for any text), how, and why two builds of one request
    may differ in it."""

    where: tuple
    path: tuple
    how: str
    reason: str


_BUILT = (JOB, LIBRARY)
_PARSED = (JOB, LIBRARY, FROZEN, SCOPE, FORMS)  # the JSON documents
_ROWS = ("libraries", "mx_libraries")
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
_SLOTS = ("cpus", "bound_by", "limits", "build_checks", "worker_memory_mb")
_HASHES = ("sha256", "record_sha256", "audit_sha256")
_SESSION = ("library_free", "session")

RUN_DEPENDENT = (
    # Times, memory and processes. Stage names, their order, facts and counters stay.
    Rule(_BUILT, ("timing", "stages", ANY, _MEASURED), MASKED, "what a stage took"),
    Rule(_BUILT, ("timing", "total", _MEASURED), MASKED, "what the whole run took"),
    Rule(_BUILT, ("timing", "stages", ANY, "workers"), MASKED, "processes a stage may run at once"),
    Rule(_BUILT, ("timing", "cpus"), MASKED, "CPUs of the machine and of the process"),
    Rule((JOB,), ("timing", "discovery", ANY, _MEASURED), MASKED, "what a discovery result took"),
    Rule(
        (JOB,),
        ("timing", "discovery", ANY, ("computed", "in_run")),
        MASKED,
        "whether this build, an earlier request of its server or a cache produced the result",
    ),
    Rule(_BUILT, ("elapsed_s",), MASKED, "wall time"),
    Rule((JOB,), (_ROWS, ANY, "elapsed_s"), MASKED, "a library's wall time"),
    Rule((LIBRARY,), ("log", ANY), TIMELESS, "a progress line starts with its time"),
    Rule(
        (LIBRARY,),
        ("build_check", "tail"),
        TAIL,
        "a progress bar redraws once or twice, by the time the check took: of the six lines "
        "kept, three or four are the check's own",
    ),
    Rule((JOB,), ("workers",), MASKED, "library processes the build ran at once"),
    Rule((JOB,), ("cpu_budget", _SLOTS), MASKED, "the CPU slots of the host and their bounds"),
    Rule((JOB,), ("shards",), DROPPED, "hosts and attempts of a multi-host build"),
    # The session and the workers as processes, and where the job stood.
    Rule((JOB,), (*_SESSION, "pid"), MASKED, "the session's process id"),
    Rule((JOB,), (*_SESSION, "tracer", "pid"), MASKED, "its tracer's process id"),
    Rule(
        (JOB,),
        (*_SESSION, "deny_roots"),
        UNBESIDE,
        "a session's guard denies every directory beside its job: which stood there is layout",
    ),
    Rule((JOB,), (*_SESSION, "allowed_roots"), BESIDE, "a server allows its work directory"),
    Rule((JOB,), (*_SESSION, "audit_file"), BESIDE, "a server keeps its audit beside its jobs"),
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
        "sha256 of each record, audit and logic file: UIDs, times, pids; each name is checked",
    ),
    Rule((FROZEN,), ("records",), MASKED, "the same hashes, as sealed; each name is checked"),
    Rule((FROZEN,), (_PUBLISHED, ANY, _HASHES), MASKED, "of a logic file, its record and audit"),
    Rule((FROZEN,), ("job_record", "sha256"), MASKED, "of the job record, which holds times"),
    Rule((FROZEN,), ("list_digest",), MASKED, "of the list of logic file hashes"),
    Rule((FROZEN,), ("frozen_at",), MASKED, "when the job was frozen"),
    # In any text of the JSON documents.
    Rule(_PARSED, (), ROOTED, "the job directory's own path"),
    Rule(_PARSED, (), STAGED, "the random name of the directory a library is checked in"),
    Rule(_PARSED, (), UNNAMED, "the index and process id of a helper that an error names"),
)

_FINAL = (MASKED, DROPPED, ORDINAL, LISTED, UNBESIDE, BESIDE, TAIL)  # nothing under these is walked
_TEXT = tuple(rule for rule in RUN_DEPENDENT if not rule.path)
_GONE = object()
_STAMP = re.compile(r"\s*\d+(?:\.\d+)?s ")  # "    12.3s " before a worker's progress message
_BAR = re.compile(
    r".*\d+%\|.*\|\s*\d+/\d+\s\[[^\]]*\]\s*\Z"
)  # "100%|####| 1/1 [00:00<00:00, 32.76it/s]"
_STAGING = re.compile(r"\.staging-[a-z0-9_]{8}(?![\w-])")  # tempfile's name in a library directory
_HELPER = re.compile(r"\bhelper \d+ \(pid \d+\)")
_PLAIN = re.compile(r"[A-Za-z_][\w-]*\Z")
_HELPER_KEYS = ("helpers", "helpers_expected")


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


def _matches(path, pattern):
    """Whether ``path`` fits the start of ``pattern``, a rule's key path."""
    return all(
        want == ANY or (have in want if isinstance(want, tuple) else have == want)
        for have, want in zip(path, pattern)
    )


def _rule(kind, path):
    for rule in _RULES.get((kind, path[0]), ()):
        if len(rule.path) == len(path) and _matches(path, rule.path):
            return rule
    return None


def _reaches(kind, path):
    """Whether a rule of ``kind`` is at ``path`` or below it."""
    rules = _RULES.get((kind, path[0]), ())
    return any(len(rule.path) >= len(path) and _matches(path, rule.path) for rule in rules)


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


def uid_key(uid):
    """A SolutionUID as TensileLite reads it, so that two spellings of one UID are one: the
    number, for an integer or for text its decoder accepts; else the text itself (also
    wherever TensileLite cannot be imported)."""
    if type(uid) is int:
        return uid
    try:
        from tensilelite.SolutionIdGen import decode_solution_uid

        return decode_solution_uid(uid)
    except (ImportError, TypeError, ValueError):
        return uid


class _Job:
    """What normalizing a job's documents needs: where the job stood when it was built, the
    sealed audits, and its SolutionUIDs in their order of first appearance."""

    def __init__(self, given, job, documents, hashes):
        recorded = job.get("out_dir")
        if not isinstance(recorded, str) or not os.path.isabs(recorded):
            raise ValueError(f"{given}: the job record does not say where the job was built")
        # As recorded by the build, as given here and as resolved here: a job may be read
        # through a symbolic link, or after it was moved. All three name this job.
        roots = {recorded, os.path.abspath(given), os.path.realpath(given)}
        longest = "|".join(map(re.escape, sorted(roots, key=len, reverse=True)))
        # Whole path components only: neither a longer name nor a path that ends in the root.
        self._roots = re.compile(rf"(?<![\w./-])(?:{longest})(?![\w.-])")
        # Its neighbours are those of the build: never those of a link it is read through.
        parent = os.path.dirname(recorded)
        self.parent = parent if len(parent) > 1 else None
        self.documents, self.hashes = documents, hashes
        session = (job.get("library_free") or {}).get("session")
        roots = session.get("deny_roots") if isinstance(session, dict) else None
        self.lists_roots = isinstance(roots, list)
        self.order = {}
        self.audits = set()  # the sealed audits a record of the job accounts for
        self.name = None  # the document being normalized

    # --- SolutionUIDs --------------------------------------------------------------------------

    def add(self, uid, name):
        if not freeze.is_uid(uid):
            raise ValueError(f"{name}: {uid!r} is not a SolutionUID")
        self.order.setdefault(uid_key(uid), len(self.order))

    def ordinal(self, uid):
        if uid is None:
            return None
        try:
            return f"uid {self.order[uid_key(uid)]}"
        except (KeyError, TypeError):
            raise ValueError(
                f"{self.name}: SolutionUID {uid!r} is in no logic file or record of the job"
            ) from None

    # --- text ----------------------------------------------------------------------------------

    def rooted(self, text):
        if HERE in text:  # it would read like a path of the job
            raise ValueError(f"{self.name}: a text holds the placeholder {HERE!r}")
        return self._roots.sub(HERE, text) if "/" in text else text

    def staged(self, text):
        return _STAGING.sub(".staging-*", text) if ".staging-" in text else text

    def unnamed(self, text):
        return _HELPER.sub("a helper", text) if "helper " in text else text

    def text(self, value):
        for rule in _TEXT:
            value = _HOW[rule.how](self, value)
        return value

    def timeless(self, line):
        found = _STAMP.match(line) if isinstance(line, str) else None
        return line[found.end() :] if found else line

    def tail(self, lines):
        """The last lines of the build check's own output, without its progress bar."""
        if not isinstance(lines, list):
            return lines
        own = [line for line in lines if not (isinstance(line, str) and _BAR.match(line))]
        return [self.text(line) if isinstance(line, str) else line for line in own[-3:]]

    # --- the session's guard -------------------------------------------------------------------

    def _placed(self, path):
        """A path of the session's guard: one at or under the job's parent, from the job."""
        if not isinstance(path, str):
            return path
        text = self.text(path)
        parent = self.parent
        if text == path and parent and (path == parent or path.startswith(parent + "/")):
            return f"{HERE}/..{path[len(parent):]}"
        return text

    def beside(self, value):
        if isinstance(value, list):  # a set of roots, sorted by the build as it stood there
            return sorted((self._placed(root) for root in value), key=str)
        return self._placed(value)

    def unbeside(self, roots):
        if not isinstance(roots, list):
            return roots
        kept = [
            root
            for root in roots
            if not (isinstance(root, str) and self.parent and os.path.dirname(root) == self.parent)
        ]
        return self.beside(kept)

    def listed(self, count):
        return RUN if self.lists_roots else count

    # --- audits --------------------------------------------------------------------------------

    def audited(self, record):
        """Check that the audit a library record names is sealed, clean and its worker's."""
        audit = record.get("library_free_audit")
        name = f"audit/{Path(str((audit or {}).get('file'))).name}"
        sealed = self.documents.get(name)
        if (
            not _clean(sealed)
            or type(audit.get("pid")) is not int
            or sealed.get("pid") != audit["pid"]
            or name in self.audits
        ):
            raise ValueError(
                f"{self.name}: its library-free audit is not sealed, clean and its own"
            )
        self.audits.add(name)

    def unhelped(self, audit):
        """A ``library_free_audit`` without its helper rows, once each is accounted for by a
        sealed audit: the rule of ``helpers.unaccounted``, on the bytes the freeze hashed."""
        if not isinstance(audit, dict):
            return audit
        if set(audit) & set(_HELPER_KEYS):
            rows, expected = audit.get("helpers"), audit.get("helpers_expected")
            if type(expected) is not int or not isinstance(rows, list) or len(rows) != expected:
                raise ValueError(f"{self.name}: the helpers listed are not the helpers expected")
            owner = Path(str(audit.get("file"))).name
            for index, row in enumerate(rows, 1):
                name = f"audit/{helpers.audit_path(owner, index).name}"
                why = self._helper(row, index, name)
                if why or name in self.audits:
                    raise ValueError(f"{self.name}: helper {index} {why or 'shares an audit'}")
                self.audits.add(name)
        kept = {key: value for key, value in audit.items() if key not in _HELPER_KEYS}
        if kept.get("helpers_failed") is None:  # set only when a helper failed
            kept.pop("helpers_failed", None)
        return kept

    def _helper(self, row, index, name):
        """Why a helper row is not accounted for by the sealed audit ``name``, or None."""
        if not isinstance(row, dict) or row.get("helper") != index:
            return "is not listed"
        if row.get("exit") != 0:
            return f"exited with {row.get('exit')}"
        summary = row.get("audit")
        if not isinstance(summary, dict) or Path(str(summary.get("file"))).name != Path(name).name:
            return "recorded no audit of its own"
        sealed = self.documents.get(name)
        if not _clean(sealed):
            return "has no sealed, clean audit"
        if type(row.get("pid")) is not int or sealed.get("pid") != row["pid"]:
            return "has the audit of another process"
        if summary.get("sha256") not in (None, self.hashes[name]):
            return "reported another audit than the sealed one"
        return None

    # --- the walk ------------------------------------------------------------------------------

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
                if item is not _GONE:
                    found[key] = item
            return found
        if isinstance(value, list):
            return [self._walk(item, kind, (*path, index)) for index, item in enumerate(value)]
        return self.text(value) if isinstance(value, str) else value

    def lines(self, name, data, uids):
        """The text of a logic file, line by line, with the SolutionUID of each solution
        (``uids``: as the freeze reads them, in file order) replaced by its ordinal."""
        import yaml

        self.name = name
        loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
        try:
            text = data.decode("utf-8")
            node = yaml.compose(text, Loader=loader)
            spans = _uid_spans(node, yaml) if node is not None else []
            if len(spans) != len(uids):
                raise ValueError(f"{len(spans)} SolutionUIDs in the text of {len(uids)} solutions")
            pieces, last = [], 0
            for (start, end), uid in zip(spans, uids):
                held = yaml.load(text[start:end], Loader=loader)  # nosec B506 - a safe loader
                if start < last or type(held) is not type(uid) or held != uid:
                    raise ValueError(f"{text[start:end]!r} is not the SolutionUID {uid!r}")
                pieces += [text[last:start], self.ordinal(uid)]
                last = end
        except (yaml.YAMLError, UnicodeDecodeError) as error:
            raise ValueError(f"{name}: not a logic file: {error}") from None
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        return "".join([*pieces, text[last:]]).split("\n")


_HOW = {
    MASKED: lambda job, value: RUN,
    DROPPED: lambda job, value: _GONE,
    ORDINAL: _Job.ordinal,
    TIMELESS: _Job.timeless,
    TAIL: _Job.tail,
    UNBESIDE: _Job.unbeside,
    BESIDE: _Job.beside,
    LISTED: _Job.listed,
    UNHELPED: _Job.unhelped,
    ROOTED: _Job.rooted,
    STAGED: _Job.staged,
    UNNAMED: _Job.unnamed,
}


def _uid_spans(node, yaml, path=()):
    """``[(start, end)]``: where the text a composed YAML ``node`` is of holds each scalar
    that ``RUN_DEPENDENT`` replaces in a logic file, in file order."""
    if isinstance(node, yaml.ScalarNode):
        replaced = path and getattr(_rule(LOGIC, path), "how", None) == ORDINAL
        return [(node.start_mark.index, node.end_mark.index)] if replaced else []
    if isinstance(node, yaml.SequenceNode):
        items = enumerate(node.value)
    else:
        scalar = yaml.ScalarNode
        items = ((key.value if isinstance(key, scalar) else None, item) for key, item in node.value)
    return [
        span
        for key, item in items
        if _reaches(LOGIC, (*path, key))
        for span in _uid_spans(item, yaml, (*path, key))
    ]


def _clean(audit):
    """Whether a sealed audit file records a guard that saw no violation."""
    return (
        isinstance(audit, dict)
        and audit.get("library_free") is True
        and audit.get("violations") in ([], 0)
    )


def _unique(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key is given twice")
    return found


def _json(name, data):
    try:
        return json.loads(data, object_pairs_hook=_unique)
    except ValueError as error:
        raise ValueError(f"{name}: not JSON a build writes: {error}") from None


def _solution_uids(name, data):
    """The SolutionUIDs of a logic file's bytes, by the freeze's own reader."""
    import yaml

    try:
        return freeze._solutions_in(data)
    except (yaml.YAMLError, ValueError) as error:
        raise ValueError(f"{name}: not a logic file: {error}") from None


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


def _is_logic(name):
    return Path(name).suffix in freeze.LOGIC


def _within(root, name):
    """The file ``name`` of the job in ``root``; ValueError if the name leads out of it."""
    parts = PurePosixPath(name).parts if isinstance(name, str) else ()
    if not parts or ".." in parts or parts[0] == "/" or (root / name).resolve() != root / name:
        raise ValueError(f"{name!r} is not a file of the job")
    return root / name


def view(job_dir):
    """The canonical view of the finished job in ``job_dir``: ``{name in the job: document}``,
    a JSON document as its values and a logic file as its lines.

    ValueError, with the reason, for a job this module cannot vouch for: a directory without
    a job record; a freeze that does not verify; a file that cannot be parsed; a job record
    without its build directory or the verdict the freeze sealed; a ``scope.json`` or form
    rows that are not the sealed ones; rows, records and published files that are not one to
    one; an audit that is not sealed, clean and of the worker or helper a record lists, or
    that no record lists; and a library whose record, logic file and freeze entry do not
    hold the same SolutionUIDs, each once.
    """
    given = Path(job_dir)
    try:
        if not (given / JOB).is_file():
            raise ValueError(f"{given} has no {JOB}")
        return _view(given)
    except (OSError, LookupError, TypeError, AttributeError, RecursionError) as error:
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
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    job, frozen = documents[JOB], _json(FROZEN, sealed)
    records = {name: found for name, found in documents.items() if _is_record(name)}
    if not isinstance(job, dict) or not all(isinstance(r, dict) for r in records.values()):
        raise ValueError(f"{given}: a record that is not a JSON object")
    verdict = job.get("verdict")
    if (verdict or {}).get("status") not in VERDICTS or frozen.get("verdict") != verdict:
        raise ValueError(f"{given}: the job record does not hold the verdict the freeze sealed")
    if not (root / SCOPE).is_file():
        raise ValueError(f"{given} has no {SCOPE}")
    scope = _json(SCOPE, (root / SCOPE).read_bytes())  # the one file here the freeze does not seal
    if not _equal(scope, job.get("scope")) or not _equal(scope, frozen.get("scope")):
        raise ValueError(f"{given}: {SCOPE} is not the scope the job and its freeze hold")
    forms = (job.get("coverage") or {}).get("variants") or {}
    if (FORMS in files or forms.get("rows_file")) and (
        forms.get("rows_file") != FORMS or forms.get("rows_sha256") != hashes.get(FORMS)
    ):
        raise ValueError(f"{given}: {FORMS} is not the form rows the gate recorded")
    context = _Job(given, job, documents, hashes)
    # One record per row, in the planned order of the job's rows.
    by_library = {}
    for name, record in sorted(records.items()):
        if by_library.setdefault(_library(record), name) != name:
            raise ValueError(f"{name}: a second record of {_named(_library(record))}")
    rows = [*(job.get("libraries") or []), *(job.get("mx_libraries") or [])]
    planned, wrote = [], set()
    for row in rows:
        key = _library(row, row=True)
        if key not in by_library:
            raise ValueError(f"{given}: no record, or two rows, of {_named(key)}")
        planned.append(by_library.pop(key))
        if row.get("logic_file"):
            wrote.add(planned[-1])
    if by_library:
        raise ValueError(f"{sorted(by_library.values())[0]}: a record of no row of the job")
    # One freeze entry per published row, each with a logic file of its own.
    entries = check["published"] + check["mx_published"]
    published = {item["record"]: item for item in entries}
    if (
        len(published) != len(entries)
        or len({item["file"] for item in entries}) != len(entries)
        or set(published) != wrote
    ):
        raise ValueError(f"{given}: its published libraries are not its rows with a logic file")
    logic = {}
    for name in planned:
        record = records[name]
        context.name = name
        context.audited(record)
        kernels = record.get("kernels") or []
        listed = [k.get("solution_uid") if isinstance(k, dict) else None for k in kernels]
        item = published.get(name)
        if item is not None:
            if _library(item, row=True) != _library(record):
                raise ValueError(f"{name}: the freeze entry is of another library")
            data = _within(root, item["file"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"{item['file']}: not the file that was verified")
            in_file = _solution_uids(item["file"], data)
            for uid in in_file:
                context.add(uid, item["file"])
            # The freeze's binding, on UIDs as TensileLite reads them: each kernel of the
            # record is one row of the file, and the freeze entry lists the record's.
            keys = [uid_key(uid) for uid in in_file]
            if len(set(keys)) != len(keys) or sorted(keys, key=repr) != sorted(
                map(uid_key, listed), key=repr
            ):
                raise ValueError(f"{item['file']}: its solutions are not the kernels of {name}")
            if item.get("solution_uids") != listed:
                raise ValueError(f"{name}: the freeze does not list its SolutionUIDs")
            logic[item["file"]] = context.lines(item["file"], data, in_file)
        for uid in listed:
            if uid is not None:
                context.add(uid, name)
    found = {
        JOB: context.normalize(JOB, JOB, job),
        FROZEN: context.normalize(FROZEN, FROZEN, frozen),
        SCOPE: context.normalize(SCOPE, SCOPE, scope),
    }
    if FORMS in documents:
        found[FORMS] = context.normalize(FORMS, FORMS, documents[FORMS])
    for name, record in records.items():
        found[name] = context.normalize(name, LIBRARY, record)
    found.update(logic)
    orphan = sorted(n for n in files if n.startswith("audit/") and n not in context.audits)
    if orphan:
        raise ValueError(f"{orphan[0]}: an audit of no worker or helper the records list")
    return found


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(view):
    """The sha256 of the canonical JSON of a view."""
    return hashlib.sha256(_canonical(view).encode()).hexdigest()


def time_limited(view):
    """``[{"library", "file", "integer_status"}]``: the libraries of a view whose minimum-cover
    solve stopped on its time limit, with or without a solution. What such a solve reports
    depends on the load of the machine in any build."""
    found = []
    for name, record in sorted(view.items()):
        cover = record.get("minimum_cover") if _is_record(name) else None
        status = cover.get("integer_status") if isinstance(cover, dict) else None
        if isinstance(status, str) and "time limit" in status.lower():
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
    for group in _ROWS:
        for index, row in enumerate(view[JOB].get(group) or []):
            found[JOB, group, index] = _named(_library(row, row=True))
    return found


def _text(path):
    """A key path as text: ``kernels[2].genome.a``; in a logic file, ``line 12``."""
    if _is_logic(path[0]):
        return " ".join(f"line {part + 1}" for part in path[1:])
    text = ""
    for part in path[1:]:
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
    """Whether two values that are not both mappings or both lists print the same JSON."""
    if type(a) is not type(b) or isinstance(a, (dict, list)):
        return False
    return repr(a) == repr(b) if isinstance(a, float) else a == b  # NaN is NaN, -0.0 is not 0.0


def _equal(a, b):
    return next(_differences(a, b), None) is None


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
    elif not _same(a, b):
        yield path, a, b


def compare(job_a, job_b, limit=LIMIT):
    """Whether two finished jobs are the same build: ``{"identical", "digests", "verdicts",
    "differences", "difference_count", "time_limited", "normalized"}``.

    ``differences`` holds the first ``limit`` places the two views differ in, each with its
    file, library if it is one's, key path (the line, in a logic file) and both values.
    ``time_limited`` lists the libraries of either job whose minimum-cover solve stopped on
    its time limit (``time_limited``): they are compared like everything else, and a
    difference there has this cause. ``normalized`` is ``RUN_DEPENDENT``. ValueError if
    either job cannot be viewed (``view``).
    """
    views = [view(job_a), view(job_b)]
    digests = [digest(found) for found in views]
    owners = {**_owners(views[1]), **_owners(views[0])}
    found, count = [], 0
    for path, a, b in _differences(*views):
        count += 1
        if len(found) < limit:
            library = owners.get(path[:1]) or owners.get(path[:3])
            found.append(
                {
                    "file": path[0],
                    **({"library": library} if library else {}),
                    "path": _text(path),
                    "a": _brief(a),
                    "b": _brief(b),
                }
            )
    if (count == 0) != (digests[0] == digests[1]):  # the walk and the digest always agree
        raise ValueError(f"{job_a}, {job_b}: {count} differences, digests {digests}")
    return {
        "identical": count == 0,
        "digests": digests,
        "verdicts": [each[JOB]["verdict"]["status"] for each in views],
        "differences": found,
        "difference_count": count,
        "time_limited": [
            {"job": side, **item} for side, each in zip("ab", views) for item in time_limited(each)
        ],
        "normalized": normalized(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.identity",
        description="Compare two frozen zero-shot jobs (exit 0: the same build, 1: they "
        "differ), or print the digest of one. Exit 2: a job cannot be viewed, or any error.",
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
