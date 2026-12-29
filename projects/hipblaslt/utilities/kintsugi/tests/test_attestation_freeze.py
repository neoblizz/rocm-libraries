# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A stored external audit is reviewed again when it is loaded, and the freeze seals only the
bytes its workers and the build reported writing; CPU fakes only."""

import gzip
import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from kintsugi.advisor import library as advisor_library
from kintsugi.advisor.zeroshot import attest, driver, freeze, guard, promotion, provenance

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
ALL = {"description": f"an Origami library of every data type for {ARCH}", "wait_seconds": 60}
SERVER_PID = os.getpid()
WORKERS = {("a", layout): 4000 + index for index, layout in enumerate(fakes.LAYOUTS)}
TRACER = {"status": "ok", "traced": True, "pid": 99, "comm": "strace"}
FAILING = {("a", "TN"): {"outcome": "failed", "logic_file": None, "error": "refused"}}


def _build(tmp_path, monkeypatch, traced=True, after=None, cwd=None, **install):
    """A job built through the MCP under a session guard. ``after(out_dir, label, layout,
    record)`` runs once a worker has returned, while the others would still be running;
    ``cwd`` is the starting directory the session records (the fakes record none)."""
    status = TRACER if traced else dict(TRACER, traced=False, pid=None)
    monkeypatch.setattr(attest, "tracer", lambda _path=None: status)
    fakes.install(monkeypatch, **install)
    if cwd is not None:
        monkeypatch.setattr(
            provenance,
            "collect",
            lambda arch, search=None, **_: dict(fakes.complete_provenance(arch, search), cwd=cwd),
        )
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


def _trace(out, extra=(), drop=(), wrapper=()):
    """An strace -f log of the fake job: each worker created by the server, writing its record
    and exiting; the server writing the job record. ``drop`` omits the workers of these
    layouts; ``wrapper`` are the calls of a process that starts the server."""
    flags = "O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0666"
    lines = [f"7 {line}" for line in wrapper]
    if wrapper:
        lines.append(f"7 clone(child_stack=NULL, flags=SIGCHLD) = {SERVER_PID}")
    lines.append(f'{SERVER_PID} execve("/usr/bin/python3", ["python3"], 0x7ffc /* 9 vars */) = 0')
    for (label, layout), pid in WORKERS.items():
        if layout in drop:
            continue
        record = f"{out}/{driver.slug(label)}/record_{layout}.json"
        lines.append(f"{SERVER_PID} clone(child_stack=NULL, flags=SIGCHLD) = {pid}")
        lines.append(f'{pid} openat(AT_FDCWD, "{record}", {flags}) = 5')
        lines.append(f"{pid} +++ exited with 0 +++")
    lines += [f"{SERVER_PID} {line}" for line in extra]
    lines.append(f'{SERVER_PID} openat(AT_FDCWD, "{out}/zero-shot-job.json", {flags}) = 5')
    target = out.parent / "trace.txt"
    target.write_text("".join(line + "\n" for line in lines))
    return target


def _attested(tmp_path, monkeypatch, extra=(), code=0, **build):
    job, out = _build(tmp_path, monkeypatch, pids=WORKERS, **build)
    trace = _trace(out, extra)
    assert attest.main([str(trace), "--job", str(out)]) == code
    return job["result"]["freeze"]["digest"], out, trace


def _stored(out):
    return json.loads((out / attest.OUTPUT).read_text())


def _store(out, document):
    (out / attest.OUTPUT).write_text(json.dumps(document))


def _gate(out):
    return promotion.check(out)["gates"]["attestation"]


def _traced_on_disk(job_path):
    """Edit the saved job record so that it says its session ran under a tracer."""
    document = json.loads(job_path.read_text())
    document["library_free"]["session"]["tracer"] = TRACER
    job_path.chmod(0o644)
    job_path.write_text(json.dumps(document))


# --- the external audit ----------------------------------------------------------------------


def test_attest_keeps_the_trace_and_load_reviews_it_again(tmp_path, monkeypatch):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored = _stored(out)
    assert gzip.decompress((out / attest.TRACE).read_bytes()) == trace.read_bytes()
    assert stored["trace_sha256"] == hashlib.sha256(trace.read_bytes()).hexdigest()
    assert attest.load(out, digest) == stored and stored["status"] == "clean"
    assert _gate(out) == {"status": "pass", "detail": "clean"}
    # The kept copy, or any gzip trace, can be attested again and gives the same record.
    trace.unlink()
    assert attest.main([str(out / attest.TRACE), "--job", str(out)]) == 0
    assert _stored(out) == stored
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
    _store(out, forged)
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "not kept" in found["reason"]
    assert _gate(out)["status"] == "unavailable"
    # With its trace beside it, the frozen job still says its session was not traced.
    data = _trace(out).read_bytes()
    (out / attest.TRACE).write_bytes(gzip.compress(data))
    _store(out, dict(forged, trace_sha256=hashlib.sha256(data).hexdigest()))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "did not run under a tracer" in found["reason"]
    assert _gate(out)["status"] == "fail"


@pytest.mark.parametrize(
    "field, edit",
    [
        ("binding", lambda stored: dict(stored["binding"], server_pid=-1)),
        ("binding", lambda stored: dict(stored["binding"], tracer=dict(TRACER, pid=1))),
        ("binding", lambda stored: dict(stored["binding"], tracer=dict(TRACER, traced=1))),
        ("binding", lambda stored: dict(stored["binding"], workers=0)),
        ("binding", lambda stored: dict(stored["binding"], processes=99)),
        ("deny_roots", lambda stored: stored["deny_roots"][:-1] + ["/elsewhere"]),
        ("lines", lambda stored: stored["lines"] + 1),
        ("events", lambda stored: 1),
        ("violations", lambda stored: [{"call": "openat", "path": "/denied/library.yaml"}]),
        ("initial_cwd", lambda stored: "/elsewhere"),
        ("reviewer", lambda stored: None),
        ("reviewer", lambda stored: "anyone"),
    ],
)
def test_an_audit_edited_after_the_review_is_refused(tmp_path, monkeypatch, field, edit):
    digest, out, _ = _attested(tmp_path, monkeypatch)
    stored = _stored(out)
    _store(out, dict(stored, **{field: edit(stored)}))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and f": {field}: not what" in found["reason"]
    assert _gate(out)["status"] == "fail"


def test_an_audit_that_names_another_trace_digest_is_refused(tmp_path, monkeypatch):
    # the kept trace is untouched: only the digest the record names is edited
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored = _stored(out)
    _store(out, dict(stored, trace_sha256="0" * 64))
    assert gzip.decompress((out / attest.TRACE).read_bytes()) == trace.read_bytes()
    found = attest.load(out, digest)
    assert found["status"] == "refused"
    assert found["reason"].endswith("the kept trace is not the one the record names")
    assert _gate(out)["status"] == "fail"


def test_an_audit_that_can_be_read_two_ways_is_not_loaded(tmp_path, monkeypatch):
    digest, out, _ = _attested(tmp_path, monkeypatch)
    text = (out / attest.OUTPUT).read_text()
    listed = '{"violations": [{"call": "openat", "path": "/denied/library.yaml"}],'
    (out / attest.OUTPUT).write_text(listed + text.lstrip()[1:])
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "duplicate JSON field" in found["reason"]
    _store(out, dict(json.loads(text), binding=[1]))
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "not bound" in found["reason"]
    assert _gate(out)["status"] == "unavailable"


def test_a_trace_with_violations_cannot_be_recorded_as_clean(tmp_path, monkeypatch):
    denied = f'openat(AT_FDCWD, "{tmp_path}/denied/a.yaml", O_RDONLY) = 3'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[denied], code=1)
    stored = _stored(out)
    assert stored["status"] == "violations" and attest.load(out, digest) == stored
    assert _gate(out)["status"] == "fail"
    _store(
        out,
        dict(stored, status="clean", violations=[], counts=dict(stored["counts"], violations=0)),
    )
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "counts, status, violations: not" in found["reason"]


def test_the_starting_directory_comes_from_the_frozen_job(tmp_path, monkeypatch):
    start = tmp_path / "denied"
    relative = 'open("a.yaml", O_RDONLY) = 3'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[relative], code=1, cwd=str(start))
    stored = _stored(out)
    assert stored["status"] == "violations" and stored["initial_cwd"] == str(start)
    assert stored["violations"][0]["path"] == str(start / "a.yaml")
    # Read from the parent directory the same trace would be clean: the record cannot say so.
    counts = dict(stored["counts"], violations=0)
    _store(
        out, dict(stored, initial_cwd=str(tmp_path), status="clean", violations=[], counts=counts)
    )
    found = attest.load(out, digest)
    assert found["status"] == "refused"
    assert "counts, initial_cwd, status, violations: not" in found["reason"]
    assert _gate(out)["status"] == "fail"
    for start in (7, "."):
        _store(out, dict(stored, initial_cwd=start))
        assert "malformed" in attest.load(out, digest)["reason"]


def test_a_clean_audit_with_a_relative_open_loads_from_any_directory(tmp_path, monkeypatch):
    relative = 'open("a.yaml", O_RDONLY) = 3'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[relative], cwd=str(tmp_path))
    stored = _stored(out)
    assert stored["status"] == "clean"
    monkeypatch.chdir(out)  # the record holds the absolute path
    assert stored["initial_cwd"] == str(tmp_path) and attest.load(out, digest) == stored
    assert _gate(out) == {"status": "pass", "detail": "clean"}
    # The directory alone, edited: not the one the frozen job records.
    _store(out, dict(stored, initial_cwd=str(tmp_path / "denied")))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and ": initial_cwd: not what" in found["reason"]
    assert _gate(out)["status"] == "fail"


def test_a_job_without_a_starting_directory_leaves_relative_paths_unresolved(tmp_path, monkeypatch):
    relative = 'open("a.yaml", O_RDONLY) = 3'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[relative], code=1)
    stored = _stored(out)
    assert stored["status"] == "inconclusive" and stored["initial_cwd"] is None
    assert stored["unresolved"][0]["path"] == "a.yaml"
    counts = dict(stored["counts"], unresolved=0)
    _store(
        out, dict(stored, initial_cwd=str(tmp_path), status="clean", unresolved=[], counts=counts)
    )
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "initial_cwd" in found["reason"]


def test_the_starting_directory_is_the_servers_not_a_wrappers(tmp_path, monkeypatch):
    _, out = _build(tmp_path, monkeypatch, pids=WORKERS, cwd=str(tmp_path))
    shell = ['execve("/bin/sh", ["sh"], 0x7ffc /* 9 vars */) = 0', 'open("b.yaml", O_RDONLY) = 3']
    assert attest.main([str(_trace(out, wrapper=shell)), "--job", str(out)]) == 1
    stored = _stored(out)
    assert stored["status"] == "inconclusive" and stored["initial_cwd"] is None
    assert [item["path"] for item in stored["unresolved"]] == ["b.yaml"]
    assert attest.main([str(_trace(out)), "--job", str(out)]) == 0
    assert _stored(out)["initial_cwd"] == str(tmp_path)


def test_the_session_records_where_it_started(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert Path(provenance.base()["cwd"]).samefile(tmp_path)


def test_a_copy_of_the_job_carries_its_audit_and_trace(tmp_path, monkeypatch):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored = _stored(out)
    copy = tmp_path / "copy"
    shutil.copytree(out, copy)
    # The trace names the directory the job was built in, which the frozen record states.
    assert attest.load(copy, digest) == stored
    assert _gate(copy)["status"] == "pass"
    (copy / attest.OUTPUT).unlink()
    assert attest.main([str(trace), "--job", str(copy)]) == 0
    assert _stored(copy) == stored


def test_the_kept_trace_has_to_be_the_reviewed_one(tmp_path, monkeypatch):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    stored, kept = _stored(out), out / attest.TRACE
    other = _trace(out, extra=[f'openat(AT_FDCWD, "{tmp_path}/ok.py", O_RDONLY) = 3'])
    kept.write_bytes(gzip.compress(other.read_bytes()))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "not the one the record names" in found["reason"]
    # A trace whose process ancestry loops, named by the record: refused, not a crash.
    looped = _trace(out).read_bytes() + b"778 clone() = 779\n779 clone() = 778\n"
    kept.write_bytes(gzip.compress(looped))
    _store(out, dict(stored, trace_sha256=hashlib.sha256(looped).hexdigest()))
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "binding, events, lines: not" in found["reason"]
    kept.write_bytes(b"not gzip")
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "cannot be reviewed" in found["reason"]
    kept.unlink()
    found = attest.load(out, digest)
    assert found["status"] == "unavailable" and "not kept" in found["reason"]
    assert _gate(out)["status"] == "unavailable"


def test_a_trace_over_the_size_limit_is_refused_before_it_is_parsed(tmp_path, monkeypatch, capsys):
    digest, out, trace = _attested(tmp_path, monkeypatch)
    monkeypatch.setattr(attest, "MAX_TRACE", 64)
    found = attest.load(out, digest)
    assert found["status"] == "refused" and "more than 64 bytes" in found["reason"]
    assert attest.main([str(trace), "--job", str(out)]) == 2
    assert "more than 64 bytes" in capsys.readouterr().err


def test_attest_writes_new_files_and_never_through_a_link(tmp_path, monkeypatch, capsys):
    _, out = _build(tmp_path, monkeypatch, pids=WORKERS)
    trace, scratch, directory = _trace(out), tmp_path / "scratch", out / "evaluation"
    scratch.write_text("keep")
    directory.mkdir()
    for name in (attest.OUTPUT, attest.TRACE):
        (out / name).symlink_to(scratch)
    assert attest.main([str(trace), "--job", str(out)]) == 0
    assert scratch.read_text() == "keep"
    assert not any(path.is_symlink() for path in directory.iterdir())
    assert sorted(path.name for path in directory.iterdir()) == [
        "external-audit.json",
        "external-audit.trace.gz",
    ]
    shutil.rmtree(directory)
    outside = tmp_path / "outside"
    outside.mkdir()
    directory.symlink_to(outside)
    assert attest.main([str(trace), "--job", str(out)]) == 2
    assert "is a link" in capsys.readouterr().err and not list(outside.iterdir())


def test_a_failed_worker_is_bound_to_the_trace_too(tmp_path, monkeypatch, capsys):
    _, out = _build(tmp_path, monkeypatch, pids=WORKERS, overrides=FAILING)
    assert attest.main([str(_trace(out, drop=("TN",))), "--job", str(out)]) == 2
    assert "the worker of a TN (pid 4002) is not in the trace" in capsys.readouterr().err
    assert attest.main([str(_trace(out)), "--job", str(out)]) == 0
    assert _stored(out)["binding"]["workers"] == len(fakes.LAYOUTS)


def test_the_review_reads_the_job_the_freeze_check_hashed(tmp_path, monkeypatch, capsys):
    _, out = _build(tmp_path, monkeypatch, traced=False, pids=WORKERS)
    trace, check = _trace(out), freeze.verified

    def edited_after_the_check(out_dir):
        found = check(out_dir)
        _traced_on_disk(Path(out_dir) / freeze.JOB)
        return found

    monkeypatch.setattr(freeze, "verified", edited_after_the_check)
    assert attest.main([str(trace), "--job", str(out)]) == 2
    assert "did not run under a tracer" in capsys.readouterr().err


# --- the trace reader ------------------------------------------------------------------------


def _audit(tmp_path, line):
    rules = guard.LibraryFree.recorded([str(tmp_path / "denied")], [])
    return guard.audit_trace([line + "\n"], rules)


def _open_through_a_link(tmp_path, result):
    """A review of one open of an allowed path whose descriptor is ``result``."""
    return _audit(tmp_path, f'7 openat(AT_FDCWD, "/safe/a", O_RDONLY) = {result}')


def test_a_cut_off_descriptor_path_is_not_read_as_a_bare_descriptor(tmp_path):
    whole = _open_through_a_link(tmp_path, f"3<{tmp_path}/denied/file>")
    assert whole["status"] == "violations" and whole["violations"][0]["via"] == "/safe/a"
    denied = f"3<{tmp_path}/denied/file"
    for cut in (denied, f"3<{tmp_path}/den", "3<", f"{denied}) = 7", f"{denied} = 7"):
        found = _open_through_a_link(tmp_path, cut)
        assert found["status"] == "inconclusive" and found["events"] == 0, cut
        assert "without a result" in found["unparsed"][0]["why"]
    assert _open_through_a_link(tmp_path, "3")["status"] == "clean"
    assert _open_through_a_link(tmp_path, "3 <0.000042>")["status"] == "clean"  # strace -T


def test_a_result_is_the_one_after_the_calls_own_arguments(tmp_path):
    # Two processes' lines run together: the first call never closes, and the result at the
    # end of the line belongs to the second.
    glued = (
        f'7 newfstatat(AT_FDCWD</work>, "/etc", {{8 openat(AT_FDCWD</work>, '
        f'"{tmp_path}/denied/a.yaml", O_RDONLY) = 3'
    )
    found = _audit(tmp_path, glued)
    assert found["status"] == "inconclusive" and found["events"] == 0
    for line, value in (
        ('7 open("/safe/x) = 5", O_RDONLY) = 3', 3),
        ('7 openat(9</safe/a(b>, "x", O_RDONLY) = 4', 4),
        ('7 newfstatat(AT_FDCWD, "/safe/a", {st_rdev=makedev(0x88, 0x1), ...}, 0) = 0', 0),
        ("7 clone(child_stack=NULL, flags=SIGCHLD) = 0x10", 16),
    ):
        events = guard._trace_events([line + "\n"])[1]
        assert events[0][4][0] == value and _audit(tmp_path, line)["status"] == "clean", line


def test_a_descriptor_path_with_an_unknown_escape_is_unparsed(tmp_path):
    found = _open_through_a_link(tmp_path, f"3<{tmp_path}/denied/\\q>")
    assert found["status"] == "inconclusive"
    assert found["unparsed"][0]["why"] == "openat: unknown escape in the fd path"


def test_an_ancestry_that_loops_is_not_followed_forever():
    lines = ["778 clone() = 779\n", "779 clone() = 778\n", '779 open("a", O_RDONLY) = 3\n']
    found = guard.audit_trace(lines, initial_cwd="/work")
    assert found["processes"][778]["parent"] == 779 and found["processes"][779]["parent"] == 778
    assert found["status"] == "inconclusive" and found["unresolved"][0]["path"] == "a"


def test_attest_does_not_call_a_cut_off_descriptor_path_clean(tmp_path, monkeypatch):
    cut = f'openat(AT_FDCWD, "/safe/a", O_RDONLY) = 3<{tmp_path}/denied/library) = 7'
    digest, out, _ = _attested(tmp_path, monkeypatch, extra=[cut], code=1)
    assert attest.load(out, digest)["status"] == "inconclusive"
    assert _gate(out)["status"] == "unavailable"


# --- the freeze ------------------------------------------------------------------------------


def _refused(tmp_path, monkeypatch, after=None, **install):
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
    for item in document["published"]:
        assert item["record_sha256"] == written[item["record"]]
        assert item["audit_sha256"] == written[item["audit"]]
    assert document["job_record"]["sha256"] == freeze._sha(out / "zero-shot-job.json")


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


@pytest.mark.parametrize("rehash", [False, True])
def test_the_freeze_lists_the_solutions_of_the_bytes_it_seals(tmp_path, monkeypatch, rehash):
    """Other solution UIDs in the file and the record only while the freeze parses them."""
    original, parse = {}, freeze._solutions_in

    def swap(out_dir, label, layout, record):
        if layout != "NT":
            return
        logic = Path(record["logic_file"])
        for path in (logic, logic.parent / "record_NT.json"):
            original[path] = path.read_bytes()
            path.write_bytes(original[path].replace(b"0uaNT0", b"wrong0"))
        if rehash:
            path = logic.parent / "record_NT.json"
            stored = json.loads(path.read_text())
            stored["validation"]["sha256"] = freeze._sha(logic)
            path.write_text(json.dumps(stored))

    def parsed_then_restored(data):
        found = parse(data)
        if "wrong0" in found:
            for path, content in original.items():
                path.write_bytes(content)
        return found

    monkeypatch.setattr(freeze, "_solutions_in", parsed_then_restored)
    reason = _refused(tmp_path, monkeypatch, swap)
    assert original and reason == (
        "freeze: a/gfx1201_NT.yaml: not the bytes its worker wrote"
        if rehash
        else "freeze: a NT: the file's bytes are not the ones the worker validated and published"
    )


@pytest.mark.parametrize("kind", ["audit", "failed-record", "added", "linked", "removed"])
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
        elif kind == "linked":
            (out_dir / "a" / "record_XX.json").symlink_to("record_TT.json")
        else:
            failed.unlink()

    # The TN library fails: it has a record and an audit, and no file for the freeze to check.
    reason = _refused(tmp_path, monkeypatch, edit, overrides=FAILING)
    expected = {
        "audit": "audit/a_TT.json: not the bytes its worker wrote",
        "failed-record": "a/record_TN.json: not the bytes its worker wrote",
        "added": "a/record_XX.json: no worker of the job reported writing it",
        "linked": "a/record_XX.json: a symbolic link, not a file a worker wrote",
        "removed": "a/record_TN.json: its worker reported writing it, but it is not in the job",
    }
    assert reason == f"freeze: {expected[kind]}"


def test_a_record_linked_into_a_frozen_job_fails_verification(tmp_path, monkeypatch):
    _, out = _build(tmp_path, monkeypatch)
    (out / "a").chmod(0o755)
    (out / "a" / "record_XX.json").symlink_to("record_TT.json")
    found = freeze.verify(out)
    assert found["status"] == "mismatch" and "a/record_XX.json: a symbolic link" in found["detail"]


def test_the_freeze_refuses_a_worker_that_reports_no_hashes(tmp_path, monkeypatch):
    def forget(out_dir, label, layout, record):
        if layout == "NN":
            del record["written"]

    reason = _refused(tmp_path, monkeypatch, forget)
    assert "a/" in reason and "no worker of the job reported writing it" in reason


@pytest.mark.parametrize("step", ["_record_names", "_read_only"])
def test_the_freeze_seals_the_job_record_the_build_wrote(tmp_path, monkeypatch, capsys, step):
    """The saved job record edited while the freeze runs: before its check, or after it."""
    plain, edited = getattr(freeze, step), []

    def edit_once(path):
        if not edited:
            edited.append(path if step == "_record_names" else path.parent)
            _traced_on_disk(edited[0] / freeze.JOB)
        return plain(path)

    monkeypatch.setattr(freeze, step, edit_once)
    job, out = _build(tmp_path, monkeypatch, traced=False, pids=WORKERS)
    assert edited == [out] and job["state"] == "failed"
    assert job["result"]["verdict"]["reasons"] == [
        (
            "freeze: zero-shot-job.json is not the record the build wrote"
            if step == "_record_names"
            else "freeze: zero-shot-job.json: content changed"
        )
    ]
    assert attest.main([str(_trace(out)), "--job", str(out)]) == 2
    assert "the job's freeze is" in capsys.readouterr().err


def test_freeze_needs_the_digest_of_the_job_record(tmp_path, monkeypatch):
    seal = freeze.freeze
    monkeypatch.setattr(
        freeze, "freeze", lambda out_dir, result, job_sha256=None: seal(out_dir, result)
    )
    assert "is not the record the build wrote" in _refused(tmp_path, monkeypatch)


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
