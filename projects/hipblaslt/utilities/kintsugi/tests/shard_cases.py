# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Hosts of a sharded zero-shot build as real processes over one directory, with the stub
generator of ``parallel_harness``.

``install`` prepares this process: the coordinator and, unless a test says otherwise
(``others_build``), a host of its own. ``start`` runs the worker command in a process group
of its own with the same stub (``python -m kintsugi.tests.shard_cases work --job DIR``), and
``coordinate`` a coordinator. The stub has no generator to fingerprint, so every process
states the manifest ``manifest`` gives. ``STEER`` holds what the libraries one host starts do
beyond the stub; a test gives each host its own.
"""

import contextlib
import hashlib
import json
import multiprocessing
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import driver, shards, synth

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness

# JSON, see ``worker`` and ``main``: {"runs": directory, "meet": [directory, hosts],
# "hang": [...], "busy": [...], "slow": {...}, "die_once": [...], "cheat_once": {...},
# "violate": true,
# "manifest": {part: value}}
STEER = "SHARD_CASES"
LEASE_S = 10.0  # long enough that a busy node expires no healthy host
LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
PATIENCE = 60.0  # seconds a library waits for the other hosts before it goes on without them
MANIFEST = {
    "toolchain": {"status": "ok", "sha256": "1" * 64, "fp8_encodings": ["ocp"]},
    "generator": "2" * 64,
    "sources": "3" * 64,
    "package": "4" * 64,
    "scorer": "5" * 64,
    "profile": "6" * 64,
    "python": "3.12.0",
    "numpy": "2.0.0",
    "scipy": "1.14.0",
    "cpu": "stub cpu",
    "settings": {"KINTSUGI_OPERAND_BUDGET_BYTES": "7" * 64},
}


def steering():
    return json.loads(os.environ.get(STEER) or "{}")


def manifest(arch):
    """A whole manifest for the stub, with the parts this process is steered to state."""
    return json.loads(json.dumps(dict(MANIFEST, **steering().get("manifest", {}))))


def _first(steer, mark):
    """Whether this is the first call with ``mark`` over every host of the test."""
    try:
        os.close(os.open(Path(steer["runs"], mark), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def _cheated(record, how, label, options):
    """``record`` as a worker that must not be believed returns it."""
    written = record["written"]
    if how == "another library":
        return dict(record, layout="NN" if record["layout"] != "NN" else "TT")
    if how == "outside its library":
        return dict(record, written=dict(written, **{"../../escaped": "0" * 64}))
    if how == "another library's file":
        return dict(record, written=dict(written, **{"zz/record_NN.json": "0" * 64}))
    if how == "a file it did not write":
        name = f"{driver.slug(label)}/record_unwritten.json"
        return dict(record, written=dict(written, **{name: "0" * 64}))
    if how == "no sha256":
        name = Path(record["logic_file"]).name
        return dict(record, written=dict(written, **{f"{driver.slug(label)}/{name}": None}))
    if how == "another verdict":  # not what the record file it wrote says
        return dict(record, kernel_count=record["kernel_count"] + 1)
    if how == "other bytes":
        logic = Path(options["stage"], driver.slug(label), Path(record["logic_file"]).name)
        logic.write_text(logic.read_text() + "# changed after the worker hashed it\n")
        return record
    raise ValueError(how)


def worker(arch, label, layout, out_dir, deny, options):
    """``harness.worker`` in a library process, steered by the ``STEER`` of its host.

    ``runs``: a directory that gets a file per library process started, and the marks of
    what happens once. ``meet``: ``[directory, hosts]``; a library goes on only once
    libraries of that many hosts have started (or ``PATIENCE`` has passed), so every host
    builds one. ``hang``: libraries that wait until their pool stops them, or their host is
    gone. ``busy``: libraries that compute inside the driver's own worker for ten minutes
    and look at nothing, as one deep in a derivation; each leaves ``busy-<library>.<pid>`` in
    ``runs``. ``slow``: seconds a library waits before it starts. ``die_once``: libraries whose
    process ends after writing every file, the first time one runs (over all hosts).
    ``cheat_once``: ``{library: how}``, a record that must be refused (``_cheated``), once.
    """
    steer, name = steering(), f"{label} {layout}"
    if steer.get("runs"):
        Path(steer["runs"], f"{label}-{layout}.{os.getpid()}").write_text("")
    if steer.get("meet"):
        directory, count = steer["meet"]
        Path(directory, str(os.getppid())).write_text("")  # the host of this process
        deadline = time.monotonic() + PATIENCE
        while len(os.listdir(directory)) < count and time.monotonic() < deadline:
            time.sleep(0.02)
    if name in steer.get("hang", ()):
        parent = os.getppid()
        while not driver._stopped() and os.getppid() == parent:
            time.sleep(0.02)
        return {"type": label, "layout": layout, "outcome": "failed", "error": "cancelled"}
    if name in steer.get("busy", ()):

        def busy(*arguments, **settings):
            Path(steer["runs"], f"busy-{label}-{layout}.{os.getpid()}").write_text("")
            time.sleep(600)

        synth.synthesize = busy
        return harness.REAL_WORKER(arch, label, layout, out_dir, deny, options)
    time.sleep(steer.get("slow", {}).get(name, 0))
    # With helpers, the stub that derives on the pool its worker gives it.
    stub = wiring.worker if options.get("helpers") else harness.worker
    record = stub(arch, label, layout, out_dir, deny, options)
    how = steer.get("cheat_once", {}).get(name)
    if how and _first(steer, f"cheated-{label}-{layout}"):
        record = _cheated(record, how, label, options)
    if name in steer.get("die_once", ()) and _first(steer, f"died-{label}-{layout}"):
        os._exit(70)
    return record


def ran(runs):
    """``{"label-layout": library processes started}`` from the ``runs`` directory."""
    found = {}
    for path in Path(runs).iterdir():
        if not path.name.startswith(("died-", "cheated-", "busy-")):
            name = path.name.rsplit(".", 1)[0]
            found[name] = found.get(name, 0) + 1
    return found


def staged(fake):
    """The CPU fake worker of ``zeroshot_fakes`` as a worker that honours its stage, the
    way ``driver._worker`` does: it writes under the stage and names the job's paths."""

    def run(arch, label, layout, out_dir, deny, options):
        stage = options.get("stage")
        if not stage:
            return fake(arch, label, layout, out_dir, deny, options)
        plain = {name: value for name, value in options.items() if name != "stage"}
        record = fake(arch, label, layout, stage, deny, plain)
        written = record.pop("written")
        record = driver._renamed(record, str(Path(stage)), str(out_dir))
        name = f"{driver.slug(label)}/record_{driver._tag(layout, options.get('mx'))}.json"
        data = (json.dumps(record, indent=1, default=str) + "\n").encode()
        Path(stage, name).write_bytes(data)
        return dict(record, written=dict(written, **{name: hashlib.sha256(data).hexdigest()}))

    return run


def install(monkeypatch, labels):
    """``harness.install`` with this module's worker and manifest."""
    harness.install(monkeypatch, labels)
    monkeypatch.setattr(driver, "_worker", worker)
    monkeypatch.setattr(shards, "manifest", manifest)


def others_build(monkeypatch):
    """Leave every library to the worker hosts: the coordinating process builds none."""
    monkeypatch.setattr(shards.Coordinator, "works", False)


def steer(monkeypatch, **settings):
    """Set ``STEER`` for the libraries this process starts and the hosts started from now on
    (``start`` replaces it for a host given its own)."""
    monkeypatch.setenv(STEER, json.dumps(settings))


def build(directory, workers=2, completions=None, cancelled=None, helpers=0, **settings):
    """One sharded job coordinated by this process; ``settings`` of ``shards.Coordinator``."""

    def progress(message):
        if completions is not None:
            completions.append(message)

    return driver.build_all(
        harness.ARCH,
        directory,
        workers=workers,
        helpers=helpers,
        progress=progress,
        cancelled=cancelled,
        attestation=lambda: {"status": "guarded", "violations": 0},
        shards=dict({"lease_s": LEASE_S}, **settings),
    )


def _relabelled(value, old, new):
    if isinstance(value, str):
        return value.replace(old, new)
    if isinstance(value, dict):
        return {key: _relabelled(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [_relabelled(item, old, new) for item in value]
    return value


def comparable(result):
    """``harness.comparable`` of a job without what only a sharded build has: its ``shards``
    directory (the transport, outside the frozen set) and the ``shards`` section of its
    record. The job is compared through links beside it, so the transport is not touched.
    The worker count and the CPU budget of a record are those of the process that wrote it,
    one host of several: they are left out as between runs of different worker counts."""
    root = Path(result["out_dir"])
    if not (root / shards.DIRECTORY).is_dir():
        found = harness.comparable(result, across_workers=True)
    else:
        mirror = root.with_name(root.name + ".compared")
        shutil.rmtree(mirror, ignore_errors=True)
        try:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if relative.parts[0] == shards.DIRECTORY:
                    continue
                if path.is_dir():
                    (mirror / relative).mkdir(parents=True, exist_ok=True)
                else:
                    (mirror / relative).parent.mkdir(parents=True, exist_ok=True)
                    os.link(path, mirror / relative)
            found = harness.comparable(dict(result, out_dir=str(mirror)), across_workers=True)
            # The records name the job itself: what the harness writes for its root.
            found = _relabelled(found, str(root), "<out>")
        finally:
            shutil.rmtree(mirror, ignore_errors=True)
    found["result"].pop("shards", None)
    found["zero-shot-job.json"].pop("shards", None)
    return found


def _environment(cpus, steer):
    environment = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(path for path in sys.path if path),
        KINTSUGI_CPU_BUDGET=str(cpus),
    )
    if steer is not None:
        environment[STEER] = json.dumps(steer)
    return environment


def _process(command, environment, log):
    with open(log or os.devnull, "ab") as output:
        return subprocess.Popen(
            [sys.executable, "-m", "kintsugi.tests.shard_cases", *command],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def start(job, cpus=2, steer=None, arguments=(), log=None):
    """A worker host of ``job`` in a process group of its own, with ``cpus`` slots; ``steer``
    replaces ``STEER`` for the libraries it starts. Its messages go to the file ``log``."""
    return _process(["work", "--job", str(job), *arguments], _environment(cpus, steer), log)


def coordinate(job, lease_s, steer=None, log=None):
    """A coordinator of ``job`` over ``LABELS`` in a process group of its own, building too,
    under a session guard as the driver's command line runs: what ``build`` does, in a
    process a test can kill."""
    command = ["build", "--job", str(job), "--lease", str(lease_s)]
    return _process(command, _environment(2, steer), log)


def _session(leader):
    """The processes of the session ``leader`` leads (it was started with a session of its
    own): itself, its libraries, their helpers and tools, whatever group each is in."""
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            with contextlib.suppress(OSError, ValueError, IndexError):
                # "pid (comm) state ppid pgrp session ...": comm may hold spaces.
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                if int(fields[3]) == leader:
                    found.append(int(entry.name))
    return found


def stop(process):
    """End a process started here with everything it started: its whole session (a library's
    worker leads a process group of its own). The session is looked at until it is empty,
    since a process can start another while it is ended; a leader that was waited for is
    not signalled again."""
    for _ in range(100):
        members = {process.pid, *_session(process.pid)}
        alive = [pid for pid in members if pid != process.pid or process.poll() is None]
        if not alive:
            break
        for pid in alive:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(pid, signal.SIGKILL)
        time.sleep(0.02)
    process.wait(timeout=60)


def running(pid):
    """Whether the process ``pid`` runs: it is there and has not ended (one that only waits
    to be collected has)."""
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return False
    return state != "Z"


def until(condition, what, timeout=120.0):
    """Wait until ``condition()`` is true; fail the test after ``timeout`` seconds."""
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(f"timed out waiting for {what}")
        time.sleep(0.05)


def tokens(job):
    """``{pid: host name}`` of the hosts that have worked on ``job``."""
    found = {}
    for path in (Path(job) / shards.DIRECTORY / "hosts").glob("host-*.json"):
        if not path.name.endswith((".audit.json", ".end.json")):
            with contextlib.suppress(OSError, ValueError, shards.ShardError):
                document = shards._document(path)
                found[document["pid"]] = document["host"]
    return found


def claims(job, pid=None):
    """``{(task, attempt): claim}`` of ``job``, of the host process ``pid`` if given."""
    found, host = {}, tokens(job).get(pid) if pid is not None else None
    if pid is not None and host is None:
        return found
    for path in (Path(job) / shards.DIRECTORY / "claims").glob("*"):
        key = shards._key(path.name)
        with contextlib.suppress(OSError, shards.ShardError):
            claim = shards._document(path)
            if key and host in (None, claim["host"]):
                found[key] = claim
    return found


_BARRIER = None  # in a racing process: where all of them wait to start together


def _ready(barrier):
    global _BARRIER
    _BARRIER = barrier


def _race(directory, names, writer):
    """Try to publish each of ``names`` as ``writer``; return the names this process won."""
    _BARRIER.wait(timeout=120)
    return [
        name
        for name in names
        if shards._publish(Path(directory) / name, {"schema": shards.SCHEMA, "writer": writer})
    ]


def race(directory, names, writers):
    """``{writer: names it won}`` after ``writers`` processes tried at once to publish every
    one of ``names`` in ``directory``."""
    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(writers)
    with context.Pool(writers, initializer=_ready, initargs=(barrier,)) as pool:
        # A process waits at the barrier with its first call, so each takes exactly one.
        results = [
            pool.apply_async(_race, (str(directory), names, writer)) for writer in range(writers)
        ]
        return {writer: found.get(timeout=300) for writer, found in enumerate(results)}


def main(argv=None):
    """The worker command with the stub in place of the generator.

    ``relay ...`` before the arguments is dropped with everything up to ``work``: a launch
    prefix of a test ends in it, and the coordinator appends its worker command. ``build``
    coordinates a job instead (``coordinate``). With ``violate`` in ``STEER`` the host's own
    guard records a violation when its first library has ended.
    """
    from kintsugi.tests import shard_cases as cases  # by its name: the libraries import it

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "relay":
        argv = argv[argv.index("work") :]
    if argv and argv[0] == "build":  # ``coordinate``: build --job DIR --lease SECONDS
        job = Path(argv[argv.index("--job") + 1])
        job.mkdir(parents=True, exist_ok=True)
        with pytest.MonkeyPatch.context() as patch:
            cases.install(patch, cases.LABELS)
            with driver._guard(job, [], job / "library-free-audit.json"):
                cases.build(job, lease_s=float(argv[-1]))
        return 0
    with pytest.MonkeyPatch.context() as patch:
        cases.install(patch, ())
        if cases.steering().get("violate"):
            plain = shards.Host._report

            def report(self, key, future):
                with contextlib.suppress(PermissionError):  # a built library's name: denied
                    open(Path(self.files.job) / "TensileLibrary_stub.co").close()
                return plain(self, key, future)

            patch.setattr(shards.Host, "_report", report)
        return shards.main(argv)


if __name__ == "__main__":
    sys.exit(main())
