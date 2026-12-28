# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Per-stage records (``kintsugi.stages/1``): what each stage measures and where it is kept."""

import json
import multiprocessing
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import pytest

from kintsugi.advisor.zeroshot import stages

from .test_certificate_stats import _synthesize

BUSY = "import time\nt = time.process_time() + 0.05\nwhile time.process_time() < t: pass"
counts_launches = pytest.mark.skipif(
    stages.launched() is None, reason="launches are counted with sys.monitoring (Python 3.12)"
)


def _busy(seconds):
    end = time.process_time() + seconds
    while time.process_time() < end:
        pass


def _exit(_):
    os._exit(3)


def test_laps_measure_time_cpu_and_children():
    counter = {"n": 0}
    recorder = stages.Stages("sleep")
    time.sleep(0.05)
    recorder.lap("busy", workers=3, round=2)
    recorder.counting(lambda: dict(counter))
    _busy(0.05)
    counter["n"] += 5
    recorder.lap("children")
    for _ in range(2):
        subprocess.run([sys.executable, "-c", BUSY], check=True)  # nosec B603: a fixed command
    recorder.note(libraries=4)
    recorder.lap("open")
    found = recorder.record()
    assert found["schema"] == stages.SCHEMA and found["clock"] == "monotonic"
    sleep, busy, children = found["stages"]
    assert [sleep["stage"], busy["stage"], children["stage"]] == ["sleep", "busy", "children"]
    assert sleep["wall_s"] >= 0.05 and sleep["cpu_s"] < sleep["wall_s"]
    assert busy["workers"] == 3 and busy["round"] == 2 and sleep["workers"] == 1
    assert busy["cpu_s"] >= 0.04 and busy["thread_cpu_s"] >= 0.04
    assert busy["n"] == 5 and children["n"] == 0  # counter changes per stage
    assert children["libraries"] == 4
    assert children["children_cpu_s"] >= 0.08
    assert children["peak_rss_mb"] > 0 and children["children_peak_rss_mb"] > 0
    assert found["total"]["wall_s"] >= sum(stage["wall_s"] for stage in found["stages"]) - 0.01
    assert json.loads(json.dumps(found)) == found
    recorder.close()
    assert [stage["stage"] for stage in recorder.record()["stages"]][-1] == "open"
    assert recorder.elapsed() >= found["total"]["wall_s"]


@counts_launches
def test_a_process_is_counted_once_when_it_has_started(tmp_path):
    command = [sys.executable, "-c", "pass"]
    context = multiprocessing.get_context("spawn")
    recorder = stages.Stages("fork_exec")
    subprocess.run(command, check=True)  # nosec B603
    recorder.lap("posix_spawn")  # the path subprocess takes when it need not close descriptors
    subprocess.run(command, check=True, close_fds=False)  # nosec B603
    recorder.lap("missing")
    with pytest.raises(OSError):
        subprocess.run([str(tmp_path / "no-such-program")], check=True)  # nosec B603
    recorder.lap("pool")
    with ProcessPoolExecutor(3, mp_context=context) as pool:
        assert list(pool.map(abs, range(-6, 0))) == [6, 5, 4, 3, 2, 1]
    recorder.lap("dies")  # a worker that started and died without a result still started
    with pytest.raises(BrokenProcessPool), ProcessPoolExecutor(1, mp_context=context) as pool:
        pool.submit(_exit, 0).result()
    recorder.close()
    started = {s["stage"]: s["processes_started"] for s in recorder.record()["stages"]}
    assert started == {"fork_exec": 1, "posix_spawn": 1, "missing": 0, "pool": 3, "dies": 1}
    # what native code starts cannot be seen from the process: unknown, never zero
    assert all(s["native_processes_started"] is None for s in recorder.record()["stages"])


def test_the_available_cpus_follow_the_allocation_not_only_the_affinity(monkeypatch):
    pytest.importorskip("tensilelite.Common.Parallel", reason="requires TensileLite")
    monkeypatch.delenv("KUBE_CPU_REQUEST", raising=False)
    free = stages.cpus()
    assert 1 <= free["available"] <= free["affinity"] <= free["machine"]
    monkeypatch.setenv("KUBE_CPU_REQUEST", "1")
    limited = stages.cpus()
    assert limited["available"] == 1 and limited["affinity"] == free["affinity"]


def test_without_the_resource_module_times_remain_and_the_rest_is_unknown():
    script = (
        "import json, sys\n"
        "sys.modules['resource'] = None\n"
        "from kintsugi.advisor.zeroshot import driver, stages, synth\n"
        "recorder = stages.Stages('only')\n"
        "sum(range(200000))\n"
        "recorder.close()\n"
        "print(json.dumps(recorder.record()))\n"
    )
    done = subprocess.run(  # nosec B603: this interpreter, a fixed script
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    record = json.loads(done.stdout.splitlines()[-1])
    (stage,) = record["stages"]
    assert stage["wall_s"] >= 0 and stage["cpu_s"] >= 0 and stage["thread_cpu_s"] >= 0
    assert stage["children_cpu_s"] is None
    assert stage["peak_rss_mb"] is None and stage["children_peak_rss_mb"] is None
    assert record["total"]["wall_s"] >= stage["wall_s"]


def test_a_producer_records_its_cost_once_for_every_later_run():
    calls = []

    @stages.producer
    def cached(kind, key, compute):
        return compute() if kind == "computed" else "stored"

    def compute():
        calls.append(1)
        time.sleep(0.05)
        return "rows"

    before = stages.Stages()
    assert cached("computed", "arch-a", compute) == "rows"
    assert cached("read", "arch-a", compute) == "stored"
    after = stages.Stages()
    found = stages.produced("arch-a", before)
    assert sorted(found) == ["computed", "read"] and calls == [1]
    assert found["computed"]["computed"] is True and found["computed"]["wall_s"] >= 0.05
    assert found["read"]["computed"] is False
    assert found["computed"]["in_run"] is True
    # a run that started later still learns what the result cost, and that it paid nothing
    later = stages.produced("arch-a", after)["computed"]
    assert later["in_run"] is False and later["wall_s"] == found["computed"]["wall_s"]
    assert stages.produced("arch-b", before) == {}
    with pytest.raises(ZeroDivisionError):
        cached("computed", "arch-c", lambda: 1 / 0)
    assert stages.produced("arch-c") == {}


def test_a_library_record_times_each_stage_of_synthesis(monkeypatch, tmp_path):
    record, _ = _synthesize(monkeypatch, tmp_path, final_regret=0.0)
    names = [stage["stage"] for stage in record["timing"]["stages"]]
    assert names == [
        "setup",
        "mode",
        "sizes",
        "seeds",
        "search",
        "round",
        "final_test",
        "write",
        "check",
        "publish",
    ]
    rounds = [stage for stage in record["timing"]["stages"] if stage["stage"] == "round"]
    assert [stage["round"] for stage in rounds] == [0]
    assert all("derivations" in stage and "scorer_calls" in stage for stage in rounds)
