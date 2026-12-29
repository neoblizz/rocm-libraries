# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Two zero-shot jobs are the same build exactly when their canonical views agree.

The jobs are real ones of ``parallel_harness``: spawned processes run its stub synthesis, with
no generator, scorer or GPU. A changed job is a copy of one, edited and frozen again by
``freeze.freeze`` (``_edited``), so every job the tool reads has a freeze that verifies and
nothing in the tool is bypassed. ``_forged`` makes the freezes ``freeze.freeze`` would refuse.
No test asserts a duration; each build checks, from its workers' audits, how many libraries
ran at one time.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import sys
import threading
from pathlib import Path

import pytest
import yaml

from kintsugi.advisor.zeroshot import budget, driver, freeze, identity, mx, synth

from . import helper_cases
from . import parallel_harness as harness

LABELS = ("b", harness.REFUSE_ALL)  # 8 libraries; every "refused" one fails; none waits
JOB, FROZEN = identity.JOB, identity.FROZEN
FIRST, SECOND = "b/record_NN.json", "b/record_NT.json"
FAILED = f"{harness.REFUSE_ALL}/record_NN.json"
LOGIC = f"b/{harness.ARCH}_Stub_b_NT.yaml"  # the logic file of SECOND
HELPER_KEYS = ("helpers", "helpers_expected", "helpers_failed")
WHOLE = (identity.UNBESIDE, identity.BESIDE, identity.TAIL)  # rules that rewrite a whole list
SHIPPED = "/opt/shipped/Logic"  # a root a session denies wherever its job is
MX_CASE = "b TT e8 row"  # a made-up MX case: of the last accepted library
FORM_ROWS = [{"type": "b", "form": "plain", "served": True}, {"type": "b", "form": "scaled"}]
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
                # A slot for every library and for each of its helpers.
                monkeypatch.setattr(driver, "_worker", helped_worker)
                result = driver.build_all(
                    harness.ARCH,
                    directory,
                    workers=workers,
                    helpers=pool,
                    budget=budget.Budget(workers * (1 + pool)),
                    progress=lambda message: None,
                    attestation=lambda: {"status": "guarded", "violations": 0},
                )
            else:
                result = harness.build(directory, workers)
            root = Path(result["out_dir"])
            assert freeze.verify(root)["status"] == "verified"
            outcomes = [row["outcome"] for row in result["libraries"]]
            assert outcomes == ["accepted"] * 4 + ["failed"] * 4
            # The build was as wide as asked: this needs a machine with that many CPU slots.
            recorded = json.loads((root / JOB).read_text())
            assert recorded["workers"] == workers, recorded["cpu_budget"]
            assert recorded["cpu_budget"]["cpus"] >= workers * (1 + pool), recorded["cpu_budget"]
            for path in root.glob("*/record_*.json"):
                audit = json.loads(path.read_text())["library_free_audit"]
                assert audit.get("helpers_expected", 0) == len(audit.get("helpers", [])) == pool
            # And it ran that wide: never more libraries at once than asked, and with several
            # workers and no helpers some of them at the same time.
            assert 1 <= _width(root) <= workers
            assert workers == 1 or pool or _width(root) > 1
            _BUILT[key] = root
        return _BUILT[key]

    return job


def _width(root):
    """The most libraries of a job that ran at one time, by when each worker's guard started
    and stopped (its audit)."""
    marks = []
    for path in root.glob("audit/*.json"):
        if ".helper-" not in path.name:
            audit = json.loads(path.read_text())
            marks += [(audit["started"], 1), (audit["stopped"], -1)]
    running = peak = 0
    for _, step in sorted(marks):
        running += step
        peak = max(peak, running)
    return peak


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
    file's and each helper audit's in the library record, every written file's in the job
    record) follow the edit. The tool then reads a freeze that verifies: no check of it is
    bypassed.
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
        for row in library["library_free_audit"].get("helpers") or []:
            row["audit"]["sha256"] = _sha(row["audit"]["file"])
        path.write_text(json.dumps(library, indent=1) + "\n")
    record["written"] = {name: _sha(root / name) for name in record["written"]}
    data = (json.dumps(record, indent=1) + "\n").encode()
    (root / JOB).write_bytes(data)
    freeze.freeze(root, record, hashlib.sha256(data).hexdigest())
    assert freeze.verify(root)["status"] == "verified"
    return root


def _forged(job, target, forge):
    """A copy of the frozen ``job`` whose freeze record ``forge(root, freeze record)`` changed
    by hand, with the hashes that ``freeze.verify`` recomputes brought in step: a freeze that
    verifies although ``freeze.freeze`` would never have written it."""
    root = Path(target).resolve()
    shutil.copytree(job, root, symlinks=True)
    for path in [root, *root.rglob("*")]:
        path.chmod(path.stat().st_mode | stat.S_IWUSR)
    document = json.loads((root / FROZEN).read_text())
    forge(root, document)
    document["job_record"]["sha256"] = _sha(root / JOB)
    document["records"] = {name: _sha(root / name) for name in document["records"]}
    (root / FROZEN).write_text(json.dumps(document, indent=1, sort_keys=True) + "\n")
    (root / freeze.MARK).write_text(_sha(root / FROZEN) + "\n")
    assert freeze.verify(root)["status"] == "verified"
    return root


def _logic(root, layout="NT"):
    """The logic file of the accepted type's library of ``layout``."""
    (path,) = root.glob(f"b/*_{layout}.yaml")
    return path


def _places(result):
    return [(item["file"], item.get("library"), item["path"]) for item in result["differences"]]


# --- the same build ----------------------------------------------------------------------------


def test_builds_with_other_worker_and_helper_counts_are_identical(built, tmp_path):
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
    # The helper rows that were normalized were there, each checked against its sealed audit.
    helped = built(3, pool=2)
    assert (helped / "audit" / "b_NN.helper-2.json").is_file()
    seen = identity.view(helped)[FIRST]["library_free_audit"]
    assert not set(seen) & set(HELPER_KEYS) and seen["library_free"] is True

    def reran(root, job):  # which helper a failing call went to before the library ran it itself
        failed = "helper 2 (pid 77) failed: RuntimeError: stub"
        _rewrite(
            root / FIRST, lambda record: record["library_free_audit"].update(helpers_failed=failed)
        )

    again = _edited(helped, tmp_path / "reran", reran)
    assert identity.compare(reference, again)["identical"] is True


def test_a_moved_copied_or_linked_job_is_the_same_build(built, tmp_path):
    job = built(3, pool=2)
    digest = identity.digest(identity.view(job))
    shutil.copytree(job, tmp_path / "copy", symlinks=True)
    (tmp_path / "link").symlink_to(job, target_is_directory=True)
    for other in (tmp_path / "copy", tmp_path / "link", _edited(job, tmp_path / "again")):
        assert identity.digest(identity.view(other)) == digest
        assert identity.compare(job, other)["identical"] is True


def test_a_copied_job_is_read_against_the_root_it_recorded(built, tmp_path):
    reference = built(1)

    def denying(name):
        """A session that denies a root which the copy made below will stand around, and one
        spelled through the job's directory to a place outside it."""

        def edit(root, job):
            archived = str(tmp_path / "archive" / name / "private")
            denied = [SHIPPED, archived, f"{root}/../outside"]
            job["library_free"]["session"] = dict(_session(root, 7, "x"), deny_roots=denied)

        return edit

    jobs = [_edited(reference, tmp_path / "runs" / name, denying(name)) for name in "AB"]
    copies = []
    for name, job in zip("AB", jobs):
        copies.append(tmp_path / "archive" / name)
        shutil.copytree(job, copies[-1], symlinks=True)
        # The copy is the same build, and its denied roots are the ones it recorded.
        assert identity.digest(identity.view(copies[-1])) == identity.digest(identity.view(job))
        denied = identity.view(copies[-1])[JOB]["library_free"]["session"]["deny_roots"]
        wanted = [SHIPPED, str(copies[-1] / "private"), f"{job}/../outside"]
        assert denied == sorted(wanted)
    for pair in (jobs, copies):
        result = identity.compare(*pair)
        assert result["identical"] is False
        paths = {item["path"].split("[")[0] for item in result["differences"]}
        assert paths == {"library_free.session.deny_roots"}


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
    budget = found[JOB]["cpu_budget"]
    assert budget["threads_per_worker"] == job_record["cpu_budget"]["threads_per_worker"]
    assert budget["cpus"] == budget["limits"] == identity.RUN
    # Each UID is its order of first appearance, library after library in planned order,
    # in the logic file's text, the record and the freeze alike.
    uids = [kernel["solution_uid"] for kernel in record["kernels"]]
    assert uids == [f"uid {index}" for index in range(4)]
    rows = [
        f"- {{SolutionUID: uid {index}, a: {kernel['genome']['a']}, b: {kernel['genome']['b']}}}"
        for index, kernel in enumerate(raw["kernels"])
    ]
    logic = found[_logic(job, "NN").relative_to(job).as_posix()]
    assert logic == [f"ArchitectureName: {harness.ARCH}", "Solutions:", *rows, ""]
    assert found[FROZEN]["published"][0]["solution_uids"] == uids
    assert found[SECOND]["kernels"][0]["solution_uid"] == "uid 4"
    assert "kernels" not in found[FAILED] and found[FAILED]["outcome"] == "failed"
    # Nothing of the audits, and no hash of a file that holds UIDs or times.
    assert not [name for name in found if name.startswith("audit/")]
    assert found[JOB]["written"] == found[FROZEN]["records"] == identity.RUN
    assert found[JOB]["library_free"]["worker_audits"] == 8
    assert json.loads(json.dumps(found)) == found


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


def _scorer_calls(root, job):
    def count(record):
        record["timing"]["stages"][-1]["scorer_calls"] = 7

    _rewrite(root / SECOND, count)


def _genome(root, job):
    def change(record):
        record["kernels"][2]["genome"]["b"] += 1

    _rewrite(root / SECOND, change)


def _source_hash(root, job):
    job["provenance"]["sources"]["sha256"] = "0" * 64


def _thread_policy(root, job):
    job["cpu_budget"]["threads_per_worker"] += 1


def _rejection(root, job):
    def reject(record):
        record["build_check"] = {
            "status": "rejected",
            "tail": ["Reject 1 solutions", "1/1 [00:01<00:00, 2.1it/s]"],
        }

    _rewrite(root / SECOND, reject)


@pytest.mark.parametrize(
    "edit, places",
    [
        (_kernel_parameter, [(LOGIC, "b NT", "line 3")]),
        (_row, [(JOB, "b NT", "libraries[1].heldout_worst_regret")]),
        (_derivation_counter, [(SECOND, "b NT", "timing.total.derivations")]),
        (_scorer_calls, [(SECOND, "b NT", "timing.stages[-1].scorer_calls")]),
        (_genome, [(SECOND, "b NT", "kernels[2].genome.b")]),
        (
            _source_hash,
            [(FROZEN, None, "provenance.sources.sha256"), (JOB, None, "provenance.sources.sha256")],
        ),
        (_thread_policy, [(JOB, None, "cpu_budget.threads_per_worker")]),
        (_rejection, [(SECOND, "b NT", "build_check")]),
    ],
    ids=[
        "kernel parameter",
        "job row",
        "derivation counter",
        "scorer calls",
        "record field",
        "provenance",
        "thread policy",
        "build check",
    ],
)
def test_a_changed_job_is_different_and_the_difference_names_library_and_path(
    built, tmp_path, edit, places
):
    reference = built(1)
    changed = _edited(reference, tmp_path / "changed", edit)
    result = identity.compare(reference, changed)
    assert result["identical"] is False and result["digests"][0] != result["digests"][1]
    last = len(json.loads((reference / SECOND).read_text())["timing"]["stages"]) - 1
    wanted = [(name, library, path.replace("[-1]", f"[{last}]")) for name, library, path in places]
    assert _places(result) == wanted and result["difference_count"] == len(wanted)
    assert all(item.get("a", item) != item.get("b", item) for item in result["differences"])
    assert identity.compare(changed, reference)["digests"] == result["digests"][::-1]


def test_a_logic_file_is_compared_as_text(built, tmp_path):
    reference = built(1)
    held = int(re.search(r"a: (\d+)", _logic(reference).read_text())[1])

    def respelled(root, job):  # the same number to PyYAML, another one to a decimal reader
        path = _logic(root)
        path.write_text(re.sub(r"a: (\d+)", f"a: 0{held:o}", path.read_text(), count=1))

    changed = _edited(reference, tmp_path / "respelled", respelled)
    assert yaml.safe_load(_logic(changed).read_text())["Solutions"][0]["a"] == held
    result = identity.compare(reference, changed)
    assert _places(result) == [(LOGIC, "b NT", "line 3")]
    (item,) = result["differences"]
    assert item["b"] == item["a"].replace(f"a: {held},", f"a: 0{held:o},") != item["a"]

    def commented(root, job):
        path = _logic(root)
        path.write_text(path.read_text() + "# a note\n")

    result = identity.compare(reference, _edited(reference, tmp_path / "commented", commented))
    assert _places(result) == [(LOGIC, "b NT", "line 7"), (LOGIC, "b NT", "line 8")]
    first, second = result["differences"]
    assert (first["a"], first["b"]) == ("", "# a note")
    assert second["b"] == "" and "a" not in second  # a line that one file does not have


def test_solution_uids_are_found_in_block_style_and_without_quotes(built, tmp_path):
    def block(prefix):
        """Each logic file as TensileLite's writer lays one out: a block mapping per solution
        and unquoted UIDs, here in the ``0u`` form and after another key."""

        def edit(root, job):
            number = 0
            for path in sorted(root.glob("b/*.yaml")):
                document = yaml.safe_load(path.read_text())
                record = next(path.parent.glob(f"record_{path.stem[-2:]}.json"))
                text = record.read_text()
                for index, solution in enumerate(document["Solutions"]):
                    number += 1
                    text = text.replace(solution["SolutionUID"], f"{prefix}K{number}")
                    document["Solutions"][index] = {
                        "SolutionIndex": index,
                        "SolutionUID": f"{prefix}K{number}",
                        "a": solution["a"],
                        "b": solution["b"],
                    }
                record.write_text(text)
                dumped = yaml.safe_dump(document, default_flow_style=False, sort_keys=False)
                assert f"  SolutionUID: {prefix}K{number}\n" in dumped
                path.write_text("# a comment before the document\n" + dumped)

        return edit

    one = _edited(built(1), tmp_path / "one", block("0u"))
    other = _edited(built(1), tmp_path / "other", block("0U"))
    assert identity.compare(one, other)["identical"] is True
    lines = identity.view(one)[LOGIC]
    assert lines[:5] == [
        "# a comment before the document",
        f"ArchitectureName: {harness.ARCH}",
        "Solutions:",
        "- SolutionIndex: 0",
        "  SolutionUID: uid 4",
    ]
    assert [line for line in lines if "UID" in line] == [
        f"  SolutionUID: uid {number}" for number in range(4, 8)
    ]
    assert identity.compare(built(1), one)["identical"] is False  # another layout is another text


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
    limited = identity.compare(reference, swapped, limit=1)
    assert limited["difference_count"] == 4 and len(limited["differences"]) == 1
    assert identity.compare(reference, swapped, limit=0)["differences"] == []

    def renamed(spell):
        def rename(root, job):
            files = sorted(root.glob("b/*.yaml"))
            uids = [uid for path in files for uid in freeze._solution_uids(path)]
            assert len(set(uids)) == 16
            for path in [*files, *root.glob("b/record_*.json")]:
                text = path.read_text()
                for index, uid in enumerate(uids):
                    text = text.replace(uid, spell(len(uids) - index))
                path.write_text(text)

        return rename

    plain = _edited(reference, tmp_path / "plain", renamed(lambda number: f"renamed-{number:03d}"))
    assert freeze._solution_uids(_logic(plain, "NN"))[0] == "renamed-016"
    result = identity.compare(reference, plain)
    assert result["identical"] is True and result["differences"] == []
    # TensileLite reads "0u..." and "0U..." as one UID: one spelling or the other is one build,
    lower = _edited(reference, tmp_path / "lower", renamed(lambda number: f"0uK{number}"))
    upper = _edited(reference, tmp_path / "upper", renamed(lambda number: f"0UK{number}"))
    assert identity.uid_key("0uK16") == identity.uid_key("0UK16") != identity.uid_key("0uK15")
    assert identity.compare(lower, upper)["identical"] is True
    assert identity.compare(reference, upper)["identical"] is True

    # and both spellings in one library are one UID twice, which no library may hold.
    def twice(root, job):
        renamed(lambda number: f"0uK{number}")(root, job)
        for path in (_logic(root, "NN"), root / FIRST):
            path.write_text(path.read_text().replace("0uK15", "0UK16"))

    with pytest.raises(ValueError, match="its solutions are not the kernels of b/record_NN.json"):
        identity.view(_edited(reference, tmp_path / "twice", twice))


def test_a_time_limited_minimum_cover_is_compared_and_reported(built, tmp_path):
    reference = built(1)

    def limited(gap, status="time limit (Time limit reached)"):
        def edit(root, job):
            cover = {
                "floor": 0.95,
                "sizes": 800,
                "integer_kernels": 9,
                "integer_status": status,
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
    # A solve that reached the limit without any solution says so in other words.
    unsolved = "no solution (Time limit reached)"
    none = _edited(reference, tmp_path / "none", limited(1.0, unsolved))
    assert identity.time_limited(identity.view(none)) == [dict(report, integer_status=unsolved)]


# --- MX libraries and form rows ----------------------------------------------------------------


def _with_mx_and_forms(root, job, rows=FORM_ROWS):
    """Give a job what the stub harness does not build. Its last accepted library becomes an MX
    library as the driver records one: a row of ``mx_libraries``, the case in its record, and
    the case's tag in the names of its record and audits. Its gate gets form rows as
    ``build_all`` writes them: the file, and its name and sha256 in the gate."""
    tag = mx.tag("TT", MX_CASE)
    (row,) = [row for row in job["libraries"] if (row["type"], row["layout"]) == ("b", "TT")]
    job["libraries"].remove(row)
    job["mx_libraries"] = [dict(row, mx=MX_CASE)]
    for path in sorted((root / "audit").glob("b_TT.*")):  # the worker's and its helpers'
        renamed = path.with_name(path.name.replace("b_TT.", f"b_{tag}.", 1))
        path.rename(renamed)
        job["written"][f"audit/{renamed.name}"] = job["written"].pop(f"audit/{path.name}")
    record = root / "b" / f"record_{tag}.json"
    (root / "b" / "record_TT.json").rename(record)
    job["written"][f"b/{record.name}"] = job["written"].pop("b/record_TT.json")
    record.write_text(record.read_text().replace("/audit/b_TT.", f"/audit/b_{tag}."))
    _rewrite(record, lambda library: library.update(mx={"case": MX_CASE}, mx_library=True))
    text = json.dumps(rows, indent=1) + "\n"
    (root / identity.FORMS).write_text(text)
    gate = job["coverage"].setdefault("variants", {})
    gate.update(rows_file=identity.FORMS, rows_sha256=hashlib.sha256(text.encode()).hexdigest())


def test_an_mx_library_and_the_form_rows_of_the_gate_are_compared(built, tmp_path):
    reference = built(1)
    one = _edited(reference, tmp_path / "one", _with_mx_and_forms)
    same = _edited(reference, tmp_path / "same", _with_mx_and_forms)
    assert identity.compare(one, same)["identical"] is True
    assert identity.compare(reference, one)["identical"] is False
    found = identity.view(one)
    tag = mx.tag("TT", MX_CASE)
    assert f"b/record_{tag}.json" in found and "b/record_TT.json" not in found
    # The MX library is the last of the planned order, after the base libraries of every type.
    (entry,) = found[FROZEN]["mx_published"]
    assert entry["mx"] == MX_CASE and entry["solution_uids"] == [f"uid {n}" for n in range(12, 16)]
    assert entry["sha256"] == entry["record_sha256"] == entry["audit_sha256"] == identity.RUN
    (row,) = found[JOB]["mx_libraries"]
    assert row["mx"] == MX_CASE and row["elapsed_s"] == identity.RUN and row["kernels"] == 4
    assert len(found[FROZEN]["published"]) == 3 and found[identity.FORMS] == FORM_ROWS

    def other_kernel(root, job):
        _with_mx_and_forms(root, job)
        path = _logic(root, "TT")
        path.write_text(
            re.sub(r"b: (\d+)", lambda held: f"b: {int(held[1]) + 1}", path.read_text(), count=1)
        )

    result = identity.compare(one, _edited(reference, tmp_path / "kernel", other_kernel))
    assert _places(result) == [(f"b/{harness.ARCH}_Stub_b_TT.yaml", MX_CASE, "line 3")]

    def other_case(root, job):
        _with_mx_and_forms(root, job)
        job["mx_libraries"][0]["certificate_passes"] = False

    result = identity.compare(one, _edited(reference, tmp_path / "case", other_case))
    assert _places(result) == [(JOB, MX_CASE, "mx_libraries[0].certificate_passes")]

    def other_form(root, job):
        _with_mx_and_forms(root, job, [FORM_ROWS[0], dict(FORM_ROWS[1], served=False)])

    result = identity.compare(one, _edited(reference, tmp_path / "form", other_form))
    assert _places(result) == [
        (identity.FORMS, None, "[1].served"),
        (JOB, None, "coverage.variants.rows_sha256"),
    ]

    def other_gate(root, document):  # form rows that are not the ones the gate recorded
        _rewrite(root / JOB, lambda job: job["coverage"]["variants"].update(rows_sha256="0" * 64))

    forged = _forged(one, tmp_path / "gate", other_gate)
    with pytest.raises(
        ValueError, match="coverage-forms.json is not the form rows the gate recorded"
    ):
        identity.view(forged)


# --- what a run leaves beside the result -------------------------------------------------------


def _session(root, pid, beside):
    return {
        "status": "guarded",
        "violations": 0,
        "pid": pid,
        "tracer": {"status": "ok", "traced": True, "pid": pid - 1, "comm": "strace"},
        "audit_file": str(root / "library-free-audit.json"),
        "deny_roots": sorted([SHIPPED, str(root.parent / beside)]),
        # A table that sorts after the job's path in "one" and before it in "two".
        "allowed_roots": sorted([str(root), str(root.parent.parent / "p" / "table.json")]),
    }


def _scattered(root, job):
    """What a multi-host build, its session and an evaluation leave in and beside a job."""
    job["shards"] = {
        "hosts": [{"token": "host-1", "cpus": 64}],
        "tasks": [{"task": 0, "attempts": [{"host": "host-1", "outcome": "accepted"}]}],
    }
    # What the freeze of a job with a ``shards`` section leaves out, where the freeze says so.
    ignored = getattr(freeze, "unfrozen", lambda sharded: freeze.UNFROZEN)(True)
    for name in {*ignored, "shards"}:
        (root / name / "work").mkdir(parents=True)
        (root / name / "report.json").write_text('{"host": "host-1"}\n')
        if name in ignored:  # what the freeze leaves out may hold copies of a library
            shutil.copy(_logic(root), root / name / "work")
            shutil.copy(root / FIRST, root / name / "work")
    job["library_free"]["session"] = _session(root, 4242, "an-earlier-job")
    job["provenance"]["cwd"] = str(root.parent / "started-here")
    # A server lists what it produced for the architecture so far, also for earlier requests.
    earlier = {"wall_s": 9.5, "computed": True, "in_run": False}
    job["timing"]["discovery"] = {"matrix": dict(earlier, in_run=True), "variants": earlier}


def test_hosts_sessions_and_neighbours_of_a_job_are_not_compared(built, tmp_path):
    reference = built(1)

    def plain(root, job):
        job["library_free"]["session"] = _session(root, 77, "another-job")
        job["provenance"]["cwd"] = "/"

    one = _edited(reference, tmp_path / "one" / "job", _scattered)
    two = _edited(reference, tmp_path / "two" / "job", plain)
    # The builds sorted their allowed roots with the job's path in them: in another order.
    table = str(tmp_path / "p" / "table.json")
    raw = [json.loads((job / JOB).read_text())["library_free"]["session"] for job in (one, two)]
    assert [roots["allowed_roots"].index(table) for roots in raw] == [1, 0]
    assert identity.compare(one, two)["identical"] is True
    session = identity.view(one)[JOB]["library_free"]["session"]
    assert session["deny_roots"] == [SHIPPED]
    assert session["allowed_roots"] == [table, "<job>"]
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
    (item,) = result["differences"]
    assert item["a"] == SHIPPED and "b" not in item

    # Read through a link, the job's neighbours are still those it was built beside: a root
    # the session denied beside the link stays compared.
    def beside_the_link(root, job):
        plain(root, job)
        job["library_free"]["session"]["deny_roots"].append(str(tmp_path / "links" / "Logic"))

    four = _edited(reference, tmp_path / "four" / "job", beside_the_link)
    (tmp_path / "links").mkdir()
    (tmp_path / "links" / "job").symlink_to(four, target_is_directory=True)
    linked = identity.view(tmp_path / "links" / "job")
    assert linked == identity.view(four)
    denied = linked[JOB]["library_free"]["session"]["deny_roots"]
    assert denied == sorted([SHIPPED, str(tmp_path / "links" / "Logic")])


def test_a_server_session_is_compared_from_where_its_job_stands(built, tmp_path):
    reference = built(1)

    def served(work, earlier, fixed=()):
        """The session of a server with the work directory ``work`` around the job: it keeps
        its audit there, may read it, and denies the entries it held when the server started
        (``earlier``) and the roots ``fixed``; it names one denied root twice."""

        def edit(root, job):
            denied = [SHIPPED, *(str(work(root) / name) for name in earlier), SHIPPED, *fixed]
            job["library_free"]["session"] = {
                "status": "guarded",
                "violations": 0,
                "pid": 5 + len(earlier),
                "audit_file": str(work(root) / "library-free-audit.json"),
                "deny_roots": denied,
                "allowed_roots": [str(work(root))],
            }
            job["provenance"]["server"]["deny_roots"] = 1 + len(earlier)

        return edit

    def parent(root):
        return root.parent

    def above(root):  # an output directory the request named, three levels into the work one
        return root.parent.parent.parent

    one = _edited(reference, tmp_path / "first" / "job", served(parent, ["old-1", "old-2"]))
    two = _edited(reference, tmp_path / "second" / "runs" / "x" / "job", served(above, ["old"]))
    assert identity.compare(one, two)["identical"] is True
    for job in (one, two):
        found = identity.view(job)[JOB]
        assert found["library_free"]["session"] == {
            "status": "guarded",
            "violations": 0,
            "pid": identity.RUN,
            "audit_file": "<job>/../library-free-audit.json",
            "deny_roots": [SHIPPED],
            "allowed_roots": ["<job>/.."],
        }
        # The count of denied roots is masked only where the session lists the roots.
        assert found["provenance"]["server"]["deny_roots"] == identity.RUN

    # A root deeper in the work directory is no neighbour, and a denied directory around the
    # job decides what is denied: both are compared, as the paths they are.
    cache, around = str(tmp_path / "third" / "cache" / "old"), str(tmp_path)
    three = _edited(reference, tmp_path / "third" / "job", served(parent, [], [cache, around]))
    roots = identity.view(three)[JOB]["library_free"]["session"]["deny_roots"]
    assert roots == sorted([SHIPPED, cache, around])
    result = identity.compare(one, three)
    assert result["identical"] is False
    paths = {item["path"].split("[")[0] for item in result["differences"]}
    assert paths == {"library_free.session.deny_roots"}

    # One session, two outputs nested in its work directory, one explicit denial beside the
    # first: only the entries of the work directory are the guard's own, so both keep it.
    private = str(tmp_path / "w" / "n" / "private")
    session = served(lambda root: tmp_path / "w", ["old"], [private])
    nested = [_edited(reference, tmp_path / "w" / where, session) for where in ("n/A", "m/B")]
    for job in nested:
        roots = identity.view(job)[JOB]["library_free"]["session"]["deny_roots"]
        assert roots == sorted([SHIPPED, private])
    assert identity.compare(*nested)["identical"] is True

    def counted(root, job):
        job["provenance"]["server"]["deny_roots"] = 3

    result = identity.compare(reference, _edited(reference, tmp_path / "counted", counted))
    assert _places(result) == [
        (FROZEN, None, "provenance.server.deny_roots"),
        (JOB, None, "provenance.server.deny_roots"),
    ]


def test_only_generated_paths_and_diagnostics_are_rewritten(built, tmp_path):
    asked = "ask helper 2 (pid 5) about .staging-abcdefgh"
    scorer = f"{tmp_path}/one/../origami-score"  # outside both jobs, spelled through the first

    def noted(root, job):
        """A job with its own path in a note, in the request and in an external path spelled
        through its directory, and with an error and a log line that name its files."""
        notes = [f"{root}/b/x.yaml", f"{root},score", f"wrote {root}/b/x.yaml"]
        error = (
            f"HelperError: helper 2 (pid 4321) failed: {root}/b/.staging-k3_9zq0a/x.yaml "
            f"is not /elsewhere/b/.staging-k3_9zq0a/x.yaml nor .staging-longer_name/x.yaml, "
            f"not {root}-2/x.yaml nor /mnt{root}/x.yaml nor {root}.old nor {root}+data/x.yaml "
            f"nor {root}/../x.yaml nor {root}/b/../../x.yaml nor {root}//x.yaml in {root}/b/"
        )
        log = [f"   12.5s b NT: wrote {root}/b/x.yaml"]
        _rewrite(root / SECOND, lambda record: record.update(notes=notes, error=error, log=log))
        job["effective_request"] = {"description": asked, "output": f"{root}/b/x.yaml"}
        job["provenance"]["scorer"]["executable"] = scorer

    one = _edited(built(1), tmp_path / "one", noted)
    other = _edited(built(1), tmp_path / "elsewhere" / "deeper", noted)
    found = identity.view(one)
    seen = found[SECOND]
    # A note, a request and an executable's path stay as they are recorded, also where they
    # are, or begin like, a path of the job.
    assert seen["notes"] == [f"{one}/b/x.yaml", f"{one},score", f"wrote {one}/b/x.yaml"]
    assert found[JOB]["effective_request"] == {"description": asked, "output": f"{one}/b/x.yaml"}
    assert found[JOB]["provenance"]["scorer"]["executable"] == scorer
    assert found[FROZEN]["provenance"]["scorer"]["executable"] == scorer
    # The paths a build writes of its own files are read from the job,
    assert seen["logic_file"] == f"<job>/{LOGIC}" and found[JOB]["out_dir"] == "<job>"
    assert seen["library_free_audit"]["file"] == "<job>/audit/b_NT.json"
    # and an error and a log line lose the job's path wherever it stands between path
    # boundaries and leads into the job; an error also the random name of a staging directory
    # of the job and a helper's identity.
    assert seen["error"] == (
        "HelperError: a helper failed: <job>/b/.staging-*/x.yaml "
        "is not /elsewhere/b/.staging-k3_9zq0a/x.yaml nor .staging-longer_name/x.yaml, "
        f"not {one}-2/x.yaml nor /mnt{one}/x.yaml nor {one}.old nor {one}+data/x.yaml "
        f"nor {one}/../x.yaml nor {one}/b/../../x.yaml nor {one}//x.yaml in <job>/b/"
    )
    assert seen["log"] == ["b NT: wrote <job>/b/x.yaml"]
    result = identity.compare(one, other)  # what is not rewritten differs between two places
    assert _places(result) == [
        (SECOND, "b NT", "error"),
        (SECOND, "b NT", "notes[0]"),
        (SECOND, "b NT", "notes[1]"),
        (SECOND, "b NT", "notes[2]"),
        (JOB, None, "effective_request.output"),
    ]

    def placeholder(root, job):
        _rewrite(root / SECOND, lambda record: record.update(error="see <job>/b/x.yaml"))

    with pytest.raises(ValueError, match=f"{SECOND}: a text holds the placeholder '<job>'"):
        identity.view(_edited(built(1), tmp_path / "placeholder", placeholder))


def _kept(stdout, stderr=""):
    """The lines ``oracle.logic_check`` keeps of a build check's output: its two streams
    joined, read in text mode (a carriage return ends a line), the last six."""
    text = "".join(each.replace("\r\n", "\n").replace("\r", "\n") for each in (stdout, stderr))
    return text.strip().splitlines()[-6:]


def test_the_build_check_is_compared_by_its_summary_whatever_progress_it_drew(built, tmp_path):
    summary = "Total  4 solutions\nKeep   3 solutions\nReject 1 solutions\n"
    cleared = "\r" + " " * 50 + "\r"  # the checker clears its own progress line first
    done = "\r100%|##########| 1/1 [{}]"
    drawn = "\r  0%|          | 0/1 [00:00<?, ?it/s]" + done.format("00:00<00:00, 32.76it/s")
    # Without tqdm, TensileLite draws its own bar on the standard output, before the summary.
    fallback = "\r[#####     ]  50%\r[##########] 100% (0.3 secs elapsed)\n\b*\n"
    streams = {
        "bar": (cleared + summary, drawn + "\n"),
        "redrawn": (cleared + summary, drawn + done.format("00:01<00:00,  3.08it/s") + "\n"),
        "no bar": (cleared + summary, ""),
        "fallback first": (fallback + cleared + summary, ""),
        "fallback alone": (fallback + summary, ""),
        "slow": ("\rValidating library logic... 5s elapsed    " + cleared + summary, ""),
        "blank": (cleared + summary + "\n", "\n" + drawn + "\n"),
    }
    tails = {name: _kept(*pair) for name, pair in streams.items()}
    # The six lines kept differ: with a bar drawn again the total is no longer among them.
    assert tails["bar"][:4] == [
        "Total  4 solutions",
        "Keep   3 solutions",
        "Reject 1 solutions",
        "",
    ]
    assert tails["redrawn"][0] == "Keep   3 solutions" and len(tails["no bar"]) == 3
    assert tails["fallback first"][0] == "\b*" and tails["slow"][0].startswith("Validating")
    assert tails["fallback alone"][1] == "[##########] 100% (0.3 secs elapsed)"
    assert len({tuple(tail) for tail in tails.values()}) == len(tails)

    def checked(tail, **counts):
        def edit(root, job):
            check = {"status": "rejected", "exit": 1, "keep": 3, "reject": 1, "tail": tail}
            _rewrite(root / SECOND, lambda record: record.update(build_check={**check, **counts}))

        return edit

    jobs = {}
    for name, tail in tails.items():
        jobs[name] = _edited(built(1), tmp_path / name, checked(tail))
        seen = identity.view(jobs[name])[SECOND]["build_check"]
        assert seen["tail"] == ["Total  4 solutions", "Keep   3 solutions", "Reject 1 solutions"]
        assert identity.compare(jobs["bar"], jobs[name])["identical"] is True
    # What the check says besides its summary and its progress stays, in its order.
    said = "Chip-ID failures  1 files\n"
    tail = _kept(cleared + summary + said, "Error: one file failed\n" + drawn + "\n")
    told = _edited(built(1), tmp_path / "told", checked(tail))
    assert identity.view(told)[SECOND]["build_check"]["tail"] == [
        "Total  4 solutions",
        "Keep   3 solutions",
        "Reject 1 solutions",
        "Chip-ID failures  1 files",
        "Error: one file failed",
    ]
    result = identity.compare(jobs["bar"], told)
    assert _places(result) == [
        (SECOND, "b NT", "build_check.tail[3]"),
        (SECOND, "b NT", "build_check.tail[4]"),
    ]
    # Another count is a difference in the count and in the summary; a check that ended
    # without a summary keeps the lines it left.
    other = _kept(cleared + summary.replace("3", "2").replace("1 s", "2 s"), drawn + "\n")
    assert other[1:3] == ["Keep   2 solutions", "Reject 2 solutions"]
    fewer = _edited(built(1), tmp_path / "fewer", checked(other, keep=2, reject=2))
    paths = [item["path"] for item in identity.compare(jobs["bar"], fewer)["differences"]]
    assert paths == [
        "build_check.keep",
        "build_check.reject",
        "build_check.tail[1]",
        "build_check.tail[2]",
    ]
    died = ["Traceback (most recent call last):", "RuntimeError: no checker"]
    ended = _edited(built(1), tmp_path / "died", checked(died, keep=None, reject=None))
    assert identity.view(ended)[SECOND]["build_check"]["tail"] == died


def test_two_long_values_never_read_the_same(built, tmp_path, capsys):
    def noted(tail):
        def edit(root, job):
            _rewrite(root / SECOND, lambda record: record.update(notes="x" * 400 + tail))

        return edit

    one = _edited(built(1), tmp_path / "one", noted("a"))
    other = _edited(built(1), tmp_path / "other", noted("b"))
    (item,) = identity.compare(one, other)["differences"]
    assert (item["file"], item["path"]) == (SECOND, "notes")
    assert item["a"] != item["b"] and len(item["a"]) < 250
    assert item["a"].startswith('"xxx') and "403 characters of JSON" in item["a"]

    def zero(sign):
        def edit(root, job):
            _rewrite(
                root / SECOND, lambda record: record.update(regret=sign * 0.0, worst=float("nan"))
            )

        return edit

    one = _edited(built(1), tmp_path / "plus", zero(1.0))
    other = _edited(built(1), tmp_path / "minus", zero(-1.0))
    # A number that JSON cannot hold is written so that a view is valid JSON.
    assert identity.view(one)[SECOND]["worst"] == {identity.NONFINITE: "nan"}
    assert "NaN" not in json.dumps(identity.view(one), allow_nan=False)
    for argv in ([str(one), "--view"], [str(one), str(other), "--json"]):
        assert identity.main(argv) in (0, 1)
        json.loads(capsys.readouterr().out, parse_constant=pytest.fail)  # no NaN, no Infinity
    assert identity.compare(one, _edited(built(1), tmp_path / "again", zero(1.0)))["identical"]
    result = identity.compare(one, other)  # the digest and the walk agree on -0.0
    assert _places(result) == [(SECOND, "b NT", "regret")]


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
    with pytest.raises(ValueError, match="scope.json is not the scope the job and its freeze"):
        identity.view(rescoped)
    refused = (
        [str(job), str(edited)],
        [str(unfrozen)],
        [str(rescoped), str(job), "--json"],
        [str(tmp_path / "empty"), str(job)],
        [str(job / JOB)],
    )
    for argv in refused:
        assert identity.main(argv) == 2
        printed = capsys.readouterr()
        assert printed.out == "" and printed.err.startswith("identity: ")


def test_a_job_with_a_pipe_or_a_link_in_place_of_a_file_is_refused_at_once(built, tmp_path, capsys):
    def replaced(name, make):
        """A copy of a job in which ``make(path)`` puts something else in place of a file."""
        copy = tmp_path / name.replace("/", "-")
        shutil.copytree(built(1), copy, symlinks=True)
        (copy / name).parent.chmod(0o755)
        (copy / name).unlink()
        make(copy / name)
        return copy

    def refused(copy):
        """The command's status for ``copy``, from a thread: a pipe that is opened is read
        for ever, and the test must end either way."""
        status = []
        thread = threading.Thread(target=lambda: status.append(identity.main([str(copy)])))
        thread.daemon = True
        thread.start()
        thread.join(120)
        return status

    for name in (freeze.LIST, "audit/b_NN.json", FIRST, LOGIC, JOB):
        copy = replaced(name, os.mkfifo)
        assert refused(copy) == [2], f"{name}: a pipe was opened"
        assert "is not a regular file" in capsys.readouterr().err or name == JOB
    kept = tmp_path / "scope-kept.json"
    kept.write_text((built(1) / identity.SCOPE).read_text())
    linked = replaced(identity.SCOPE, lambda path: path.symlink_to(kept))
    with pytest.raises(ValueError, match="scope.json is not a regular file"):
        identity.view(linked)
    # A freeze that names another file as its job record would have that one read.
    forged = tmp_path / "another-record"
    shutil.copytree(built(1), forged, symlinks=True)
    for name in (FROZEN, freeze.MARK):
        (forged / name).chmod(0o644)
    document = json.loads((forged / FROZEN).read_text())
    document["job_record"] = {"file": identity.SCOPE, "sha256": _sha(forged / identity.SCOPE)}
    (forged / FROZEN).write_text(json.dumps(document, indent=1, sort_keys=True) + "\n")
    (forged / freeze.MARK).write_text(_sha(forged / FROZEN) + "\n")
    with pytest.raises(ValueError, match="does not seal zero-shot-job.json as its job record"):
        identity.view(forged)


def test_only_a_difference_exits_with_one(built, monkeypatch, capsys):
    one, other = built(1), built(3)

    def broken(job):
        raise RuntimeError("an error the tool does not expect")

    monkeypatch.setattr(identity, "view", broken)
    assert identity.main([str(one), str(other)]) == 2
    printed = capsys.readouterr()
    assert printed.out == "" and printed.err.startswith("identity: RuntimeError: an error")


def test_a_job_whose_audits_or_records_do_not_account_for_it_is_refused(built, tmp_path):
    refused = harness.REFUSE_ALL

    def unclean(root, job):
        _rewrite(
            root / "audit" / f"{refused}_NN.json", lambda audit: audit.update(library_free=False)
        )

    def another_process(root, job):
        _rewrite(
            root / "audit" / f"{refused}_NN.json", lambda audit: audit.update(pid=audit["pid"] + 1)
        )

    for name, edit in (("unclean", unclean), ("process", another_process)):
        changed = _edited(built(1), tmp_path / name, edit)
        with pytest.raises(
            ValueError, match=f"{FAILED}: its library-free audit is not sealed, clean"
        ):
            identity.view(changed)

    def unclean_helper(root, job):
        audit = root / "audit" / f"{refused}_NN.helper-1.json"
        _rewrite(audit, lambda document: document.update(violations=[{"path": "/x"}]))

    def another_helper(root, job):
        audit = root / "audit" / f"{refused}_NN.helper-2.json"
        _rewrite(audit, lambda document: document.update(pid=document["pid"] + 1))

    def unclean_summary(root, job):  # what the helper told its library, against its own audit
        def change(record):
            record["library_free_audit"]["helpers"][0]["audit"]["library_free"] = False

        _rewrite(root / FAILED, change)

    for name, edit, why in (
        ("helper", unclean_helper, "helper 1 has no sealed, clean audit"),
        ("helper-pid", another_helper, "helper 2 has the audit of another process"),
        ("helper-summary", unclean_summary, "helper 1 reported an audit that is not clean"),
    ):
        changed = _edited(built(3, pool=2), tmp_path / name, edit)
        with pytest.raises(ValueError, match=f"{FAILED}: {why}"):
            identity.view(changed)

    def orphan(root, job):  # an audit that the build reports and no record lists
        shutil.copy(root / "audit" / "b_NN.json", root / "audit" / "b_extra.json")
        job["written"]["audit/b_extra.json"] = None

    changed = _edited(built(1), tmp_path / "orphan", orphan)
    with pytest.raises(ValueError, match="audit/b_extra.json: an audit of no worker or helper"):
        identity.view(changed)

    def unlisted(root, job):
        del job["libraries"][-1]

    changed = _edited(built(1), tmp_path / "unlisted", unlisted)
    with pytest.raises(ValueError, match="record_TT.json: a record of no row of the job"):
        identity.view(changed)

    def twice(root, job):
        job["libraries"].append(dict(job["libraries"][-1]))

    changed = _edited(built(1), tmp_path / "twice", twice)
    with pytest.raises(ValueError, match=f"no record, or two rows, of {refused} TT"):
        identity.view(changed)

    def no_verdict(root, job):
        job["verdict"] = {"status": "failed", "reasons": []}

    changed = _edited(built(1), tmp_path / "verdict", no_verdict)
    with pytest.raises(ValueError, match="does not hold the verdict the freeze sealed"):
        identity.view(changed)

    def another_detail(root, job):  # the job's own summary of its rows' errors
        job["detail"] = job["detail"].replace("refused", "accepted", 1)

    changed = _edited(built(1), tmp_path / "detail", another_detail)
    with pytest.raises(ValueError, match="its detail is not the errors of its rows"):
        identity.view(changed)

    def unpublished(root, job):  # a failed library that claims a validated file
        _rewrite(root / FAILED, lambda record: record.update(validation={"sha256": "0" * 64}))

    changed = _edited(built(1), tmp_path / "unpublished", unpublished)
    with pytest.raises(ValueError, match=f"{FAILED}: it names a logic file that the job does not"):
        identity.view(changed)


def test_a_freeze_that_verifies_but_does_not_account_for_its_libraries_is_refused(built, tmp_path):
    job = built(1)

    def one_record_twice(root, document):  # the first library's file under the second's record
        document["published"][0]["record"] = document["published"][1]["record"]

    def no_uids(root, document):
        del document["published"][2]["solution_uids"]

    def another_library(root, document):
        document["published"][0]["layout"] = "TT"

    def another_hash(root, document):
        document["published"][0]["record_sha256"] = "0" * 64

    def another_audit(root, document):
        document["published"][0]["audit"] = document["published"][1]["audit"]

    def another_verdict(root, document):
        document["verdict"] = {"status": "complete", "reasons": []}

    def no_manifest(root, document):  # the files the workers reported writing
        _rewrite(root / JOB, lambda record: record.update(written={}))

    def another_count(root, document):
        _rewrite(root / JOB, lambda record: record["libraries"][0].update(kernels=5))

    def another_path(root, document):
        _rewrite(root / JOB, lambda record: record["libraries"][0].update(logic_file="/x.yaml"))

    disagree = f"{FIRST}: the freeze entry, the row and the record disagree"
    cases = (
        (one_record_twice, "its published libraries are not its rows with a logic file"),
        (no_uids, "b/record_TN.json: the freeze does not list its SolutionUIDs"),
        (another_library, disagree),
        (another_hash, disagree),
        (another_audit, disagree),
        (another_count, disagree),
        (another_path, disagree),
        (another_verdict, "does not hold the verdict the freeze sealed"),
        (no_manifest, "the files its workers wrote are not the files it seals"),
    )
    for forge, why in cases:
        forged = _forged(job, tmp_path / forge.__name__, forge)
        with pytest.raises(ValueError, match=why):
            identity.view(forged)

    def no_forms(root, document):  # the gate names form rows; the file is gone
        (root / identity.FORMS).unlink()
        del document["records"][identity.FORMS]

    def no_hash(root, document):
        _rewrite(root / JOB, lambda record: record["coverage"]["variants"].pop("rows_sha256"))

    def empty_hash(root, document):
        no_forms(root, document)
        _rewrite(root / JOB, lambda record: record["coverage"]["variants"].update(rows_sha256=""))

    with_forms = _edited(job, tmp_path / "forms", _with_mx_and_forms)
    for forge in (no_forms, no_hash, empty_hash):
        forged = _forged(with_forms, tmp_path / forge.__name__, forge)
        with pytest.raises(ValueError, match="is not the form rows the gate recorded"):
            identity.view(forged)


def test_a_logic_file_that_does_not_hold_each_uid_once_and_plainly_is_refused(built, tmp_path):
    def laid_out(change):
        """A job whose logic files are block mappings with unquoted ``0u`` UIDs, one of them
        changed by ``change(text)`` so that PyYAML still reads the same UIDs from it."""

        def edit(root, job):
            number = 0
            for path in sorted(root.glob("b/*.yaml")):
                document = yaml.safe_load(path.read_text())
                record = next(path.parent.glob(f"record_{path.stem[-2:]}.json"))
                text = record.read_text()
                for index, solution in enumerate(document["Solutions"]):
                    number += 1
                    text = text.replace(solution["SolutionUID"], f"0uK{number}")
                    document["Solutions"][index] = {
                        "SolutionUID": f"0uK{number}",
                        "a": solution["a"],
                    }
                record.write_text(text)
                dumped = yaml.safe_dump(document, default_flow_style=False, sort_keys=False)
                if path.name.endswith("_NN.yaml"):
                    assert "- SolutionUID: 0uK1\n  a: " in dumped
                    original, dumped = dumped, change(dumped)
                    assert dumped != original
                    assert freeze._solutions_in(dumped.encode())[0] == "0uK1"
                path.write_text(dumped)

        return edit

    first, second = "- SolutionUID: 0uK1\n", "- SolutionUID: 0uK2\n"
    cases = {
        "block": lambda text: text.replace(first, "- SolutionUID: |- # a note\n    0uK1\n"),
        "anchor": lambda text: text.replace(first, "- SolutionUID: &uid 0uK1\n"),
        "tag": lambda text: text.replace(first, "- SolutionUID: !!str 0uK1\n"),
        "alias": lambda text: text.replace(first, "- name: &uid 0uK1\n  SolutionUID: *uid\n"),
        "twice": lambda text: text.replace(first, "- SolutionUID: 0uK99\n  SolutionUID: 0uK1\n"),
        "merge": lambda text: text.replace(first, "- <<: {SolutionUID: 0uK1}\n"),
        "padded": lambda text: text.replace(first, "- SolutionUID: '0uK1'  # the first\n"),
        "row alias": lambda text: text.replace(
            "Solutions:\n", "Row: &row {SolutionUID: 0uK1}\nSolutions:\n"
        ).replace(first + text.split(first)[1].split("- SolutionUID")[0], "- *row\n"),
        "list alias": lambda text: text.replace("Solutions:\n", "Kept: &list\n")
        + "Solutions: *list\n",
        "nested alias": lambda text: text.replace(
            first, first + "  other: &row {SolutionUID: 0uK2}\n"
        ).replace(second + text.split(second)[1].split("- SolutionUID")[0], "- *row\n"),
    }
    for name, change in cases.items():
        changed = _edited(built(1), tmp_path / name, laid_out(change))
        if name == "padded":  # a quoted UID and a comment after it are the UID alone
            lines = identity.view(changed)[f"b/{harness.ARCH}_Stub_b_NN.yaml"]
            assert lines[2] == "- SolutionUID: uid 0  # the first"
            continue
        with pytest.raises(ValueError, match=f"b/{harness.ARCH}_Stub_b_NN.yaml: "):
            identity.view(changed)


def test_solution_uids_need_the_decoder_and_follow_the_planned_order(built, tmp_path, monkeypatch):
    def reordered(root, job):  # the plan lists the second library first
        job["libraries"][0], job["libraries"][1] = job["libraries"][1], job["libraries"][0]

    changed = _edited(built(1), tmp_path / "reordered", reordered)
    found = identity.view(changed)
    assert found[SECOND]["kernels"][0]["solution_uid"] == "uid 0"
    assert found[FIRST]["kernels"][0]["solution_uid"] == "uid 4"
    assert found[LOGIC][2].startswith("- {SolutionUID: uid 0, ")
    assert identity.compare(built(1), changed)["identical"] is False
    monkeypatch.setitem(sys.modules, "tensilelite.SolutionIdGen", None)  # it cannot be imported
    with pytest.raises(ValueError, match="TensileLite's SolutionUID decoder cannot be imported"):
        identity.view(built(1))


# --- the table ---------------------------------------------------------------------------------


def _everything(root, job):
    """A job in which every rule of ``RUN_DEPENDENT`` has something to normalize, at every
    key a rule names."""
    _with_mx_and_forms(root, job)
    _scattered(root, job)
    session = job["library_free"]["session"]
    session["audit_file"] = str(root.parent / "library-free-audit.json")
    session["allowed_roots"] = [str(root), str(root.parent)]
    job["timing"]["discovery"] = {"matrix": {"wall_s": 1.5, "computed": True, "in_run": True}}
    failed = "HelperError: helper 1 (pid 99) died while computing"
    for row in (job["libraries"][-1], job["mx_libraries"][0]):
        row["error"] = failed
    rows = [*job["libraries"], *job["mx_libraries"]]
    errors = [f"{row['mx'] or row['type'] + ' ' + row['layout']}: {row['error']}" for row in rows]
    job["detail"] = "; ".join(error for error, row in zip(errors, rows) if row["error"])[:2000]
    job["always_on"]["unmet"] = [{"type": harness.REFUSE_ALL, "layout": "TT", "failed": failed}]

    def check(record):
        output = ["Keep   4 solutions", "Reject 0 solutions", ""]
        bars = ["  0%|          | 0/1 [00:00<?, ?it/s]", "100%|####| 1/1 [00:00<00:00, 32it/s]"]
        check = {"status": "accepted", "keep": 4, "reject": 0, "tail": [*output, *bars]}
        record["build_check"] = check
        record["log"] = ["     2.5s b NN: 24 seeds", "   12.25s b NN: written"]
        record["error"] = failed
        record["validation"]["detail"] = f"checked in {root}/b/.staging-k3_9zq0a/x.yaml"

    _rewrite(root / FIRST, check)


def _explaining(kind, path):
    """The rule of the table that covers ``path`` in a document of ``kind``, matched here and
    not by the tool; None if the table has none."""
    found = []
    for rule in identity.RUN_DEPENDENT:
        if kind not in rule.where:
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


def _changes(raw, seen, kind, path=()):
    """What a view (``seen``) changed in the document it was made from: the key path of each
    value that differs or is gone."""
    rule = _explaining(kind, path) if path else None
    if rule is not None and rule.how in WHOLE:
        if raw != seen:
            yield path
    elif isinstance(raw, dict) and isinstance(seen, dict):
        assert set(seen) <= set(raw), (path, set(seen) - set(raw))  # a view adds nothing
        for key, value in raw.items():
            if key in seen:
                yield from _changes(value, seen[key], kind, (*path, key))
            else:
                yield (*path, key)
    elif isinstance(raw, list) and isinstance(seen, list) and len(raw) == len(seen):
        for index, (value, other) in enumerate(zip(raw, seen)):
            yield from _changes(value, other, kind, (*path, index))
    elif raw != seen or type(raw) is not type(seen):
        yield path


def test_the_table_is_exactly_what_a_view_normalizes(built, tmp_path):
    hows = {
        value
        for name, value in vars(identity).items()
        if name.isupper() and isinstance(value, str) and value in identity._HOW
    }
    for rule in identity.RUN_DEPENDENT:
        assert rule.how in hows and rule.where and len(rule.reason.strip()) > 8, rule
        assert identity.LOGIC not in rule.where or rule.how == identity.ORDINAL  # else it is text
    assert hows == {rule.how for rule in identity.RUN_DEPENDENT}
    places = [(rule.where, rule.path, rule.how) for rule in identity.RUN_DEPENDENT]
    assert len(set(places)) == len(places)
    rows = identity.normalized()
    assert [row["reason"] for row in rows] == [rule.reason for rule in identity.RUN_DEPENDENT]
    assert json.loads(json.dumps(rows)) == rows
    job = _edited(built(3, pool=2), tmp_path / "all" / "job", _everything)
    found = identity.view(job)
    # The view holds the job record, the freeze record, the scope, every library record and
    # every published logic file, and nothing else.
    records = {path.relative_to(job).as_posix() for path in job.glob("*/record_*.json")}
    logic = {path.relative_to(job).as_posix() for path in job.glob("b/*.yaml")}
    assert len(records) == 8 and len(logic) == 4
    assert set(found) == {JOB, FROZEN, identity.SCOPE, identity.FORMS} | records | logic
    assert all(rule.path for rule in identity.RUN_DEPENDENT)  # no rule for any text
    used = set()
    reached = {}  # the keys a rule that names several was used at, by rule and position
    (ordinal,) = [rule for rule in identity.RUN_DEPENDENT if identity.LOGIC in rule.where]
    number = 0
    for name in sorted(found, key=lambda name: (name not in logic, name)):
        text = (job / name).read_text()
        if name in logic:
            # Exactly the SolutionUID of each solution is replaced, in file order.
            for uid in freeze._solution_uids(job / name):
                assert text.count(f"SolutionUID: '{uid}'") == 1
                text = text.replace(f"SolutionUID: '{uid}'", f"SolutionUID: uid {number}")
                number += 1
            assert found[name] == text.split("\n")
            used.add(ordinal)
            continue
        kind = identity.LIBRARY if name in records else name
        for change in _changes(json.loads(text), found[name], kind):
            rule = _explaining(kind, change)
            assert rule is not None, f"{name}: {change} is normalized without a rule and a reason"
            assert kind in rule.where
            used.add(rule)
            for position, want in enumerate(rule.path):
                if isinstance(want, tuple):
                    reached.setdefault((rule, position), set()).add(change[position])
    # Every rule normalized something here, at every key it names: a new rule, or a new key
    # of one, needs a job that shows what it is for.
    assert used == set(identity.RUN_DEPENDENT)
    several = {
        (rule, position): set(want)
        for rule in identity.RUN_DEPENDENT
        for position, want in enumerate(rule.path)
        if isinstance(want, tuple)
    }
    assert reached == several


def test_the_module_names_no_architecture_and_writes_nothing(built, tmp_path):
    source = Path(identity.__file__).read_text(encoding="utf-8")
    assert not re.search(r"gfx\d", source)
    # A view and a comparison leave a job as they found it, byte for byte and mode for mode.
    job = _edited(built(3, pool=2), tmp_path / "job")

    def state():
        paths = sorted(job.rglob("*"))
        return [
            (str(path), path.stat().st_mode, path.stat().st_mtime_ns)
            + ((_sha(path),) if path.is_file() else ())
            for path in [job, *paths]
        ]

    before = state()
    assert identity.compare(job, built(1))["identical"] is True
    assert identity.main([str(job), "--view"]) == 0
    assert state() == before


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
    line = r"'- \{SolutionUID: uid 4, a: \d+, b: \d+\}'"
    assert re.fullmatch(rf"  {re.escape(LOGIC)} \(b NT\): line 3: {line} \| {line}", printed[1])
    assert identity.main([str(one), str(changed), "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == identity.compare(one, changed)
    with pytest.raises(SystemExit) as stopped:  # a usage error, as argparse reports one
        identity.main([str(one), str(changed), "--view"])
    assert stopped.value.code == 2 and "--view takes one job" in capsys.readouterr().err
