# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Real libraries built by two hosts over one job directory.

As in ``test_budget_synthesis``: the driver's own worker with the real generator, scorer,
selection, solver and build check; discovery, the gate and the provenance are the job fakes.
One host is this process, the other the worker command as an operator starts it, with the
manifest it states by itself. This checks the transport of real records and files, not what a
kernel computes.
"""

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, driver, freeze, shards

from . import shard_cases as cases
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_budget_synthesis import ARCH, LABEL, LAYOUTS, library
from .test_zeroshot import needs_scorer


@needs_generator
@needs_scorer
def test_real_libraries_are_built_by_two_hosts_and_published_into_one_job(tmp_path, monkeypatch):
    monkeypatch.delenv(budget_module.LIMIT_VARIABLE, raising=False)
    stated = shards.manifest(ARCH)  # with the real scorer probe, before the fakes replace it
    assert not [name for name, value in stated.items() if value is None], stated
    fakes.install(monkeypatch, labels=(LABEL,))
    for layout, verdict in coverage._MATRIX[ARCH][0]["layouts"].items():
        verdict["origami_scoreable"] = True
        if layout not in LAYOUTS:
            verdict["status"] = "excluded"
    monkeypatch.setattr(driver, "ProcessPoolExecutor", ProcessPoolExecutor)
    monkeypatch.setattr(shards, "manifest", lambda arch: stated)
    job = tmp_path / "job"
    command = [sys.executable, "-m", "kintsugi.advisor.zeroshot.shards", "work"]
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
    with open(tmp_path / "worker.log", "ab") as log:
        worker = subprocess.Popen(
            [*command, "--job", str(job), "--cpus", "1"],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    try:
        result = driver.build_all(
            ARCH,
            job,
            workers=1,  # one library here, the other on the worker
            options={"generations": 1, "offspring": 8},
            progress=lambda _m: None,
            attestation=lambda: {"status": "guarded", "violations": 0},
            shards={},
        )
        said = (tmp_path / "worker.log").read_text()
        assert worker.wait(timeout=300) == 0, said
    finally:
        cases.stop(worker)
    section = result["shards"]
    assert [task["attempts"][-1]["outcome"] for task in section["tasks"]] == ["published"] * 2, (
        section,
        said,
    )
    assert [len(task["attempts"]) for task in section["tasks"]] == [1, 1], section
    hosts = {host["host"]: host for host in section["hosts"]}
    assert sorted(host["local"] for host in hosts.values()) == [False, True], (section, said)
    remote = next(host for host in hosts.values() if not host["local"])
    assert remote["state"] == "ended" and remote["published"] is True, (section, said)
    assert remote["guard"] == {"status": "guarded", "violations": 0}
    audit = job / "shards" / "hosts" / f"{remote['host']}.audit.json"
    assert remote["audit"] == {
        "sha256": hashlib.sha256(audit.read_bytes()).hexdigest(),
        "violations": 0,
        "library_free": True,
    }
    assert [(row["type"], row["layout"]) for row in result["libraries"]] == [
        (LABEL, layout) for layout in LAYOUTS
    ]
    assert result["verdict"]["status"] != "failed", result["verdict"]
    assert freeze.verify(job)["status"] == "verified"
    for layout in LAYOUTS:
        record, document, _ = library(tmp_path, layout)  # accepted, its UIDs the file's
        assert record["minimum_cover"] and record["certificate"] and record["rounds"]
        assert record["generator_derivations"] > 0 and record["origami_calls"] > 0
        assert document["Solutions"]
        stored = json.loads((job / driver.slug(LABEL) / f"record_{layout}.json").read_text())
        assert stored["logic_file"].startswith(str(job / driver.slug(LABEL)) + os.sep)
        audit = json.loads((job / "audit" / f"{driver.slug(LABEL)}_{layout}.json").read_text())
        assert audit["library_free"] is True and str(job / "shards") in audit["denied_roots"]
    assert not list((job / "shards" / "work").glob("*/tree"))  # every stage was published
