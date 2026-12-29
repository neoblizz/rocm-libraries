# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build one zero-shot job as N independent shares, on any hosts, and merge them.

No host shares anything with another while it builds. ``driver --out JOB --share K/N`` is an
ordinary build on one host that plans the whole job, as any build does, and builds the K-th
of N shares of it: the libraries are dealt in start order (longest first), library i to
share ``i mod N + 1``. It writes into a directory of its own,
``JOB.shares/K-of-N/<nonce>/``, made by one exclusive step, and nothing beside it; its
libraries are staged under ``tree/<the job's own name>/``, so every check that reads the
names on the way up from a file sees the job's name where a plain build has it, and its
records name the paths the files will have in JOB (``driver._worker`` with a stage). When
everything of the share has ended it writes one file last, whole and exclusively,
``outcome.json``: the digest of the plan, the libraries of the share by their numbers in it,
every file the share's directory holds then, with its sha256, and what the host is
(``fingerprint``). The outcome holds no record: each library's record, as its worker
returned it, is a file of the share (``records/<number>.json``), so an outcome is a few
hundred bytes for each library. A share without that file is not complete.

``driver --out JOB --merge-shares N`` plans the job itself, takes for every share its first
complete attempt that it can take, and creates nothing before every share is checked whole.
It trusts no summary a share states of itself: the directory must hold exactly the files
the outcome lists, with those bytes; every record, read from its file as it is hashed, must
be the record file its library wrote, be of the task
the merge's own plan has there and state the settings that plan gave its worker; every
audit is parsed from the bytes that were hashed, the session's too, and what the job says
of a share's session is derived from them. It then makes JOB, in one exclusive step (a JOB
that exists is refused: a job has one merge, ever), copies the libraries' own files in plan
order, checking the bytes it copies, and goes on as any build does after synthesis: the
late form libraries, the gate, the job record, the freeze.

A host that dies, an allocation that is cancelled, a share that is killed before its
outcome: that share is built again, into a new directory (the old one is never read), and
then the job is merged. Nothing waits for anything, so there is no lease, heartbeat or claim.
"""

from __future__ import annotations

import collections
import errno
import hashlib
import json
import os
import platform
import re
import shutil
import stat
from pathlib import Path

SCHEMA = "kintsugi.shares/1"
SUFFIX = ".shares"  # JOB.shares holds the shares of JOB
OUTCOME = "outcome.json"  # the last file of a share: without it the share is not complete
AUDIT = "library-free-audit.json"  # the session audit of the process that built a share
TREE = "tree"  # a share's files, under the job's own name and the names they have in it
RECORDS = "records"  # each library's record as its worker returned it, by its plan number
MOST = 1 << 28  # bytes of a file of a share
MOST_OUTCOME = 1 << 24  # bytes of an outcome: it lists files, and holds none
# No link is followed, and what is not a regular file (a pipe) is opened without waiting.
_READ = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
_INTO = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_DIRECTORY", 0)
# What the generator reads of the environment besides its own Tensile_* and TENSILE_*
# variables: where its toolchain is and which HIP version it builds for.
GENERATOR_ENV = (
    "ROCM_VERSION",
    "ROCM_PATH",
    "HIP_PATH",
    "HIP_DIR",
    "LLVM_BIN",
    "CMAKE_CXX_COMPILER",
    "CMAKE_C_COMPILER",
    "GPU_TARGET",
    "HSA_MODEL_MEMFILE",
)
RESOURCES = (".yaml", ".yml", ".json", ".txt", ".toml", ".cfg", ".csv")  # beside its sources
GUARD_AUDIT = "kintsugi.library-free-audit/1"  # what a session's guard writes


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
    """The CPU model of this host as its kernel names it; None if it names none."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as lines:
            for line in lines:
                name, _, value = line.partition(":")
                if name.strip() in ("model name", "cpu model", "Processor") and value.strip():
                    return " ".join(value.split())
    except OSError:
        pass
    return None


def _files_digest(root, wanted=lambda path: True):
    """sha256 over the name and content of every file under ``root`` that is ``wanted``,
    tests and bytecode caches aside."""
    from .provenance import sha256_file

    digest = hashlib.sha256()
    for path in sorted(Path(root).rglob("*")):
        relative = path.relative_to(root)
        if {"tests", "Tests", "__pycache__"} & set(relative.parts):
            continue
        if path.is_file() and wanted(path):
            digest.update(f"{relative.as_posix()}\0{sha256_file(path)}\0".encode())
    return digest.hexdigest()


def _package_digest():
    """sha256 over every file of the installed package, data files too."""
    from .provenance import PACKAGE

    return _files_digest(PACKAGE)


def _resources():
    """sha256 over what the generator bundles beside its Python sources (its known-bugs
    list among them): the generator digest covers the sources alone."""
    from tensilelite.Kintsugi.space import catalog

    return _files_digest(catalog.GENERATOR, lambda path: path.suffix in RESOURCES)


def _compiler():
    """The ROCm compiler TensileLite derives and assembles kernels with, as this host
    resolves it: the name and the sha256 of the file it is, through any link. Two compilers
    can answer the capability probes alike and still take different kernels."""
    from tensilelite.Kintsugi import logic_loader

    from .provenance import sha256_file

    found = logic_loader.validateToolchain(logic_loader.ToolchainDefaults.CXX_COMPILER)
    path = os.path.realpath(found)
    return {"name": os.path.basename(path), "sha256": sha256_file(path)}


def _hip(arch):
    """The HIP build version the generator selects kernel settings by, as the assembler it
    builds the kernels of ``arch`` with states it."""
    from tensilelite.Kintsugi.logic_loader import _toolchain

    assembler, _ = _toolchain(arch)
    return ".".join(str(part) for part in assembler.rocm_version)


def _scorer_executable():
    """sha256 of the scorer executable the scorer module is found beside."""
    from .provenance import sha256_file

    found = shutil.which(os.environ.get("KINTSUGI_SCORER", "origami-score"))
    return sha256_file(os.path.realpath(found)) if found else None


def _yaml():
    """The YAML reader the logic files are read with: its version, and whether it is the
    compiled one."""
    import yaml

    return {"version": yaml.__version__, "libyaml": bool(yaml.__with_libyaml__)}


def _denied():
    """What the guards of this host deny besides a build's own roots, as they resolve it
    (``guard.LibraryFree``, ``driver.main``): the sha256 of each absolute path. A path that
    is not absolute names another directory on a host that runs elsewhere."""

    def digest(path):
        return hashlib.sha256(os.path.abspath(path).encode()).hexdigest()

    extra = os.environ.get("KINTSUGI_DENY_PATHS", "")
    logic = os.environ.get("KINTSUGI_LOGIC_ROOT")
    return {
        "deny_paths": sorted({digest(path) for path in extra.split(os.pathsep) if path}),
        "logic_root": digest(logic) if logic else None,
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


def fingerprint(arch):
    """What a library's record depends on besides its task, as this host has it.

    ``{part: value}``: the toolchain (``provenance.toolchain``), the compiler it is probed
    with and the HIP version the generator builds for; the generator's sources and what it
    bundles beside them; the Kintsugi sources and every other file of the package; the
    scorer module, which must be there and answer for ``arch``, its executable and what its
    probe says of ``arch``; the Python, NumPy, SciPy and YAML reader versions; the CPU
    model; the sha256 of every variable Kintsugi and the generator read of the environment
    (``KINTSUGI_*`` but ``host_settings``, ``Tensile_*``, ``TENSILE_*``, ``GENERATOR_ENV``);
    and the sha256 of what this host's guards deny. A part that cannot be read is None.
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

    def read(name):
        return (
            name.startswith(("KINTSUGI_", "Tensile_", "TENSILE_")) or name in GENERATOR_ENV
        ) and name not in skipped

    toolchain = part(provenance.toolchain, arch) or {}
    scorer = part(coverage.scorer_digest, arch)
    answers = (part(lambda: probe_native(arch=arch)) or {}).get("available") is True
    skipped = host_settings()
    found = {
        "toolchain": toolchain if toolchain.get("status") == "ok" else None,
        "compiler": part(_compiler),
        "hip": part(_hip, arch),
        "generator": part(coverage.generator_digest),
        "resources": part(_resources),
        "sources": part(coverage.source_digest),
        "package": part(_package_digest),
        "scorer": scorer if answers and scorer != "unavailable" else None,
        "scorer_executable": part(_scorer_executable),
        "profile": part(coverage.profile_digest, arch),
        "python": platform.python_version(),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "yaml": part(_yaml),
        "cpu": cpu_model(),
        "settings": {
            name: hashlib.sha256(value.encode()).hexdigest()
            for name, value in sorted(os.environ.items())
            if read(name)
        },
        "guard": _denied(),
    }
    return json.loads(json.dumps(found))


def differences(mine, theirs, mixed_cpus=False):
    """The parts in which two fingerprints differ, a part of a part by its name.
    ``mixed_cpus``: two CPU models may differ, if each host names its own."""
    found = []
    for name in sorted(mine.keys() | theirs.keys()):
        first, second = mine.get(name), theirs.get(name)
        named = all(type(model) is str and model for model in (first, second))
        if first == second or (mixed_cpus and name == "cpu" and named):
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


def _plain(value):
    """``value`` with its tuples as lists and its mappings as sorted pairs, keys of any kind."""
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        pairs = ([repr(key), _plain(item)] for key, item in value.items())
        return sorted(pairs, key=lambda pair: pair[0])
    return value


def _same(first, second):
    """Whether two values are one but for what a record file cannot tell apart: a tuple
    and a list of the same items."""
    return _plain(first) == _plain(second)


def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key is given twice")
    return found


def _opened(inside, name, path, flags):
    """A descriptor of the entry ``name`` of the open directory ``inside``. It is opened by
    its full ``path``, so that a guard of this process sees what is opened, never through a
    link, and must be that very entry: what someone puts on the way meanwhile is not
    taken for it. OSError otherwise."""
    listed = os.stat(name, dir_fd=inside, follow_symlinks=False)
    descriptor = os.open(path, flags)
    try:
        status = os.fstat(descriptor)
        if (status.st_dev, status.st_ino) != (listed.st_dev, listed.st_ino):
            raise OSError(errno.ESTALE, "it was replaced while it was opened", str(path))
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _into(anchor, steps):
    """An open descriptor of the directory ``steps`` below the directory ``anchor``: each
    step a directory that is no link, and the entry of the directory before it
    (``_opened``). OSError if one is not that."""
    path = Path(anchor)
    inside = os.open(path, _INTO)
    try:
        for step in steps:
            path = path / step
            deeper = _opened(inside, step, path, _INTO)
            os.close(inside)
            inside = deeper
    except BaseException:
        os.close(inside)
        raise
    return inside


def _staged(place, name, most=MOST, names=1):
    """The bytes of the regular file ``name`` under ``place``, ``(anchor, steps)`` of a
    directory, ``most`` at most. ShareError unless every directory down to it is a real
    directory and it is a regular file (never a link; a pipe is not waited for) with no
    more than ``names`` names: a file that is also a file of something else is not the
    share's alone."""
    steps = name.split("/")
    if any(step in ("", ".", "..") for step in steps):
        raise ShareError(f"{name} is not under real directories of its share")
    try:
        inside = _into(place[0], [*place[1], *steps[:-1]])
        try:
            descriptor = _opened(inside, steps[-1], Path(place[0], *place[1], *steps), _READ)
        finally:
            os.close(inside)
        try:
            status = os.fstat(descriptor)
            if not stat.S_ISREG(status.st_mode):
                raise ShareError(f"{name} is not a file")
            if status.st_nlink > names:
                raise ShareError(f"{name} has another name: it is not this share's alone")
            chunks, size = [], 0
            while chunk := os.read(descriptor, 1 << 20):
                size += len(chunk)
                if size > most:
                    raise ShareError(f"{name} holds more than {most} bytes")
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            os.close(descriptor)
    except OSError as error:
        raise ShareError(f"{name} cannot be read: {error}") from None


def _held(place):
    """``{name: (device, inode, names)}`` of everything below ``place`` but its real
    directories; a link to a directory is a name, and no directory is listed through one."""
    found, left = {}, [""]
    while left:
        inside = left.pop()
        descriptor = _into(place[0], [*place[1], *(inside.split("/") if inside else [])])
        try:
            with os.scandir(descriptor) as entries:
                for entry in entries:
                    name = f"{inside}/{entry.name}" if inside else entry.name
                    if entry.is_dir(follow_symlinks=False):
                        left.append(name)
                    else:
                        status = entry.stat(follow_symlinks=False)
                        found[name] = (status.st_dev, status.st_ino, status.st_nlink)
        finally:
            os.close(descriptor)
    return found


def _audit(data, what, schema=None):
    """``(pid, violations)`` of a guard's audit, from its bytes: the process it is of and
    how many reads its guard refused. ShareError unless it is such an audit (of ``schema``,
    if one is asked for) and its own word of being clean agrees with its list."""
    try:
        document = json.loads(data)
    except ValueError:
        document = None
    violations = document.get("violations") if type(document) is dict else None
    if (
        type(violations) is not list
        or type(document.get("pid")) is not int
        or document.get("library_free") is not (not violations)
        or (schema is not None and document.get("schema") != schema)
    ):
        raise ShareError(f"{what} is no audit of a guard")
    return document["pid"], len(violations)


def _dead(record, plan):
    """Whether ``record`` is exactly the row a build writes for a library whose worker
    died (``driver.build_all``): its failure text and, of a library with an MX plan, the
    plan's case. Nothing else is taken without the files a worker reports."""
    error = record.get("error")
    more = {"mx": {"case": plan["case"]}, "mx_library": not plan["base"]} if plan else {}
    return (
        set(record) == {"type", "layout", "outcome", "error", *more}
        and record["outcome"] == "failed"
        and type(error) is str
        and error.startswith("worker: ")
        and all(_same(record[key], value) for key, value in more.items())
    )


def _unplanned(record, spec, arch):
    """What ``record`` states of how its library was built that is not what the plan gave
    its worker (``spec``), else None: the architecture, the search settings, the pins and
    attachments, the form, the MX plan."""
    from . import always_on

    if "arch" in record and record["arch"] != arch:
        return "another architecture"
    search = record.get("search")
    if search is not None and not (
        type(search) is dict and all(_same(spec.get(key), value) for key, value in search.items())
    ):
        return "other search settings"
    if "always_on" in record:
        stated = record["always_on"] if type(record["always_on"]) is dict else {}
        wanted = always_on.parse(spec.get("always_on")).as_dict()
        if not all(_same(stated.get(key), value) for key, value in wanted.items()):
            return "other pins or attachments"
    form, stated = spec.get("form"), record.get("form")
    if stated is not None:
        names = (("name", "name"), ("class", "cls"), ("fields", "fields"), ("pins", "pins"))
        if not (
            form
            and type(stated) is dict
            and all(_same(stated.get(theirs), form.get(mine)) for theirs, mine in names)
        ):
            return "another form"
    plan, stated = spec.get("mx"), record.get("mx")
    if stated is not None or plan:
        if not (
            plan
            and type(stated) is dict
            and "case" in stated
            and all(_same(plan.get(key), value) for key, value in stated.items())
        ):
            return "another MX plan"
    return None


def _written(arch, job, record):
    """``{name: sha256}`` of the files the library of ``record`` wrote, by their names in
    the job. ShareError unless they are exactly the files such a library writes (its
    record, its audit, its numbered helpers' audits and, if it has one, its logic file in
    its own directory), each with a sha256, the record is the record file, and the logic
    file and the helpers' audits are the ones the record itself states."""
    from . import driver, freeze

    written = record.get("written")
    plan = record.get("mx") if record.get("mx_library") else None
    case = plan.get("case") if isinstance(plan, dict) else None
    folder = driver.slug(str(record.get("type")))
    tag = driver.mx_module.tag(str(record.get("layout")), case)
    audit = f"audit/{folder}_{tag}"
    names, stated = {f"{folder}/record_{tag}.json", f"{audit}.json"}, {}
    found = record.get("library_free_audit")
    if type(found) is not dict or found.get("file") != str(Path(job) / f"{audit}.json"):
        raise ShareError("its record does not name the audit of its library in the job")
    for helper in found.get("helpers") or []:
        if type(helper) is dict and helper.get("audit"):
            if type(helper.get("helper")) is not int or helper["helper"] < 0:
                raise ShareError("its record does not number the helpers of its library")
            names.add(f"{audit}.helper-{helper['helper']}.json")
            if type(helper["audit"]) is dict:
                stated[f"{audit}.helper-{helper['helper']}.json"] = helper["audit"].get("sha256")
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
        validation = record.get("validation")
        stated[f"{folder}/{path.name}"] = (
            validation.get("sha256") if type(validation) is dict else None
        )
    if type(written) is not dict or set(written) != names:
        raise ShareError("its record does not name exactly the files of its library")
    if not all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) for v in written.values()):
        raise ShareError("its record states no sha256 for a file it names")
    for name, sha256 in stated.items():
        if written[name] != sha256:
            raise ShareError(f"{name} is not the file its record states")
    text = {key: value for key, value in record.items() if key != "written"}
    data = (json.dumps(text, indent=1, default=str) + "\n").encode()
    if _sha256(data) != written[f"{folder}/record_{tag}.json"]:
        raise ShareError("its record is not the record file it wrote")
    return written


class _Plan:
    """What a share and the merge of a job have in common: the job, how many shares it has,
    and, once the build has planned it (``plan``), the libraries in the order they are
    dealt, what each worker is given, and the digest of all that. Making one switches a
    configured coverage cache off (``uncached``): a share and a merge use none."""

    def __init__(self, job, shares):
        from . import coverage, provenance

        if type(shares) is not int or shares < 1:
            raise ValueError("a job has one share or more")
        self.job, self.shares = Path(job).resolve(), shares
        self.arch = self.tasks = self.digest = self.fingerprint = None
        # The hosts of a job share nothing: a coverage cache is not used. One inside the
        # job or its shares is refused; any other is switched off, for this process and
        # the ones it starts (``uncached`` then says which it was).
        self.uncached = None
        cache = coverage._cache_dir()
        if cache is not None:
            cache = Path(cache).resolve()
            for root in (self.job, home(self.job)):
                if root == cache or root in cache.parents:
                    raise ShareError(
                        f"the coverage cache {cache} lies inside {root}: a share writes into "
                        "its own directory only, and the job is its merge's to make"
                    )
            self.uncached = str(cache)
            coverage.set_cache_dir(None)
            os.environ.pop(coverage.CACHE_ENV, None)
        package = provenance.PACKAGE
        if package == self.job.parent or package in self.job.parents:
            raise ShareError(
                f"{self.job} lies inside the installed package ({package}), which every "
                "host reads to say what it is: build the job elsewhere"
            )

    def place(self, share):
        """The directory of the attempts of ``share``."""
        return home(self.job) / f"{share}-of-{self.shares}"

    def _steps(self, share, nonce=None):
        """``(anchor, steps)`` of the directory of ``share``'s attempts, or of its attempt
        ``nonce``: opened from the job's own parent directory, step by step."""
        steps = [home(self.job).name, f"{share}-of-{self.shares}"]
        return self.job.parent, steps + ([nonce] if nonce else [])

    def plan(self, arch, scope, tasks, common=None):
        """Take the build's plan: ``tasks`` is ``[label, layout, options]`` of every library
        in start order, with all its worker is given but what only its host decides, and
        ``common`` what the build has beside its tasks (the settings every worker gets, the
        roots it denies, the effective request). ShareError if this host cannot say what it
        is (``fingerprint``) or the plan cannot be written down."""
        self.arch, self.tasks = arch, [(label, layout) for label, layout, _ in tasks]
        self._specs = [options for _, _, options in tasks]
        document = {
            "schema": SCHEMA,
            "arch": arch,
            "job": str(self.job),
            "shares": self.shares,
            "scope": scope,
            "common": common,
            "tasks": [[label, layout, options] for label, layout, options in tasks],
        }
        try:
            self.digest = _sha256(_canonical(document).encode())
        except (TypeError, ValueError) as error:
            raise ShareError(f"the plan of the job cannot be written down: {error}") from None
        self.fingerprint = fingerprint(arch)
        missing = sorted(name for name, value in self.fingerprint.items() if value is None)
        if missing:
            raise ShareError(
                f"this host cannot state its {', '.join(missing)}: without each, no other "
                "host can be shown to build the same libraries"
            )

    def dealt(self, share):
        """The numbers, in the plan, of the libraries of ``share``."""
        return [number for number in range(len(self.tasks)) if number % self.shares == share - 1]

    def _case(self, number):
        """The MX case of the library ``number`` if it is an MX library, else None."""
        plan = self._specs[number].get("mx")
        return plan["case"] if plan and not plan.get("base") else None


class Share(_Plan):
    """One share of a job: what ``driver.build_all(shares=...)`` builds of it, and where."""

    def __init__(self, job, share, shares):
        super().__init__(job, shares)
        if type(share) is not int or not 1 <= share <= shares:
            raise ValueError(f"share {share!r} is not one of {shares}")
        self.share, self.nonce, self.root, self.records = share, None, None, None

    def reserve(self):
        """Make this attempt's directory: a new one, by one exclusive step, below real
        directories (``JOB.shares`` and ``K-of-N`` are made if they are not there, and are
        never links). Nothing of the share is written outside it."""
        if os.path.lexists(self.job):
            raise ShareError(f"{self.job} exists: its shares were merged, or it is another build's")
        anchor, steps = self._steps(self.share)
        try:
            os.makedirs(anchor, exist_ok=True)
            inside, path = os.open(anchor, _INTO), Path(anchor)
            try:
                for step in steps:
                    try:
                        os.mkdir(step, dir_fd=inside)
                    except FileExistsError:
                        pass
                    path = path / step
                    deeper = _opened(inside, step, path, _INTO)
                    os.close(inside)
                    inside = deeper
                for _ in range(8):
                    self.nonce = os.urandom(8).hex()
                    try:
                        os.mkdir(self.nonce, dir_fd=inside)
                        break
                    except FileExistsError:
                        continue
                else:
                    raise ShareError(f"no new directory could be made in {self.place(self.share)}")
            finally:
                os.close(inside)
        except OSError as error:
            raise ShareError(
                f"no directory of the share can be made in {self.place(self.share)}: {error}"
            ) from None
        self.root = self.place(self.share) / self.nonce
        return self.root

    @property
    def tree(self):
        """Where the libraries of this share write: under the job's own name, as in the
        job, and under the names they have there."""
        return self.root / TREE / self.job.name

    def mine(self, ordered):
        """Of the libraries ``ordered`` as the plan has them, those of this share."""
        return [ordered[number] for number in self.dealt(self.share)]

    def built(self, records):
        """Take the records of this share's libraries, as their workers returned them."""

        def number(record):
            case = (record.get("mx") or {}).get("case") if record.get("mx_library") else None
            for found in self.dealt(self.share):
                if (*self.tasks[found], self._case(found)) == (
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
        (the sha256 of its audit, its violation count), for whoever reads the outcome; a
        merge reads the audit itself. ShareError, and no outcome, if a file of a library is
        not what its worker reported, if the directory holds anything that is no regular
        file of its own (a link, a pipe, a file with a second name), a file of more than
        ``MOST`` bytes, or if the outcome itself would be larger than a merge reads
        (``MOST_OUTCOME``). A file no library reported (what a worker that died or failed
        left) is listed like the others and goes into the job with them, where the build's
        own rules meet it as on one host. Returns ``{share, shares, nonce, directory, outcome_sha256, libraries,
        failed}``."""
        from ...schema import atomic_write
        from . import coverage

        if self.records is None:
            raise ShareError("the share was not built")
        # Each record as its worker returned it (a tuple stays a tuple), in a file of its
        # own: the outcome names it, and a merge reads it from there.
        libraries = []
        try:
            (self.root / RECORDS).mkdir(exist_ok=True)
            for number, record in self.records:
                name = f"{RECORDS}/{number}.json"
                text = json.dumps(coverage._encode(record), separators=(",", ":"))
                (self.root / name).write_bytes(text.encode())
                libraries.append(
                    {
                        "task": number,
                        "type": record.get("type"),
                        "layout": record.get("layout"),
                        "record": name,
                    }
                )
        except (TypeError, ValueError) as error:
            raise ShareError(f"a record of the share cannot be written: {error}") from None
        # Everything the directory holds now, the libraries' own files marked: the merge
        # takes the share only as it is at this moment.
        inside = f"{TREE}/{self.job.name}/"
        published = {
            inside + name: sha256
            for _, record in self.records
            for name, sha256 in (record.get("written") or {}).items()
        }
        place = self._steps(self.share, self.nonce)
        try:
            held = {name: _sha256(_staged(place, name)) for name in sorted(_held(place))}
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
        if len(data) > MOST_OUTCOME:
            raise ShareError(
                f"the outcome of the share would hold {len(data)} bytes, more than the "
                f"{MOST_OUTCOME} a merge reads: build the job in more shares"
            )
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
    model are taken (recorded). ``owned``: called once this merge has made the job.
    ``notes``: what ``check`` passed over and why, for the build's progress output."""

    def __init__(self, job, shares, mixed_cpus=False, owned=None):
        super().__init__(job, shares)
        self.mixed_cpus, self.owned, self._taken, self.notes = bool(mixed_cpus), owned, None, []
        if os.path.lexists(self.job):  # before anything is read
            raise ShareError(f"{self.job} exists: a job is made once, by one merge of its shares")

    def _attempt(self, share, nonce):
        """One complete attempt, checked whole against this merge's own plan: of this job,
        plan and share, of a host like this one, its directory a real one holding exactly
        the files its outcome lists, with those bytes; every record the record file of the
        library the plan has there, built with the settings the plan gave it; every audit
        an audit of the process its record names. What the job will say of the share's
        session is read from the session audit itself. ShareError says what is not."""
        from . import coverage, driver, freeze

        place = self._steps(share, nonce)
        try:
            os.close(_into(*place))
        except OSError:
            raise ShareError("it is no directory of its own (a link, or a file)") from None
        data = _staged(place, OUTCOME, MOST_OUTCOME, names=2)
        try:
            outcome = json.loads(data, object_pairs_hook=_object)
        except ValueError as error:
            raise ShareError(f"its outcome is not one JSON object: {error}") from None
        wanted = (SCHEMA, share, self.shares, nonce, self.digest)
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
            (entry.get("task"), entry.get("record")) if type(entry) is dict else None
            for entry in libraries
        ] != [(number, f"{RECORDS}/{number}.json") for number in self.dealt(share)]:
            raise ShareError("its outcome does not hold exactly the libraries of its share")
        # The directory holds exactly what the outcome lists, with those bytes: what was
        # there when the share ended, and nothing that came, went or changed since. A
        # second name of the outcome itself (its writer was killed before it removed the
        # name it wrote under) is the outcome. Records and audits are kept as they are
        # hashed: what is checked below is what was read here.
        there = _held(place)
        itself = there.pop(OUTCOME, (None, None, 0))
        second = [name for name, inode in there.items() if inode[:2] == itself[:2]]
        if itself[2] != 1 + len(second):
            raise ShareError("its outcome has a name outside the share")
        there = set(there) - set(second)
        inside, found, audits, kept = f"{TREE}/{self.job.name}/", [], {}, {}
        for name in sorted(there | files.keys()):
            if name not in files:
                raise ShareError(f"{name} is in the share, and its outcome does not list it")
            if name not in there:
                raise ShareError(f"{name} is listed in its outcome and is not in the share")
            content = _staged(place, name)
            if _sha256(content) != files[name]["sha256"]:
                raise ShareError(f"{name} is not the bytes its outcome states")
            if name == AUDIT or name.startswith((f"{RECORDS}/", f"{inside}audit/")):
                kept[name] = content
        for number in self.dealt(share):
            try:
                record = coverage._decode(json.loads(kept.pop(f"{RECORDS}/{number}.json")))
            except (KeyError, ValueError):
                raise ShareError(f"the record of its library {number} cannot be read") from None
            label, layout = self.tasks[number]
            case = (
                (record.get("mx") or {}).get("case")
                if type(record) is dict and record.get("mx_library")
                else None
            )
            if type(record) is not dict or (record.get("type"), record.get("layout"), case) != (
                label,
                layout,
                self._case(number),
            ):
                raise ShareError(f"its record of library {number} is of another library")
            if "written" not in record:
                # Its worker died: only the row a build writes then, with nothing to read.
                if not _dead(record, self._specs[number].get("mx")):
                    raise ShareError(
                        f"{label} {layout}: its record names no files and is not the row "
                        "of a library whose worker died"
                    )
                found.append((number, record, {}))
                continue
            try:
                written = _written(self.arch, self.job, record)
            except ShareError as error:
                raise ShareError(f"{label} {layout}: {error}") from None
            unplanned = _unplanned(record, self._specs[number], self.arch)
            if unplanned:
                raise ShareError(
                    f"{label} {layout}: its record states {unplanned} than the plan gave "
                    "its worker"
                )
            tag = driver.mx_module.tag(layout, case)
            audits[f"{inside}audit/{driver.slug(label)}_{tag}.json"] = (
                f"{label} {layout}",
                record["library_free_audit"],
            )
            found.append((number, record, written))
        named = {
            inside + name: sha256 for _, _, written in found for name, sha256 in written.items()
        }
        if named != {name: entry["sha256"] for name, entry in files.items() if entry["published"]}:
            raise ShareError("its outcome does not mark exactly the files its records name")
        # What else the tree holds (a file a worker that died or failed left): it goes into
        # the job with the libraries, and the build's own rules meet it there as on one host.
        left = {
            name[len(inside) :]: entry["sha256"]
            for name, entry in files.items()
            if name.startswith(inside) and name not in named
        }
        own = {
            "scope.json",
            AUDIT,
            freeze.JOB,
            freeze.FORMS,
            freeze.LIST,
            freeze.RECORD,
            freeze.MARK,
        }
        for name in sorted(left):
            if name in own or name.split("/")[0] in freeze.UNFROZEN:
                raise ShareError(
                    f"{inside}{name} has the name of a file the build itself writes in the "
                    "job: no library leaves one"
                )
        # Each library's audit is the audit of the process its record names, and is clean
        # where the record says so.
        for name, (library, said) in sorted(audits.items()):
            pid, violations = _audit(kept[name], name)
            if pid != said.get("pid") or (said.get("library_free") is True and violations):
                raise ShareError(f"{library}: {name} is not the audit its record is of")
        # The session of the share, from its audit: what a share says of itself is only
        # held to it.
        session = None
        if AUDIT in kept:
            _, violations = _audit(kept[AUDIT], AUDIT, GUARD_AUDIT)
            session = {
                "sha256": files[AUDIT]["sha256"],
                "violations": violations,
                "library_free": not violations,
            }
        if outcome.get("session") is not None and outcome["session"] != session:
            raise ShareError(
                "its outcome's word of its session is not what its session audit holds"
            )
        host = outcome.get("host")
        return {
            "share": share,
            "host_sha256": _sha256(host.encode()) if type(host) is str and host else None,
            "nonce": nonce,
            "place": place,
            "outcome_sha256": _sha256(data),
            "libraries": found,
            "left": left,
            "session": session,
            "fingerprint_sha256": _sha256(_canonical(theirs).encode()),
            "cpu": theirs.get("cpu"),
        }

    def check(self):
        """Choose, for every share, its first complete attempt (by the name of its
        directory) that is whole and of this plan, having read and hashed every file of
        it. Nothing is created. ShareError names every share that has none, with the
        reason: those are the shares to build again."""
        taken, again, self.notes = {}, [], []
        for share in range(1, self.shares + 1):
            passed, complete = [], []
            try:
                inside = _into(*self._steps(share))
            except OSError:
                inside = None  # no directory of this share's attempts, or a link in its place
            links = set()
            if inside is not None:
                try:
                    for name in sorted(os.listdir(inside)):
                        try:
                            entry = os.stat(name, dir_fd=inside, follow_symlinks=False)
                            if stat.S_ISLNK(entry.st_mode):
                                links.add(name)  # never followed: it is no attempt's directory
                            elif stat.S_ISDIR(entry.st_mode):
                                os.stat(f"{name}/{OUTCOME}", dir_fd=inside, follow_symlinks=False)
                            else:
                                continue
                            complete.append(name)
                        except OSError:
                            continue  # no outcome: nothing of it is read
                finally:
                    os.close(inside)
            for name in complete:
                try:
                    if name in links:
                        raise ShareError("it is no directory of its own (a link, or a file)")
                    taken[share] = self._attempt(share, name)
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
            self.notes += [
                f"zero-shot: share {share}: attempt {p['nonce']} is not taken: {p['reason']}"
                for p in passed
            ]
            if share not in taken:
                why = "; ".join(f"{p['nonce']}: {p['reason']}" for p in passed)
                again.append(f"{share} ({why or 'no complete attempt'})")
                continue
            taken[share].update(
                complete=len(set(complete) - links),
                passed_over=[{"nonce": p["nonce"]} for p in passed],
            )
        if again:
            raise ShareError(
                f"{self.job} cannot be merged; build again share {', '.join(again)} of {self.shares}"
            )
        names = collections.Counter(
            name
            for found in taken.values()
            for group in (*(written for _, _, written in found["libraries"]), found["left"])
            for name in group
        )
        twice = sorted(name for name, count in names.items() if count > 1)
        if twice:
            raise ShareError(f"{twice[0]} is in the job twice: no job holds both files")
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
        if self.owned is not None:
            self.owned()

    def take(self):
        """Copy the trees of the shares into the job, the libraries in plan order and then
        what else the trees hold, and return the records in plan order. A file enters the
        job only with the bytes the share's outcome states: it is hashed as it is copied,
        and a share that changed since it was checked ends the merge (ShareError; the job
        directory then holds part of a job and is to be removed)."""
        inside = f"{TREE}/{self.job.name}/"

        def copy(share, place, name, sha256):
            try:
                data = _staged(place, inside + name)
            except ShareError:
                data = None
            if data is None or _sha256(data) != sha256:
                raise ShareError(
                    f"{name} of share {share} changed while the job was merged: remove "
                    f"{self.job} and merge again"
                )
            target = self.job / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "xb") as file:  # never in place of a file
                file.write(data)

        by_task = {
            number: (share, found["place"], record, written)
            for share, found in self._taken.items()
            for number, record, written in found["libraries"]
        }
        records = []
        for number in range(len(self.tasks)):
            share, place, record, written = by_task[number]
            for name, sha256 in sorted(written.items()):
                copy(share, place, name, sha256)
            records.append(record)
        for share, found in sorted(self._taken.items()):
            for name, sha256 in sorted(found["left"].items()):
                copy(share, found["place"], name, sha256)
        return records

    def section(self):
        """The ``shards`` section of the job record: the sha256 of the fingerprint the merge
        held the shares to and, for each share, the attempt that was taken (the name of its
        directory, the sha256 of its outcome, of its host's name and of its fingerprint,
        what its session's guard recorded as its audit holds it), how many complete
        attempts there were and which were passed over. It holds no host's name, no path
        and no text of a share."""
        return {
            "schema": SCHEMA,
            "shares": self.shares,
            "plan": self.digest,
            "mixed_cpus": self.mixed_cpus,
            "fingerprint_sha256": _sha256(_canonical(self.fingerprint).encode()),
            "parts": [
                {
                    key: found[key]
                    for key in (
                        "share",
                        "host_sha256",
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
