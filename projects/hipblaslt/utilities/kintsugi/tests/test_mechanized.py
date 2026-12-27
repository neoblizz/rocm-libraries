# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-shot steps the MCP performs or checks itself, through the tool surface; CPU fakes only."""

import json
import os
import stat
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import driver, provenance
from kintsugi.mcp.server import Server, _tool_result
from kintsugi.mcp.tools import InvalidArguments

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
REAL_COLLECT = provenance.collect
ALL = {"description": f"an Origami library of every data type for {ARCH}"}


def build(server, **arguments):
    return server.handlers.call("kintsugi_build_library", dict(ALL, wait_seconds=60, **arguments))


# --- 1. verdict ------------------------------------------------------------------------------


def _result(**changes):
    rows = [
        {
            "type": "a",
            "layout": "NN",
            "outcome": "accepted",
            "logic_file": "x.yaml",
            "certificate_passes": True,
            "validation": "accepted",
        }
    ]
    result = {
        "libraries": rows,
        "coverage": {"passes": True, "reasons": []},
        "library_free": {"all_library_free": True},
        "always_on": {"unmet": []},
        "provenance": fakes.complete_provenance(),
    }
    for key, value in changes.items():
        if key in rows[0]:
            rows[0][key] = value
        else:
            result[key] = value
    return result


@pytest.mark.parametrize(
    "change, words",
    [
        ({"coverage": {"passes": False, "reasons": ["gap: b NN"]}}, "coverage: gap: b NN"),
        ({"library_free": {"all_library_free": False}}, "library-free"),
        ({"certificate_passes": False}, "certificate a NN"),
        ({"certificate_passes": None}, "certificate a NN"),
        ({"validation": "unchecked"}, "loader a NN: unchecked"),
        ({"outcome": "unchecked"}, "library a NN: unchecked"),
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
    server = Server(tmp_path, library_free=True)
    job = build(server)
    assert job["state"] == "incomplete", job
    assert job["result"]["verdict"]["status"] == "incomplete"
    assert job["error"]["reason"] == "incomplete"
    wrapped = _tool_result(job)
    assert wrapped["content"][0]["text"].startswith("INCOMPLETE: coverage: gap: b NN")
    assert not wrapped["isError"]
    assert json.loads(wrapped["content"][1]["text"])["state"] == "incomplete"
    persisted = fakes.load(job["persisted"]["file"])
    assert persisted["state"] == "incomplete"


def test_a_job_whose_certificates_all_fail_is_not_succeeded(tmp_path, monkeypatch):
    fakes.install(
        monkeypatch,
        overrides={("a", layout): {"certificate": {"passes": False}} for layout in fakes.LAYOUTS},
    )
    job = build(Server(tmp_path, library_free=True))
    assert job["result"]["outcome"] == "accepted"  # outcome keeps its meaning
    assert job["state"] == "incomplete"
    assert len(job["result"]["verdict"]["reasons"]) == len(fakes.LAYOUTS)


def test_a_forged_verdict_is_recomputed_by_the_job_runner(tmp_path):
    from kintsugi.advisor.jobs import Jobs

    forged = dict(
        _result(coverage={"passes": False, "reasons": ["gap"]}),
        source="zero-shot",
        schema=driver.SCHEMA,
        verdict={"status": "complete", "reasons": []},
    )
    job = Jobs(tmp_path).start("library", lambda _job: forged, wait=10)
    assert job.state == "incomplete" and job.result["verdict"]["status"] == "incomplete"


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
    server = Server(tmp_path, library_free=True)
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
    server = Server(tmp_path, library_free=True)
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


def test_an_unlisted_logic_file_refuses_the_freeze(tmp_path, monkeypatch):
    def stray(arch, label, layout, out_dir, *rest):
        record = fakes.worker()(arch, label, layout, out_dir, *rest)
        (Path(out_dir) / "stray.yaml").write_text("x: 1\n")
        return record

    fakes.install(monkeypatch)
    fakes.Pool.worker = stray
    job = build(Server(tmp_path, library_free=True))
    assert job["state"] == "failed"
    assert job["result"]["freeze"]["status"] == "refused"
    assert "stray.yaml" in job["result"]["verdict"]["reasons"][0]
    assert not (Path(job["result"]["out_dir"]) / "FROZEN").exists()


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


# --- 6. library-free attestation in the record -----------------------------------------------


def test_the_job_records_the_session_and_a_session_violation_is_incomplete(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import guard

    fakes.install(monkeypatch)
    server = Server(tmp_path, library_free=True)
    job = build(server)
    session = job["result"]["library_free"]["session"]
    assert session["status"] == "no session guard" and "device_masks" in session
    assert session["external_trace"]["status"] in ("pending", "not traced")
    server.session_guard = guard.LibraryFree(denied_roots=[str(tmp_path / "Logic")])
    server.session_guard.violations.append({"path": "x"})
    job = build(server)
    session = job["result"]["library_free"]["session"]
    assert session["status"] == "guarded" and session["violations"] == 1
    assert str(tmp_path / "Logic") in session["deny_roots"]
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


# --- 6. external trace attestation -----------------------------------------------------------


def test_attest_binds_a_trace_review_to_the_freeze(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import attest, guard

    server, job, out = _frozen_job(tmp_path, monkeypatch)
    del server
    monkeypatch.setattr(attest, "deny_roots", lambda root, job: [str(tmp_path / "L")])
    trace = tmp_path / "trace.txt"
    trace.write_text(f'openat(AT_FDCWD, "{tmp_path}/ok.py", O_RDONLY) = 3\n')
    assert attest.main([str(trace), "--job", str(out)]) == 0
    clean = json.loads((out / attest.OUTPUT).read_text())
    assert clean["status"] == "clean" and clean["freeze_digest"] == job["result"]["freeze"]["digest"]
    trace.write_text('openat(AT_FDCWD, "x.yaml", O_RDONLY) = 3\n')  # relative, no initial cwd
    assert attest.main([str(trace), "--job", str(out)]) == 1
    assert json.loads((out / attest.OUTPUT).read_text())["status"] == "inconclusive"
    trace.write_text(f'openat(AT_FDCWD, "{tmp_path}/L/a.yaml", O_RDONLY) = 3\n')
    assert attest.main([str(trace), "--job", str(out)]) == 1
    assert json.loads((out / attest.OUTPUT).read_text())["status"] == "violations"
    assert attest.load(out, "0" * 64)["status"] == "refused"
    assert attest.main([str(trace), "--job", str(tmp_path)]) == 2  # not frozen
    del guard
