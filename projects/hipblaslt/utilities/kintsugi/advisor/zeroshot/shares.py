# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build one zero-shot job as N independent shares, on any hosts, and merge them.

No host shares anything with another while it builds. ``driver --out JOB --share K/N`` is an
ordinary build on one host that plans the whole job, as any build does, and builds the K-th
of N shares of it: the libraries are dealt in start order (longest first), library i to
share ``i mod N + 1``. It writes into a directory of its own,
``JOB.shares/K-of-N/<nonce>/``, made by one exclusive step, and nothing outside it; its
records name the paths the files will have in JOB (``driver._worker`` with a stage). When
everything of the share has ended it writes one file last, whole and exclusively,
``outcome.json``: the digest of the plan, each library's record with the sha256 of every
file it wrote, every file the share's directory holds then, with its sha256, what the host is
(``fingerprint``) and what the session's guard recorded. A share without that file is not
complete.

``driver --out JOB --merge-shares N`` plans the job itself, takes for every share its first
complete attempt that is of this plan and of a host like this one, and reads and hashes
every file of it against its outcome before it creates anything: the directory must hold
exactly the files the outcome lists, with those bytes. It then makes JOB, in one
exclusive step (a JOB that exists is refused: a job has one writer, ever), copies the
libraries in plan order, checking the bytes it copied, and goes on as any build does after
synthesis: the late form libraries, the gate, the job record, the freeze.

A host that dies, an allocation that is cancelled, a share that is killed: that share has
no outcome. It is built again, into a new directory (the old one is never read), and then
the job is merged. Nothing waits for anything, so there is no lease, heartbeat or claim.
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import platform
import re
import stat
from pathlib import Path

SCHEMA = "kintsugi.shares/1"
SUFFIX = ".shares"  # JOB.shares holds the shares of JOB
OUTCOME = "outcome.json"  # the last file of a share: without it the share is not complete
AUDIT = "library-free-audit.json"  # the session audit of the process that built a share
TREE = "tree"  # a share's files, under the names they have in the job
MOST = 1 << 28  # bytes of an outcome, and of a file of a library
# No link is followed, and what is not a regular file (a pipe) is opened without waiting.
_READ = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
_INTO = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_DIRECTORY", 0)


class ShareError(RuntimeError):
    """A share that cannot be built, or shares that cannot be merged."""


def parse(text):
    """``(K, N)`` of ``"K/N"``, share K of N; ValueError unless 1 <= K <= N."""
    found = re.fullmatch(r"([0-9]+)/([0-9]+)", str(text))
    share, shares = (int(part) for part in found.groups()) if found else (0, 0)
    if not 1 <= share <= shares:
        raise ValueError(f"a share is K/N with 1 <= K <= N, not {text!r}")
    return share, shares


def home(job):
    """The directory beside ``job`` that holds its shares. The job's path is resolved, as
    a build resolves it: records name the job by that path."""
    job = Path(job).resolve()
    return job.with_name(job.name + SUFFIX)


# --- what a host is --------------------------------------------------------------------------


def cpu_model():
    """The CPU model of this host as its kernel names it, else its machine type."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as lines:
            for line in lines:
                name, _, value = line.partition(":")
                if name.strip() in ("model name", "cpu model", "Processor") and value.strip():
                    return " ".join(value.split())
    except OSError:
        pass
    return platform.processor() or platform.machine() or None


def _package_digest(apart=()):
    """sha256 over every file of the installed package (data files too), tests aside, and
    aside from what lies under the directories ``apart``: a job, its shares or a cache that
    someone put inside the package is no part of it."""
    from .provenance import PACKAGE, sha256_file

    apart = [Path(os.path.abspath(path)) for path in apart if path]
    digest = hashlib.sha256()
    for path in sorted(PACKAGE.rglob("*")):
        relative = path.relative_to(PACKAGE)
        if {"tests", "__pycache__"} & set(relative.parts) or not path.is_file():
            continue
        if any(root == path or root in path.parents for root in apart):
            continue
        digest.update(f"{relative.as_posix()}\0{sha256_file(path)}\0".encode())
    return digest.hexdigest()


def _compiler():
    """The ROCm compiler TensileLite derives and assembles kernels with, as this host
    resolves it: the name and the sha256 of the file it is, through any link. Two compilers
    can answer the capability probes alike and still take different kernels."""
    from tensilelite.Kintsugi import logic_loader

    from .provenance import sha256_file

    found = logic_loader.validateToolchain(logic_loader.ToolchainDefaults.CXX_COMPILER)
    path = os.path.realpath(found)
    return {"name": os.path.basename(path), "sha256": sha256_file(path)}


def _denied():
    """What the guards of this host deny besides a build's own roots, as they resolve it
    (``guard.LibraryFree``, ``driver.main``): a path that is not absolute names another
    directory on a host that runs elsewhere."""
    extra = os.environ.get("KINTSUGI_DENY_PATHS", "")
    logic = os.environ.get("KINTSUGI_LOGIC_ROOT")
    return {
        "deny_paths": sorted({os.path.abspath(path) for path in extra.split(os.pathsep) if path}),
        "logic_root": os.path.abspath(logic) if logic else None,
    }


def host_settings():
    """The ``KINTSUGI_*`` variables that only say what one host may use (its CPUs, its
    memory per worker, where its caches are): they change no library."""
    from . import budget, coverage, mx

    return (
        budget.LIMIT_VARIABLE,
        budget.WORKER_MEMORY_VARIABLE,
        coverage.CACHE_ENV,
        mx.WORKERS_ENV,
        "KINTSUGI_CACHE_DIR",
    )


def fingerprint(arch, job=None):
    """What a library's record depends on besides its task, as this host has it.

    ``{part: value}``: the toolchain (``provenance.toolchain``) and the compiler it is
    probed with, the generator, the Kintsugi sources and every other file of the package
    (what lies under ``job`` and its shares aside), the scorer module, which must be there
    and answer for ``arch``, and what its probe says of ``arch``, the Python, NumPy and SciPy
    versions, the CPU model, the sha256 of every ``KINTSUGI_*`` variable but
    ``host_settings``, and what this host's guards deny. A part that cannot be read is None.
    """
    from importlib import metadata

    from . import coverage, provenance
    from .scoring import probe_native

    def part(function, *arguments):
        try:
            return function(*arguments)
        except Exception:  # noqa: BLE001 - a part without a value is reported as missing
            return None

    def version(name):
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            return None

    toolchain = part(provenance.toolchain, arch) or {}
    scorer = part(coverage.scorer_digest, arch)
    answers = (part(lambda: probe_native(arch=arch)) or {}).get("available") is True
    apart = [job, home(job), part(coverage._cache_dir)] if job else [part(coverage._cache_dir)]
    skipped = host_settings()
    found = {
        "toolchain": toolchain if toolchain.get("status") == "ok" else None,
        "compiler": part(_compiler),
        "generator": part(coverage.generator_digest),
        "sources": part(coverage.source_digest),
        "package": part(_package_digest, apart),
        "scorer": scorer if answers and scorer != "unavailable" else None,
        "profile": part(coverage.profile_digest, arch),
        "python": platform.python_version(),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "cpu": cpu_model(),
        "settings": {
            name: hashlib.sha256(value.encode()).hexdigest()
            for name, value in sorted(os.environ.items())
            if name.startswith("KINTSUGI_") and name not in skipped
        },
        "guard": _denied(),
    }
    return json.loads(json.dumps(found))


def differences(mine, theirs, mixed_cpus=False):
    """The parts in which two fingerprints differ, a part of a part by its name;
    ``mixed_cpus`` leaves the CPU model out."""
    found = []
    for name in sorted(mine.keys() | theirs.keys()):
        first, second = mine.get(name), theirs.get(name)
        if first == second or (mixed_cpus and name == "cpu"):
            continue
        if isinstance(first, dict) and isinstance(second, dict) and name != "toolchain":
            found += [
                f"{name}: {key}"
                for key in sorted(first.keys() | second.keys())
                if first.get(key) != second.get(key)
            ]
        else:
            found.append(name)
    return found


# --- files -----------------------------------------------------------------------------------


def _canonical(value):
    """One text for one value: the tagged encoding of the coverage cache (a tuple stays a
    tuple), with sorted keys."""
    from . import coverage

    return json.dumps(coverage._encode(value), sort_keys=True, separators=(",", ":"))


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key is given twice")
    return found


def _read(path, most=MOST, inside=None, name=None):
    """The bytes of the regular file ``path`` itself (no link is followed), ``most`` at most;
    ``inside``: the open directory ``path`` is a name of. ShareError for anything else that
    is there; OSError if it cannot be opened."""
    descriptor = os.open(path, _READ, dir_fd=inside)
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ShareError(f"{name or path} is not a file")
        chunks, size = [], 0
        while chunk := os.read(descriptor, 1 << 20):
            size += len(chunk)
            if size > most:
                raise ShareError(f"{name or path} holds more than {most} bytes")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _into(root, steps):
    """An open descriptor of the directory ``steps`` below ``root``. Each step, ``root``
    too, is opened in the directory before it as a directory that is no link: nothing on
    the way is followed, whatever is put there meanwhile. OSError if one is not there."""
    inside = os.open(root, _INTO)
    try:
        for step in steps:
            deeper = os.open(step, _INTO, dir_fd=inside)
            os.close(inside)
            inside = deeper
    except BaseException:
        os.close(inside)
        raise
    return inside


def _staged(tree, name):
    """The bytes of the file ``name`` of a share's tree. ShareError unless every directory
    down to it, ``tree`` itself too, is a real directory and it is a regular file."""
    steps = name.split("/")
    if any(step in ("", ".", "..") for step in steps):
        raise ShareError(f"{name} is not under real directories of its share")
    try:
        inside = _into(tree, steps[:-1])
        try:
            return _read(steps[-1], inside=inside, name=name)
        finally:
            os.close(inside)
    except OSError as error:
        raise ShareError(f"{name} cannot be read: {error}") from None


def _held(root):
    """The names of everything below ``root`` but its real directories, sorted; a link to
    a directory is a name, and no directory is listed through one (``_into``)."""
    found, left = [], [""]
    while left:
        inside = left.pop()
        descriptor = _into(root, inside.split("/") if inside else [])
        try:
            with os.scandir(descriptor) as entries:
                for entry in entries:
                    name = f"{inside}/{entry.name}" if inside else entry.name
                    (left if entry.is_dir(follow_symlinks=False) else found).append(name)
        finally:
            os.close(descriptor)
    return sorted(found)


def _written(arch, job, record):
    """``{name: sha256}`` of the files the library of ``record`` wrote, by their names in
    the job. ShareError unless they are exactly the files such a library writes (its
    record, its audit, its numbered helpers' audits and, if it has one, its logic file in
    its own directory), each with a sha256."""
    from . import driver, freeze

    written = record.get("written")
    if written is None and str(record.get("error", "")).startswith("worker: "):
        return {}  # its worker died: it reported nothing, as on one host
    plan = record.get("mx") if record.get("mx_library") else None
    case = plan.get("case") if isinstance(plan, dict) else None
    folder = driver.slug(str(record.get("type")))
    tag = driver.mx_module.tag(str(record.get("layout")), case)
    audit = f"audit/{folder}_{tag}"
    names = {f"{folder}/record_{tag}.json", f"{audit}.json"}
    found = record.get("library_free_audit")
    if type(found) is not dict or found.get("file") != str(Path(job) / f"{audit}.json"):
        raise ShareError("its record does not name the audit of its library in the job")
    for helper in found.get("helpers") or []:
        if type(helper) is dict and helper.get("audit"):
            if type(helper.get("helper")) is not int or helper["helper"] < 0:
                raise ShareError("its record does not number the helpers of its library")
            names.add(f"{audit}.helper-{helper['helper']}.json")
    logic = record.get("logic_file")
    if logic:
        path, problem = Path(str(logic)), record.get("problem_type")
        if (
            path.parent != Path(job) / folder
            or path.suffix not in freeze.LOGIC
            or path.name.startswith("record_")
            or (problem is not None and path.name != f"{arch}_{problem}.yaml")
        ):
            raise ShareError(f"its record names {logic}, which is no logic file of its library")
        names.add(f"{folder}/{path.name}")
    if type(written) is not dict or set(written) != names:
        raise ShareError("its record does not name exactly the files of its library")
    if not all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) for v in written.values()):
        raise ShareError("its record states no sha256 for a file it names")
    stated = {key: value for key, value in record.items() if key != "written"}
    text = (json.dumps(stated, indent=1, default=str) + "\n").encode()
    if _sha256(text) != written[f"{folder}/record_{tag}.json"]:
        raise ShareError("its record is not the record file it wrote")
    return written


class _Plan:
    """What a share and the merge of a job have in common: the job, how many shares it has,
    and, once the build has planned it (``plan``), the libraries in the order they are
    dealt and the digest of all that."""

    def __init__(self, job, shares):
        if type(shares) is not int or shares < 1:
            raise ValueError("a job has one share or more")
        self.job, self.shares = Path(job).resolve(), shares
        self.arch = self.tasks = self.digest = self.fingerprint = None
        from . import coverage

        cache = coverage._cache_dir()
        cache = Path(cache).resolve() if cache else None
        for root in (self.job, home(self.job)) if cache else ():
            if root == cache or root in cache.parents:
                raise ShareError(
                    f"the coverage cache {cache} lies inside {root}: a share writes into its "
                    "own directory only, and the job is its merge's to make"
                )

    def place(self, share):
        """The directory of the attempts of ``share``."""
        return home(self.job) / f"{share}-of-{self.shares}"

    def plan(self, arch, scope, tasks):
        """Take the build's plan: ``tasks`` is ``[label, layout, options]`` of every library
        in start order, with all its worker is given but what only its host decides.
        ShareError if this host cannot say what it is (``fingerprint``)."""
        self.arch, self.tasks = arch, [(label, layout) for label, layout, _ in tasks]
        self._cases = [
            (
                (options.get("mx") or {}).get("case")
                if not (options.get("mx") or {}).get("base")
                else None
            )
            for _, _, options in tasks
        ]
        document = {
            "schema": SCHEMA,
            "arch": arch,
            "job": str(self.job),
            "shares": self.shares,
            "scope": scope,
            "tasks": [[label, layout, options] for label, layout, options in tasks],
        }
        self.digest = _sha256(_canonical(document).encode())
        self.fingerprint = fingerprint(arch, self.job)
        missing = sorted(name for name, value in self.fingerprint.items() if value is None)
        if missing:
            raise ShareError(
                f"this host cannot state its {', '.join(missing)}: without each, no other "
                "host can be shown to build the same libraries"
            )

    def dealt(self, share):
        """The numbers, in the plan, of the libraries of ``share``."""
        return [number for number in range(len(self.tasks)) if number % self.shares == share - 1]


class Share(_Plan):
    """One share of a job: what ``driver.build_all(shares=...)`` builds of it, and where."""

    def __init__(self, job, share, shares):
        super().__init__(job, shares)
        if type(share) is not int or not 1 <= share <= shares:
            raise ValueError(f"share {share!r} is not one of {shares}")
        self.share, self.nonce, self.root, self.records = share, None, None, None

    def reserve(self):
        """Make this attempt's directory: a new one, by one exclusive step. Nothing of the
        share is written outside it."""
        if os.path.lexists(self.job):
            raise ShareError(f"{self.job} exists: its shares were merged, or it is another build's")
        place = self.place(self.share)
        try:
            os.makedirs(place, exist_ok=True)
            for _ in range(8):
                self.nonce = os.urandom(8).hex()
                try:
                    os.mkdir(place / self.nonce)
                    break
                except FileExistsError:
                    continue
            else:
                raise ShareError(f"no new directory could be made in {place}")
        except OSError as error:
            raise ShareError(f"no directory of the share can be made in {place}: {error}") from None
        self.root = place / self.nonce
        return self.root

    @property
    def tree(self):
        """Where the libraries of this share write, under the names they have in the job."""
        return self.root / TREE

    def mine(self, ordered):
        """Of the libraries ``ordered`` as the plan has them, those of this share."""
        return [ordered[number] for number in self.dealt(self.share)]

    def built(self, records):
        """Take the records of this share's libraries, as their workers returned them."""

        def number(record):
            case = (record.get("mx") or {}).get("case") if record.get("mx_library") else None
            for found in self.dealt(self.share):
                if (*self.tasks[found], self._cases[found]) == (
                    record.get("type"),
                    record.get("layout"),
                    case,
                ):
                    return found
            raise ShareError(
                f"a record of {record.get('type')} {record.get('layout')}, "
                "which is no library of this share"
            )

        self.records = sorted(((number(record), record) for record in records), key=lambda r: r[0])
        if [found for found, _ in self.records] != self.dealt(self.share):
            raise ShareError("the records of the share are not one of each of its libraries")

    def finish(self, session=None):
        """Write the share's outcome, last and whole, and never in place of another: the
        share is complete with it. ``session``: what the guard of this process recorded
        (the sha256 of its audit, its violation count); None if it ran under none.
        Returns ``{share, shares, nonce, directory, outcome_sha256, libraries, failed}``."""
        from ...schema import atomic_write
        from . import coverage

        if self.records is None:
            raise ShareError("the share was not built")
        try:
            libraries = [
                {
                    "task": number,
                    "type": record.get("type"),
                    "layout": record.get("layout"),
                    "record": coverage._encode(record),
                }
                for number, record in self.records
            ]
        except TypeError as error:
            raise ShareError(f"a record of the share cannot be written: {error}") from None
        # Everything the directory holds now, the libraries' own files marked: the merge
        # takes the share only as it is at this moment.
        published = {
            f"{TREE}/{name}": sha256
            for _, record in self.records
            for name, sha256 in (record.get("written") or {}).items()
        }
        try:
            held = {name: _sha256(_staged(self.root, name)) for name in _held(self.root)}
        except OSError as error:
            raise ShareError(f"the share's directory cannot be read: {error}") from None
        for name, sha256 in sorted(published.items()):
            if held.get(name) != sha256:
                raise ShareError(f"{name} is not the file its library reported writing")
        document = {
            "schema": SCHEMA,
            "share": self.share,
            "shares": self.shares,
            "nonce": self.nonce,
            "job": str(self.job),
            "plan": self.digest,
            "host": platform.node() or None,
            "fingerprint": self.fingerprint,
            "libraries": libraries,
            "files": {
                name: {"sha256": sha256, "published": name in published}
                for name, sha256 in sorted(held.items())
            },
            "session": session,
        }
        data = (json.dumps(document, indent=1, default=str) + "\n").encode()
        atomic_write(self.root / OUTCOME, data, overwrite=False)
        return {
            "share": self.share,
            "shares": self.shares,
            "nonce": self.nonce,
            "directory": str(self.root),
            "outcome_sha256": _sha256(data),
            "libraries": len(self.records),
            "failed": [
                f"{record.get('type')} {record.get('layout')}: {record.get('error') or record.get('outcome')}"
                for _, record in self.records
                if record.get("outcome") != "accepted"
            ],
        }


class Merge(_Plan):
    """The merge of a job's shares: what ``driver.build_all(shares=...)`` takes instead of
    building the libraries of its first pass. ``mixed_cpus``: shares built on another CPU
    model are taken (recorded). ``owned``: called once this merge has made the job."""

    def __init__(self, job, shares, mixed_cpus=False, owned=None):
        super().__init__(job, shares)
        self.mixed_cpus, self._owned, self._taken = bool(mixed_cpus), owned, None
        if os.path.lexists(self.job):  # before anything is read
            raise ShareError(f"{self.job} exists: a job is made once, by one merge of its shares")

    def _attempt(self, share, root):
        """The outcome of one complete attempt, checked whole: of this job, plan and share,
        of a host like this one, and its directory holding exactly the files the outcome
        lists, with those bytes, the libraries' own among them. ShareError says what is not."""
        if not stat.S_ISDIR(os.lstat(root).st_mode):
            raise ShareError("it is no directory of its own (a link, or a file)")
        data = _staged(root, OUTCOME)
        try:
            outcome = json.loads(data, object_pairs_hook=_object)
        except ValueError as error:
            raise ShareError(f"its outcome is not one JSON object: {error}") from None
        from . import coverage

        wanted = (SCHEMA, share, self.shares, root.name, self.digest)
        names = ("schema", "share", "shares", "nonce", "plan")
        if type(outcome) is not dict:
            raise ShareError("its outcome is of another plan, job or share")
        if outcome.get("job") != str(self.job):  # the records carry the path, and the plan
            raise ShareError(
                f"it was built for the job {str(outcome.get('job'))[:300]!r}: every host must "
                f"resolve the job to one path, and this one resolves it to {self.job}"
            )
        if tuple(outcome.get(name) for name in names) != wanted:
            raise ShareError("its outcome is of another plan, job or share")
        theirs = outcome.get("fingerprint")
        differs = differences(
            self.fingerprint, theirs if type(theirs) is dict else {}, self.mixed_cpus
        )
        if differs:
            raise ShareError(f"it was built by a host that differs in {', '.join(differs)}")
        files = outcome.get("files")
        if type(files) is not dict or not all(
            type(entry) is dict
            and type(entry.get("published")) is bool
            and type(entry.get("sha256")) is str
            and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
            for entry in files.values()
        ):
            raise ShareError("its outcome does not list the files of the share")
        libraries = outcome.get("libraries")
        if type(libraries) is not list or [
            entry.get("task") if type(entry) is dict else None for entry in libraries
        ] != self.dealt(share):
            raise ShareError("its outcome does not hold exactly the libraries of its share")
        found = []
        for entry in libraries:
            record = coverage._decode(entry.get("record"))
            label, layout = self.tasks[entry["task"]]
            case = (
                (record.get("mx") or {}).get("case")
                if type(record) is dict and record.get("mx_library")
                else None
            )
            if type(record) is not dict or (record.get("type"), record.get("layout"), case) != (
                label,
                layout,
                self._cases[entry["task"]],
            ):
                raise ShareError(f"its record of library {entry['task']} is of another library")
            try:
                written = _written(self.arch, self.job, record)
            except ShareError as error:
                raise ShareError(f"{label} {layout}: {error}") from None
            found.append((entry["task"], record, written))
        named = {
            f"{TREE}/{name}": sha256 for _, _, written in found for name, sha256 in written.items()
        }
        if named != {name: entry["sha256"] for name, entry in files.items() if entry["published"]}:
            raise ShareError("its outcome does not mark exactly the files its records name")
        session = outcome.get("session")
        if session is not None:
            clean = type(session) is dict and type(session.get("violations")) is int
            if not clean:
                raise ShareError("its outcome states no violation count of its session")
            stated = (files.get(AUDIT) or {}).get("sha256")
            if session.get("sha256") is not None and session["sha256"] != stated:
                raise ShareError("its session audit is not the file its outcome lists")
        # The directory holds exactly what the outcome lists, with those bytes: what was
        # there when the share ended, and nothing that came, went or changed since.
        there = set(_held(root)) - {OUTCOME}
        for name in sorted(there | files.keys()):
            if name not in files:
                raise ShareError(f"{name} is in the share, and its outcome does not list it")
            if name not in there:
                raise ShareError(f"{name} is listed in its outcome and is not in the share")
            if _sha256(_staged(root, name)) != files[name]["sha256"]:
                raise ShareError(f"{name} is not the bytes its outcome states")
        host = outcome.get("host")
        return {
            "share": share,
            "host": host if type(host) is str else None,
            "nonce": root.name,
            "root": root,
            "outcome_sha256": _sha256(data),
            "libraries": found,
            "session": session,
            "fingerprint_sha256": _sha256(_canonical(theirs).encode()),
            "cpu": theirs.get("cpu"),
        }

    def check(self):
        """Choose, for every share, its first complete attempt (by the name of its
        directory) that is whole and of this plan, having read and hashed every file of
        it. Nothing is created. ShareError names every share that has none, with the
        reason: those are the shares to build again."""
        taken, again = {}, []
        for share in range(1, self.shares + 1):
            passed = []
            try:
                attempts = sorted(os.listdir(self.place(share)))
            except OSError:
                attempts = []
            complete = [
                name for name in attempts if os.path.lexists(self.place(share) / name / OUTCOME)
            ]
            for name in complete:
                try:
                    taken[share] = self._attempt(share, self.place(share) / name)
                    break
                except (
                    ShareError,
                    OSError,
                    ValueError,
                    LookupError,
                    TypeError,
                    AttributeError,
                    RecursionError,
                ) as error:
                    passed.append({"nonce": name, "reason": str(error)[:500]})
            if share not in taken:
                why = "; ".join(f"{p['nonce']}: {p['reason']}" for p in passed)
                again.append(f"{share} ({why or 'no complete attempt'})")
                continue
            taken[share].update(complete=len(complete), passed_over=passed)
        if again:
            raise ShareError(
                f"{self.job} cannot be merged; build again share {', '.join(again)} of {self.shares}"
            )
        names = collections.Counter(
            name
            for found in taken.values()
            for _, _, written in found["libraries"]
            for name in written
        )
        twice = sorted(name for name, count in names.items() if count > 1)
        if twice:
            raise ShareError(f"{twice[0]} is written by two libraries: no job holds both")
        self._taken = taken

    def make(self):
        """Make the job's directory: the one step only one merge can take."""
        if self._taken is None:
            raise ShareError("the shares were not checked")
        try:
            os.mkdir(self.job)
        except FileExistsError:
            raise ShareError(
                f"{self.job} exists: a job is made once, by one merge of its shares"
            ) from None
        if self._owned is not None:
            self._owned()

    def take(self):
        """Copy every library into the job, in plan order, and return their records in that
        order. A file enters the job only with the bytes its record states: it is hashed
        as it is copied, and a share that changed since it was checked ends the merge
        (ShareError; the job directory then holds part of a job and is to be removed)."""
        by_task = {
            number: (found["root"], record, written)
            for found in self._taken.values()
            for number, record, written in found["libraries"]
        }
        records = []
        for number in range(len(self.tasks)):
            root, record, written = by_task[number]
            for name, sha256 in sorted(written.items()):
                try:
                    data = _staged(root / TREE, name)
                except ShareError:
                    data = None
                if data is None or _sha256(data) != sha256:
                    raise ShareError(
                        f"{name} of share {number % self.shares + 1} changed while the job was "
                        f"merged: remove {self.job} and merge again"
                    )
                target = self.job / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, "xb") as file:  # never in place of a file
                    file.write(data)
            records.append(record)
        return records

    def section(self):
        """The ``shards`` section of the job record: for each share the attempt that was
        taken (the host that built it, as it names itself, its directory's name, the sha256
        of its outcome, what its session's guard recorded), how many complete attempts
        there were and why any was passed over."""
        return {
            "schema": SCHEMA,
            "shares": self.shares,
            "plan": self.digest,
            "mixed_cpus": self.mixed_cpus,
            "fingerprint": self.fingerprint,
            "parts": [
                {
                    key: found[key]
                    for key in (
                        "share",
                        "host",
                        "nonce",
                        "outcome_sha256",
                        "session",
                        "fingerprint_sha256",
                        "cpu",
                        "complete",
                        "passed_over",
                    )
                }
                | {"libraries": len(found["libraries"])}
                for _, found in sorted(self._taken.items())
            ],
        }
