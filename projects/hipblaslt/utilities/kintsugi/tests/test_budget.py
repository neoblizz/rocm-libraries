# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The CPU budget of zero-shot builds: what bounds it, how builds share it, and that a job's
records are the same for any number of slots. CPU fakes and stub workers; no generator."""

import json
import os
import subprocess
import threading
import time
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, driver, oracle
from kintsugi.mcp.server import arguments as server_arguments

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
WAIT = 60  # seconds a test waits for a thread or an event before it fails
GUARDED = {"status": "guarded", "violations": 0}
# Fields of a job that may differ between two runs of one request.
VOLATILE = {"workers", "cpu_budget", "elapsed_s", "pid", "created", "digest", "list_digest"}


@pytest.fixture
def machine(monkeypatch):
    """A machine with 8 usable CPUs, plenty of memory and no operator or Slurm setting."""
    monkeypatch.setattr(budget_module, "_available", lambda: 8)
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 20)
    for name in (budget_module.LIMIT_VARIABLE, budget_module.WORKER_MEMORY_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)


# --- detection ---------------------------------------------------------------------------


def detect(monkeypatch, environ=None, limit=None, available=8, memory_mb=1 << 20):
    monkeypatch.setattr(budget_module, "_available", lambda: available)
    if memory_mb is not None:
        monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: memory_mb)
    return budget_module.detect(limit, environ=environ or {})


def test_the_default_budget_is_every_cpu_the_process_may_use(monkeypatch):
    found = detect(monkeypatch)
    assert (found["cpus"], found["bound_by"]) == (8, "available")
    assert found["limits"] == {"available": 8, "slurm": None, "operator": None, "memory": 2048}
    assert found["worker_memory_mb"] == budget_module.WORKER_MEMORY_MB
    assert found["threads_per_worker"] == 1


@pytest.mark.parametrize(
    "environ, cpus",
    [
        ({"SLURM_JOB_ID": "7", "SLURM_CPUS_PER_TASK": "2", "SLURM_CPUS_ON_NODE": "6"}, 2),
        ({"SLURM_JOB_ID": "7", "SLURM_CPUS_ON_NODE": "6"}, 6),
        ({"SLURM_JOB_ID": "7", "SLURM_CPUS_ON_NODE": "64"}, 8),
        # Left over from another shell: not a job, so not an allocation.
        ({"SLURM_CPUS_PER_TASK": "2"}, 8),
    ],
)
def test_a_slurm_allocation_caps_the_budget(monkeypatch, environ, cpus):
    found = detect(monkeypatch, environ)
    assert found["cpus"] == cpus
    assert found["bound_by"] == ("slurm" if cpus < 8 else "available")


def test_the_operator_limit_caps_the_budget_and_never_raises_it(monkeypatch):
    variable = budget_module.LIMIT_VARIABLE
    assert detect(monkeypatch, limit=3)["cpus"] == 3
    assert detect(monkeypatch, {variable: "5"})["bound_by"] == "operator"
    assert detect(monkeypatch, {variable: "5"}, limit=3)["limits"]["operator"] == 3
    assert detect(monkeypatch, {variable: "2"}, limit=3)["cpus"] == 2
    assert detect(monkeypatch, limit=64)["cpus"] == 8
    assert detect(monkeypatch, limit=0)["limits"]["operator"] is None  # as omitted
    for bad in ({variable: "0"}, {variable: "many"}, {variable: "-2"}):
        with pytest.raises(ValueError, match=variable):
            detect(monkeypatch, bad)
    for bad in (-1, 2.5, True, "x"):
        with pytest.raises(ValueError, match="worker limit"):
            detect(monkeypatch, limit=bad)


def test_memory_caps_the_budget_at_the_documented_figure_or_the_operators(monkeypatch):
    variable = budget_module.WORKER_MEMORY_VARIABLE
    found = detect(monkeypatch, memory_mb=3 * budget_module.WORKER_MEMORY_MB + 1)
    assert (found["cpus"], found["bound_by"]) == (3, "memory")
    found = detect(monkeypatch, {variable: "1024"}, memory_mb=4096)
    assert (found["cpus"], found["worker_memory_mb"]) == (4, 1024)
    assert detect(monkeypatch, memory_mb=1)["cpus"] == 1  # never less than one worker
    with pytest.raises(ValueError, match=variable):
        detect(monkeypatch, {variable: "lots"})


def test_slurm_memory_is_read_inside_a_job(monkeypatch):
    monkeypatch.setattr(
        budget_module.os, "sysconf", lambda name: {"SC_PAGE_SIZE": 4096}.get(name, 1 << 22)
    )
    physical = (1 << 22) * 4096 // 2**20
    job = {"SLURM_JOB_ID": "7"}
    assert budget_module._memory_mb({}) == physical
    assert budget_module._memory_mb({"SLURM_MEM_PER_NODE": "2048"}) == physical
    assert budget_module._memory_mb(dict(job, SLURM_MEM_PER_NODE="2048")) == 2048
    per_cpu = dict(job, SLURM_MEM_PER_CPU="512", SLURM_CPUS_ON_NODE="6")
    assert budget_module._memory_mb(per_cpu) == 3072
    assert budget_module._memory_mb(dict(job, SLURM_MEM_PER_NODE="0")) == physical  # no limit


def test_the_real_machine_has_at_least_one_cpu():
    assert budget_module.cpus() >= 1
    assert budget_module.cpus(1) == 1


def test_a_budget_checks_its_settings_at_once_and_detects_at_first_use(monkeypatch, machine):
    detected, detect = [], budget_module.detect
    monkeypatch.setattr(budget_module, "detect", lambda *a: detected.append(a) or detect(*a))
    with pytest.raises(ValueError, match="worker limit"):
        budget_module.Budget(-2)
    monkeypatch.setenv(budget_module.LIMIT_VARIABLE, "some")
    with pytest.raises(ValueError, match=budget_module.LIMIT_VARIABLE):
        budget_module.Budget()
    monkeypatch.delenv(budget_module.LIMIT_VARIABLE)
    idle = budget_module.Budget(3)
    assert not detected
    assert idle.cpus == 3 and idle.record["bound_by"] == "operator" and detected == [(3,)]
    assert idle.record["build_checks"] == 1
    assert (idle.workers(10), idle.workers(2), idle.workers(10, 2), idle.workers(0)) == (3, 2, 2, 1)


def test_build_checks_follow_the_budget(monkeypatch, machine):
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 30)
    for available, checks in ((1, 1), (47, 1), (48, 2), (1000, 41)):
        monkeypatch.setattr(budget_module, "_available", lambda: available)
        assert budget_module.Budget().record["build_checks"] == checks


# --- plain functions ---------------------------------------------------------------------


def test_shares_split_the_slots_and_count_the_owner():
    assert budget_module.shares(24, 36) == [1] * 36
    assert budget_module.shares(8, 8) == [1] * 8
    assert budget_module.shares(128, 36) == [4] * 20 + [3] * 16
    assert budget_module.shares(7, 3) == [3, 2, 2]
    assert budget_module.shares(8, 0) == []
    for cpus, count in ((128, 36), (1000, 138), (7, 3), (5, 5)):
        assert sum(budget_module.shares(cpus, count)) == cpus


def test_longest_first_keeps_the_order_of_equal_costs():
    tasks = [("a", 1), ("b", 3), ("c", 1), ("d", 3), ("e", 2)]
    ordered = budget_module.longest_first(tasks, lambda task: task[1])
    assert ordered == [("b", 3), ("d", 3), ("e", 2), ("a", 1), ("c", 1)]
    assert tasks[0] == ("a", 1)  # the plan is not reordered in place


def test_thread_limits_hold_inside_the_block_and_the_environment_returns(monkeypatch):
    monkeypatch.setenv("OMP_NUM_THREADS", "7")
    monkeypatch.delenv("OPENBLAS_NUM_THREADS", raising=False)
    with budget_module.thread_limits():
        assert {os.environ[name] for name in budget_module.THREAD_VARIABLES} == {"1"}
        with budget_module.thread_limits():  # a build inside a build
            assert os.environ["OMP_NUM_THREADS"] == "1"
        assert os.environ["OPENBLAS_NUM_THREADS"] == "1"
    assert os.environ["OMP_NUM_THREADS"] == "7"
    assert "OPENBLAS_NUM_THREADS" not in os.environ


# --- the gate ----------------------------------------------------------------------------


class Calls:
    """Calls that block until released, with the most that ran at once."""

    def __init__(self):
        self.lock = threading.Lock()
        self.started = []
        self.events = {}
        self.running = self.peak = 0

    def event(self, name):
        with self.lock:
            return self.events.setdefault(name, threading.Event())

    def run(self, name, result=None):
        with self.lock:
            self.started.append(name)
            self.running += 1
            self.peak = max(self.peak, self.running)
        try:
            assert self.event(name).wait(WAIT), f"{name} was never released"
            if isinstance(result, Exception):
                raise result
            return name if result is None else result
        finally:
            with self.lock:
                self.running -= 1

    def wait_started(self, count):
        deadline = time.monotonic() + WAIT
        while len(self.started) < count:
            assert time.monotonic() < deadline, f"{len(self.started)} of {count} calls started"
            time.sleep(0.005)
        return list(self.started)

    def release(self, *names):
        for name in names:
            self.event(name).set()


def test_a_gate_never_runs_more_calls_than_the_budget_has_slots(machine):
    calls, shared = Calls(), budget_module.Budget(3)
    names = [f"call{index}" for index in range(10)]
    calls.release(*names)
    with ThreadPoolExecutor(8) as threads, shared.gate(threads) as pool:
        futures = {pool.submit(calls.run, name): name for name in names}
        assert {future.result(WAIT) for future in as_completed(futures, WAIT)} == set(names)
        assert all(future.result() == name for future, name in futures.items())
    assert calls.peak <= 3 and sorted(calls.started) == names


def test_a_gate_starts_calls_in_the_order_given_and_frees_slots_as_they_end(machine):
    calls, shared = Calls(), budget_module.Budget(2)
    with ThreadPoolExecutor(8) as threads, shared.gate(threads) as pool:
        futures = [pool.submit(calls.run, name) for name in "abcd"]
        assert calls.wait_started(2) == ["a", "b"]
        assert not futures[2].done() and not futures[2].running()
        calls.release("b")
        assert futures[1].result(WAIT) == "b"
        assert calls.wait_started(3) == ["a", "b", "c"]
        calls.release("a", "c", "d")
        assert [future.result(WAIT) for future in futures] == list("abcd")
    assert calls.peak == 2


def test_a_free_slot_goes_to_the_build_that_holds_the_fewest(machine):
    calls, shared = Calls(), budget_module.Budget(2)
    with ThreadPoolExecutor(8) as threads:
        with shared.gate(threads) as first, shared.gate(threads) as second:
            ahead = [first.submit(calls.run, f"first{index}") for index in range(4)]
            calls.wait_started(2)
            behind = [second.submit(calls.run, f"second{index}") for index in range(2)]
            calls.release("first0")
            # first holds one slot and second none: second's call starts before first's next.
            assert calls.wait_started(3)[2] == "second0"
            calls.release("second0")
            # Both hold... first one, second none again.
            assert calls.wait_started(4)[3] == "second1"
            calls.release(*(f"first{index}" for index in range(1, 4)), "second1")
            assert [future.result(WAIT) for future in ahead + behind]
    assert calls.peak == 2


def test_a_gate_limit_leaves_slots_to_other_builds(machine):
    calls, shared = Calls(), budget_module.Budget(4)
    with ThreadPoolExecutor(8) as threads, shared.gate(threads, 1) as pool:
        futures = [pool.submit(calls.run, name) for name in "abc"]
        calls.wait_started(1)
        with shared.slots() as free:
            assert free == 3
        calls.release(*"abc")
        assert [future.result(WAIT) for future in futures] == list("abc")
    assert calls.peak == 1


def test_a_call_can_hold_several_slots(machine):
    calls, shared = Calls(), budget_module.Budget(4)
    with ThreadPoolExecutor(8) as threads, shared.gate(threads) as pool:
        wide = pool.submit(calls.run, "wide", slots=3)
        narrow = [pool.submit(calls.run, name) for name in "ab"]
        assert calls.wait_started(2) == ["wide", "a"]
        calls.release("a")
        assert calls.wait_started(3)[2] == "b"
        calls.release("wide", "b")
        assert [future.result(WAIT) for future in [wide, *narrow]] == ["wide", "a", "b"]
        # More than the budget has is cut to the budget instead of waiting forever.
        calls.release("all")
        assert pool.submit(calls.run, "all", slots=99).result(WAIT) == "all"


def test_a_failed_call_reports_its_error_and_frees_its_slot(machine):
    calls, shared = Calls(), budget_module.Budget(1)
    calls.release("bad", "good")
    with ThreadPoolExecutor(2) as threads, shared.gate(threads) as pool:
        bad = pool.submit(calls.run, "bad", KeyError("lost"))
        good = pool.submit(calls.run, "good")
        assert isinstance(bad.exception(WAIT), KeyError)
        assert good.result(WAIT) == "good"


def test_a_pool_that_refuses_a_call_fails_that_call_only(machine):
    class Broken:
        def submit(self, function, *args):
            raise BrokenProcessPool("a worker died")

    shared = budget_module.Budget(1)
    with shared.gate(Broken()) as pool:
        futures = [pool.submit(print, index) for index in range(3)]
        assert all(isinstance(f.exception(WAIT), BrokenProcessPool) for f in futures)
    with shared.slots() as free:  # every slot came back
        assert free == 1


def test_leaving_a_gate_cancels_what_has_not_started(machine):
    calls, shared = Calls(), budget_module.Budget(1)
    with ThreadPoolExecutor(2) as threads:
        with pytest.raises(RuntimeError, match="stop"):
            with shared.gate(threads) as pool:
                running = pool.submit(calls.run, "running")
                waiting = [pool.submit(calls.run, name) for name in "xy"]
                calls.wait_started(1)
                raise RuntimeError("stop")
        assert all(future.cancelled() for future in waiting)
        calls.release("running", "x", "y")
        assert running.result(WAIT) == "running"
    assert calls.started == ["running"]
    with shared.slots() as free:
        assert free == 1


def test_slots_feed_a_plain_worker_count(machine):
    shared = budget_module.Budget(4)
    with shared.slots() as everything:
        assert everything == 4
    with shared.slots(2) as some, shared.slots() as rest:
        assert (some, rest) == (2, 2)
    calls = Calls()
    with ThreadPoolExecutor(8) as threads, shared.gate(threads) as pool:
        futures = [pool.submit(calls.run, name) for name in "abcd"]
        calls.wait_started(4)
        waited = []

        def discovery():
            with shared.slots() as granted:  # waits for a library to end
                waited.append(granted)

        thread = threading.Thread(target=discovery)
        thread.start()
        thread.join(0.2)
        assert thread.is_alive() and not waited
        calls.release("c")
        thread.join(WAIT)
        assert waited == [1]
        calls.release(*"abd")
        assert [future.result(WAIT) for future in futures] == list("abcd")


def test_a_synchronous_pool_does_not_recurse(machine):
    """A pool that runs each call inside ``submit`` (the job tests' fake) starts the next call
    from a loop, not from the previous call's callback."""

    class Inline:
        def submit(self, function, *args):
            future = Future()
            future.set_result(function(*args))
            return future

    shared, count = budget_module.Budget(2), 3000
    with shared.gate(Inline()) as pool:
        futures = [pool.submit(int, index) for index in range(count)]
        assert [future.result(WAIT) for future in futures] == list(range(count))


# --- worker processes --------------------------------------------------------------------


def _environment():
    """A worker's thread variables as it was started with, and as it runs."""
    names = [name.encode() for name in budget_module.THREAD_VARIABLES]
    pairs = (item.partition(b"=") for item in Path("/proc/self/environ").read_bytes().split(b"\0"))
    started = {name.decode(): value.decode() for name, _, value in pairs if name in names}
    running = {name: os.environ.get(name) for name in budget_module.THREAD_VARIABLES}
    return started, running, budget_module._WORKER["build_checks"] is not None


def _check(directory, count, hold):
    """One build check's (start, end), entered once ``count`` workers are waiting for it."""
    directory = Path(directory)
    (directory / f"ready-{os.getpid()}").touch()
    deadline = time.monotonic() + WAIT
    while len(list(directory.glob("ready-*"))) < count and time.monotonic() < deadline:
        time.sleep(0.01)
    with budget_module.build_check_slot():
        started = time.monotonic()
        time.sleep(hold)
        return started, time.monotonic()


def _exit_or_return(dies, value):
    if dies:
        os._exit(70)
    time.sleep(0.05)
    return value


def _pool(shared, workers):
    import multiprocessing

    return ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("spawn"),
        **shared.pool_options(),
    )


@pytest.mark.skipif(not Path("/proc/self/environ").exists(), reason="needs /proc")
def test_workers_start_with_one_thread_per_math_library(machine, monkeypatch):
    monkeypatch.setenv("OMP_NUM_THREADS", "7")
    monkeypatch.delenv("OPENBLAS_NUM_THREADS", raising=False)
    shared = budget_module.Budget(2)
    with _pool(shared, 2) as processes, shared.gate(processes) as pool:
        started, running, throttled = pool.submit(_environment).result(WAIT)
    limited = dict.fromkeys(budget_module.THREAD_VARIABLES, "1")
    assert started == limited  # inherited when the process was spawned: before any import
    assert running == limited and throttled
    assert os.environ["OMP_NUM_THREADS"] == "7" and "OPENBLAS_NUM_THREADS" not in os.environ


def test_a_worker_that_dies_fails_its_pools_calls_and_frees_every_slot(machine):
    """The pool tells the gate about the death from a callback it runs under its own lock;
    the calls still waiting must then be refused, not left waiting."""
    shared = budget_module.Budget(2)
    with _pool(shared, 2) as processes, shared.gate(processes) as pool:
        futures = [pool.submit(_exit_or_return, index == 1, index) for index in range(8)]
        outcomes = [future.exception(WAIT) for future in futures]
        late = pool.submit(_exit_or_return, False, 8)  # the pool is broken by now
        assert isinstance(late.exception(WAIT), BrokenProcessPool)
    assert isinstance(outcomes[1], BrokenProcessPool)
    for index, (future, outcome) in enumerate(zip(futures, outcomes)):
        assert isinstance(outcome, BrokenProcessPool) or future.result() == index
    with shared.slots() as free:
        assert free == 2


def _most_at_once(intervals):
    events = sorted([(start, 1) for start, _ in intervals] + [(end, -1) for _, end in intervals])
    running = most = 0
    for _, change in events:
        running += change
        most = max(most, running)
    return most


@pytest.mark.parametrize("cpus_per_check, most", [(budget_module.BUILD_CHECK_CPUS, 1), (1, 4)])
def test_build_checks_wait_their_turn_and_all_run(
    machine, monkeypatch, tmp_path, cpus_per_check, most
):
    monkeypatch.setattr(budget_module, "BUILD_CHECK_CPUS", cpus_per_check)
    shared = budget_module.Budget(4)
    assert shared.record["build_checks"] == most
    with _pool(shared, 4) as processes, shared.gate(processes) as pool:
        futures = [pool.submit(_check, str(tmp_path), 4, 0.3) for _ in range(4)]
        intervals = [future.result(WAIT) for future in futures]
    assert len(intervals) == 4  # none skipped
    # Four checks become ready together: they overlap unless the budget makes them take turns.
    overlap = _most_at_once(intervals)
    assert overlap == 1 if most == 1 else 1 < overlap <= most


def test_a_build_check_runs_at_once_outside_a_budget_and_after_a_lost_slot(monkeypatch):
    assert budget_module._WORKER["build_checks"] is None
    with budget_module.build_check_slot():
        pass
    lost = threading.BoundedSemaphore(1)
    lost.acquire()  # a worker that was killed while it held the slot
    monkeypatch.setitem(budget_module._WORKER, "build_checks", lost)
    monkeypatch.setattr(budget_module, "BUILD_CHECK_WAIT_S", 0.05)
    ran = []
    with budget_module.build_check_slot():
        ran.append(True)
    assert ran and not lost.acquire(blocking=False)  # ran, and released nothing it did not hold


def test_the_logic_check_holds_a_build_check_slot_while_it_runs(monkeypatch, tmp_path):
    slot = threading.BoundedSemaphore(1)
    monkeypatch.setitem(budget_module._WORKER, "build_checks", slot)

    def run(command, **_):
        assert not slot.acquire(blocking=False), "the check ran without its slot"
        return subprocess.CompletedProcess(command, 0, "Keep 2 solutions\nReject 0 solutions\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    found = oracle.logic_check(tmp_path / "x.yaml", ARCH)
    assert (found["status"], found["keep"], found["reject"]) == ("accepted", 2, 0)
    assert slot.acquire(blocking=False)  # released


# --- jobs --------------------------------------------------------------------------------

LABELS = ("a", "b", "c")


def install(monkeypatch, pool, labels=LABELS, modelled=()):
    """The job fakes with ``pool`` as the driver's pool; ``modelled`` labels get
    matrix-instruction libraries."""
    fakes.install(monkeypatch, labels=labels)
    for row in coverage._MATRIX[ARCH]:
        for verdict in row["layouts"].values():
            verdict["origami_scoreable"] = row["type"] in modelled
    monkeypatch.setattr(driver, "ProcessPoolExecutor", pool)


def threads(calls=None, delay=lambda label, layout: 0.0):
    """A pool of threads that runs the fake worker, ``delay`` seconds late."""
    work = fakes.worker()

    def run(arch, label, layout, *rest):
        if calls is not None:
            calls.release((label, layout))
            calls.run((label, layout), True)
        time.sleep(delay(label, layout))
        return work(arch, label, layout, *rest)

    class Threads(ThreadPoolExecutor):
        def __init__(self, max_workers=None, **_):
            super().__init__(max_workers)

        def submit(self, function, *args):
            return super().submit(run, *args)

    return Threads


def build(directory, **options):
    with fakes.session(directory):
        return driver.build_all(
            ARCH,
            directory / "job",
            progress=lambda _m: None,
            attestation=lambda: GUARDED,
            **options,
        )


def comparable(value, root):
    """A job or a record without the fields that may differ between runs of one request."""
    if isinstance(value, dict):
        return {k: comparable(v, root) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [comparable(item, root) for item in value]
    return value.replace(str(root), "ROOT") if isinstance(value, str) else value


def files(directory):
    """Every file a job wrote except its freeze, by relative path, comparable."""
    found = {}
    for path in sorted((directory / "job").rglob("*")):
        name = str(path.relative_to(directory))
        if not path.is_file() or path.name in ("freeze.json", "FROZEN", "SHA256SUMS"):
            continue
        text = path.read_text()
        found[name] = (
            comparable(json.loads(text), directory)
            if path.suffix == ".json"
            else text.replace(str(directory), "ROOT")
        )
    return found


def test_a_job_is_the_same_for_any_worker_count_and_completion_order(
    tmp_path, monkeypatch, machine
):
    planned = [(label, layout) for label in LABELS for layout in coverage.LAYOUTS]
    late = {task: 0.002 * (len(planned) - index) for index, task in enumerate(planned)}
    jobs = {}
    for name, workers, delay in (
        ("one", 1, lambda *task: 0.0),
        ("three", 3, lambda *task: late[task]),  # the last planned finishes first
        ("eight", 8, lambda *task: late[task]),
        ("default", None, lambda *task: 0.002 * (hash(task) % 7)),
    ):
        install(monkeypatch, threads(delay=delay), modelled=("b",))
        (tmp_path / name).mkdir()
        result = build(tmp_path / name, workers=workers)
        assert result["verdict"]["status"] == "complete", result["verdict"]
        assert result["workers"] == min(len(planned), workers or 8)
        assert [(row["type"], row["layout"]) for row in result["libraries"]] == planned
        jobs[name] = (comparable(result, tmp_path / name), files(tmp_path / name))
    assert len(jobs["one"][1]) > 2 * len(planned)  # records, audits, libraries, scope, job
    for name in ("three", "eight", "default"):
        assert jobs[name] == jobs["one"], name


def test_a_job_starts_the_longest_libraries_first_and_lists_them_as_planned(
    tmp_path, monkeypatch, machine
):
    calls = Calls()
    install(monkeypatch, threads(calls), modelled=("b", "c"))
    result = build(tmp_path, workers=1)
    layouts = list(coverage.LAYOUTS)
    assert calls.started == [(label, layout) for label in "bca" for layout in layouts]
    assert [(row["type"], row["layout"]) for row in result["libraries"]] == [
        (label, layout) for label in "abc" for layout in layouts
    ]
    assert calls.peak == 1


def test_a_job_records_its_budget(tmp_path, monkeypatch, machine):
    install(monkeypatch, threads())
    result = build(tmp_path, workers=3)
    assert result["workers"] == 3
    assert result["cpu_budget"]["cpus"] == 3 and result["cpu_budget"]["bound_by"] == "operator"
    assert result["cpu_budget"]["limits"] == {
        "available": 8,
        "slurm": None,
        "operator": 3,
        "memory": 2048,
    }
    assert (
        result["cpu_budget"]["threads_per_worker"] == 1
        and result["cpu_budget"]["build_checks"] == 1
    )
    saved = json.loads((tmp_path / "job" / "zero-shot-job.json").read_text())
    assert saved["cpu_budget"] == result["cpu_budget"]


def test_builds_of_one_process_share_one_budget(tmp_path, monkeypatch, machine):
    """Two builds at once on a 2-slot budget: never more than two libraries run, and the
    second build gets a slot as soon as the first frees one."""
    calls, shared = Calls(), budget_module.Budget(2)
    work = fakes.worker()

    def run(arch, label, layout, out_dir, *rest):
        return calls.run(
            (Path(out_dir).parent.name, label, layout), work(arch, label, layout, out_dir, *rest)
        )

    class Threads(ThreadPoolExecutor):
        def __init__(self, max_workers=None, **_):
            super().__init__(max_workers)

        def submit(self, function, *args):
            return super().submit(run, *args)

    install(monkeypatch, Threads, labels=("a", "b"))
    results = {}

    def job(name):
        (tmp_path / name).mkdir()
        results[name] = driver.build_all(
            ARCH,
            tmp_path / name / "job",
            budget=shared,
            progress=lambda _m: None,
            attestation=lambda: GUARDED,
        )

    with fakes.session(tmp_path):
        first = threading.Thread(target=job, args=("first",))
        first.start()
        calls.wait_started(2)
        second = threading.Thread(target=job, args=("second",))
        second.start()
        deadline = time.monotonic() + WAIT
        while len(shared._claims) < 2:  # the second build is waiting for a slot
            assert time.monotonic() < deadline
            time.sleep(0.005)
        calls.release(calls.started[0])
        assert calls.wait_started(3)[2][0] == "second"
        for index in range(3, 16):
            calls.release(*calls.wait_started(index))
        calls.release(*calls.wait_started(16))
        first.join(WAIT)
        second.join(WAIT)
    assert calls.peak == 2 and len(calls.started) == 16
    for name in ("first", "second"):
        assert results[name]["verdict"]["status"] == "complete", results[name]["verdict"]
        assert results[name]["cpu_budget"]["cpus"] == 2 and results[name]["workers"] == 2


def stub_worker(arch, label, layout, out_dir, deny, options):
    """A library worker for real worker processes: the fake's record, and a note of the
    thread variables it was started with."""
    record = fakes.worker()(arch, label, layout, out_dir, deny, options)
    started, running, throttled = _environment()
    note = {"pid": os.getpid(), "started": started, "running": running, "throttled": throttled}
    (Path(out_dir).parent / f"worker-{label}-{layout}.json").write_text(json.dumps(note))
    return record


@pytest.mark.skipif(not Path("/proc/self/environ").exists(), reason="needs /proc")
def test_a_job_on_real_worker_processes_is_the_same_for_one_and_three(
    tmp_path, monkeypatch, machine
):
    install(monkeypatch, ProcessPoolExecutor, labels=("a", "b"))
    monkeypatch.setattr(driver, "_worker", stub_worker)
    limited = dict.fromkeys(budget_module.THREAD_VARIABLES, "1")
    jobs = {}
    for name, workers in (("one", 1), ("three", 3)):
        (tmp_path / name).mkdir()
        result = build(tmp_path / name, workers=workers)
        assert result["verdict"]["status"] == "complete", result["verdict"]
        notes = [
            json.loads(path.read_text()) for path in sorted((tmp_path / name).glob("worker-*.json"))
        ]
        assert len(notes) == 8 and 1 <= len({note["pid"] for note in notes}) <= workers
        assert os.getpid() not in {note["pid"] for note in notes}
        assert all(note["started"] == limited == note["running"] for note in notes)
        assert all(note["throttled"] for note in notes)
        jobs[name] = (comparable(result, tmp_path / name), files(tmp_path / name))
    assert jobs["three"] == jobs["one"]


# --- the server --------------------------------------------------------------------------


def test_the_server_option_is_the_operators(monkeypatch, capsys, machine):
    assert server_arguments([]).cpu_budget is None
    assert server_arguments(["--cpu-budget", "6"]).cpu_budget == 6
    for bad in ("0", "-3", "many"):
        with pytest.raises(SystemExit):
            server_arguments(["--cpu-budget", bad])
    assert "--cpu-budget" in capsys.readouterr().err
    monkeypatch.setenv(budget_module.WORKER_MEMORY_VARIABLE, "0")
    with pytest.raises(SystemExit):
        server_arguments([])
    assert budget_module.WORKER_MEMORY_VARIABLE in capsys.readouterr().err


def test_a_bad_setting_stops_a_build_before_anything_is_written(tmp_path, monkeypatch, machine):
    install(monkeypatch, threads())
    monkeypatch.setattr(coverage, "matrix", lambda *_: pytest.fail("discovery ran"))
    for bad in ({"workers": -1}, {"environ": "0"}):
        if "environ" in bad:
            monkeypatch.setenv(budget_module.LIMIT_VARIABLE, bad.pop("environ"))
        with pytest.raises(ValueError, match="positive integer"):
            driver.build_all(ARCH, tmp_path / "job", **bad)
    assert not (tmp_path / "job").exists()


def test_every_build_of_a_server_draws_on_its_budget(tmp_path, monkeypatch, machine):
    install(monkeypatch, threads())
    seen = []
    real = driver.build_all
    monkeypatch.setattr(
        driver, "build_all", lambda *a, **k: seen.append(k["budget"]) or real(*a, **k)
    )
    request = {
        "description": f"an Origami library of every data type for {ARCH}",
        "wait_seconds": WAIT,
    }
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path, cpu_budget=2)
        jobs = [server.handlers.call("kintsugi_build_library", dict(request)) for _ in range(2)]
    assert seen == [server.budget, server.budget] and server.budget.cpus == 2
    for job in jobs:
        assert job["state"] == "succeeded", job
        assert (
            job["result"]["cpu_budget"]["limits"]["operator"] == 2 and job["result"]["workers"] == 2
        )
