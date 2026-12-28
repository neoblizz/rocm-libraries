# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A stored external audit is reviewed again when it is loaded, and the freeze seals only the
bytes its workers reported writing; CPU fakes only."""

import gzip
import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from kintsugi.advisor import library as advisor_library
from kintsugi.advisor.zeroshot import attest, driver, freeze, guard, promotion

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
ALL = {"description": f"an Origami library of every data type for {ARCH}", "wait_seconds": 60}
SERVER_PID = os.getpid()
WORKERS = {("a", layout): 4000 + index for index, layout in enumerate(fakes.LAYOUTS)}
TRACER = {"status": "ok", "traced": True, "pid": 99, "comm": "strace"}


def _build(tmp_path, monkeypatch, traced=True, after=None, **install):
    """A job built through the MCP under a session guard. ``after(out_dir, label, layout,
    record)`` runs once a worker has returned, while the others would still be running."""
    status = TRACER if traced else dict(TRACER, traced=False, pid=None)
    monkeypatch.setattr(attest, "tracer", lambda _path=None: status)
    fakes.install(monkeypatch, **install)
    if after is not None:
        plain = fakes.Pool.worker

        def changed(arch, label, layout, out_dir, *rest):
            record = plain(arch, label, layout, out_dir, *rest)
            after(Path(out_dir), label, layout, record)
            return record

        fakes.Pool.worker = changed
    with fakes.session(tmp_path):
        job = fakes.server(tmp_path).handlers.call("kintsugi_build_library", dict(ALL))
    return job, Path(job["result"]["out_dir"])


def _trace(out, extra=(), name="trace.txt"):
    """An strace -f log of the fake job: each worker created by the server, writing its record
    and exiting; the server writing the job record."""
    flags = "O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666"
    lines = [f'{SERVER_PID} execve("/usr/bin/python3", ["python3"], 0x7ffc /* 9 vars */) = 0']
    for (label, layout), pid in WORKERS.items():
        record = f"{out}/{driver.slug(label)}/record_{layout}.json"
        lines.append(f"{SERVER_PID} clone(child_stack=NULL, flags=SIGCHLD) = {pid}")
        lines.append(f'{pid} openat(AT_FDCWD, "{record}", {flags}) = 5')
        lines.append(f"{pid} +++ exited with 0 +++")
    lines += [f"{SERVER_PID} {line}" for line in extra]
    lines.append(f'{SERVER_PID} openat(AT_FDCWD, "{out}/zero-shot-job.json", {flags}) = 5')
    target = out.parent / name
    target.write_text("".join(line + "\n" for line in lines))
    return target


def _attested(tmp_path, monkeypatch, extra=(), code=0):
    job, out = _build(tmp_path, monkeypatch, pids=WORKERS)
    trace = _trace(out, extra)
    assert attest.main([str(trace), "--job", str(out)]) == code
    return job["result"]["freeze"]["digest"], out, trace


def _gate(out):
    return promotion.check(out)["gates"]["attestation"]


# --- the external audit ----------------------------------------------------------------------


def test_attest_keeps_the_trace_and_load_reviews_it_again(tmp_path, monkeypatch):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored = json.loads((out / attest.OUTPUT).read_text())
    assert gzip.decompress((out / attest.TRACE).read_bytes()) == trace.read_bytes()
    assert stored["trace_sha256"] == hashlib.sha256(trace.read_bytes()).hexdigest()
    assert attest.load(out, digest) == stored and stored["status"] == "clean"
    assert _gate(out) == {"status": "pass", "detail": "clean"}
    # The kept copy, or any gzip trace, can be attested again and gives the same record.
    trace.unlink()
    assert attest.main([str(out / attest.TRACE), "--job", str(out)]) == 0
    assert json.loads((out / attest.OUTPUT).read_text()) == stored
    assert freeze.verify(out)["status"] == "verified"  # both files are outside the frozen set


def test_a_forged_audit_of_an_untraced_job_does_not_load(tmp_path, monkeypatch):
    job, out = _build(tmp_path, monkeypatch, traced=False, pids=WORKERS)
    digest = job["result"]["freeze"]["digest"]
    forged = {
        "schema": attest.SCHEMA,
        "freeze_digest": digest,
        "trace_sha256": "0" * 64,
        "initial_cwd": None,
        "status": "clean",
        "lines": 1,
        "events": 1,
        "binding": {"server_pid": -1},
        "violations": [{"call": "openat", "path": "/denied/library.yaml"}],
        "counts": {name: 0 for name in attest.COUNTS},
    }
    (out / "evaluation").mkdir()
    (out / attest.OUTPUT).write_text(json.dumps(forged))
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "not kept" in found["reason"]
    assert _gate(out)["status"] == "unavailable"
    # With a trace beside it, the frozen job still says its session was not traced.
    (out / attest.TRACE).write_bytes(gzip.compress(_trace(out).read_bytes()))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "did not run under a tracer" in found["reason"]
    assert _gate(out)["status"] == "fail"


@pytest.mark.parametrize(
    "field, edit",
    [
        ("binding", lambda stored: dict(stored["binding"], server_pid=-1)),
        ("binding", lambda stored: dict(stored["binding"], tracer=dict(TRACER, pid=1))),
        ("binding", lambda stored: dict(stored["binding"], workers=0)),
        ("binding", lambda stored: dict(stored["binding"], processes=99)),
        ("deny_roots", lambda stored: stored["deny_roots"][:-1] + ["/elsewhere"]),
        ("trace_sha256", lambda stored: "0" * 64),
        ("lines", lambda stored: stored["lines"] + 1),
        ("events", lambda stored: 1),
        ("violations", lambda stored: [{"call": "openat", "path": "/denied/library.yaml"}]),
        ("reviewer", lambda stored: "anyone"),
    ],
)
def test_an_audit_edited_after_the_review_is_refused(tmp_path, monkeypatch, field, edit):
    digest, out, _ = _attested(tmp_path, monkeypatch)
    stored = json.loads((out / attest.OUTPUT).read_text())
    (out / attest.OUTPUT).write_text(json.dumps(dict(stored, **{field: edit(stored)})))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and f": {field}: not what" in found["reason"]
    assert _gate(out)["status"] == "fail"


def test_a_trace_with_violations_cannot_be_recorded_as_clean(tmp_path, monkeypatch):
    denied = f'openat(AT_FDCWD, "{tmp_path}/denied/a.yaml", O_RDONLY) = 3'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[denied], code=1)
    stored = json.loads((out / attest.OUTPUT).read_text())
    assert stored["status"] == "violations" and attest.load(out, digest) == stored
    assert _gate(out)["status"] == "fail"
    clean = dict(stored, status="clean", violations=[], counts=dict(stored["counts"], violations=0))
    (out / attest.OUTPUT).write_text(json.dumps(clean))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "counts, status, violations: not" in found["reason"]


def test_the_declared_starting_directory_is_reviewed_with_the_trace(tmp_path, monkeypatch):
    _, out = _build(tmp_path, monkeypatch, pids=WORKERS)
    trace = _trace(out, extra=['open("a.yaml", O_RDONLY) = 3'])
    monkeypatch.chdir(tmp_path)
    assert attest.main([str(trace), "--job", str(out), "--initial-cwd", "."]) == 0
    stored = json.loads((out / attest.OUTPUT).read_text())
    digest = stored["freeze_digest"]
    monkeypatch.chdir(out)  # the record holds the absolute path
    assert stored["initial_cwd"] == str(tmp_path) and attest.load(out, digest) == stored
    # From the denied root the same open is a violation, so the clean record no longer holds.
    moved = dict(stored, initial_cwd=str(tmp_path / "denied"))
    (out / attest.OUTPUT).write_text(json.dumps(moved))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "counts, status, violations: not" in found["reason"]
    for start in (7, "."):
        (out / attest.OUTPUT).write_text(json.dumps(dict(stored, initial_cwd=start)))
        assert "malformed" in attest.load(out, digest)["reason"]


def test_a_copy_of_the_job_carries_its_audit_and_trace(tmp_path, monkeypatch):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored = json.loads((out / attest.OUTPUT).read_text())
    copy = tmp_path / "copy"
    shutil.copytree(out, copy)
    # The trace names the directory the job was built in, which the frozen record states.
    assert attest.load(copy, digest) == stored
    assert _gate(copy)["status"] == "pass"
    (copy / attest.OUTPUT).unlink()
    assert attest.main([str(trace), "--job", str(copy)]) == 0
    assert json.loads((copy / attest.OUTPUT).read_text()) == stored


def test_the_kept_trace_has_to_be_the_reviewed_one(tmp_path, monkeypatch):
    digest, out, _ = _attested(tmp_path, monkeypatch)
    kept = out / attest.TRACE
    other = _trace(out, extra=[f'openat(AT_FDCWD, "{tmp_path}/ok.py", O_RDONLY) = 3'])
    kept.write_bytes(gzip.compress(other.read_bytes()))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "trace_sha256" in found["reason"]
    kept.write_bytes(b"not gzip")
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "cannot be reviewed" in found["reason"]
    kept.unlink()
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "not kept" in found["reason"]
    assert _gate(out)["status"] == "unavailable"


# --- the trace reader ------------------------------------------------------------------------


def _open_through_a_link(tmp_path, result):
    """A review of one open of an allowed path whose descriptor is ``result``."""
    rules = guard.LibraryFree.recorded([str(tmp_path / "denied")], [])
    return guard.audit_trace([f'7 openat(AT_FDCWD, "/safe/a", O_RDONLY) = {result}\n'], rules)


def test_a_cut_off_descriptor_path_is_not_read_as_a_bare_descriptor(tmp_path):
    whole = _open_through_a_link(tmp_path, f"3<{tmp_path}/denied/file>")
    assert whole["status"] == "violations" and whole["violations"][0]["via"] == "/safe/a"
    for cut in (f"3<{tmp_path}/denied/file", f"3<{tmp_path}/den", "3<"):
        found = _open_through_a_link(tmp_path, cut)
        assert found["status"] == "inconclusive" and found["events"] == 0, cut
        assert "without a result" in found["unparsed"][0]["why"]
    assert _open_through_a_link(tmp_path, "3")["status"] == "clean"
    assert _open_through_a_link(tmp_path, "3 <0.000042>")["status"] == "clean"  # strace -T


def test_a_descriptor_path_with_an_unknown_escape_is_unparsed(tmp_path):
    found = _open_through_a_link(tmp_path, f"3<{tmp_path}/denied/\\q>")
    assert found["status"] == "inconclusive"
    assert found["unparsed"][0]["why"] == "openat: unknown escape in the fd path"


def test_attest_does_not_call_a_cut_off_descriptor_path_clean(tmp_path, monkeypatch):
    cut = f'openat(AT_FDCWD, "/safe/a", O_RDONLY) = 3<{tmp_path}/denied/library'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[cut], code=1)
    assert attest.load(out, digest)["status"] == "inconclusive"
    assert _gate(out)["status"] == "unavailable"


# --- the freeze ------------------------------------------------------------------------------


def _refused(tmp_path, monkeypatch, after, **install):
    job, out = _build(tmp_path, monkeypatch, after=after, **install)
    assert job["state"] == "failed" and job["result"]["freeze"]["status"] == "refused"
    assert not (out / "FROZEN").exists() and not (out / "libraries.sha256").exists()
    return job["result"]["verdict"]["reasons"][0]


def test_the_freeze_seals_what_the_workers_reported_writing(tmp_path, monkeypatch):
    job, out = _build(tmp_path, monkeypatch)
    written = job["result"]["written"]
    assert json.loads((out / "zero-shot-job.json").read_text())["written"] == written
    document = json.loads((out / "freeze.json").read_text())
    libraries = dict(
        reversed(line.split("  ")) for line in (out / "libraries.sha256").read_text().splitlines()
    )
    assert written == {**document["records"], **libraries}
    assert len(libraries) == len(fakes.LAYOUTS) and len(written) == 3 * len(fakes.LAYOUTS)


def test_the_freeze_refuses_a_library_and_its_record_edited_together(tmp_path, monkeypatch):
    def edit(out_dir, label, layout, record):
        if layout != "NT":
            return
        logic = Path(record["logic_file"])
        logic.write_text(logic.read_text() + "# same header and solutions, other bytes\n")
        validation = dict(record["validation"], sha256=freeze._sha(logic))
        stored = {name: value for name, value in record.items() if name != "written"}
        (logic.parent / "record_NT.json").write_text(
            json.dumps(dict(stored, validation=validation))
        )

    reason = _refused(tmp_path, monkeypatch, edit)
    assert reason == "freeze: a/gfx1201_NT.yaml: not the bytes its worker wrote"


@pytest.mark.parametrize("kind", ["audit", "failed-record", "added", "removed"])
def test_the_freeze_refuses_records_and_audits_that_changed(tmp_path, monkeypatch, kind):
    def edit(out_dir, label, layout, record):
        if layout != "TT":
            return
        audit = Path(record["library_free_audit"]["file"])
        failed = out_dir / "a" / "record_TN.json"
        if kind == "audit":  # still a clean audit, of another process
            audit.write_text(json.dumps(dict(json.loads(audit.read_text()), pid=1)))
        elif kind == "failed-record":
            failed.write_text(json.dumps(dict(json.loads(failed.read_text()), error=None)))
        elif kind == "added":
            (out_dir / "a" / "record_XX.json").write_text("{}")
        else:
            failed.unlink()

    # The TN library fails: it has a record and an audit, and no file for the freeze to check.
    failing = {("a", "TN"): {"outcome": "failed", "logic_file": None, "error": "refused"}}
    reason = _refused(tmp_path, monkeypatch, edit, overrides=failing)
    expected = {
        "audit": "audit/a_TT.json: not the bytes its worker wrote",
        "failed-record": "a/record_TN.json: not the bytes its worker wrote",
        "added": "a/record_XX.json: no worker of the job reported writing it",
        "removed": "a/record_TN.json: its worker reported writing it, but it is not in the job",
    }
    assert reason == f"freeze: {expected[kind]}"


def test_the_freeze_refuses_a_worker_that_reports_no_hashes(tmp_path, monkeypatch):
    def forget(out_dir, label, layout, record):
        if layout == "NN":
            del record["written"]

    reason = _refused(tmp_path, monkeypatch, forget)
    assert "a/" in reason and "no worker of the job reported writing it" in reason


def test_a_worker_returns_the_hash_of_each_file_as_it_wrote_it(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import synth

    def synthesize(arch, label, layout, directory, progress=None, **options):
        target = Path(directory) / f"{arch}_{layout}.yaml"
        sha256 = advisor_library.publish(target, b"Solutions: []\n")
        return {
            "type": label,
            "layout": layout,
            "outcome": "accepted",
            "logic_file": str(target),
            "validation": {"status": "accepted", "sha256": sha256},
        }

    monkeypatch.setattr(synth, "synthesize", synthesize)
    out = tmp_path / "job"
    record = driver._worker(ARCH, "f8->b8/f32", "NN", str(out), [], {})
    names = ["audit/f8_b8_f32_NN.json", "f8_b8_f32/gfx1201_NN.yaml", "f8_b8_f32/record_NN.json"]
    assert sorted(record["written"]) == names
    assert record["written"] == {name: freeze._sha(out / name) for name in names}
    assert "written" not in json.loads((out / names[2]).read_text())
    # A library that was not published has no logic file to report.
    monkeypatch.setattr(synth, "synthesize", lambda *_, **__: {"outcome": "failed"})
    record = driver._worker(ARCH, "a", "TT", str(out), [], {})
    assert sorted(record["written"]) == ["a/record_TT.json", "audit/a_TT.json"]
