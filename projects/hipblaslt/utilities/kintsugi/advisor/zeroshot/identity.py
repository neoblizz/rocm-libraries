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
``withdrawn-audit/`` and ``shards/`` are not part of a view. A job is read against the build
directory its record states, wherever it is read from. Nothing is written.

Usage: ``python -m kintsugi.advisor.zeroshot.identity JOB_A [JOB_B] [--json]``. With two jobs:
exit 0 if they are identical, 1 if they differ; with one, its digest. Exit 2 for a job that
cannot be viewed, and for any other error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from pathlib import Path, PurePosixPath
from typing import NamedTuple

from . import freeze, helpers

# The documents of a view, by the name each has in the job.
JOB, FROZEN, SCOPE, FORMS = freeze.JOB, freeze.RECORD, "scope.json", freeze.FORMS
LIBRARY, LOGIC = "*/record_*.json", "*.yaml"
ANY = "*"  # in a key path: any key or index
RUN, ABSENT, HERE = "<run-dependent>", "<absent>", "<job>"
NONFINITE = "<non-finite>"  # the key of a float that JSON cannot hold: {NONFINITE: "nan"}
MASKED, DROPPED, ORDINAL = "masked", "dropped", "order of first appearance"
TIMELESS = "time prefix removed, job path replaced"
TAIL = "progress output removed, the summary written from its counts"
UNHELPED, LISTED = "helper rows removed", "masked where the roots are listed"
UNBESIDE = "neighbours removed, a path of the job from the job, sorted"
BESIDE = "from the job where it is around it, sorted"
ROOTED, DERIVED = (
    "a generated path of the job, from the job",
    "checked against the rows, then masked",
)
DIAGNOSED = "job path, staging name and helper identity replaced"
LIMIT = 50  # differences ``compare`` lists
VERDICTS = ("complete", "incomplete")  # of a job that was frozen


class Rule(NamedTuple):
    """One thing a view normalizes: the documents it is in, its key path there (``ANY``, or a
    tuple of keys for any of them), how, and why two builds of one request may differ in it."""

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
    Rule(
        (JOB,),
        ("timing", "discovery"),
        MASKED,
        "what each discovery result cost the process that produced it: the results listed "
        "are those its process produced so far, also for earlier requests of a server",
    ),
    Rule(_BUILT, ("elapsed_s",), MASKED, "wall time"),
    Rule((JOB,), (_ROWS, ANY, "elapsed_s"), MASKED, "a library's wall time"),
    Rule((LIBRARY,), ("log", ANY), TIMELESS, "a progress line starts with its time"),
    Rule(
        (LIBRARY,),
        ("build_check",),
        TAIL,
        "the six output lines kept hold progress output that follows the time the check took",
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
        "a session's guard denies what stood beside its job, or in its work directory: layout",
    ),
    Rule((JOB,), (*_SESSION, "allowed_roots"), BESIDE, "a server allows its work directory"),
    Rule((JOB,), (*_SESSION, "audit_file"), BESIDE, "a server keeps its audit in that directory"),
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
        "how many helpers ran, and which one a failing call went to, is not part of the "
        "result; each listed one is checked clean first",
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
    # Diagnostics: the only texts in which a path of the job is looked for.
    Rule((LIBRARY,), ("error",), DIAGNOSED, "an error names a check's directory or a helper"),
    Rule((LIBRARY,), ("validation", "detail"), DIAGNOSED, "the loader names the checked file"),
    Rule((JOB,), (_ROWS, ANY, "error"), DIAGNOSED, "a library's error, as its row repeats it"),
    Rule(
        (JOB,),
        ("detail",),
        DERIVED,
        "the rows' errors joined and cut at a length: where the cut falls follows the job's path",
    ),
    Rule((JOB,), ("always_on", "unmet", ANY, "failed"), DIAGNOSED, "a library's error again"),
    # The paths a build writes of its own files. Any other text stays as recorded.
    Rule((JOB,), ("out_dir",), ROOTED, "where the job was built"),
    Rule((JOB,), (_ROWS, ANY, "logic_file"), ROOTED, "a library's file in the job"),
    Rule((JOB,), ("library_free", "audit_dir"), ROOTED, "the job's audit directory"),
    Rule((LIBRARY,), ("logic_file",), ROOTED, "the library's file in the job"),
    Rule((LIBRARY,), ("library_free_audit", "file"), ROOTED, "the worker's audit in the job"),
)

_FINAL = (
    MASKED,
    DROPPED,
    ORDINAL,
    LISTED,
    UNBESIDE,
    BESIDE,
    DIAGNOSED,
    TIMELESS,
    DERIVED,
    ROOTED,
)
(_LOGIC_UID,) = (rule for rule in RUN_DEPENDENT if LOGIC in rule.where)
_GONE = object()
_STAMP = re.compile(r"\s*\d+(?:\.\d+)?s ")  # "    12.3s " before a worker's progress message
# Progress output of the build check: tqdm's "100%|####| 1/1 [00:00<00:00, 32.76it/s]",
# TensileLite's own "[####    ]  50%", "[########] 100% (0.3 secs elapsed)" and spinner, and
# its "Validating library logic... 5s elapsed".
_PROGRESS = re.compile(
    r".*\d+%\|.*\|\s*\d+/\d+\s\[[^\]]*\]\s*\Z"
    r"|\s*\[[^\]]*\]\s+\d+%(?: \([\d.]+ secs elapsed\))?\s*\Z"
    r"|\s*Validating library logic\.\.\. \d+s elapsed\s*\Z"
    r"|[\s|/\\*\x08-]*\Z"
)
# tempfile's name of the directory, inside a library's directory, that a library is checked in
_STAGING = re.compile(re.escape(HERE) + r"(/[^/\s]+/\.staging-)[a-z0-9_]{8}(?![\w-])")
_HELPER = re.compile(r"\bhelper \d+ \(pid \d+\)")
# Around the job's path in a sentence: a boundary before it; after it the rest of the path,
# up to the next boundary.
_BEFORE = r"""(?<![^\s'"(=:\[{,])"""
_REST = r"""((?:/[^\s'"),;:\]}]*)?)(?![^\s'"),;:\]}])"""
_OPEN = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
_PLAIN = re.compile(r"[A-Za-z_][\w-]*\Z")
_HELPER_ROWS = ("helpers", "helpers_expected")  # with them: "helpers_failed", which names one


def _indexed():
    """``{(document, first key): rules}``."""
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


def normalized():
    """``RUN_DEPENDENT`` as JSON rows: ``{"in", "path", "how", "reason"}``."""

    def text(part):
        return "|".join(part) if isinstance(part, tuple) else part

    return [
        {
            "in": list(rule.where),
            "path": ".".join(text(part) for part in rule.path),
            "how": rule.how,
            "reason": rule.reason,
        }
        for rule in RUN_DEPENDENT
    ]


def uid_key(uid):
    """A SolutionUID as TensileLite reads it, so that two spellings of one UID are one: the
    number, for an integer and for text its decoder accepts; else the text itself, which
    TensileLite would refuse and this module does not judge. ValueError without the decoder."""
    if type(uid) is int:
        return uid
    try:
        from tensilelite.SolutionIdGen import decode_solution_uid
    except ImportError as error:
        raise ValueError(f"TensileLite's SolutionUID decoder cannot be imported: {error}") from None
    try:
        return decode_solution_uid(uid)
    except (TypeError, ValueError):
        return uid


class _Job:
    """What normalizing a job's documents needs: where the job stood when it was built, the
    sealed audits, and its SolutionUIDs in their order of first appearance."""

    def __init__(self, given, job, documents, hashes):
        recorded = job.get("out_dir")
        if not isinstance(recorded, str) or not os.path.isabs(recorded) or len(recorded) < 2:
            raise ValueError(f"{given}: the job record does not say where the job was built")
        # The root the job recorded is the one its sealed paths are read against, wherever the
        # job is read from: a copy or a link is found through it, and no other path is touched.
        self.recorded = recorded
        self._roots = re.compile(f"{_BEFORE}{re.escape(recorded)}{_REST}")
        self.job, self.documents, self.hashes = job, documents, hashes
        session = (job.get("library_free") or {}).get("session")
        session = session if isinstance(session, dict) else {}
        self.lists_roots = isinstance(session.get("deny_roots"), list)
        # The directory whose entries a session's guard denies by itself: the work directory
        # a server allows around the job; for a session that allows no such directory, the
        # job's parent.
        allowed = [root for root in session.get("allowed_roots") or [] if isinstance(root, str)]
        self.around = set(filter(self._levels, allowed)) or {os.path.dirname(recorded)}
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

    def _inside(self, path):
        """``path`` from the job if it is the recorded job directory or a path inside it that
        is spelled without ``.``, ``..`` or an empty component; else None."""
        if path == self.recorded:
            return HERE
        rest = path[len(self.recorded) + 1 :]
        if path.startswith(self.recorded + "/") and not {"", ".", ".."} & set(rest.split("/")):
            return f"{HERE}/{rest}"
        return None

    def rooted(self, path):
        """A path the build wrote of one of its own files, from the job; any other value, a
        path that only begins like the job's included, as it is recorded."""
        if not isinstance(path, str):
            return path
        if HERE in path:  # it would read like a path of the job
            raise ValueError(f"{self.name}: a path holds the placeholder {HERE!r}")
        return self._inside(path) or path

    def _local(self, found):
        """A path of the job in a sentence, from the job; as it is written if it is spelled
        with ``.``, ``..`` or an empty component, which may lead out of the job."""
        rest = found.group(1)
        parts = rest.split("/")[1:]
        plain = not {"", ".", ".."} & set(parts[:-1] if parts[-1:] == [""] else parts)
        return HERE + rest if plain else found.group(0)

    def embedded(self, text):
        """A diagnostic with the job's path replaced wherever it stands between path
        boundaries, the random name of a staging directory in it and a helper's identity."""
        if not isinstance(text, str):
            return text
        if HERE in text:
            raise ValueError(f"{self.name}: a text holds the placeholder {HERE!r}")
        text = self._roots.sub(self._local, text) if "/" in text else text
        return _HELPER.sub("a helper", _STAGING.sub(HERE + r"\1*", text))

    def timeless(self, line):
        found = _STAMP.match(line) if isinstance(line, str) else None
        return self.embedded(line[found.end() :] if found else line)

    def derived(self, detail):
        """The job's ``detail`` masked, once it is what ``build_all`` joins from its rows."""
        rows = [*(self.job.get(_ROWS[0]) or []), *(self.job.get(_ROWS[1]) or [])]
        failed = [
            f"{_named(_library(row, row=True))}: {row['error']}" for row in rows if row["error"]
        ]
        if detail != "; ".join(failed)[:2000]:
            raise ValueError(f"{self.name}: its detail is not the errors of its rows")
        return RUN

    def tail(self, check):
        """A build check with the lines kept of its output reduced to what they mean: the
        summary, written from the counts the check recorded, and every other line that is
        not progress output. Which of its last lines the six kept ones are follows how
        often a progress bar was drawn, so a summary line among them is not compared."""
        if not isinstance(check, dict) or not isinstance(check.get("tail"), list):
            return check
        keep, reject = check.get("keep"), check.get("reject")
        summary = []
        if type(keep) is int and type(reject) is int:  # as TensileLite prints them
            total = f"Total  {keep + reject} solutions"
            summary = [total, f"Keep   {keep} solutions", f"Reject {reject} solutions"]
        said = {" ".join(line.split()) for line in summary}
        other = [
            self.embedded(line)
            for line in check["tail"]
            if not isinstance(line, str)
            or not (_PROGRESS.match(line) or " ".join(line.split()) in said)
        ]
        return {**check, "tail": [*summary, *other]}

    # --- the session's guard -------------------------------------------------------------------

    def _levels(self, path):
        """How many directories above the job ``path`` is, if it is one of them; else 0."""
        levels, above = 0, self.recorded
        while os.path.dirname(above) != above:
            levels, above = levels + 1, os.path.dirname(above)
            if above == path:
                return levels
        return 0

    def _placed(self, path, around=True, file=False):
        """A path of the session's guard, from the job if it is in the job or (``around``) is a
        directory around it, at whatever depth (``file``: a file in one); else as it is."""
        if not isinstance(path, str):
            return path
        if HERE in path:
            raise ValueError(f"{self.name}: a path holds the placeholder {HERE!r}")
        if self._inside(path):
            return self._inside(path)
        if around and self._levels(os.path.dirname(path) if file else path):
            return f"{HERE}/.." + (f"/{os.path.basename(path)}" if file else "")
        return path

    def beside(self, value):
        if isinstance(value, list):  # a set of roots, which the build sorted as it stood there
            return sorted({self._placed(root) for root in value}, key=str)
        return self._placed(value, file=True)

    def unbeside(self, roots):
        """Denied roots without the entries a guard denies by itself (``around``). A denied
        directory around the job stays the path it is: which one it is decides what is denied."""
        if not isinstance(roots, list):
            return roots
        kept = {
            self._placed(root, around=False)
            for root in roots
            if not (isinstance(root, str) and os.path.dirname(root) in self.around)
        }
        return sorted(kept, key=str)

    def listed(self, count):
        return RUN if self.lists_roots else count

    # --- audits --------------------------------------------------------------------------------

    def audited(self, record):
        """The name of the audit a library record names, once it is checked: sealed, clean,
        under the job's ``audit/`` and of the record's own worker."""
        audit = record.get("library_free_audit")
        audit = audit if isinstance(audit, dict) else {}
        name = f"audit/{Path(str(audit.get('file'))).name}"
        sealed = self.documents.get(name)
        if (
            audit.get("file") != f"{self.recorded}/{name}"
            or audit.get("library_free") is not True
            or audit.get("violations") != 0
            or not _clean(sealed)
            or type(audit.get("pid")) is not int
            or sealed.get("pid") != audit["pid"]
            or name in self.audits
        ):
            raise ValueError(
                f"{self.name}: its library-free audit is not sealed, clean and its own"
            )
        self.audits.add(name)
        return name

    def unhelped(self, audit):
        """A ``library_free_audit`` without its helper rows, once each is accounted for by a
        sealed audit: the rule of ``helpers.unaccounted``, on the bytes the freeze hashed."""
        if not isinstance(audit, dict):
            return audit
        if set(audit) & set(_HELPER_ROWS):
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
        gone = (*_HELPER_ROWS, "helpers_failed")
        return {key: value for key, value in audit.items() if key not in gone}

    def _helper(self, row, index, name):
        """Why a helper row is not accounted for by the sealed audit ``name``, or None."""
        if not isinstance(row, dict) or row.get("helper") != index:
            return "is not listed"
        if row.get("exit") != 0:
            return f"exited with {row.get('exit')}"
        summary = row.get("audit")
        if not isinstance(summary, dict) or summary.get("file") != f"{self.recorded}/{name}":
            return "recorded no audit of its own"
        if summary.get("library_free") is not True or summary.get("violations") != 0:
            return "reported an audit that is not clean"
        sealed = self.documents.get(name)
        if not _clean(sealed):
            return "has no sealed, clean audit"
        if type(row.get("pid")) is not int or sealed.get("pid") != row["pid"]:
            return "has the audit of another process"
        if summary.get("sha256") != self.hashes[name]:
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
        if isinstance(value, float) and not math.isfinite(value):
            return {NONFINITE: repr(value)}  # a view is valid JSON
        return value

    def lines(self, name, data, uids):
        """The text of a logic file, line by line, with the SolutionUID of each solution
        (``uids``: as the freeze reads them, in file order) replaced by its ordinal.

        ValueError unless every solution is a mapping that holds its UID once, as one plain or
        quoted scalar on one line right after its key: nothing else of the text is replaced,
        and a UID that comes from an alias, a merge or a second key is no solution's own."""
        import yaml

        self.name = name
        top, _, key = _LOGIC_UID.path
        try:
            text = data.decode("utf-8")
            node = yaml.compose(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
            lists = _pairs(node, top, yaml)
            if len(lists) != 1 or not isinstance(lists[0][1], yaml.SequenceNode):
                raise ValueError(f"not one {top} list")
            listed = lists[0][1]
            if len(listed.value) != len(uids):
                raise ValueError(
                    f"{len(listed.value)} solutions where the freeze reads {len(uids)}"
                )
            # An alias stands for a node that is written elsewhere: the list after its key
            # and every solution inside the list, in order, are written where they are read.
            pieces, done, last = [], 0, listed.start_mark.index  # text spliced; mapping ended
            if last < lists[0][0].end_mark.index:
                raise ValueError(f"the {top} list is an alias")
            for solution, uid in zip(listed.value, uids):
                held = _pairs(solution, key, yaml)
                if len(held) != 1 or not isinstance(held[0][1], yaml.ScalarNode):
                    raise ValueError(f"a solution that does not hold one {key} of its own")
                after, start = held[0][0].end_mark.index, held[0][1].start_mark.index
                end = held[0][1].end_mark.index
                spelled = (
                    (str(uid), f"'{uid}'", f'"{uid}"') if isinstance(uid, str) else (str(uid),)
                )
                inside = last <= solution.start_mark.index <= after <= start
                if not inside or solution.end_mark.index > listed.end_mark.index:
                    raise ValueError(f"the solution of {key} {uid!r} is an alias")
                if text[after:start].strip() != ":" or text[start:end] not in spelled:
                    raise ValueError(f"{text[start:end]!r} is not the {key} {uid!r} alone")
                pieces += [text[done:start], self.ordinal(uid)]
                done, last = end, max(end, solution.end_mark.index)
        except (yaml.YAMLError, UnicodeDecodeError) as error:
            raise ValueError(f"{name}: not a logic file: {error}") from None
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        return "".join([*pieces, text[done:]]).split("\n")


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
    DIAGNOSED: _Job.embedded,
    DERIVED: _Job.derived,
    ROOTED: _Job.rooted,
}


def _pairs(node, name, yaml):
    """``[(key node, value node)]`` of the key ``name`` in a composed YAML mapping."""
    if not isinstance(node, yaml.MappingNode):
        return []
    scalar = yaml.ScalarNode
    return [pair for pair in node.value if isinstance(pair[0], scalar) and pair[0].value == name]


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


def _plain(name):
    """Whether ``name`` is the one way to write a relative path to a place inside a job."""
    parts = PurePosixPath(name).parts if isinstance(name, str) else ()
    return bool(parts) and "/".join(parts) == name and not {".", "..", "/"} & set(parts)


def _within(root, name):
    """The file ``name`` of the job in ``root``; ValueError unless the name is the one way to
    write a relative path to a file inside it that is no link."""
    if not _plain(name) or (root / name).resolve() != root / name or not (root / name).is_file():
        raise ValueError(f"{name!r} is not a file of the job")
    return root / name


def _read(path):
    """The bytes of a regular file, opened without following a link and without waiting for
    the writer of a pipe; ValueError for anything else."""
    fd = os.open(path, os.O_RDONLY | _OPEN)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{path} is not a regular file")
        chunks = []
        while True:
            chunks.append(os.read(fd, 1 << 20))
            if not chunks[-1]:
                return b"".join(chunks)
    finally:
        os.close(fd)


def _regular(root):
    """ValueError unless every file the freeze check opens in the job is a regular file of the
    job that no link leads to: a pipe would be read for ever, a link leads elsewhere. These are
    the freeze's own three files, the job record, the records, audits and form rows it finds,
    and the logic files its list names. The names are checked before the freeze check reads,
    not its open files: a file exchanged in between is not seen. (This module opens what it
    reads itself without following a link or waiting, and checks what it opened.)"""

    def check(names):
        for name in names:
            try:
                mode = os.lstat(root / name).st_mode
            except FileNotFoundError:
                continue  # the freeze check says what is missing
            if not stat.S_ISREG(mode) or (root / name).resolve() != root / name:
                raise ValueError(f"{root}: {name} is not a regular file of the job")

    names = [freeze.MARK, FROZEN, freeze.LIST, JOB, SCOPE]
    for pattern in ("*/record_*.json", "audit/*.json", FORMS):
        names += sorted(path.relative_to(root).as_posix() for path in root.glob(pattern))
    check(names)
    try:
        lines = _read(root / freeze.LIST).decode().splitlines()
        sealed = json.loads(_read(root / FROZEN))
    except (OSError, ValueError):
        return  # the freeze check says what is missing or unreadable
    listed = [line.split("  ", 1)[1] for line in lines if "  " in line]
    for name in listed:
        if not _plain(name):
            raise ValueError(f"{root}: {freeze.LIST} names {name!r}, which is no file of the job")
    check(listed)
    if not isinstance(sealed, dict) or (sealed.get("job_record") or {}).get("file") != JOB:
        raise ValueError(f"{root}: the freeze does not seal {JOB} as its job record")


def view(job_dir):
    """The canonical view of the finished job in ``job_dir``: ``{name in the job: document}``,
    a JSON document as its values and a logic file as its lines.

    ValueError, with the reason, for a job this module cannot vouch for: a directory without
    a job record; a file of the job that is a pipe, a link or anything else than a regular
    file; a freeze that does not verify; a file that cannot be parsed; a job record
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
        _regular(given.resolve())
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
    sealed = _read(root / FROZEN)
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
    # The one file of a view that the freeze does not seal: it must be the sealed scope.
    scope = _json(SCOPE, _read(_within(root, SCOPE)))
    if not _equal(scope, job.get("scope")) or not _equal(scope, frozen.get("scope")):
        raise ValueError(f"{given}: {SCOPE} is not the scope the job and its freeze hold")
    forms = (job.get("coverage") or {}).get("variants") or {}
    if (FORMS in files or "rows_file" in forms or "rows_sha256" in forms) and (
        FORMS not in files
        or forms.get("rows_file") != FORMS
        or forms.get("rows_sha256") != hashes[FORMS]
    ):
        raise ValueError(f"{given}: {FORMS} is not the form rows the gate recorded")
    context = _Job(given, job, documents, hashes)
    # One record per row, in the planned order of the job's rows.
    by_library = {}
    for name, record in sorted(records.items()):
        if by_library.setdefault(_library(record), name) != name:
            raise ValueError(f"{name}: a second record of {_named(_library(record))}")
    planned, wrote = [], {group: set() for group in _ROWS}
    for group in _ROWS:
        for row in job.get(group) or []:
            key = _library(row, row=True)
            if key not in by_library:
                raise ValueError(f"{given}: no record, or two rows, of {_named(key)}")
            planned.append((by_library.pop(key), row))
            if row.get("logic_file"):
                wrote[group].add(planned[-1][0])
    if by_library:
        raise ValueError(f"{sorted(by_library.values())[0]}: a record of no row of the job")
    # One freeze entry per published row, each with a logic file of its own; and the files
    # the workers reported writing are exactly the sealed ones, with their sealed hashes.
    entries = [*check["published"], *check["mx_published"]]
    published = {item["record"]: item for item in entries}
    if (
        len(published) != len(entries)
        or len({item["file"] for item in entries}) != len(entries)
        or any({i["record"] for i in check[e]} != wrote[g] for e, g in zip(_PUBLISHED, _ROWS))
    ):
        raise ValueError(f"{given}: its published libraries are not its rows with a logic file")
    written = {name: sha for name, sha in hashes.items() if name not in (JOB, FORMS)}
    written.update({item["file"]: item["sha256"] for item in entries})
    if job.get("written") != written:
        raise ValueError(f"{given}: the files its workers wrote are not the files it seals")
    logic = {}
    for name, row in planned:
        record = records[name]
        context.name = name
        audit = context.audited(record)
        kernels = record.get("kernels") or []
        listed = [k.get("solution_uid") if isinstance(k, dict) else None for k in kernels]
        item = published.get(name)
        if item is None and (
            record.get("logic_file") or "sha256" in (record.get("validation") or {})
        ):
            raise ValueError(f"{name}: it names a logic file that the job does not publish")
        if item is not None:
            path = f"{context.recorded}/{item['file']}"
            if (
                _library(item, row=True) != _library(record)
                or not record.get("logic_file") == row.get("logic_file") == path
                or (record.get("validation") or {}).get("sha256") != item["sha256"]
                or (item.get("record_sha256"), item.get("audit")) != (hashes[name], audit)
                or item.get("audit_sha256") != hashes[audit]
                or not len(listed) == record.get("kernel_count") == row.get("kernels") > 0
            ):
                raise ValueError(f"{name}: the freeze entry, the row and the record disagree")
            data = _read(_within(root, item["file"]))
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
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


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
    """A value as a difference shows it: itself if short, else the start of its JSON with its
    length and sha256, so that two long values never read the same."""
    text = _canonical(value)
    if len(text) <= length:
        return value
    sha = hashlib.sha256(text.encode()).hexdigest()[:12]
    return f"{text[:length]}... ({len(text)} characters of JSON, sha256 {sha})"


def _same(a, b):
    """Whether two values that are not both mappings or both lists print the same JSON."""
    if type(a) is not type(b) or isinstance(a, (dict, list)):
        return False
    return repr(a) == repr(b) if isinstance(a, float) else a == b  # -0.0 is not 0.0


def _equal(a, b):
    return next(_differences(a, b), None) is None


def _differences(a, b, path=()):
    """``(path, a's value, b's value)`` wherever two documents differ, depth first."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            if key in a and key in b:
                yield from _differences(a[key], b[key], (*path, key))
            else:
                yield (*path, key), a.get(key, _GONE), b.get(key, _GONE)
    elif isinstance(a, list) and isinstance(b, list):
        for index in range(max(len(a), len(b))):
            if index < len(a) and index < len(b):
                yield from _differences(a[index], b[index], (*path, index))
            else:
                yield (
                    (*path, index),
                    a[index] if index < len(a) else _GONE,
                    b[index] if index < len(b) else _GONE,
                )
    elif not _same(a, b):
        yield path, a, b


def compare(job_a, job_b, limit=LIMIT):
    """Whether two finished jobs are the same build: ``{"identical", "digests", "verdicts",
    "differences", "difference_count", "time_limited", "normalized"}``.

    ``differences`` holds the first ``limit`` places the two views differ in: ``file``,
    ``path`` (a key path; the line, in a logic file), ``library`` if the place is one's
    (``library_b`` too, if it is another's in job B) and the values ``a`` and ``b``, of which
    the job that does not have the place has none. ``time_limited`` lists the libraries of
    either job whose minimum-cover solve stopped on its time limit (``time_limited``): they
    are compared like everything else, and such a solve is a likely cause of a difference
    there. ``normalized`` is ``RUN_DEPENDENT``. ValueError if either job cannot be viewed
    (``view``).
    """
    views = [view(job_a), view(job_b)]
    digests = [digest(found) for found in views]
    owners = [_owners(found) for found in views]
    found, count = [], 0
    for path, a, b in _differences(*views):
        count += 1
        if len(found) < limit:
            mine, other = (each.get(path[:1]) or each.get(path[:3]) for each in owners)
            found.append(
                {
                    "file": path[0],
                    **({"library": mine or other} if mine or other else {}),
                    **({"library_b": other} if mine and other and mine != other else {}),
                    "path": _text(path),
                    **({} if a is _GONE else {"a": _brief(a)}),
                    **({} if b is _GONE else {"b": _brief(b)}),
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
        description="Compare two frozen zero-shot jobs (exit 0 and 'identical: DIGEST': the "
        "same build; exit 1 and 'different: ...': they differ), or print the digest of one. "
        "Exit 2: a job cannot be viewed, or another error of this command.",
        epilog="Python itself exits 1 if it cannot import the package: read the first word of "
        "the output, not the status alone. The output is valid JSON with --json and --view.",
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
                text = json.dumps(found, indent=1, sort_keys=True, allow_nan=False)
        else:
            result = compare(args.job_a, args.job_b, max(0, args.limit))
            text = _report(result)
        if args.json and not args.view:
            text = json.dumps(result, indent=1, allow_nan=False)
        print(text)
        for item in result["time_limited"] if not args.json else ():
            where = f"job {item['job']}, " if "job" in item else ""
            status = item["integer_status"]
            print(
                f"time-limited minimum cover ({where}{item['library']}): {status}", file=sys.stderr
            )
        sys.stdout.flush()
    except Exception as error:  # noqa: BLE001 - exit 1 must only ever mean that two jobs differ
        why = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
        print(f"identity: {why}", file=sys.stderr)
        return 2
    return 0 if args.job_b is None or result["identical"] else 1


def _report(result):
    """The lines a comparison prints: "identical" or "different" with the digests, then each
    difference."""
    if result["identical"]:
        return f"identical: {result['digests'][0]}"
    lines = [f"different: {result['digests'][0]} {result['digests'][1]}"]
    for item in result["differences"]:
        library = " and ".join(item[name] for name in ("library", "library_b") if name in item)
        sides = " | ".join(repr(item[side]) if side in item else ABSENT for side in "ab")
        lines.append(f"  {item['file']}{library and f' ({library})'}: {item['path']}: {sides}")
    more = result["difference_count"] - len(result["differences"])
    if more > 0:
        lines.append(f"  and {more} more")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
