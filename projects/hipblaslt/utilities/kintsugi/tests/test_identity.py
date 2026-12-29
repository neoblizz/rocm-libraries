# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Two zero-shot jobs are the same build exactly when their canonical views agree.

The jobs are real ones of ``parallel_harness``: spawned processes run its stub synthesis, with
no generator, scorer or GPU. A changed job is a copy of one, edited and frozen again by
``freeze.freeze`` (``_edited``), so every job the tool reads has a freeze that verifies and
nothing in the tool is bypassed. No test depends on timing.
"""

import hashlib
import json
import re
import shutil
import stat
from pathlib import Path

import pytest

from kintsugi.advisor.zeroshot import driver, freeze, identity, synth

from . import helper_cases
from . import parallel_harness as harness

LABELS = ("b", harness.REFUSE_ALL)  # 8 libraries; every "refused" one fails; none waits
JOB, FROZEN = identity.JOB, identity.FROZEN
FIRST, SECOND = "b/record_NN.json", "b/record_NT.json"
FAILED = f"{harness.REFUSE_ALL}/record_NN.json"
HELPER_KEYS = ("helpers", "helpers_expected", "helpers_failed")
HOWS = {
    identity.MASKED,
    identity.DROPPED,
    identity.ORDINAL,
    identity.TIMELESS,
    identity.UNBESIDE,
    identity.BESIDE,
    identity.LISTED,
    identity.UNHELPED,
    identity.ROOTED,
}
SHIPPED = "/opt/shipped/Logic"  # a root a session denies wherever its job is
_BUILT = {}


def helped_synthesize(*arguments, helpers=None, **options):
    """The harness's stub synthesis for a worker that was given a ``HelperPool``: its helpers
    start, compute once under the library's guard and leave their audits."""
    if helpers is not None:
        helpers.install("echo", helper_cases.echo, 2)
        assert [value for value, _ in helpers.map("echo", [1, 2, 3])] == [2, 4, 6]
    return harness.synthesize(*arguments, **options)


def helped_worker(arch, label, layout, out_dir, deny, options):
    """``driver._worker`` with ``helped_synthesize``, in the process that runs it."""
    synth.synthesize = helped_synthesize
    return harness.REAL_WORKER(arch, label, layout, out_dir, deny, options)


@pytest.fixture
def built(tmp_path_factory, monkeypatch):
    """``built(workers, stub_helpers=0, pool=0)``: the job of the one request, built once per
    combination and only read afterwards. ``stub_helpers`` derive beside the stub synthesis;
    ``pool`` is the driver's helper count, whose helpers are in the library's audit."""

    def job(workers, stub_helpers=0, pool=0):
        key = (workers, stub_helpers, pool)
        if key not in _BUILT:
            harness.install(monkeypatch, LABELS)
            harness.steer(monkeypatch, stub_helpers)
            directory = tmp_path_factory.mktemp("identity") / "job"
            if pool:
                monkeypatch.setattr(driver, "_worker", helped_worker)
                result = driver.build_all(
                    harness.ARCH,
                    directory,
                    workers=workers,
                    helpers=pool,
                    progress=lambda message: None,
                    attestation=lambda: {"status": "guarded", "violations": 0},
                )
            else:
                result = harness.build(directory, workers)
            assert freeze.verify(result["out_dir"])["status"] == "verified"
            outcomes = [row["outcome"] for row in result["libraries"]]
            assert outcomes == ["accepted"] * 4 + ["failed"] * 4
            _BUILT[key] = Path(result["out_dir"])
        return _BUILT[key]

    return job


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _rewrite(path, change):
    """Apply ``change`` to the JSON document in ``path``."""
    document = json.loads(path.read_text())
    change(document)
    path.write_text(json.dumps(document, indent=1) + "\n")


def _edited(job, target, edit=None):
    """A copy of the frozen ``job`` at ``target`` as a build there would have left it, changed
    by ``edit(root, job record)`` and frozen again by ``freeze.freeze``.

    The copy's records name the copy, and the hashes a worker and the build state (a logic
    file's in its record, every written file's in the job record) follow the edit. The tool
    then reads a freeze that verifies: no check of it is bypassed.
    """
    root = Path(target).resolve()
    shutil.copytree(job, root, symlinks=True)
    for path in [root, *root.rglob("*")]:
        path.chmod(path.stat().st_mode | stat.S_IWUSR)
    for path in root.rglob("*.json"):
        path.write_text(path.read_text().replace(str(job), str(root)))
    for name in (freeze.MARK, freeze.RECORD, freeze.LIST):
        (root / name).unlink()
    record = json.loads((root / JOB).read_text())
    if edit is not None:
        edit(root, record)
    for path in sorted(root.glob("*/record_*.json")):
        library = json.loads(path.read_text())
        if library.get("logic_file"):
            library["validation"]["sha256"] = _sha(library["logic_file"])
            path.write_text(json.dumps(library, indent=1) + "\n")
    record["written"] = {name: _sha(root / name) for name in record["written"]}
    data = (json.dumps(record, indent=1) + "\n").encode()
    (root / JOB).write_bytes(data)
    freeze.freeze(root, record, hashlib.sha256(data).hexdigest())
    assert freeze.verify(root)["status"] == "verified"
    return root


def _logic(root, layout="NT"):
    """The logic file of the accepted type's library of ``layout``."""
    (path,) = root.glob(f"b/*_{layout}.yaml")
    return path


def _places(result):
    return [(item["file"], item.get("library"), item["path"]) for item in result["differences"]]


# --- the same build ----------------------------------------------------------------------------


def test_builds_with_other_worker_and_helper_counts_are_identical(built):
    reference = built(1)
    digest = identity.digest(identity.view(reference))
    for other in (built(3), built(3, stub_helpers=2), built(3, pool=2)):
        result = identity.compare(reference, other)
        assert result["differences"] == [] and result["difference_count"] == 0
        assert result["identical"] is True and result["digests"] == [digest, digest]
        assert result["verdicts"] == ["incomplete", "incomplete"]  # the all-refused type
        assert result["time_limited"] == [] and result["normalized"] == identity.normalized()
        # No two builds give the same bytes.
        assert (reference / FIRST).read_bytes() != (other / FIRST).read_bytes()
        assert _logic(reference).read_bytes() != _logic(other).read_bytes()
    # The helper rows that were normalized were there, each checked against its audit.
    helped = built(3, pool=2)
    audit = json.loads((helped / FIRST).read_text())["library_free_audit"]
    assert len(audit["helpers"]) == audit["helpers_expected"] == 2
    assert (helped / "audit" / "b_NN.helper-2.json").is_file()
    seen = identity.view(helped)[FIRST]["library_free_audit"]
    assert not set(seen) & set(HELPER_KEYS) and seen["library_free"] is True


def test_a_moved_copied_or_linked_job_is_the_same_build(built, tmp_path):
    job = built(3, pool=2)
    digest = identity.digest(identity.view(job))
    shutil.copytree(job, tmp_path / "copy", symlinks=True)
    (tmp_path / "link").symlink_to(job, target_is_directory=True)
    for other in (tmp_path / "copy", tmp_path / "link", _edited(job, tmp_path / "again")):
        assert identity.digest(identity.view(other)) == digest
        assert identity.compare(job, other)["identical"] is True


def test_a_view_keeps_counters_stages_and_provenance_and_orders_the_solution_uids(built):
    job = built(1)
    found = identity.view(job)
    raw, record = json.loads((job / FIRST).read_text()), found[FIRST]
    stages = record["timing"]["stages"]
    assert [stage["stage"] for stage in stages] == [s["stage"] for s in raw["timing"]["stages"]]
    counted = [stage.get("derivations") for stage in stages]
    assert counted == [stage.get("derivations") for stage in raw["timing"]["stages"]]
    total = record["timing"]["total"]["derivations"]
    assert total == raw["timing"]["total"]["derivations"] == raw["generator_derivations"] > 0
    assert all(stage["wall_s"] == identity.RUN for stage in stages)
    assert all(stage["native_processes_started"] is None for stage in stages)
    for name in ("seed_legal", "seed_refused", "search", "targets", "refusals_top"):
        assert record[name] == raw[name]
    job_record = json.loads((job / JOB).read_text())
    assert found[JOB]["provenance"] == job_record["provenance"]
    assert found[JOB]["options"] == job_record["options"] and found[JOB]["out_dir"] == "<job>"
    # Each UID is its order of first appearance, library after library in planned order,
    # in the logic file, the record and the freeze alike.
    uids = [kernel["solution_uid"] for kernel in record["kernels"]]
    assert uids == [f"uid {index}" for index in range(4)]
    logic = found[_logic(job, "NN").relative_to(job).as_posix()]
    assert [solution["SolutionUID"] for solution in logic["Solutions"]] == uids
    assert [solution["a"] for solution in logic["Solutions"]] == [
        kernel["genome"]["a"] for kernel in raw["kernels"]
    ]
    assert found[FROZEN]["published"][0]["solution_uids"] == uids
    assert found[SECOND]["kernels"][0]["solution_uid"] == "uid 4"
    assert "kernels" not in found[FAILED] and found[FAILED]["outcome"] == "failed"
    # Nothing of the audits, and no hash of a file that holds UIDs or times.
    assert not [name for name in found if name.startswith("audit/")]
    assert found[JOB]["written"] == found[FROZEN]["records"] == identity.RUN
    assert found[JOB]["library_free"]["worker_audits"] == 8


# --- another build -----------------------------------------------------------------------------


def _kernel_parameter(root, job):
    path = _logic(root)
    text = re.sub(r"a: (\d+)", lambda found: f"a: {int(found[1]) + 1}", path.read_text(), count=1)
    path.write_text(text)


def _row(root, job):
    job["libraries"][1]["heldout_worst_regret"] = 0.25


def _derivation_counter(root, job):
    def count(record):
        record["timing"]["total"]["derivations"] += 1

    _rewrite(root / SECOND, count)


def _genome(root, job):
    def change(record):
        record["kernels"][2]["genome"]["b"] += 1

    _rewrite(root / SECOND, change)


def _source_hash(root, job):
    job["provenance"]["sources"]["sha256"] = "0" * 64


@pytest.mark.parametrize(
    "edit, places",
    [
        (_kernel_parameter, [("b/{arch}_Stub_b_NT.yaml", "b NT", "Solutions[0].a")]),
        (_row, [(JOB, "b NT", "libraries[1].heldout_worst_regret")]),
        (_derivation_counter, [(SECOND, "b NT", "timing.total.derivations")]),
        (_genome, [(SECOND, "b NT", "kernels[2].genome.b")]),
        (
            _source_hash,
            [(FROZEN, None, "provenance.sources.sha256"), (JOB, None, "provenance.sources.sha256")],
        ),
    ],
    ids=["kernel parameter", "job row", "derivation counter", "record field", "provenance"],
)
def test_a_changed_job_is_different_and_the_difference_names_library_and_path(
    built, tmp_path, edit, places
):
    reference = built(1)
    changed = _edited(reference, tmp_path / "changed", edit)
    result = identity.compare(reference, changed)
    assert result["identical"] is False and result["digests"][0] != result["digests"][1]
    wanted = [(name.format(arch=harness.ARCH), library, path) for name, library, path in places]
    assert _places(result) == wanted and result["difference_count"] == len(wanted)
    assert all(item["a"] != item["b"] for item in result["differences"])
    assert identity.compare(changed, reference)["digests"] == result["digests"][::-1]


def test_swapped_solution_uids_differ_and_consistently_renamed_ones_do_not(built, tmp_path):
    reference = built(1)

    def swap(root, job):
        path = _logic(root, "NN")
        first, second = freeze._solution_uids(path)[:2]
        text = path.read_text().replace(first, "\0").replace(second, first).replace("\0", second)
        path.write_text(text)

    swapped = _edited(reference, tmp_path / "swapped", swap)
    result = identity.compare(reference, swapped)
    # The file's rows read as before; the record's kernels now name other rows of it.
    assert result["identical"] is False and sorted(_places(result)) == [
        (FIRST, "b NN", "kernels[0].solution_uid"),
        (FIRST, "b NN", "kernels[1].solution_uid"),
        (FROZEN, "b NN", "published[0].solution_uids[0]"),
        (FROZEN, "b NN", "published[0].solution_uids[1]"),
    ]
    assert identity.compare(reference, swapped, limit=1)["difference_count"] == 4
    assert len(identity.compare(reference, swapped, limit=1)["differences"]) == 1

    def rename(root, job):
        files = sorted(root.glob("b/*.yaml"))
        uids = [uid for path in files for uid in freeze._solution_uids(path)]
        assert len(set(uids)) == 16
        for path in [*files, *root.glob("b/record_*.json")]:
            text = path.read_text()
            for index, uid in enumerate(uids):
                text = text.replace(uid, f"renamed-{len(uids) - index:03d}")
            path.write_text(text)

    renamed = _edited(reference, tmp_path / "renamed", rename)
    assert freeze._solution_uids(_logic(renamed, "NN"))[0] == "renamed-016"
    result = identity.compare(reference, renamed)
    assert result["identical"] is True and result["differences"] == []


def test_a_time_limited_minimum_cover_is_compared_and_reported(built, tmp_path):
    reference = built(1)

    def limited(gap):
        def edit(root, job):
            cover = {
                "floor": 0.95,
                "sizes": 800,
                "integer_kernels": 9,
                "integer_status": "time limit (Time limit reached)",
                "integer_bound": 9.0 - gap,
                "integer_gap": gap,
            }
            _rewrite(root / SECOND, lambda record: record.update(minimum_cover=cover))
            optimal = dict(cover, integer_status="optimal", integer_bound=9.0, integer_gap=0.0)
            _rewrite(root / FIRST, lambda record: record.update(minimum_cover=optimal))

        return edit

    report = {
        "library": "b NT",
        "file": SECOND,
        "integer_status": "time limit (Time limit reached)",
    }
    one = _edited(reference, tmp_path / "one", limited(1.0))
    same = _edited(reference, tmp_path / "same", limited(1.0))
    other = _edited(reference, tmp_path / "other", limited(2.5))
    assert identity.time_limited(identity.view(one)) == [report]
    result = identity.compare(one, same)
    assert result["identical"] is True
    assert result["time_limited"] == [dict(report, job="a"), dict(report, job="b")]
    result = identity.compare(reference, other)
    assert result["time_limited"] == [dict(report, job="b")]
    result = identity.compare(one, other)  # the solver's statistics are not masked
    assert result["identical"] is False and _places(result) == [
        (SECOND, "b NT", "minimum_cover.integer_bound"),
        (SECOND, "b NT", "minimum_cover.integer_gap"),
    ]
    assert len(result["time_limited"]) == 2


# --- what a run leaves beside the result -------------------------------------------------------


def _session(root, pid, beside):
    return {
        "status": "guarded",
        "violations": 0,
        "pid": pid,
        "tracer": {"status": "ok", "traced": True, "pid": pid - 1, "comm": "strace"},
        "audit_file": str(root / "library-free-audit.json"),
        "deny_roots": sorted([SHIPPED, str(root.parent / beside)]),
        "allowed_roots": [str(root)],
    }


def _scattered(root, job):
    """What a multi-host build, its session and an evaluation leave in and beside a job."""
    job["shards"] = {
        "hosts": [{"token": "host-1", "cpus": 64}],
        "tasks": [{"task": 0, "attempts": [{"host": "host-1", "outcome": "accepted"}]}],
    }
    for name in {*freeze.UNFROZEN, "shards"}:
        (root / name / "work").mkdir(parents=True)
        (root / name / "report.json").write_text('{"host": "host-1"}\n')
        if name in freeze.UNFROZEN:  # what the freeze leaves out may hold copies of a library
            shutil.copy(_logic(root), root / name / "work")
            shutil.copy(root / FIRST, root / name / "work")
    job["library_free"]["session"] = _session(root, 4242, "an-earlier-job")
    job["provenance"]["cwd"] = str(root.parent / "started-here")


def test_hosts_sessions_and_neighbours_of_a_job_are_not_compared(built, tmp_path):
    reference = built(1)

    def plain(root, job):
        job["library_free"]["session"] = _session(root, 77, "another-job")
        job["provenance"]["cwd"] = "/"

    one = _edited(reference, tmp_path / "one" / "job", _scattered)
    two = _edited(reference, tmp_path / "two" / "job", plain)
    assert identity.compare(one, two)["identical"] is True
    session = identity.view(one)[JOB]["library_free"]["session"]
    assert session["deny_roots"] == [SHIPPED] and session["allowed_roots"] == ["<job>"]
    assert session["audit_file"] == "<job>/library-free-audit.json"
    assert session["tracer"] == {
        "status": "ok",
        "traced": True,
        "pid": identity.RUN,
        "comm": "strace",
    }
    assert "shards" not in identity.view(one)[JOB]

    def undenied(root, job):
        plain(root, job)
        job["library_free"]["session"]["deny_roots"].remove(SHIPPED)

    three = _edited(reference, tmp_path / "three" / "job", undenied)
    result = identity.compare(one, three)
    assert _places(result) == [(JOB, None, "library_free.session.deny_roots[0]")]
    assert (result["differences"][0]["a"], result["differences"][0]["b"]) == (SHIPPED, "<absent>")


def test_a_server_session_is_compared_from_where_its_job_stands(built, tmp_path):
    reference = built(1)

    def served(earlier):
        """The session of a server whose work directory held ``earlier`` jobs when it started:
        it keeps its audit beside the job, may read its work directory and denies those jobs."""

        def edit(root, job):
            work = root.parent
            denied = [SHIPPED, str(work / "cache" / "old"), *(str(work / name) for name in earlier)]
            job["library_free"]["session"] = {
                "status": "guarded",
                "violations": 0,
                "pid": 5 + len(earlier),
                "audit_file": str(work / "library-free-audit.json"),
                "deny_roots": denied,
                "allowed_roots": [str(work)],
            }
            job["provenance"]["server"]["deny_roots"] = 1 + len(earlier)

        return edit

    one = _edited(reference, tmp_path / "first" / "job", served(["library-1", "library-2"]))
    two = _edited(reference, tmp_path / "second" / "work" / "job", served([]))
    assert identity.compare(one, two)["identical"] is True
    found = identity.view(one)[JOB]
    assert found["library_free"]["session"] == {
        "status": "guarded",
        "violations": 0,
        "pid": identity.RUN,
        "audit_file": "<job>/../library-free-audit.json",
        "deny_roots": [SHIPPED, "<job>/../cache/old"],
        "allowed_roots": ["<job>/.."],
    }
    # The count of denied roots is masked only where the session lists the roots themselves.
    assert found["provenance"]["server"]["deny_roots"] == identity.RUN

    def counted(root, job):
        job["provenance"]["server"]["deny_roots"] = 3

    result = identity.compare(reference, _edited(reference, tmp_path / "counted", counted))
    assert _places(result) == [
        (FROZEN, None, "provenance.server.deny_roots"),
        (JOB, None, "provenance.server.deny_roots"),
    ]


def test_a_view_holds_json_values_whatever_a_logic_file_holds(built, tmp_path):
    def dated(root, job):
        path = _logic(root)
        path.write_text(path.read_text() + "Released: 2026-12-28\n7: seven\n")

    one = _edited(built(1), tmp_path / "one", dated)
    found = identity.view(one)
    logic = found[_logic(one).relative_to(one).as_posix()]
    assert logic["Released"] == "2026-12-28" and logic["7"] == "seven"
    assert json.loads(json.dumps(found)) == found
    assert identity.compare(one, _edited(built(1), tmp_path / "two", dated))["identical"] is True

    def twice(root, job):  # two keys of a YAML mapping that would read the same in a view
        dated(root, job)
        path = _logic(root)
        path.write_text(path.read_text() + "'7': again\n")

    with pytest.raises(ValueError, match="two keys read '7'"):
        identity.view(_edited(built(1), tmp_path / "twice", twice))


def test_two_long_values_never_read_the_same(built, tmp_path):
    def noted(tail):
        def edit(root, job):
            _rewrite(root / SECOND, lambda record: record.update(notes="x" * 400 + tail))

        return edit

    one = _edited(built(1), tmp_path / "one", noted("a"))
    other = _edited(built(1), tmp_path / "other", noted("b"))
    (item,) = identity.compare(one, other)["differences"]
    assert (item["file"], item["path"]) == (SECOND, "notes")
    assert item["a"] != item["b"] and len(item["a"]) < 250 and "401 characters" in item["a"]


# --- jobs that are refused ---------------------------------------------------------------------


def test_a_job_whose_freeze_does_not_verify_is_refused(built, tmp_path, capsys):
    job = built(1)
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="empty has no zero-shot-job.json"):
        identity.view(tmp_path / "empty")
    edited = tmp_path / "edited"
    shutil.copytree(job, edited, symlinks=True)
    record = edited / FIRST
    record.chmod(0o644)
    record.write_text(record.read_text().replace('"seed_legal": ', '"seed_legal": 1'))
    with pytest.raises(ValueError, match=f"does not verify: {FIRST}: content changed"):
        identity.view(edited)
    with pytest.raises(ValueError, match="does not verify"):
        identity.compare(job, edited)
    unfrozen = tmp_path / "unfrozen"
    shutil.copytree(job, unfrozen, symlinks=True)
    (unfrozen / freeze.MARK).chmod(0o644)
    (unfrozen / freeze.MARK).unlink()
    with pytest.raises(ValueError, match="does not verify: no FROZEN"):
        identity.view(unfrozen)
    rescoped = tmp_path / "rescoped"  # the one file of a view that the freeze does not seal
    shutil.copytree(job, rescoped, symlinks=True)
    _rewrite(rescoped / identity.SCOPE, lambda scope: scope["types"].append("c"))
    assert freeze.verify(rescoped)["status"] == "verified"
    with pytest.raises(ValueError, match="scope.json is not the scope the job record holds"):
        identity.view(rescoped)
    refused = (
        [str(job), str(edited)],
        [str(unfrozen)],
        [str(rescoped), str(job), "--json"],
        [str(tmp_path / "empty"), str(job)],
    )
    for argv in refused:
        assert identity.main(argv) == 2
        printed = capsys.readouterr()
        assert printed.out == "" and printed.err.startswith("identity: ")


def test_only_a_difference_exits_with_one(built, monkeypatch, capsys):
    one, other = built(1), built(3)

    def broken(job):
        raise RuntimeError("an error the tool does not expect")

    monkeypatch.setattr(identity, "view", broken)
    assert identity.main([str(one), str(other)]) == 2
    printed = capsys.readouterr()
    assert printed.out == "" and printed.err.startswith("identity: RuntimeError: an error")


def test_a_job_whose_audits_or_records_do_not_account_for_it_is_refused(built, tmp_path):
    def unclean(root, job):
        audit = root / "audit" / f"{harness.REFUSE_ALL}_NN.json"
        _rewrite(audit, lambda document: document.update(library_free=False))

    changed = _edited(built(1), tmp_path / "owner", unclean)
    with pytest.raises(ValueError, match=f"{FAILED}: its library-free audit is not sealed and"):
        identity.view(changed)

    def unclean_helper(root, job):
        audit = root / "audit" / f"{harness.REFUSE_ALL}_NN.helper-1.json"
        _rewrite(audit, lambda document: document.update(violations=1))

    changed = _edited(built(3, pool=2), tmp_path / "helper", unclean_helper)
    with pytest.raises(ValueError, match=f"{FAILED}: the audit of helper 1 is not clean"):
        identity.view(changed)

    def unlisted(root, job):
        del job["libraries"][-1]

    changed = _edited(built(1), tmp_path / "unlisted", unlisted)
    with pytest.raises(ValueError, match="record_TT.json: a record of no row of the job"):
        identity.view(changed)

    def twice(root, job):
        job["libraries"].append(dict(job["libraries"][-1]))

    changed = _edited(built(1), tmp_path / "twice", twice)
    with pytest.raises(ValueError, match=f"no record, or two rows, of {harness.REFUSE_ALL} TT"):
        identity.view(changed)


# --- the table ---------------------------------------------------------------------------------


def _everything(root, job):
    """A job in which every rule of ``RUN_DEPENDENT`` has something to normalize."""
    _scattered(root, job)
    session = job["library_free"]["session"]
    session["audit_file"] = str(root.parent / "library-free-audit.json")
    session["allowed_roots"] = [str(root), str(root.parent)]

    def check(record):
        record["build_check"] = {"status": "accepted", "keep": 4, "tail": ["1/1 [00:00, 32it/s]"]}
        record["log"] = ["     2.5s b NN: 24 seeds", "   12.25s b NN: written"]

    _rewrite(root / FIRST, check)


def _changes(raw, seen, root, path=()):
    """The key paths at which a view (``seen``) is not the document it was made from: where a
    value differs or is gone, and ``()`` where only the job's own path was replaced."""
    if isinstance(raw, dict) and isinstance(seen, dict):
        assert set(seen) <= set(raw), (path, set(seen) - set(raw))  # a view adds nothing
        for key, value in raw.items():
            if key in seen:
                yield from _changes(value, seen[key], root, (*path, key))
            else:
                yield (*path, key)
    elif isinstance(raw, list) and isinstance(seen, list) and len(raw) == len(seen):
        for index, (value, other) in enumerate(zip(raw, seen)):
            yield from _changes(value, other, root, (*path, index))
    elif isinstance(raw, str) and raw != seen and raw.replace(root, identity.HERE) == seen:
        yield ()
    elif raw != seen or type(raw) is not type(seen):
        yield path


def _explaining(kind, path):
    """The rule of the table that covers ``path`` in a document of ``kind``, matched here and
    not by the tool; None if the table has none."""
    found = []
    for rule in identity.RUN_DEPENDENT:
        if kind not in rule.where and identity.ANY not in rule.where:
            continue
        if rule.how == identity.UNHELPED:
            covers = path[:-1] == rule.path and path[-1] in HELPER_KEYS
        else:
            covers = len(path) == len(rule.path) and all(
                want == identity.ANY or (have in want if isinstance(want, tuple) else have == want)
                for have, want in zip(path, rule.path)
            )
        if covers:
            found.append(rule)
    assert len(found) <= 1, (kind, path)
    return found[0] if found else None


def test_the_table_is_exactly_what_a_view_normalizes(built, tmp_path):
    import yaml

    for rule in identity.RUN_DEPENDENT:
        assert rule.how in HOWS and rule.where and len(rule.reason.strip()) > 8, rule
    places = [(rule.where, rule.path) for rule in identity.RUN_DEPENDENT]
    assert len(set(places)) == len(places)
    rows = identity.normalized()
    assert [row["reason"] for row in rows] == [rule.reason for rule in identity.RUN_DEPENDENT]
    assert json.loads(json.dumps(rows)) == rows
    job = _edited(built(3, pool=2), tmp_path / "all" / "job", _everything)
    used = set()
    for name, seen in identity.view(job).items():
        text = (job / name).read_text()
        if name.endswith(".yaml"):
            kind, raw = identity.LOGIC, yaml.safe_load(text)
        else:
            kind = (
                name if name in (JOB, FROZEN, identity.SCOPE, identity.FORMS) else identity.LIBRARY
            )
            raw = json.loads(text)
        for path in _changes(raw, seen, str(job)):
            rule = _explaining(kind, path)
            assert rule is not None, f"{name}: {path} is normalized without a rule and a reason"
            used.add(rule)
    # Every rule normalized something here: a new one needs a job that shows what it is for.
    assert used == set(identity.RUN_DEPENDENT)


# --- the command line --------------------------------------------------------------------------


def test_the_command_line_compares_two_jobs_or_prints_the_digest_of_one(built, tmp_path, capsys):
    one, other = built(1), built(3)
    digest = identity.digest(identity.view(one))
    assert identity.main([str(one), str(other)]) == 0
    assert capsys.readouterr().out == f"identical: {digest}\n"
    assert identity.main([str(one)]) == 0
    assert capsys.readouterr().out == f"{digest}\n"
    assert identity.main([str(one), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"digest": digest, "time_limited": []}
    assert identity.main([str(one), "--view"]) == 0
    assert json.loads(capsys.readouterr().out) == identity.view(one)
    changed = _edited(one, tmp_path / "changed", _kernel_parameter)
    assert identity.main([str(one), str(changed)]) == 1
    printed = capsys.readouterr().out.splitlines()
    assert printed[0].startswith(f"different: {digest} ") and len(printed) == 2
    assert re.fullmatch(
        rf"  b/{harness.ARCH}_Stub_b_NT.yaml \(b NT\): Solutions\[0\].a: \d+ \| \d+", printed[1]
    )
    assert identity.main([str(one), str(changed), "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == identity.compare(one, changed)
    with pytest.raises(SystemExit) as stopped:  # a usage error, as argparse reports one
        identity.main([str(one), str(changed), "--view"])
    assert stopped.value.code == 2 and "--view takes one job" in capsys.readouterr().err
