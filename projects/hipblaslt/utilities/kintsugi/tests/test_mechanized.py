# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-shot steps the MCP performs or checks itself, through the tool surface; CPU fakes only."""

import json
import os
import stat
import threading
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, provenance
from kintsugi.mcp.server import Server, _tool_result
from kintsugi.mcp.tools import InvalidArguments

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
REAL_COLLECT = provenance.collect
REAL_REPORT = coverage.report
ALL = {"description": f"an Origami library of every data type for {ARCH}"}


@pytest.fixture(autouse=True)
def session_guard(tmp_path):
    """Every test runs as a library-free session does: under an active guard."""
    with fakes.session(tmp_path) as active:
        yield active


def build(server, **arguments):
    return server.handlers.call("kintsugi_build_library", dict(ALL, wait_seconds=60, **arguments))


# --- 1. verdict ------------------------------------------------------------------------------


def _result(**changes):
    constants = driver.search_constants()
    rows = [
        {
            "type": "a",
            "layout": "NN",
            "outcome": "accepted",
            "logic_file": "x.yaml",
            "certificate_passes": True,
            "validation": "accepted",
            "search": constants,
        }
    ]
    result = {
        "outcome": "accepted",
        "libraries": rows,
        "coverage": {"passes": True, "reasons": []},
        "library_free": {
            "all_library_free": True,
            "session": {"status": "guarded", "violations": 0},
        },
        "always_on": {"unmet": []},
        "provenance": fakes.complete_provenance(),
    }
    for key, value in changes.items():
        if key == "job_outcome":
            result["outcome"] = value
        elif key in rows[0]:
            rows[0][key] = value
        else:
            result[key] = value
    return result


def _session(**session):
    return {"library_free": {"all_library_free": True, "session": session}}


@pytest.mark.parametrize(
    "change, words",
    [
        ({"coverage": {"passes": False, "reasons": ["gap: b NN"]}}, "coverage: gap: b NN"),
        ({"library_free": {"all_library_free": False}}, "library-free"),
        ({"library_free": {"all_library_free": True}}, "no session audit (not recorded)"),
        (_session(status="no session guard", violations=None), "no session audit"),
        (_session(status="guarded", violations=None), "no violation count"),
        (_session(status="guarded", violations=2), "recorded 2 violations"),
        ({"job_outcome": "failed"}, "outcome: failed"),
        ({"job_outcome": None}, "outcome: not recorded"),
        ({"certificate_passes": False}, "certificate a NN"),
        ({"certificate_passes": None}, "certificate a NN"),
        ({"validation": "unchecked"}, "loader a NN: unchecked"),
        ({"outcome": "unchecked"}, "library a NN: unchecked"),
        ({"search": {"seed": 1}}, "search a NN"),
        ({"always_on": {"unmet": [{"type": "a"}]}}, "always_on"),
    ],
)
def test_each_failing_input_makes_the_verdict_incomplete(change, words):
    assert driver.verdict(_result())["status"] == "complete"
    found = driver.verdict(_result(**change))
    assert found["status"] == "incomplete"
    assert any(words in reason for reason in found["reasons"]), found


def test_no_file_is_failed_and_a_recorded_verdict_is_ignored():
    assert driver.verdict(_result(logic_file=None))["status"] == "failed"
    forged = _result(coverage={"passes": False, "reasons": ["gap"]}, verdict={"status": "complete"})
    assert driver.verdict(forged)["status"] == "incomplete"


def test_a_partial_job_is_incomplete_through_the_mcp(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=("a", "b"), gate_passes=False)
    server = fakes.server(tmp_path)
    job = build(server)
    assert job["state"] == "incomplete", job
    assert job["result"]["verdict"]["status"] == "incomplete"
    assert job["error"]["reason"] == "incomplete"
    wrapped = _tool_result(job)
    assert wrapped["content"][0]["text"].startswith("INCOMPLETE: outcome: partial; coverage: gap")
    assert not wrapped["isError"]
    assert json.loads(wrapped["content"][1]["text"])["state"] == "incomplete"
    persisted = fakes.load(job["persisted"]["file"])
    assert persisted["state"] == "incomplete"


def test_a_job_whose_certificates_all_fail_is_not_succeeded(tmp_path, monkeypatch):
    fakes.install(
        monkeypatch,
        overrides={("a", layout): {"certificate": {"passes": False}} for layout in fakes.LAYOUTS},
    )
    job = build(fakes.server(tmp_path))
    assert job["result"]["outcome"] == "accepted"  # outcome keeps its meaning
    assert job["state"] == "incomplete"
    assert len(job["result"]["verdict"]["reasons"]) == len(fakes.LAYOUTS)


def _run(tmp_path, result):
    from kintsugi.advisor.jobs import Jobs

    return Jobs(tmp_path / "jobs").start("library", lambda _job: result, wait=10)


def test_a_forged_verdict_is_recomputed_by_the_job_runner(tmp_path):
    forged = dict(
        _result(coverage={"passes": False, "reasons": ["gap"]}),
        source="zero-shot",
        schema=driver.SCHEMA,
        verdict={"status": "complete", "reasons": []},
    )
    job = _run(tmp_path, forged)
    assert job.state != "succeeded" and job.result["verdict"]["status"] != "complete"


def test_the_job_runner_needs_the_outcome_the_session_audit_and_the_freeze(tmp_path, monkeypatch):
    # Rows that pass are not enough: no accepted outcome, no session audit, no freeze.
    bare = dict(_result(job_outcome="failed"), source="zero-shot", schema=driver.SCHEMA)
    bare["library_free"] = {"all_library_free": True}
    job = _run(tmp_path, bare)
    assert job.state == "failed" and "not frozen" in job.error["message"]
    unfrozen = dict(_result(), source="zero-shot", schema=driver.SCHEMA)
    assert driver.verdict(unfrozen)["status"] == "complete"  # the sealed verdict alone
    assert _run(tmp_path, unfrozen).state == "failed"
    # A real job, published under another digest than the one its freeze has on disk.
    fakes.install(monkeypatch)
    built = build(fakes.server(tmp_path))["result"]
    assert _run(tmp_path, dict(built)).state == "succeeded"
    forged = dict(built, freeze=dict(built["freeze"], digest="0" * 64))
    job = _run(tmp_path, forged)
    assert job.state == "failed" and "not the digest the build issued" in job.error["message"]


def test_normal_mode_jobs_keep_succeeded(tmp_path):
    from kintsugi.advisor.jobs import Jobs

    job = Jobs(tmp_path).start("library", lambda _job: {"outcome": "partial"}, wait=10)
    assert job.state == "succeeded"
    assert (
        "content" in _tool_result(job.describe())
        and len(_tool_result(job.describe())["content"]) == 1
    )


def test_type_coverage_accepts_an_incomplete_job(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=("a", "b"), gate_passes=False)
    server = fakes.server(tmp_path)
    job = build(server)
    gate = server.handlers.call("kintsugi_type_coverage", {"job_id": job["job_id"]})
    assert gate["kind"] == "gate" and not gate["passes"]


# --- 2. reject what the build ignores --------------------------------------------------------


@pytest.mark.parametrize(
    "arguments",
    [
        {"description": f"every data type for {ARCH} at 90% of peak"},
        {"description": f"every data type for {ARCH}, done in 2 hours"},
        {"description": f"every data type for {ARCH} with the roofline model"},
        {"description": f"every data type for {ARCH} on 32 CUs"},
        {"description": f"every data type for {ARCH} with relu"},
        {"backend": "roofline"},
        {"basis": "pool"},
        {"hardware": {"compute_units": 32}},
        {"compute_units": 32},
        {"bias": True},
        {"aux": True},
        {"gradient": True},
        {"scale_alpha_vector": True},
        {"target_efficiency": 0.9},
        {"time_budget_s": 60},
        {"max_kernels": 4},
        {"problems": ["64x64x64"]},
    ],
)
def test_a_stated_field_the_build_ignores_is_a_question(tmp_path, monkeypatch, arguments):
    fakes.install(monkeypatch)
    server = Server(tmp_path, library_free=True)
    calls = []
    monkeypatch.setattr(server.jobs, "start", lambda *a, **k: calls.append(a))
    result = server.handlers.call("kintsugi_build_library", dict(ALL, **arguments))
    assert result["needs_input"] and not calls
    assert "request" not in result and result["effective_request"]["source"] == "zero-shot"
    from kintsugi.mcp.tools import TOOL_SCHEMAS

    if set(arguments) <= set(TOOL_SCHEMAS["kintsugi_parse_request"]["properties"]):
        parsed = server.handlers.call(
            "kintsugi_parse_request", dict(ALL, mode="library", **arguments)
        )
        assert not parsed["ready"]


def test_a_layout_is_reported_ignored_and_no_defaults_are_echoed(tmp_path, monkeypatch):
    fakes.install(monkeypatch)
    server = Server(tmp_path, library_free=True)
    arguments = {"description": f"an Origami library of every data type for {ARCH}, NN layout"}
    parsed = server.handlers.call("kintsugi_parse_request", dict(arguments, mode="library"))
    assert parsed["ready"], parsed["questions"]
    effective = parsed["effective_request"]
    assert effective["ignored"][0]["field"] == "layout NN"
    assert effective["certificate_targets"] == driver.search_constants()["targets"]
    job = server.handlers.call("kintsugi_build_library", dict(arguments, wait_seconds=60))
    result = job["result"]
    assert result["effective_request"]["ignored"] == effective["ignored"]
    assert result["effective_request"]["types"] == ["a"]
    for key in ("request", "target_efficiency", "basis", "time_budget_s", "pool"):
        assert key not in result and key not in result["effective_request"]
    assert not any("600 seconds" in note for note in result["assumptions"])


def test_normal_mode_still_takes_a_percentage(tmp_path):
    server = Server(tmp_path)
    parsed = server.handlers.call(
        "kintsugi_parse_request",
        {"description": "bf16 NN library on gfx942 at 90% of the best kernel within 2 minutes"},
    )
    assert parsed["target_efficiency"] == 0.9 and parsed["time_budget_s"] == 120
    assert "target_efficiency" in parsed["stated"]


# --- 3. scorer capability --------------------------------------------------------------------


def test_capabilities_probe_every_modelled_arch_without_a_default(tmp_path, monkeypatch):
    from kintsugi.advisor import models
    from kintsugi.advisor.zeroshot import scoring

    seen = []

    def probe(executable=None, *, arch):
        seen.append(arch)
        return fakes.probe(arch != "gfx942")(executable, arch=arch)

    monkeypatch.setattr(scoring, "probe_native", probe)
    server = Server(tmp_path, library_free=True)
    every = server.handlers.call("kintsugi_capabilities", {})["modes"]["library"]
    assert sorted(every["zero_shot_native"]) == sorted(models.ORIGAMI_HARDWARE) == sorted(seen)
    seen.clear()
    one = server.handlers.call("kintsugi_capabilities", {"arch": "gfx942"})["modes"]["library"]
    assert seen == ["gfx942"] and not one["available"]
    assert one["zero_shot_native"]["gfx942"]["runtime_profile"]["status"] == "unknown"


def test_an_unavailable_scorer_stops_the_build(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import scoring

    fakes.install(monkeypatch)
    monkeypatch.setattr(scoring, "probe_native", fakes.probe(False))
    server = Server(tmp_path, library_free=True)
    calls = []
    monkeypatch.setattr(server.jobs, "start", lambda *a, **k: calls.append(a))
    result = server.handlers.call("kintsugi_build_library", ALL)
    assert "scorer" in result["needs_input"][0] and not calls


def test_a_module_without_the_profile_field_reports_unknown():
    from kintsugi.advisor.zeroshot import scoring

    class Module:
        pass

    class Reporting:
        @staticmethod
        def runtime_profile_source(arch):
            return "exact"

    assert scoring.runtime_profile(Module(), "gfxX")["status"] == "unknown"
    assert scoring.runtime_profile(Reporting(), "gfxX") == {"status": "reported", "source": "exact"}


# --- 4. provenance ---------------------------------------------------------------------------


def test_the_job_records_complete_provenance_with_fixed_targets(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import coverage

    fakes.install(monkeypatch)
    monkeypatch.setattr(provenance, "collect", REAL_COLLECT)
    monkeypatch.setattr(coverage, "toolchain_digest", lambda arch: "4" * 64)
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: {"OCP"})
    job = build(Server(tmp_path, library_free=True))
    record = job["result"]["provenance"]
    for key in ("git", "sources", "scorer", "toolchain", "search", "always_on", "server"):
        assert key in record, key
    targets = dict(record["certificate_targets"])
    assert targets.pop("overridable") is False
    assert targets == driver.search_constants()["targets"]
    assert record["search"]["seed"] == driver.search_constants()["seed"]
    assert record["toolchain"] == {"status": "ok", "sha256": "4" * 64, "fp8_encodings": ["OCP"]}
    assert record["sources"]["status"] == "ok"
    # the fake scorer module is not on disk: unavailable, so the job is incomplete
    assert record["scorer"]["status"] == "unavailable"
    assert job["state"] == "incomplete"
    assert any(r.startswith("provenance scorer") for r in job["result"]["verdict"]["reasons"])


def test_targets_cannot_be_passed():
    with pytest.raises(InvalidArguments, match="targets"):
        Server("/nonexistent").handlers.call(
            "kintsugi_build_library", dict(ALL, targets={"worst": 0.5})
        )


def test_git_missing_is_unavailable_and_incomplete(monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    state = provenance.git_state()
    assert state["status"] == "unavailable"
    assert driver.verdict(_result(provenance=dict(fakes.complete_provenance(), git=state))) == {
        "status": "incomplete",
        "reasons": ["provenance git: git is not on PATH"],
    }


def test_git_state_is_pathspec_limited_and_sees_a_dirty_file(tmp_path, monkeypatch):
    import subprocess

    package = tmp_path / "repo" / "pkg"
    package.mkdir(parents=True)
    (package / "a.py").write_text("x = 1\n")
    (tmp_path / "repo" / "Logic").mkdir()
    git = ["git", "-C", str(tmp_path / "repo")]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run(
        [*git, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True
    )
    clean = provenance.git_state(package)
    assert clean["status"] == "ok" and not clean["dirty"] and clean["pathspec"] == ["pkg"]
    (package / "a.py").write_text("x = 2\n")
    calls = []
    run = subprocess.run

    def spy(argv, **kwargs):
        calls.append(argv)
        return run(argv, **kwargs)

    monkeypatch.setattr(subprocess, "run", spy)
    assert provenance.git_state(package)["dirty"] is True
    status = next(argv for argv in calls if "status" in argv)
    assert status[status.index("--") + 1 :] == ["pkg"]
    assert not any("Logic" in part for argv in calls for part in argv)


# --- 5. freeze -------------------------------------------------------------------------------


def _frozen_job(tmp_path, monkeypatch, **install):
    fakes.install(monkeypatch, **install)
    server = fakes.server(tmp_path)
    job = build(server)
    return server, job, Path(job["result"]["out_dir"])


def test_every_build_is_frozen_and_verifies(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import freeze

    server, job, out = _frozen_job(tmp_path, monkeypatch)
    assert job["result"]["freeze"]["status"] == "frozen" and job["state"] == "succeeded"
    check = server.handlers.call("kintsugi_freeze_check", {"job_id": job["job_id"]})
    assert check["status"] == "verified" and check["libraries"] == len(fakes.LAYOUTS)
    assert (out / "FROZEN").read_text().strip() == freeze._sha(out / "freeze.json")
    document = json.loads((out / "freeze.json").read_text())
    assert document["verdict"]["status"] == "complete" and document["provenance"]
    for line in (out / "libraries.sha256").read_text().splitlines():
        sha, name = line.split("  ")
        assert freeze._sha(out / name) == sha and not freeze._writable(out / name)
    assert check["read_only"]["writable"] == []
    assert freeze.main(["verify", str(out)]) == 0
    # The freeze lists each library with the kernels its worker recorded and its file holds.
    assert [item["solution_uids"] for item in check["published"]] == [
        [fakes.uid("a", layout, index) for index in range(2)] for layout in fakes.LAYOUTS
    ]


def _writable(path):
    for item in (path.parent, path):
        if item.exists():
            item.chmod(item.stat().st_mode | stat.S_IWUSR)


@pytest.mark.parametrize("tamper", ["edit", "append", "delete", "add"])
def test_a_tampered_library_fails_verification(tmp_path, monkeypatch, tamper):
    server, job, out = _frozen_job(tmp_path, monkeypatch)
    name = (out / "libraries.sha256").read_text().splitlines()[0].split("  ")[1]
    target = out / name
    _writable(target)
    if tamper == "edit":
        target.write_text(target.read_text().replace("Solutions", "Solution"))
    elif tamper == "append":
        target.write_text(target.read_text() + "# more\n")
    elif tamper == "delete":
        target.unlink()
    else:
        target = target.parent / "extra.yaml"
        target.write_text("x: 1\n")
        name = target.relative_to(out).as_posix()
    check = server.handlers.call("kintsugi_freeze_check", {"job_id": job["job_id"]})
    assert check["status"] == "mismatch" and name in check["detail"], check


def test_a_tampered_freeze_record_fails(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import freeze

    _, _, out = _frozen_job(tmp_path, monkeypatch)
    _writable(out / "freeze.json")
    document = json.loads((out / "freeze.json").read_text())
    document["verdict"] = {"status": "complete", "reasons": ["edited"]}
    (out / "freeze.json").write_text(json.dumps(document))
    assert "does not match FROZEN" in freeze.verify(out)["detail"]
    assert freeze.main(["verify", str(out)]) == 1


def _refused_freeze(tmp_path, monkeypatch, after=None, **install):
    """Build with a worker whose artifacts ``after`` changes once the record is written."""
    fakes.install(monkeypatch, **install)
    if after is not None:
        plain = fakes.Pool.worker

        def changed(arch, label, layout, out_dir, *rest):
            record = plain(arch, label, layout, out_dir, *rest)
            after(Path(out_dir), label, layout, record)
            return record

        fakes.Pool.worker = changed
    job = build(fakes.server(tmp_path))
    assert job["state"] == "failed" and job["result"]["freeze"]["status"] == "refused"
    assert not (Path(job["result"]["out_dir"]) / "FROZEN").exists()
    return job["result"]["verdict"]["reasons"][0]


def test_an_unlisted_logic_file_refuses_the_freeze(tmp_path, monkeypatch):
    def stray(out_dir, *_):
        (out_dir / "stray.yaml").write_text("x: 1\n")

    assert "stray.yaml" in _refused_freeze(tmp_path, monkeypatch, stray)


def test_the_freeze_refuses_bytes_the_worker_did_not_validate(tmp_path, monkeypatch):
    def append(out_dir, label, layout, record):
        if layout == "NT":  # after the worker recorded the publication hash
            with open(record["logic_file"], "a") as handle:
                handle.write("# appended while other workers ran\n")

    reason = _refused_freeze(tmp_path, monkeypatch, append)
    assert "a NT" in reason and "not the ones the worker validated" in reason


@pytest.mark.parametrize(
    "override, words",
    [
        ({"kernels": []}, "lists no kernels"),
        ({"kernels": [{"solution_uid": 7}, {"solution_uid": 7}]}, "distinct solution UIDs"),
        (
            {"kernels": [{"solution_uid": "0uaTN0"}, {"solution_uid": None}]},
            "distinct solution UIDs",
        ),
        ({"kernel_count": 8}, "kernel counts"),
        ({"kernels": [{"solution_uid": 7}, {"solution_uid": 8}]}, "not the worker record's"),
        ({"type": "b"}, "another library"),
    ],
)
def test_the_freeze_refuses_a_record_that_is_not_the_files(tmp_path, monkeypatch, override, words):
    def rewrite(out_dir, label, layout, record):
        if layout == "TN":  # the row the job keeps still says two kernels of type a
            path = Path(record["logic_file"]).parent / "record_TN.json"
            path.write_text(json.dumps(dict(record, **override)))

    reason = _refused_freeze(tmp_path, monkeypatch, rewrite)
    assert "a TN" in reason and words in reason


@pytest.mark.parametrize("missing", ["record", "audit"])
def test_the_freeze_needs_every_worker_record_and_audit(tmp_path, monkeypatch, missing):
    def remove(out_dir, label, layout, record):
        if layout == "TT" and missing == "record":
            (Path(record["logic_file"]).parent / "record_TT.json").unlink()
        elif layout == "TT":
            Path(record["library_free_audit"]["file"]).write_text('{"library_free": false}')

    reason = _refused_freeze(tmp_path, monkeypatch, remove)
    assert "a TT" in reason and ("unreadable record" in reason or "audit is not clean" in reason)


def test_a_frozen_dir_is_not_frozen_again_and_unfrozen_dirs_say_so(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import freeze

    _, job, out = _frozen_job(tmp_path, monkeypatch)
    with pytest.raises(freeze.FreezeError, match="already frozen"):
        freeze.freeze(out, job["result"])
    assert freeze.verify(tmp_path)["status"] == "not frozen"


def test_an_incomplete_job_is_frozen_with_its_verdict(tmp_path, monkeypatch):
    _, job, out = _frozen_job(tmp_path, monkeypatch, labels=("a", "b"), gate_passes=False)
    assert job["state"] == "incomplete" and job["result"]["freeze"]["status"] == "frozen"
    assert json.loads((out / "freeze.json").read_text())["verdict"]["status"] == "incomplete"


def test_python_callers_cannot_change_the_targets_and_the_record_holds_what_ran(
    tmp_path, monkeypatch
):
    from kintsugi.advisor.zeroshot import challenge

    fakes.install(monkeypatch)
    for options in ({"targets": {"worst": 1}}, {"taken_uids": [1]}, {"seed": "x"}):
        with pytest.raises(ValueError, match="cannot be set|must be"):
            driver.build_all(ARCH, tmp_path / "refused", options=options)
    result = driver.build_all(
        ARCH,
        tmp_path / "seeded",
        options={"seed": 123},
        attestation=lambda: {"status": "guarded", "violations": 0},
    )
    assert result["verdict"]["status"] == "complete", result["verdict"]
    assert result["provenance"]["search"]["seed"] == 123
    assert all(row["search"]["seed"] == 123 for row in result["libraries"])
    assert result["provenance"]["certificate_targets"]["worst"] == 0.05
    # The challenge set excludes the splits of the seed that ran, not of the default one.
    drawn = challenge.draw(tmp_path / "seeded", draws=8, per_stratum=1)
    assert not {challenge.shape_module.key(s) for s in challenge.synthesis_sizes(123)} & {
        challenge.shape_module.key(s) for s in drawn["sizes"]
    }
    # A worker that ran other settings than the record's makes the job incomplete.
    fakes.install(monkeypatch, overrides={("a", "NN"): {"search": {"seed": 1}}})
    job = build(fakes.server(tmp_path))
    assert "search a NN" in "; ".join(job["result"]["verdict"]["reasons"])


def test_provenance_needs_its_values_not_only_a_status():
    complete = fakes.complete_provenance()
    assert provenance.missing(complete) == []
    for key in provenance.REQUIRED:
        assert provenance.missing(dict(complete, **{key: {"status": "ok"}})) == [
            f"provenance {key}: recorded without its values"
        ]
    assert provenance.missing(dict(complete, certificate_targets={"overridable": False}))
    assert provenance.missing(dict(complete, search={}))


# --- 6. library-free attestation in the record -----------------------------------------------


def test_the_job_records_the_session_and_a_missing_audit_or_violation_is_incomplete(
    tmp_path, monkeypatch, session_guard
):
    from kintsugi.advisor.zeroshot import guard

    fakes.install(monkeypatch)
    job = build(Server(tmp_path, library_free=True))
    session = job["result"]["library_free"]["session"]
    assert session["status"] == "no session guard" and "device_masks" in session
    assert session["external_trace"]["status"] in ("pending", "not traced")
    assert job["state"] == "incomplete"
    assert "no session audit (no session guard)" in job["result"]["verdict"]["reasons"][0]
    idle = Server(tmp_path, library_free=True)
    idle.session_guard = guard.LibraryFree()  # a guard that is not the one checking the process
    job = build(idle)
    assert job["result"]["library_free"]["session"]["status"] == "session guard not active"
    assert job["state"] == "incomplete"
    server = fakes.server(tmp_path)
    job = build(server)
    session = job["result"]["library_free"]["session"]
    assert session["status"] == "guarded" and session["violations"] == 0
    assert session["pid"] == os.getpid() and str(tmp_path) in session["allowed_roots"]
    assert str(tmp_path / "denied") in session["deny_roots"] and job["state"] == "succeeded"
    session_guard.violations.append({"path": "x"})
    job = build(server)
    assert job["result"]["library_free"]["session"]["violations"] == 1
    assert job["state"] == "incomplete"
    assert "session audit recorded 1 violations" in job["result"]["verdict"]["reasons"][0]


def test_tracer_detection_reads_tracer_pid(tmp_path):
    from kintsugi.advisor.zeroshot import attest

    status = tmp_path / "status"
    status.write_text("Name:\tpython\nTracerPid:\t0\n")
    assert attest.tracer(status) == {"status": "ok", "traced": False, "pid": None, "comm": None}
    status.write_text(f"Name:\tpython\nTracerPid:\t{os.getpid()}\n")
    traced = attest.tracer(status)
    assert traced["traced"] and traced["pid"] == os.getpid() and traced["comm"]
    assert attest.session(None, status_path=status)["external_trace"]["status"] == "pending"
    assert attest.tracer(tmp_path / "missing")["status"] == "unavailable"


def test_a_library_free_server_needs_every_device_mask(monkeypatch):
    from kintsugi.mcp import server as server_module

    for mask in ("HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(mask, "-1")
    assert server_module.arguments(["--library-free"]).require_masks is True
    monkeypatch.setenv("ROCR_VISIBLE_DEVICES", "0")
    with pytest.raises(SystemExit):
        server_module.arguments(["--library-free"])
    assert server_module.arguments(["--library-free", "--no-require-masks"]).require_masks is False
    assert server_module.arguments([]).require_masks is False


# --- 7. challenge sizes ----------------------------------------------------------------------


def _challenge(server, job, **arguments):
    arguments = dict({"draws": 8, "per_stratum": 1}, **arguments)
    return server.handlers.call("kintsugi_challenge_sizes", dict(job_id=job["job_id"], **arguments))


def test_challenge_sizes_are_sealed_by_the_freeze(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import challenge, shapes

    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=("a", "b"))
    first = _challenge(server, job)
    assert first["status"] == "drawn"
    manifest = first["manifest"]
    check = server.handlers.call("kintsugi_freeze_check", {"job_id": job["job_id"]})
    assert manifest["freeze_digest"] == check["digest"]
    assert manifest["seed"] == challenge.seed(ARCH, check["list_digest"])
    assert set(manifest["pairs"]) == {f"{t} {l}" for t in ("a", "b") for l in fakes.LAYOUTS}
    again = _challenge(server, job)
    assert again["status"] == "existing" and again["manifest"] == manifest
    sizes = json.loads((out / "evaluation/challenge/sizes.json").read_text())
    synthesis = {
        shapes.key(s) for s in challenge.synthesis_sizes(driver.search_constants()["seed"])
    }
    assert not synthesis & {shapes.key(s) for s in sizes}
    with pytest.raises(InvalidArguments, match="never redrawn"):
        _challenge(server, job, max_mnk=10)


def test_the_exclusion_uses_the_builder_synthesis_uses_and_the_recorded_feedback(
    tmp_path, monkeypatch
):
    from kintsugi.advisor.zeroshot import challenge, shapes, synth

    seed = driver.search_constants()["seed"]
    splits = synth.split_sizes(seed)
    keys = [{shapes.key(s) for s in split} for split in splits.values()]
    assert sum(map(len, keys)) == len(set().union(*keys))  # the splits are disjoint
    assert {shapes.key(s) for s in challenge.synthesis_sizes(seed)} == set().union(*keys)
    server, job, out = _frozen_job(tmp_path, monkeypatch)
    manifest = _challenge(server, job)["manifest"]
    sizes = json.loads((out / "evaluation/challenge/sizes.json").read_text())
    hole, fed = (shapes.key(dict(s, batch=1)) for s in (fakes.HOLE, fakes.FEEDBACK))
    samples = {}
    for size in sizes:
        samples.setdefault(shapes.key(size), set()).add(size["sample"])
    # The hole the last round fed back is training data: neither a draw nor a residual hole.
    assert fed not in samples and samples[hole] == {"residual-hole"}
    assert manifest["samples"] == {"fresh": len(sizes) - 4, "residual-hole": 4}
    assert all(pair["fresh"] > 0 for pair in manifest["pairs"].values())


def test_caps_that_empty_a_library_refuse_the_draw_and_zero_strata_is_kept(tmp_path, monkeypatch):
    server, job, out = _frozen_job(tmp_path, monkeypatch)
    with pytest.raises(InvalidArguments, match="no fresh case for a NN"):
        _challenge(server, job, max_mnk=8)
    assert not (out / "evaluation/challenge").exists()  # nothing was sealed
    drawn = _challenge(server, job, per_stratum=0)
    assert drawn["manifest"]["parameters"]["per_stratum"] == 0
    sizes = json.loads((out / "evaluation/challenge/sizes.json").read_text())
    assert {s["stratum"] for s in sizes} == {"challenge", "hole"}


def test_two_draws_at_once_publish_one_set(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import challenge

    _, _, out = _frozen_job(tmp_path, monkeypatch)
    stored, both = challenge._stored, threading.Barrier(2, timeout=30)
    seen = threading.local()

    def unseen_once(directory):
        if getattr(seen, "done", False):
            return stored(directory)
        seen.done = True
        both.wait()  # both calls are past the existence check before either publishes
        return None

    monkeypatch.setattr(challenge, "_stored", unseen_once)
    found = []
    threads = [
        threading.Thread(target=lambda: found.append(challenge.draw(out, draws=8, per_stratum=1)))
        for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(result["status"] for result in found) == ["drawn", "existing"]
    assert found[0]["manifest"] == found[1]["manifest"] and found[0]["sizes"] == found[1]["sizes"]
    assert not list((out / "evaluation").glob(".challenge-*"))


def test_another_freeze_gets_another_seed():
    from kintsugi.advisor.zeroshot import challenge

    assert challenge.seed(ARCH, "a" * 64) != challenge.seed(ARCH, "b" * 64)
    assert challenge.seed(ARCH, "a" * 64) != challenge.seed("gfx942", "a" * 64)


def test_challenge_refuses_a_tampered_job_or_an_edited_set(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import challenge

    server, job, out = _frozen_job(tmp_path, monkeypatch)
    _challenge(server, job)
    sizes, manifest = (out / "evaluation/challenge" / n for n in ("sizes.json", "manifest.json"))
    original = sizes.read_text()
    sizes.write_text(original.replace('"m": ', '"m": 1', 1))
    with pytest.raises(InvalidArguments, match="edited"):
        _challenge(server, job)
    # Dropping a case and re-signing the manifest is still not the set this freeze draws.
    fewer = json.loads(original)[1:]
    sizes.write_text(json.dumps(fewer))
    document = json.loads(manifest.read_text())
    manifest.write_text(json.dumps(dict(document, sizes_sha256=challenge._digest(fewer))))
    with pytest.raises(InvalidArguments, match="not the set this freeze draws"):
        _challenge(server, job)
    name = (out / "libraries.sha256").read_text().split("  ")[1].split("\n")[0]
    _writable(out / name)
    (out / name).write_text("x: 1\n")
    with pytest.raises(InvalidArguments, match="mismatch"):
        _challenge(server, job)


def test_challenge_refuses_an_unfrozen_job_and_bad_parameters(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import challenge

    with pytest.raises(challenge.ChallengeError, match="not frozen"):
        challenge.draw(tmp_path)
    for parameters in ({"draws": 0}, {"per_stratum": -1}, {"max_mnk": True}, {"other": 1}):
        with pytest.raises(challenge.ChallengeError, match="must be an integer|unknown"):
            challenge.draw(tmp_path, **parameters)


# --- 6. external trace attestation -----------------------------------------------------------

SERVER_PID = os.getpid()


def _traced_job(tmp_path, monkeypatch, traced=True, **install):
    from kintsugi.advisor.zeroshot import attest

    status = {"status": "ok", "traced": traced, "pid": 99 if traced else None, "comm": "strace"}
    monkeypatch.setattr(attest, "tracer", lambda _path=None: status)
    return _frozen_job(tmp_path, monkeypatch, **install)


def _trace(out, pids=None, drop=(), extra=(), label="a"):
    """An strace -f log of the fake job: each worker created by the server, writing its
    record and exiting; the server writing the job record. ``drop`` omits kinds of lines."""
    flags = "O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666"
    lines = [f'{SERVER_PID} execve("/usr/bin/python3", ["python3"], 0x7ffc /* 9 vars */) = 0']
    for layout in fakes.LAYOUTS:
        pid = (pids or {}).get((label, layout), SERVER_PID)
        record = f"{out}/{driver.slug(label)}/record_{layout}.json"
        if pid != SERVER_PID and "clone" not in drop:
            lines.append(f"{SERVER_PID} clone(child_stack=NULL, flags=SIGCHLD) = {pid}")
        if "record" not in drop:
            lines.append(f'{pid} openat(AT_FDCWD, "{record}", {flags}) = 5')
        if pid != SERVER_PID and "exit" not in drop:
            lines.append(f"{pid} +++ exited with 0 +++")
    lines += [f"{SERVER_PID} {line}" for line in extra]
    if "job" not in drop:
        lines.append(f'{SERVER_PID} openat(AT_FDCWD, "{out}/zero-shot-job.json", {flags}) = 5')
    target = out.parent / "trace.txt"
    target.write_text("".join(line + "\n" for line in lines))
    return str(target)


WORKERS = {("a", layout): 4000 + index for index, layout in enumerate(fakes.LAYOUTS)}


def test_attest_binds_a_trace_of_the_job_to_the_freeze(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import attest

    _, job, out = _traced_job(tmp_path, monkeypatch, pids=WORKERS)
    assert attest.main([_trace(out, WORKERS), "--job", str(out)]) == 0
    clean = json.loads((out / attest.OUTPUT).read_text())
    assert clean["status"] == "clean" and clean["events"] > 0
    assert clean["freeze_digest"] == job["result"]["freeze"]["digest"]
    assert clean["binding"] == {
        "server_pid": SERVER_PID,
        "tracer": {"status": "ok", "traced": True, "pid": 99, "comm": "strace"},
        "processes": 5,
        "workers": 4,
    }
    assert attest.load(out, clean["freeze_digest"])["status"] == "clean"
    assert attest.load(out, "0" * 64)["status"] == "refused"
    for extra, status in (
        (['openat(AT_FDCWD, "x.yaml", O_RDONLY) = 3'], "inconclusive"),  # no initial cwd
        (["not a syscall line"], "inconclusive"),
        ([f'openat(AT_FDCWD, "{tmp_path}/denied/a.yaml", O_RDONLY) = 3'], "violations"),
        ([f'openat(AT_FDCWD, "/safe/a", O_RDONLY) = 3<{tmp_path}/denied/b>'], "violations"),
    ):
        assert attest.main([_trace(out, WORKERS, extra=extra), "--job", str(out)]) == 1
        assert json.loads((out / attest.OUTPUT).read_text())["status"] == status
    assert attest.main([_trace(out, WORKERS), "--job", str(tmp_path)]) == 2  # not frozen


@pytest.mark.parametrize(
    "drop, words",
    [
        ("job", "no traced process wrote the job record"),
        ("record", "is not seen writing its record"),
        ("clone", "does not descend from the server"),
        ("exit", "ends before the worker"),
        ("all", "is not in the trace"),
        ("unrelated", "is not in the trace"),
    ],
)
def test_attest_refuses_a_trace_that_is_not_of_the_job(tmp_path, monkeypatch, capsys, drop, words):
    from kintsugi.advisor.zeroshot import attest

    _, _, out = _traced_job(tmp_path, monkeypatch, pids=WORKERS)
    trace = _trace(out, WORKERS, drop=(drop,))
    if drop == "all":
        Path(trace).write_text("")
    elif drop == "unrelated":
        Path(trace).write_text(f'openat(AT_FDCWD, "{tmp_path}/ok.py", O_RDONLY) = 3\n')
    assert attest.main([trace, "--job", str(out)]) == 2
    assert words in capsys.readouterr().err and not (out / attest.OUTPUT).exists()


def test_attest_refuses_a_job_that_was_not_traced(tmp_path, monkeypatch, capsys):
    from kintsugi.advisor.zeroshot import attest

    _, job, out = _traced_job(tmp_path, monkeypatch, traced=False)
    assert job["result"]["library_free"]["session"]["external_trace"]["status"] == "not traced"
    assert attest.main([_trace(out), "--job", str(out)]) == 2
    assert "did not run under a tracer" in capsys.readouterr().err
    assert attest.load(out, job["result"]["freeze"]["digest"])["status"] == "unavailable"


def test_a_stored_audit_is_validated_when_it_is_loaded(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import attest

    _, job, out = _traced_job(tmp_path, monkeypatch)
    digest = job["result"]["freeze"]["digest"]
    assert attest.main([_trace(out), "--job", str(out)]) == 0
    stored = json.loads((out / attest.OUTPUT).read_text())
    for edit in (
        {"schema": "kintsugi.external-audit/1"},
        {"status": "clean", "counts": dict(stored["counts"], unresolved=3)},
        {"events": 0},
        {"binding": {}},
        {"trace_sha256": None},
    ):
        (out / attest.OUTPUT).write_text(json.dumps(dict(stored, **edit)))
        found = attest.load(out, digest)
        assert found["status"] == "unavailable" and "malformed" in found["reason"], edit
    (out / attest.OUTPUT).write_text(json.dumps({"freeze_digest": digest, "status": "clean"}))
    assert attest.load(out, digest)["status"] == "unavailable"


# --- 8-11. evaluation plan, results, parity, promotion ---------------------------------------

LABEL = "f8->b8/f32"
BAR = {"schema": "kintsugi.promotion-bar/1", "criteria": {"min_speedup": 1.0}}
HELP = "usage: fakebench\n" + "".join(
    f"  {flag} X\n"
    for flag in "--uid --type --layout --lib --size --init --flush --warm --cold --iters".split()
)


def methodology(**changes):
    def item(value, status="documented"):
        return {"value": value, "source": "product methodology, section X", "status": status}

    select = "--type {type} --layout {layout} --lib {library_dir}"
    case = "--size {m}x{n}x{k} --init {initialization}"
    commands = {
        "per_kernel_sweep": f"fakebench sweep --uid {{solution_uid}} {select}",
        "strict_verify": f"fakebench verify {case} {select}",
        "timing": f"fakebench time {case} {select} --flush {{cache_flush}} "
        "--warm {warmup_iterations} --cold {cold_iterations} --iters {iteration_rule}",
        "library_load_proof": "fakebench load --lib {library_dir}",
    }
    document = {
        "schema": "kintsugi.eval-methodology/1",
        "steps": {
            name: {"command": command, "source": "owner note", "status": "owner-instruction"}
            for name, command in commands.items()
        },
        "settings": {
            "initialization": item(["rand_int", "hpl"]),
            "cache_flush": item("rotating"),
            "warmup_iterations": item(10),
            "cold_iterations": item(1),
            "iteration_rule": item("adaptive"),
            "uid_capture": item("solution uid field"),
        },
    }
    for path, value in changes.items():
        section, name, *key = path.split("__")
        if value is None:
            del document[section][name]
        elif key:
            document[section][name][key[0]] = value
        else:
            document[section][name] = value
    return document


def _plan_call(server, job, **arguments):
    call = dict({"job_id": job["job_id"], "methodology": methodology()}, **arguments)
    return server.handlers.call("kintsugi_evaluation_plan", call)


def _planned(tmp_path, monkeypatch, labels=(LABEL,), **arguments):
    from kintsugi.advisor.zeroshot import evaluation

    monkeypatch.setattr(evaluation, "scorer_identity", lambda: fakes.SCORER_MODULE)
    monkeypatch.setattr(evaluation, "predict", _replay())
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=labels)
    _challenge(server, job)
    return server, job, out, _plan_call(server, job, **arguments)


def test_a_plan_covers_every_kernel_case_and_initialization(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch, gates=BAR)
    document = json.loads((out / "evaluation/plan.json").read_text())
    assert plan["label"] == "promotion" and not plan["flags_validated"]
    assert plan["flags_detail"] == "no bench --help capture"
    sweep = document["steps"]["per_kernel_sweep"]
    assert len(sweep) == 2 * len(fakes.LAYOUTS)  # every frozen kernel
    # Each sweep command selects its own kernel of its own library, by a job-relative path.
    assert len({entry["command"] for entry in sweep}) == len(sweep)
    for entry in sweep:
        assert f"--uid {entry['solution_uid']} " in entry["command"]
        assert entry["command"].endswith(f"--layout {entry['layout']} --lib f8_b8_f32")
    verify = document["steps"]["strict_verify"]
    assert {e["initialization"] for e in verify} == {"rand_int", "hpl"}  # 8-bit type: both
    assert len({e["command"] for e in verify}) == len(verify) == plan["counts"]["timing"]
    sides = {}
    for entry in document["steps"]["timing"]:
        sides.setdefault(entry["case"], set()).add(entry["options"])
        assert "--flush rotating --warm 10 --cold 1 --iters adaptive" in entry["options"]
    assert all(len(options) == 1 for options in sides.values())
    assert len({next(iter(options)) for options in sides.values()}) == len(sides)
    assert {e["sample"] for e in verify} == {"fresh", "residual-hole"}
    assert document["freeze_digest"] == job["result"]["freeze"]["digest"]
    assert plan["plan_sha256"] == _sha(out / "evaluation/plan.json")
    with pytest.raises(InvalidArguments, match="never replaced"):
        _plan_call(server, job)


def _sha(path):
    import hashlib

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.mark.parametrize(
    "change, words",
    [
        ({"settings__initialization": None}, "initialization: missing"),
        ({"settings__cache_flush": None}, "cache_flush: missing"),
        ({"settings__warmup_iterations": None}, "warmup_iterations: missing"),
        ({"settings__iteration_rule__source": ""}, "no source"),
        ({"settings__cache_flush__status": "guessed"}, "status must be"),
        ({"steps__timing__command": "fakebench {nonsense}"}, "unknown placeholders"),
        ({"settings__initialization__value": ["rand_int"]}, "two initializations"),
        # A step that does not select what it claims to check, or a setting that cannot run.
        ({"steps__per_kernel_sweep__command": "true"}, "per_kernel_sweep: .* does not bind"),
        ({"steps__strict_verify__command": "true"}, "strict_verify: .* does not bind init"),
        ({"steps__timing__command": "true"}, "does not bind .*cache_flush"),
        ({"steps__library_load_proof__command": "true"}, "does not bind library_dir"),
        (
            {"steps__per_kernel_sweep__command": "b --uid {solution_uid} --lib {library_dir}"},
            "does not bind type, layout",
        ),
        (
            {
                "steps__per_kernel_sweep__command": "b {solution_uid} {library_dir} {type} "
                "{layout} --size {m}"
            },
            "no value in this step",
        ),
        ({"settings__uid_capture__value": False}, "uid_capture: value must be"),
        ({"settings__warmup_iterations__value": -1}, "warmup_iterations: value must be"),
        ({"settings__cold_iterations__value": True}, "cold_iterations: value must be"),
        ({"settings__initialization__value": ["hpl", "hpl"]}, "initialization: value must be"),
    ],
)
def test_an_incomplete_methodology_is_refused(tmp_path, monkeypatch, change, words):
    server, job, _ = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    with pytest.raises(InvalidArguments, match=words):
        _plan_call(server, job, methodology=methodology(**change))


def test_inferred_settings_need_a_source(tmp_path):
    from kintsugi.advisor.zeroshot import evaluation

    document = methodology(settings__cold_iterations__status="inferred")
    evaluation.check_methodology(document)
    document["settings"]["cold_iterations"]["source"] = None
    with pytest.raises(evaluation.EvaluationError, match="no source for its inferred"):
        evaluation.check_methodology(document)


def test_flags_are_validated_only_against_a_help_capture_that_holds_them():
    from kintsugi.advisor.zeroshot import evaluation

    assert evaluation.check_methodology(methodology(), HELP)[2]["validated"] is True
    with pytest.raises(evaluation.EvaluationError, match="--lib"):
        evaluation.check_methodology(methodology(), HELP.replace("--lib", "--library"))
    for capture in (None, "", "  \n"):
        found = evaluation.check_methodology(methodology(), capture)[2]
        assert found == {"validated": False, "detail": "no bench --help capture"}
    bare = methodology(steps__library_load_proof__command="load {library_dir}")
    found = evaluation.check_methodology(bare, HELP)[2]
    assert found == {"validated": False, "detail": "no flag to check in library_load_proof"}


def test_a_plan_needs_a_frozen_job_and_a_challenge_set(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    with pytest.raises(evaluation.EvaluationError, match="not frozen"):
        evaluation.plan(tmp_path, methodology())
    server, job, _ = _frozen_job(tmp_path, monkeypatch)
    with pytest.raises(InvalidArguments, match="challenge set first"):
        _plan_call(server, job)


def test_an_incomplete_freeze_needs_its_exact_reasons_and_is_diagnostic(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=("a", "b"), gate_passes=False)
    server = fakes.server(tmp_path)
    job = build(server)
    _challenge(server, job)
    with pytest.raises(InvalidArguments, match="acknowledge"):
        _plan_call(server, job)
    with pytest.raises(InvalidArguments, match="acknowledge"):
        _plan_call(server, job, acknowledge=["gap"])
    reasons = job["result"]["verdict"]["reasons"]
    plan = _plan_call(server, job, acknowledge=reasons)
    assert plan["label"] == "diagnostic"
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert not promotion["eligible"] and promotion["gates"]["plan"]["status"] == "fail"


def test_an_uncovered_pair_is_never_planned(tmp_path, monkeypatch):
    failed = {(LABEL, "TT"): {"outcome": "failed", "logic_file": None}}
    fakes.install(monkeypatch, labels=(LABEL,), overrides=failed)
    server = fakes.server(tmp_path)
    job = build(server)
    _challenge(server, job)
    _plan_call(server, job, acknowledge=job["result"]["verdict"]["reasons"])
    document = json.loads((Path(job["result"]["out_dir"]) / "evaluation/plan.json").read_text())
    assert [LABEL, "TT"] not in document["covered"]
    assert not any(":TT:" in e["id"] for e in document["steps"]["strict_verify"])


def test_the_two_initialization_rule_reads_the_typed_key_in_every_position(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    assert evaluation.eight_bit(["F4", "F8", "H", "S"])  # an 8-bit second operand
    assert evaluation.eight_bit(["H", "H", "I8", "S"]) and evaluation.eight_bit(["B8N", "H", "H"])
    assert not evaluation.eight_bit(["H", "H", "H", "F8"])  # the compute type is not storage
    mixed = "fp4xf8->f16/f32"
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(mixed,))
    _challenge(server, job)
    one = methodology(settings__initialization__value=["hpl"])
    with pytest.raises(InvalidArguments, match="two initializations"):
        _plan_call(server, job, methodology=one)
    _plan_call(server, job)
    document = json.loads((out / "evaluation/plan.json").read_text())
    assert document["initializations"] == {mixed: ["rand_int", "hpl"]}


def test_every_table_entry_that_stores_an_operand_in_one_byte_needs_two_initializations():
    data_type = pytest.importorskip("tensilelite.Common.DataType").DataType
    from kintsugi.advisor.zeroshot import evaluation

    table = coverage.candidates()
    chars = {char for row in table.values() for char in row["key"][:3]}
    # The rule's type set is TensileLite's own: the types it stores in exactly one byte.
    assert {char for char in chars if data_type(char).numBytes() == 1} == evaluation.EIGHT_BIT
    second = [
        label
        for label, row in table.items()
        if row["key"][1] in evaluation.EIGHT_BIT and row["key"][0] not in evaluation.EIGHT_BIT
    ]
    assert "fp4xf8->f16/f32" in second and "bf6xb8->bf16/f32" in second
    assert all(evaluation.eight_bit(table[label]["key"]) for label in second)
    assert not evaluation.eight_bit(table["f16->f16/f32"]["key"])


# --- dataset registration ---


def _job_with_guards(tmp_path, session, workers):
    """A job directory holding only what dataset isolation reads: the session and the audits."""
    (tmp_path / "audit").mkdir()
    for index, (denied, allowed) in enumerate(workers):
        document = {"denied_roots": denied, "allowed_roots": allowed}
        (tmp_path / "audit" / f"a_{index}.json").write_text(json.dumps(document))
    denied, allowed = session
    record = {"status": "guarded", "deny_roots": denied, "allowed_roots": allowed}
    return {"library_free": {"session": record}}


def test_a_dataset_is_isolated_only_if_every_guard_refused_it(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    held, work = tmp_path / "held", tmp_path / "held" / "work"
    work.mkdir(parents=True)
    suite, inside = held / "suite.csv", work / "suite.csv"
    for path in (suite, inside):
        path.write_text("m,n,k\n1,2,3\n")
    job = _job_with_guards(tmp_path, ([str(held)], [str(work)]), [([str(held)], [str(work)])] * 2)
    found = evaluation.register_dataset(suite, tmp_path, job)
    assert found["isolation"] == "proven" and len(found["sha256"]) == 64
    assert found["use"].startswith("registered only") and found["bytes"] == suite.stat().st_size
    # The allowed work directory inside the denied root could be read: not isolated.
    found = evaluation.register_dataset(inside, tmp_path, job)
    assert found["isolation"] == "unproven" and "the session was allowed" in found["detail"]
    link = tmp_path / "link.csv"
    link.symlink_to(suite)  # judged by its target
    assert evaluation.register_dataset(link, tmp_path, job)["path"] == str(suite)
    with pytest.raises(evaluation.EvaluationError, match="not a regular file"):
        evaluation.register_dataset(held, tmp_path, job)
    with pytest.raises(evaluation.EvaluationError, match="cannot be read"):
        evaluation.register_dataset(tmp_path / "absent.csv", tmp_path, job)
    monkeypatch.setattr(evaluation, "MAX_DATASET_BYTES", 4)
    with pytest.raises(evaluation.EvaluationError, match="larger than 4 bytes"):
        evaluation.register_dataset(suite, tmp_path, job)


def test_one_workers_deny_root_does_not_prove_isolation(tmp_path):
    from kintsugi.advisor.zeroshot import evaluation

    sibling = tmp_path / "sibling"
    sibling.mkdir()
    (sibling / "suite.csv").write_text("x\n")
    workers = [([str(sibling)], []), ([], [])]
    job = _job_with_guards(tmp_path, ([], []), workers)
    found = evaluation.register_dataset(sibling / "suite.csv", tmp_path, job)
    assert found["isolation"] == "unproven" and "the session was allowed" in found["detail"]
    job["library_free"]["session"]["deny_roots"] = [str(sibling)]
    found = evaluation.register_dataset(sibling / "suite.csv", tmp_path, job)
    assert found["isolation"] == "unproven" and "worker of a_1.json" in found["detail"]
    job["library_free"]["session"]["status"] = "no session guard"
    found = evaluation.register_dataset(sibling / "suite.csv", tmp_path, job)
    assert found["detail"] == "the job records no session guard"


def test_the_server_never_reads_a_dataset_it_is_denied_or_one_outside_its_roots(
    tmp_path, monkeypatch, session_guard
):
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    denied = tmp_path / "denied" / "suite.csv"  # the session cannot even create it
    with pytest.raises(InvalidArguments, match="denied to this library-free server"):
        _plan_call(server, job, dataset=str(denied))
    assert session_guard.violations == []  # refused without touching it
    outside = tmp_path.parent / f"{tmp_path.name}-outside.csv"
    outside.write_text("x\n")
    with pytest.raises(InvalidArguments, match="inside the work directory or an evaluation root"):
        _plan_call(server, job, dataset=str(outside))
    server.evaluation_roots = [tmp_path.parent]
    plan = _plan_call(server, job, dataset=str(outside), gates=BAR)
    assert plan["dataset"]["isolation"] == "unproven"
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["gates"]["dataset"]["status"] == "fail" and "dataset" in promotion["blocking"]


# --- results ---


def _rows(out, receipt, by_case=None):
    """One passing result row per planned step of the plan."""
    plan = json.loads((out / "evaluation/plan.json").read_text())
    steps, rows = plan["steps"], []
    uid_of = by_case or {}

    def uid(entry):
        return uid_of.get(entry["case"], fakes.uid(entry["type"], entry["layout"], 0))

    for entry in steps["per_kernel_sweep"]:
        rows.append(
            {
                "id": entry["id"],
                "passed": True,
                "solution_uid": entry["solution_uid"],
                "command": entry["command"],
            }
        )
    for entry in steps["strict_verify"]:
        rows.append(
            {
                "id": entry["id"],
                "passed": True,
                "solution_uid": uid(entry),
                "initialization": entry["initialization"],
                "command": entry["command"],
            }
        )
    for entry in steps["timing"]:
        row = {"id": entry["id"], "passed": True, "options": entry["options"]}
        row["time_us"] = 10.0 if entry["side"] == "zero-shot" else 12.0
        if entry["side"] == "zero-shot":
            row["solution_uid"] = uid(entry)
        rows.append(row)
    shas = [line.split("  ")[0] for line in steps["library_load_proof"]["libraries"]]
    rows.append({"id": "library-load-proof", "passed": True, "loaded_sha256": shas})
    for row in rows:
        row.update(freeze_digest=plan["freeze_digest"], plan_sha256=receipt)
    return rows


def _first(rows, prefix, **having):
    return next(
        row
        for row in rows
        if row["id"].startswith(prefix) and all(row.get(k) == v for k, v in having.items())
    )


def _break(rows, kind):
    """``rows`` with one aspect broken."""
    timed = _first(rows, "timing:")  # a zero-shot row: the plan lists that side first
    if kind == "missing":
        return [r for r in rows if not r["id"].startswith("verify:")]
    if kind == "uid":
        timed["solution_uid"] = fakes.uid("f", "NN", 1)
    elif kind == "foreign":
        _first(rows, "verify:")["solution_uid"] = 999999
    elif kind == "other-library":  # a frozen UID, of another layout's library
        _first(rows, "verify:")["solution_uid"] = fakes.uid("f", "TT", 0)
    elif kind == "options":
        timed["options"] = "other"
    elif kind == "one-init":
        return [r for r in rows if r.get("initialization") != "hpl"]
    elif kind == "wrong-init":  # another case of the type supplies rand_int, not this one
        row = _first(rows, "verify:", initialization="hpl")
        row["initialization"] = "rand_int"
        del row["solution_uid"]
    elif kind == "load":
        return [r for r in rows if r["id"] != "library-load-proof"]
    elif kind == "load-short":
        rows[-1]["loaded_sha256"] = rows[-1]["loaded_sha256"][1:]
    elif kind == "sweep-uid":
        _first(rows, "sweep:")["solution_uid"] += "x"
    elif kind == "sweep-no-uid":
        del _first(rows, "sweep:")["solution_uid"]
    elif kind == "command":
        _first(rows, "verify:")["command"] = "true"
    elif kind == "unexpected":
        rows.append(dict(rows[0], id="verify:unplanned"))
    elif kind == "no-time":
        del timed["time_us"]
    elif kind == "zero-time":
        timed["time_us"] = 0
    elif kind == "timing-failed":
        timed["passed"] = False
    elif kind == "no-verdict":
        del _first(rows, "verify:")["passed"]
    elif kind == "no-uids":  # all but one case lose their launched kernel
        keep = timed["id"].split(":", 1)[1].rsplit(":", 1)[0]
        for row in rows:
            if row["id"].startswith(("timing:", "verify:")) and keep not in row["id"]:
                row.pop("solution_uid", None)
    return rows


def _write(out, rows, name="ok", files=1):
    directory = out.parent / f"results-{name}"
    directory.mkdir()
    for index in range(files):
        (directory / f"bench-{index}.json").write_text(json.dumps(rows[index::files]))
    return str(directory)


def _record(server, job, results_dir, receipt):
    call = {"job_id": job["job_id"], "results_dir": results_dir, "plan_sha256": receipt}
    return server.handlers.call("kintsugi_record_evaluation", call)


def _replay(agree=True):
    def replay(arch, logic_file, shapes):
        layout = Path(logic_file).stem.split("_")[-1]
        return [fakes.uid(LABEL, layout, 0 if agree else 1) for _ in shapes]

    return replay


def _attested(tmp_path, monkeypatch, **arguments):
    """A planned job whose session was traced, with a clean external audit of its trace."""
    from kintsugi.advisor.zeroshot import attest

    status = {"status": "ok", "traced": True, "pid": 99, "comm": "strace"}
    monkeypatch.setattr(attest, "tracer", lambda _path=None: status)
    server, job, out, plan = _planned(tmp_path, monkeypatch, **arguments)
    assert attest.main([_trace(out, label=LABEL), "--job", str(out)]) == 0
    return server, job, out, plan


def test_complete_results_record_and_promote(tmp_path, monkeypatch):
    server, job, out, plan = _attested(tmp_path, monkeypatch, gates=BAR, bench_help=HELP)
    receipt = plan["plan_sha256"]
    assert plan["flags_validated"] is True
    recorded = _record(server, job, _write(out, _rows(out, receipt), files=3), receipt)
    assert recorded["status"] == "complete", recorded["reasons"][:5]
    assert recorded["evaluation_only"] and recorded["plan_sha256"] == receipt
    parity = recorded["parity"]
    planned = plan["counts"]["timing"] // 2
    assert parity["status"] == "ok" and parity["agree"] == parity["cases"] == planned
    bar = recorded["bar"]
    assert bar["passes"] is True and bar["fresh"]["measured"] == bar["fresh"]["cases"]
    assert bar["criteria"]["min_speedup"]["measured"] == pytest.approx(1.2)
    assert bar["residual_holes"]["cases"] == 4  # summarized apart from the fresh sample
    assert fakes.load(out / "evaluation/results.json") == {
        k: v for k, v in recorded.items() if k != "job_id"
    }
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["eligible"], promotion["gates"]
    assert promotion["gates"]["runtime_profile"]["detail"].startswith("unknown profile")
    assert promotion["gates"]["bar"]["detail"].startswith("min_speedup pass: measured 1.2")
    assert "changes nothing" in promotion["advisory"]
    with pytest.raises(InvalidArguments, match="results exist"):
        _plan_call(server, job)


def test_an_unattested_job_or_unvalidated_flags_are_not_eligible(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch, gates=BAR)
    receipt = plan["plan_sha256"]
    assert _record(server, job, _write(out, _rows(out, receipt)), receipt)["status"] == "complete"
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert not promotion["eligible"] and promotion["blocking"] == ["attestation", "flags"]
    assert promotion["gates"]["flags"] == {
        "status": "unavailable",
        "detail": "no bench --help capture",
    }


@pytest.mark.parametrize(
    "kind, words",
    [
        ("missing", "missing: verify:"),
        ("uid", "uid mismatch"),
        ("foreign", "foreign uid 999999"),
        ("other-library", "foreign uid 0ufTT0"),
        ("options", "option mismatch"),
        ("one-init", "not verified under two initializations"),
        ("wrong-init", "initialization mismatch"),
        ("load", "missing: library-load-proof"),
        ("load-short", "not every frozen library was loaded"),
        ("sweep-uid", "sweep ran another kernel"),
        ("sweep-no-uid", "sweep ran another kernel"),
        ("command", "command mismatch"),
        ("unexpected", "unexpected result: verify:unplanned"),
        ("no-time", "no measurement"),
        ("zero-time", "no measurement"),
        ("timing-failed", "timing failed"),
        ("no-verdict", "verify failed"),
        ("no-uids", "no launched uid"),
    ],
)
def test_each_result_gap_is_a_named_reason(tmp_path, monkeypatch, kind, words):
    server, job, out, plan = _planned(tmp_path, monkeypatch)
    receipt = plan["plan_sha256"]
    rows = _break(_rows(out, receipt), kind)
    recorded = _record(server, job, _write(out, rows, kind), receipt)
    assert recorded["status"] == "incomplete"
    assert any(words in reason for reason in recorded["reasons"]), recorded["reasons"][:6]


def test_missing_kernel_ids_never_pass_parity(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch, gates=BAR)
    receipt = plan["plan_sha256"]
    rows = _break(_rows(out, receipt), "no-uids")
    recorded = _record(server, job, _write(out, rows), receipt)
    parity = recorded["parity"]
    planned = plan["counts"]["timing"] // 2
    assert parity["status"] == "mismatch" and parity["cases"] == planned
    assert parity["agree"] == 1 and parity["unlaunched"] == planned - 1
    assert "parity: mismatch" in recorded["reasons"]


@pytest.mark.parametrize("order", ["failed-first", "failed-last", "other-file"])
def test_a_failed_attempt_is_not_replaced_by_a_passing_one(tmp_path, monkeypatch, order):
    server, job, out, plan = _planned(tmp_path, monkeypatch, gates=BAR)
    receipt = plan["plan_sha256"]
    rows = _rows(out, receipt)
    failed = dict(_first(rows, "verify:"), passed=False)
    directory = Path(_write(out, [failed, *rows] if order == "failed-first" else [*rows, failed]))
    if order == "other-file":
        (directory / "bench-0.json").write_text(json.dumps(rows))
        (directory / "attempt.json").write_text(json.dumps(failed))
    recorded = _record(server, job, str(directory), receipt)
    assert recorded["status"] == "incomplete"
    assert f"verify failed: {failed['id']}" in recorded["failures"]
    assert f"duplicate result: {failed['id']} (2 records)" in recorded["reasons"]
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["gates"]["results"]["status"] == "fail"


def test_a_failure_survives_a_later_passing_ingest(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    server, job, out, plan = _attested(tmp_path, monkeypatch, gates=BAR, bench_help=HELP)
    receipt = plan["plan_sha256"]
    for kind in ("timing-failed", "sweep-failed"):
        rows = _rows(out, receipt)
        (_first(rows, "sweep:") if kind == "sweep-failed" else _first(rows, "timing:"))[
            "passed"
        ] = False
        assert _record(server, job, _write(out, rows, kind), receipt)["status"] == "incomplete"
    again = _record(server, job, _write(out, _rows(out, receipt)), receipt)
    assert again["status"] == "incomplete" and len(again["ingests"]) == 3
    assert [item["failures"] for item in again["ingests"]] == [1, 1, 0]
    assert sum("an earlier run failed and is never replaced" in r for r in again["reasons"]) == 2
    assert any(f.startswith("ingest 1: timing failed") for f in again["failures"])
    assert any(f.startswith("ingest 2: sweep failed") for f in again["failures"])
    # results.json is derived: deleting it changes nothing, and the ingests are kept.
    (out / "evaluation/results.json").unlink()
    assert evaluation.review(out)["status"] == "incomplete"
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert not promotion["eligible"] and "results" in promotion["blocking"]
    assert sorted(p.name for p in (out / "evaluation/ingests").iterdir()) == [
        "0001.json",
        "0002.json",
        "0003.json",
    ]


def test_results_for_another_freeze_or_plan_are_refused_without_echoing_them(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch)
    receipt = plan["plan_sha256"]
    rows = _rows(out, receipt)
    rows[0]["freeze_digest"] = "SECRET-VALUE"
    with pytest.raises(InvalidArguments, match="another freeze: 1 of") as refused:
        _record(server, job, _write(out, rows, "freeze"), receipt)
    assert "SECRET-VALUE" not in str(refused.value)
    rows = _rows(out, receipt)
    del rows[3]["plan_sha256"]
    rows[4]["plan_sha256"] = "0" * 64
    with pytest.raises(InvalidArguments, match="not produced under this plan: 2 of"):
        _record(server, job, _write(out, rows, "plan"), receipt)
    with pytest.raises(InvalidArguments, match="not the receipt this session issued"):
        _record(server, job, _write(out, _rows(out, receipt), "receipt"), "0" * 64)
    assert not (out / "evaluation/ingests").exists()  # a refused ingest stores nothing


def test_result_inputs_are_bounded_regular_files_inside_the_servers_roots(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    server, job, out, plan = _planned(tmp_path, monkeypatch)
    receipt = plan["plan_sha256"]
    good = Path(_write(out, _rows(out, receipt)))
    with pytest.raises(InvalidArguments, match="inside the work directory or an evaluation root"):
        _record(server, job, "/etc", receipt)
    link = tmp_path / "linked-results"
    link.symlink_to(good)
    with pytest.raises(evaluation.EvaluationError, match="not a link"):
        evaluation.record(out, link, plan_sha256=receipt)
    special = tmp_path / "special"
    special.mkdir()
    (special / "rows.json").symlink_to(good / "bench-0.json")
    with pytest.raises(InvalidArguments, match="rows.json is not a regular file"):
        _record(server, job, str(special), receipt)
    (special / "rows.json").unlink()
    with pytest.raises(InvalidArguments, match="holds 0 .json files"):
        _record(server, job, str(special), receipt)
    (special / "rows.json").write_text('{"id": "x", "note": "PRIVATE"')
    with pytest.raises(InvalidArguments, match="rows.json is not JSON") as refused:
        _record(server, job, str(special), receipt)
    assert "PRIVATE" not in str(refused.value)
    (special / "rows.json").write_text('["PRIVATE"]')
    with pytest.raises(InvalidArguments, match="not a JSON object or a list of them"):
        _record(server, job, str(special), receipt)
    monkeypatch.setattr(evaluation, "MAX_RESULT_BYTES", 64)
    with pytest.raises(InvalidArguments, match="exceed 64 bytes"):
        _record(server, job, str(good), receipt)
    monkeypatch.setattr(evaluation, "MAX_RESULT_FILES", 0)
    with pytest.raises(InvalidArguments, match="1 to 0 are read"):
        _record(server, job, str(good), receipt)
    assert not (out / "evaluation/ingests").exists()


def test_malformed_rows_are_counted_and_keep_the_results_incomplete(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch)
    receipt = plan["plan_sha256"]
    rows = _rows(out, receipt)
    rows += [{"id": 7}, dict(rows[0], solution_uid=1.5), dict(rows[1], passed="yes")]
    recorded = _record(server, job, _write(out, rows), receipt)
    assert "3 malformed result rows were not read" in recorded["reasons"]
    assert recorded["status"] == "incomplete"


def test_parity_counts_mismatches_and_fails_closed(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    server, job, out, plan = _planned(tmp_path, monkeypatch)
    receipt = plan["plan_sha256"]
    monkeypatch.setattr(evaluation, "predict", _replay(agree=False))
    recorded = _record(server, job, _write(out, _rows(out, receipt)), receipt)
    parity = recorded["parity"]
    assert parity["status"] == "mismatch" and parity["agree"] == 0 and parity["mismatches"]

    def missing(*_):
        raise ValueError("origami-score is not installed")

    monkeypatch.setattr(evaluation, "predict", missing)
    again = evaluation.review(out)
    assert again["parity"]["status"] == "unavailable" and "parity: unavailable" in again["reasons"]
    # A replay that predicts fewer cases than it was given is not an agreement.
    monkeypatch.setattr(
        evaluation, "predict", lambda arch, logic, shapes: _replay()(0, logic, shapes[:1])
    )
    assert "1 of" in evaluation.review(out)["parity"]["reason"]
    # Nor is one by another scorer module than the frozen job recorded.
    monkeypatch.setattr(evaluation, "predict", _replay())
    monkeypatch.setattr(evaluation, "scorer_identity", lambda: "9" * 64)
    found = evaluation.review(out)["parity"]
    assert (
        found["status"] == "unavailable"
        and "not the one the frozen job recorded" in found["reason"]
    )


# --- the promotion bar and the plan's identity ---


@pytest.mark.parametrize(
    "bar, words",
    [
        ({}, "must be a kintsugi.promotion-bar/1 document"),
        ({"min_speedup": 1.0}, "must be a kintsugi.promotion-bar/1 document"),
        ({"schema": "kintsugi.promotion-bar/1", "criteria": {}}, "at least one"),
        ({"schema": "kintsugi.promotion-bar/1", "criteria": {"fastest": 1}}, "unknown criterion"),
        (dict(BAR, late=1), "unknown late"),
        (
            {"schema": "kintsugi.promotion-bar/1", "criteria": {"min_speedup": True}},
            "finite number",
        ),
        ({"schema": "kintsugi.promotion-bar/1", "criteria": {"min_speedup": 0}}, "positive"),
        (
            {"schema": "kintsugi.promotion-bar/1", "criteria": {"max_slower_fraction": 2}},
            "finite number in range",
        ),
    ],
)
def test_a_bar_that_cannot_be_evaluated_is_refused(tmp_path, monkeypatch, bar, words):
    server, job, _ = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    with pytest.raises(InvalidArguments, match=words):
        _plan_call(server, job, gates=bar)


def test_a_bar_is_evaluated_on_the_measurements(tmp_path, monkeypatch):
    high = {
        "schema": "kintsugi.promotion-bar/1",
        "criteria": {"min_speedup": 100000, "min_geomean_speedup": 1.1, "max_slower_fraction": 0},
    }
    server, job, out, plan = _attested(tmp_path, monkeypatch, gates=high, bench_help=HELP)
    receipt = plan["plan_sha256"]
    rows = _rows(out, receipt)
    recorded = _record(server, job, _write(out, rows, "measured"), receipt)
    criteria = recorded["bar"]["criteria"]
    assert recorded["status"] == "complete" and recorded["bar"]["passes"] is False
    assert criteria["min_speedup"]["status"] == "fail"
    assert criteria["min_geomean_speedup"]["status"] == "pass"
    assert criteria["max_slower_fraction"] == {
        "required": 0,
        "measured": 0.0,
        "status": "pass",
        "over": "fraction of the fresh cases whose ratio is below 1",
    }
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert not promotion["eligible"] and promotion["blocking"] == ["bar"]
    assert "min_speedup fail: measured 1.2, required 100000" in promotion["gates"]["bar"]["detail"]
    # Without a measurement on both sides of every fresh case no criterion can be evaluated.
    for row in rows:
        row.pop("time_us", None)
    recorded = _record(server, job, _write(out, rows, "unmeasured"), receipt)
    assert {c["status"] for c in recorded["bar"]["criteria"].values()} == {"unavailable"}
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["gates"]["bar"]["status"] == "unavailable"


def test_a_plan_changed_after_it_was_issued_is_never_read(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    server, job, out, plan = _attested(tmp_path, monkeypatch, gates=BAR, bench_help=HELP)
    receipt = plan["plan_sha256"]
    rows = _rows(out, receipt)
    assert _record(server, job, _write(out, rows), receipt)["status"] == "complete"
    path = out / "evaluation/plan.json"
    original = path.read_text()
    path.chmod(0o644)
    document = json.loads(original)
    # A lower bar under the old digest, and no sweep to answer for.
    document["gates"]["document"]["criteria"]["min_speedup"] = 0.5
    document["steps"]["per_kernel_sweep"] = []
    path.write_text(json.dumps(document, indent=1) + "\n")
    fewer = [dict(r, plan_sha256=_sha(path)) for r in rows if not r["id"].startswith("sweep:")]
    for call in (
        lambda: _record(server, job, _write(out, fewer, "fewer"), receipt),
        lambda: evaluation.record(out, _write(out, fewer, "cli"), plan_sha256=_sha(path)),
    ):
        with pytest.raises((InvalidArguments, evaluation.EvaluationError), match="changed after"):
            call()
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["gates"]["plan"]["status"] == "fail"
    assert promotion["gates"]["results"]["status"] == "fail" and not promotion["eligible"]
    # Re-signed too: the digest matches the edited bar, but not the receipt or the ingest.
    document["gates"]["sha256"] = evaluation._canonical(document["gates"]["document"])
    document["steps"] = json.loads(original)["steps"]
    path.write_text(json.dumps(document, indent=1) + "\n")
    with pytest.raises(InvalidArguments, match="not the one issued under this plan_sha256"):
        _record(server, job, _write(out, rows, "resigned"), receipt)
    with pytest.raises(evaluation.EvaluationError, match="recorded under another plan"):
        evaluation.review(out)
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["gates"]["results"]["status"] == "fail" and not promotion["eligible"]
    path.write_text(original)
    assert server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})["eligible"]
    other = {"job_id": job["job_id"], "plan_sha256": "0" * 64}
    with pytest.raises(InvalidArguments, match="not the receipt this session issued"):
        server.handlers.call("kintsugi_promotion_check", other)
    server.issued_plans.clear()  # a later session: the caller's receipt is what is checked
    promotion = server.handlers.call("kintsugi_promotion_check", other)
    assert promotion["gates"]["results"]["status"] == "fail" and not promotion["eligible"]


def test_two_plans_at_once_publish_one(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import evaluation

    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    build_plan, both = evaluation._build, threading.Barrier(2, timeout=30)

    def together(*args, **kwargs):
        document = build_plan(*args, **kwargs)
        both.wait()  # both calls are past the existence check before either publishes
        return document

    monkeypatch.setattr(evaluation, "_build", together)
    found = []

    def call(speedup):
        bar = {"schema": "kintsugi.promotion-bar/1", "criteria": {"min_speedup": speedup}}
        try:
            found.append(evaluation.plan(out, methodology(), gates=bar)["plan_sha256"])
        except evaluation.EvaluationError as error:
            found.append(str(error))

    threads = [threading.Thread(target=call, args=(speedup,)) for speedup in (1.0, 2.0)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(found, key=len) == [
        "a plan exists for this freeze; it is never replaced",
        _sha(out / "evaluation/plan.json"),
    ]


def test_promotion_without_anything_is_not_eligible(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import promotion

    result = promotion.check(tmp_path)
    assert not result["eligible"] and result["gates"]["freeze"]["status"] == "fail"
    assert all(g["status"] == "unavailable" for n, g in result["gates"].items() if n != "freeze")
    assert set(result["gates"]) == {"freeze", *promotion.AFTER_FREEZE}
    _, job, out = _frozen_job(tmp_path, monkeypatch)
    result = promotion.check(out)
    waiting = ("attestation", "plan", "flags", "results", "parity", "bar", "runtime_profile")
    assert result["blocking"] == list(waiting)
    assert all(result["gates"][name]["status"] == "unavailable" for name in waiting)


# --- 13-14. coverage variants, tool list and instructions ------------------------------------

NEW_TOOLS = (
    "kintsugi_freeze_check",
    "kintsugi_challenge_sizes",
    "kintsugi_evaluation_plan",
    "kintsugi_record_evaluation",
    "kintsugi_promotion_check",
)


def test_variants_are_returned_only_when_asked(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import coverage

    fakes.install(monkeypatch)
    monkeypatch.setattr(coverage, "report", REAL_REPORT)
    monkeypatch.setattr(coverage, "_VARIANTS", {ARCH: [{"type": "a", "status": "scoped"}]})
    server = fakes.server(tmp_path)
    plain = server.handlers.call("kintsugi_type_coverage", {"arch": ARCH})
    assert "variants" not in plain
    asked = server.handlers.call("kintsugi_type_coverage", {"arch": ARCH, "variants": True})
    assert asked["variants"]["counts"]["scoped"] == 1


def test_tools_list_and_instructions_name_every_new_tool():
    from kintsugi.mcp.tools import INSTRUCTIONS, TOOLS, listed_tools

    names = [tool["name"] for tool in listed_tools(50)]
    assert names == [tool["name"] for tool in TOOLS]
    for name in NEW_TOOLS:
        assert name in names and name in INSTRUCTIONS


@pytest.mark.parametrize("name", NEW_TOOLS)
def test_new_tools_reject_unknown_properties(name):
    from kintsugi.mcp.tools import TOOL_SCHEMAS

    assert TOOL_SCHEMAS[name]["additionalProperties"] is False
    arguments = {"job_id": "j", "methodology": {}, "results_dir": "r", "plan_sha256": "0" * 64}
    arguments = {k: v for k, v in arguments.items() if k in TOOL_SCHEMAS[name]["properties"]}
    with pytest.raises(InvalidArguments, match="not a known field"):
        Server("/nonexistent").handlers.call(name, dict(arguments, x=1))
    with pytest.raises(InvalidArguments, match="job_id is required"):
        Server("/nonexistent").handlers.call(name, {})
