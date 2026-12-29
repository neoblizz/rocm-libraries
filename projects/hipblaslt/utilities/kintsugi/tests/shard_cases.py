# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Hosts of a sharded zero-shot build as real processes over one directory, with the stub
generator of ``parallel_harness``.

``install`` prepares this process: the coordinator and, unless a test says otherwise, a host
of its own. ``start`` runs the worker command in a process group of its own with the same
stub (``python -m kintsugi.tests.shard_cases work --job DIR``). The stub has no generator to
fingerprint, so every process states the manifest ``manifest`` gives. ``STEER`` holds what
the libraries one host starts do beyond the stub; a test gives each host its own.
"""

import contextlib
import json
import multiprocessing
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from kintsugi.advisor.zeroshot import driver, shards

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness

# JSON, see ``worker`` and ``main``: {"runs": directory, "hang": [...], "slow": {...},
# "die_once": [...], "cheat_once": {...}, "violate": true, "manifest": {part: value}}
STEER = "SHARD_CASES"
LEASE_S = 10.0  # long enough that a busy node expires no healthy host
LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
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
    "settings": {"KINTSUGI_OPERAND_BUDGET_BYTES": "17179869184"},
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
    if how == "another library":
        return dict(record, layout="NN" if record["layout"] != "NN" else "TT")
    if how == "outside its library":
        return dict(record, written=dict(record["written"], **{"../../escaped": "0" * 64}))
    if how == "another library's file":
        return dict(record, written=dict(record["written"], **{"zz/record_NN.json": "0" * 64}))
    if how == "a file it did not write":
        name = f"{driver.slug(label)}/record_unwritten.json"
        return dict(record, written=dict(record["written"], **{name: "0" * 64}))
    if how == "other bytes":
        logic = Path(options["stage"], driver.slug(label), Path(record["logic_file"]).name)
        logic.write_text(logic.read_text() + "# changed after the worker hashed it\n")
        return record
    raise ValueError(how)


def worker(arch, label, layout, out_dir, deny, options):
    """``harness.worker`` in a library process, steered by the ``STEER`` of its host.

    ``runs``: a directory that gets a file per library process started, and the marks of
    what happens once. ``hang``: libraries that wait until their pool stops them, or their
    host is gone. ``slow``: seconds a library waits before it starts. ``die_once``: libraries
    whose process ends after writing every file, the first time one runs (over all hosts).
    ``cheat_once``: ``{library: how}``, a record that must be refused (``_cheated``), once.
    """
    steer, name = steering(), f"{label} {layout}"
    if steer.get("runs"):
        Path(steer["runs"], f"{label}-{layout}.{os.getpid()}").write_text("")
    if name in steer.get("hang", ()):
        parent = os.getppid()
        while not driver._stopped() and os.getppid() == parent:
            time.sleep(0.02)
        return {"type": label, "layout": layout, "outcome": "failed", "error": "cancelled"}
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
        if not path.name.startswith(("died-", "cheated-")):
            name = path.name.rsplit(".", 1)[0]
            found[name] = found.get(name, 0) + 1
    return found


def install(monkeypatch, labels):
    """``harness.install`` with this module's worker and manifest."""
    harness.install(monkeypatch, labels)
    monkeypatch.setattr(driver, "_worker", worker)
    monkeypatch.setattr(shards, "manifest", manifest)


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


def comparable(result):
    """``harness.comparable`` of a job without what only a sharded build has: its ``shards``
    directory (outside the frozen set) and the ``shards`` section of its record."""
    root = Path(result["out_dir"])
    hidden = root.with_name(root.name + ".shards")
    moved = (root / shards.DIRECTORY).is_dir()
    if moved:
        (root / shards.DIRECTORY).rename(hidden)
    try:
        found = harness.comparable(result)
    finally:
        if moved:
            hidden.rename(root / shards.DIRECTORY)
    found["result"].pop("shards", None)
    found["zero-shot-job.json"].pop("shards", None)
    return found


def start(job, cpus=2, steer=None, arguments=(), log=None):
    """A worker host of ``job`` in a process group of its own, with ``cpus`` slots; ``steer``
    replaces ``STEER`` for the libraries it starts. Its messages go to the file ``log``."""
    environment = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(path for path in sys.path if path),
        KINTSUGI_CPU_BUDGET=str(cpus),
    )
    if steer is not None:
        environment[STEER] = json.dumps(steer)
    command = [sys.executable, "-m", "kintsugi.tests.shard_cases", "work", "--job", str(job)]
    with open(log or os.devnull, "ab") as output:
        return subprocess.Popen(
            [*command, *arguments],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def coordinate(job, lease_s, log=None):
    """A coordinator of ``job`` over ``LABELS`` in a process group of its own, building too:
    what ``build`` does, in a process a test can kill."""
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join(path for path in sys.path if path))
    command = [sys.executable, "-m", "kintsugi.tests.shard_cases", "build", "--job", str(job)]
    with open(log or os.devnull, "ab") as output:
        return subprocess.Popen(
            [*command, "--lease", str(lease_s)],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def stop(process):
    """End a host started by ``start`` with everything it started."""
    if process.poll() is None:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=60)


def until(condition, what, timeout=120.0):
    """Wait until ``condition()`` is true; fail the test after ``timeout`` seconds."""
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(f"timed out waiting for {what}")
        time.sleep(0.05)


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
    coordinates a job instead (``coordinate``). With
    ``violate`` in ``STEER`` the host's own guard records a violation when its first library
    has ended.
    """
    from kintsugi.tests import shard_cases as cases  # by its name: the libraries import it

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "relay":
        argv = argv[argv.index("work") :]
    if argv and argv[0] == "build":  # ``coordinate``: build --job DIR --lease SECONDS
        with pytest.MonkeyPatch.context() as patch:
            cases.install(patch, cases.LABELS)
            cases.build(argv[argv.index("--job") + 1], lease_s=float(argv[-1]))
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
