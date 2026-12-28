# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Per-stage records (``kintsugi.stages/1``): what each stage measures and where it is kept."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from kintsugi.advisor.zeroshot import stages

from .test_certificate_stats import _synthesize


def _busy(seconds):
    end = time.process_time() + seconds
    while time.process_time() < end:
        pass


def test_laps_measure_time_cpu_children_and_launches():
    counter = {"n": 0}
    recorder = stages.Stages()
    recorder.lap("sleep")
    time.sleep(0.05)
    recorder.lap("busy", workers=3, round=2)
    recorder.counting(lambda: dict(counter))
    _busy(0.05)
    counter["n"] += 5
    recorder.lap("children")
    for _ in range(2):
        subprocess.run(  # nosec B603: a fixed command
            [
                sys.executable,
                "-c",
                "import time\nt = time.process_time() + 0.05\n"
                "while time.process_time() < t: pass",
            ],
            check=True,
        )
    recorder.note(libraries=4)
    recorder.lap("open")
    found = recorder.record()
    assert found["schema"] == stages.SCHEMA and found["clock"] == "monotonic"
    assert found["cpus"]["available"] >= 1
    sleep, busy, children = found["stages"]
    assert [sleep["stage"], busy["stage"], children["stage"]] == ["sleep", "busy", "children"]
    assert sleep["wall_s"] >= 0.05 and sleep["cpu_s"] < sleep["wall_s"]
    assert busy["workers"] == 3 and busy["round"] == 2 and sleep["workers"] == 1
    assert busy["cpu_s"] >= 0.04 and busy["thread_cpu_s"] >= 0.04
    assert busy["n"] == 5 and children["n"] == 0  # counter changes per stage
    assert children["processes_started"] == 2 and children["libraries"] == 4
    assert children["children_cpu_s"] >= 0.08
    assert children["peak_rss_mb"] > 0 and children["children_peak_rss_mb"] > 0
    assert found["total"]["wall_s"] >= sum(stage["wall_s"] for stage in found["stages"]) - 0.01
    assert json.loads(json.dumps(found)) == found
    recorder.close()
    assert [stage["stage"] for stage in recorder.record()["stages"]][-1] == "open"
    assert recorder.elapsed() >= found["total"]["wall_s"]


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


def test_the_stage_module_names_no_architecture():
    assert not re.search(r"gfx\d", Path(stages.__file__).read_text(encoding="utf-8"))
