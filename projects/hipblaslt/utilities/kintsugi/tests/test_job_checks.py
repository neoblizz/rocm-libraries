# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A job's gate and freeze check the libraries' files in any number of worker processes with
the result of one: the freeze files byte for byte, every refusal with its text, and the first
one in the libraries' order.

Real spawned check processes (``job_check_cases``) on jobs of the stub harness
(``parallel_harness``) and of the fake workers. No generator, scorer or GPU.
"""

import contextlib
import datetime
import hashlib
import json
import os
import re
import stat
import threading
import types
from pathlib import Path

import pytest
import yaml
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, freeze, mx

from . import job_check_cases as cases
from . import parallel_harness as harness
from . import zeroshot_fakes as fakes

ARCH = harness.ARCH
FILES = (freeze.LIST, freeze.RECORD, freeze.MARK)
LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
LAYOUTS = ("NN", "NT", "TN", "TT")
DIED = "the process checking it died before it answered"
MX_LABEL = "f8->bf16/f32"
# The logic and configuration files the generator's tests keep.
FIXTURES = Path(__file__).resolve().parents[3] / "tensilelite/tensilelite/Kintsugi/tests/fixtures"


@pytest.fixture(autouse=True)
def one_time(monkeypatch):
    """A freeze records when it was made: every freeze of a test is made at one time."""
    when = datetime.datetime(2026, 12, 25, 12, tzinfo=datetime.timezone.utc)

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return when

    clock = types.SimpleNamespace(datetime=Clock, timezone=datetime.timezone)
    monkeypatch.setattr(freeze, "datetime", clock)


@pytest.fixture
def machine(monkeypatch):
    """A machine with 8 usable CPUs, plenty of memory and descriptors and no operator or Slurm
    setting."""
    monkeypatch.setattr(budget_module, "_available", lambda: 8)
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 20)
    monkeypatch.setattr(budget_module, "_files", lambda: None)
    for name in (budget_module.LIMIT_VARIABLE, budget_module.WORKER_MEMORY_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)


@pytest.fixture
def grants(monkeypatch):
    """Every claim of a budget's slots: ``[wanted, granted, held meanwhile, held after]``."""
    found, slots = [], budget_module.Budget.slots

    @contextlib.contextmanager
    def watched(self, wanted=None, cancelled=None):
        claim = [wanted]
        found.append(claim)
        try:
            with slots(self, wanted, cancelled) as count:
                claim += [count, self._used]
                yield count
        finally:
            claim.append(self._used)

    monkeypatch.setattr(budget_module.Budget, "slots", watched)
    return found


def _job(tmp_path, monkeypatch, labels=("a", "b"), failures=None, workers=4, name="job"):
    """``(root, result)`` of a job of the stub harness, built by real library workers."""
    harness.install(monkeypatch, labels)
    harness.steer(monkeypatch, 0, failures)
    result = harness.build(tmp_path / name / "job", workers)
    return Path(result["out_dir"]), result


def _thaw(root):
    """Undo the freeze of a test's own job: writable again, without the freeze files."""
    for path in [root, *root.rglob("*")]:
        path.chmod(path.stat().st_mode | stat.S_IWUSR)
    for name in FILES:
        (root / name).unlink(missing_ok=True)


def _sealed(root):
    """The job record the build wrote and its sha256: what its freeze was given."""
    data = (root / freeze.JOB).read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def _state(root):
    """The bytes of the freeze files, and the mode of everything in the job."""
    files = {name: (root / name).read_bytes() for name in FILES if (root / name).exists()}
    modes = {
        path.relative_to(root).as_posix(): stat.S_IMODE(path.stat().st_mode)
        for path in sorted(root.rglob("*"))
    }
    return files, modes


def _refreeze(root, workers):
    """``(outcome, freeze files, modes)`` of freezing the job again from its record, its
    libraries checked where ``workers`` says."""
    _thaw(root)
    result, sha256 = _sealed(root)
    with coverage.checking(workers):
        return freeze.freeze(root, result, sha256), *_state(root)


def _refusal(root, workers):
    """Why the job's freeze is refused; nothing may be written or made read-only."""
    _thaw(root)
    result, sha256 = _sealed(root)
    before = _state(root)
    with coverage.checking(workers), pytest.raises(freeze.FreezeError) as refused:
        freeze.freeze(root, result, sha256)
    assert _state(root) == before and not before[0]
    return str(refused.value)


def _row(root, label, layout):
    rows = _sealed(root)[0]["libraries"]
    return next(row for row in rows if (row["type"], row["layout"]) == (label, layout))


def _ran(notes):
    """The processes that noted a check, and the notes removed."""
    found = {int(note.name) for note in notes.iterdir()}
    for note in notes.iterdir():
        note.unlink()
    return found


# --- the checks: answers by position, in processes on a budget's slots ------------------------


def test_answers_are_placed_by_position_not_by_completion():
    calls = [(index, "slow" if index < 2 else None) for index in range(8)]
    here = coverage.checked(None, cases.answer, calls)
    assert here == [(index, os.getpid()) for index in range(8)]
    for workers in (2, 8, 20):
        found = coverage.checked(workers, cases.answer, calls)
        assert [position for position, _ in found] == list(range(8)), workers
        assert os.getpid() not in {pid for _, pid in found}
    # One worker, or one call: no process is started for it.
    assert coverage.checked(1, cases.answer, calls[2:]) == here[2:]
    assert coverage.checked(8, cases.answer, calls[2:3]) == here[2:3]
    assert coverage.checked(8, cases.answer, []) == []


@pytest.mark.parametrize("workers", [None, 1, 4])
def test_the_error_raised_is_the_one_of_the_first_call_in_order(workers):
    # The later failure answers first; the calls before the first failure are slow too.
    calls = [(0, "slow"), (1, None), (2, "slow-raise"), (3, None), (4, "raise"), (5, None)]
    with pytest.raises(ValueError, match="^check 2 failed$"):
        coverage.checked(workers, cases.answer, calls)


def test_a_check_process_that_dies_fails_the_checks_closed(tmp_path):
    files = [tmp_path / f"{index}.yaml" for index in range(4)]
    calls = [(0, "die"), (1, None), (2, None), (3, None)]
    with fakes.session(tmp_path) as active, pytest.raises(coverage.CheckDied) as died:
        coverage.checked(3, cases.answer, calls, files)
    assert died.value.position == 0 and isinstance(died.value, coverage.CoverageError)
    assert str(died.value) == f"the process checking {files[0]} died before it answered"
    # The session's audit holds the processes, none of them as fully reported.
    assert 1 <= len(active.children) <= 3
    assert not any(child["complete"] for child in active.children.values())


def test_a_budget_lends_the_checks_its_slots_only_while_they_run(
    tmp_path, monkeypatch, machine, grants
):
    shared = budget_module.Budget(6)
    files = [tmp_path / f"{index}.yaml" for index in range(6)]
    for path in files:
        path.write_bytes(b"0123456789")
    calls = [(index, None) for index in range(6)]

    def claim():  # as a build claims: within its own cap on the budget
        return shared.slots(4)

    monkeypatch.setattr(coverage, "POOLED_BYTES", 60)
    with fakes.session(tmp_path) as active:
        found = coverage.checked(claim, cases.answer, calls, files)
    assert [position for position, _ in found] == list(range(6))
    assert grants == [[4, 4, 4, 0]]  # four slots held while the processes ran, then none
    # Never more processes than slots, each under the session's rules and in its audit.
    pids = {pid for _, pid in found}
    assert os.getpid() not in pids and pids <= set(active.children)
    assert 1 <= len(active.children) <= 4
    assert all(child["complete"] for child in active.children.values())
    assert not active.violations
    # Files too small to pay for processes: nothing is claimed, the checks run here.
    monkeypatch.setattr(coverage, "POOLED_BYTES", 61)
    assert coverage.checked(claim, cases.answer, calls, files) == [
        (index, os.getpid()) for index in range(6)
    ]
    assert len(grants) == 1
    # A claim that is granted one slot holds it while this process checks.
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    found = coverage.checked(lambda: shared.slots(1), cases.answer, calls, files)
    assert found == [(index, os.getpid()) for index in range(6)] and grants[1] == [1, 1, 1, 0]
    with shared.slots() as free:
        assert free == 6


def test_what_is_stated_around_a_check_is_its_worker_count_on_that_thread_only():
    calls = [(index, None) for index in range(4)]
    here = [(index, os.getpid()) for index in range(4)]
    found = {}

    def elsewhere():
        found["thread"] = coverage.checked(None, cases.answer, calls)

    with coverage.checking(3):
        pooled = coverage.checked(None, cases.answer, calls)
        assert coverage.checked(1, cases.answer, calls) == here  # a count the caller names
        with coverage.checking(None):
            assert coverage.checked(None, cases.answer, calls) == here
        again = coverage.checked(None, cases.answer, calls)
        thread = threading.Thread(target=elsewhere)
        thread.start()
        thread.join()
    for answers in (pooled, again):
        assert [position for position, _ in answers] == list(range(4))
        assert os.getpid() not in {pid for _, pid in answers}
    assert found["thread"] == here and coverage.checked(None, cases.answer, calls) == here


def test_a_claim_cancelled_while_it_waits_for_a_slot_runs_no_check(tmp_path, monkeypatch, machine):
    shared = budget_module.Budget(2)
    files = [tmp_path / "0.yaml", tmp_path / "1.yaml"]
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)

    def claim():  # of a job that is cancelled
        return shared.slots(None, lambda: True)

    with shared.slots() as held:  # another build holds every slot
        assert held == 2
        with pytest.raises(Cancelled):
            coverage.checked(claim, cases.answer, [(0, None), (1, None)], files)
    with shared.slots() as free:
        assert free == 2


# --- the freeze --------------------------------------------------------------------------------


def test_a_freeze_is_the_same_bytes_in_any_number_of_processes(tmp_path, monkeypatch):
    root, result = _job(tmp_path, monkeypatch, LABELS, {"b NT": "raise"}, workers=3)
    built = (result["freeze"], *_state(root))
    assert built[0]["libraries"] == 7 and sorted(built[1]) == sorted(FILES)
    notes = tmp_path / "notes"
    notes.mkdir()
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    # The first two libraries answer after the others.
    cases.steer(monkeypatch, {"notes": str(notes), "a NN": "slow", "a NT": "slow"})
    for workers in (None, 1, 2, 5):
        assert _refreeze(root, workers) == built, workers
        assert freeze.verify(root)["status"] == "verified"
        ran = _ran(notes)
        if workers in (None, 1):
            assert ran == {os.getpid()}
        else:
            assert ran and os.getpid() not in ran and len(ran) <= workers
    # What a process sealed is what verification finds: an edited file is still caught.
    logic = Path(_row(root, "b", "TT")["logic_file"])
    logic.chmod(0o600)
    logic.write_bytes(logic.read_bytes() + b"# edited\n")
    assert freeze.verify(root)["detail"] == f"{logic.relative_to(root).as_posix()}: content changed"


def test_a_callers_freeze_runs_in_its_own_process(tmp_path, monkeypatch, grants):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    notes = tmp_path / "notes"
    notes.mkdir()
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    cases.steer(monkeypatch, {"notes": str(notes)})
    _thaw(root)
    record, sha256 = _sealed(root)
    # Nothing is stated around the call: no claim, no process, whatever the job's size.
    assert (freeze.freeze(root, record, sha256), *_state(root)) == built
    assert _ran(notes) == {os.getpid()} and grants == []


def _damage(root, label, layout, kind):
    """Edit a published library after its worker returned, in one of the ways a freeze refuses."""
    logic = Path(_row(root, label, layout)["logic_file"])
    record = logic.parent / f"record_{layout}.json"
    audit = root / "audit" / f"{label}_{layout}.json"
    if kind == "bytes":
        logic.write_bytes(logic.read_bytes() + b"# edited\n")
    elif kind == "record":
        record.unlink()
    elif kind == "kernels":
        stored = json.loads(record.read_text())
        stored["kernels"] = stored["kernels"][:-1]
        record.write_text(json.dumps(stored))
    else:
        stored = json.loads(audit.read_text())
        audit.write_text(json.dumps(dict(stored, library_free=False)))


@pytest.mark.parametrize(
    "kind, reason",
    [
        ("bytes", "the file's bytes are not the ones the worker validated and published"),
        ("record", "unreadable record, audit or logic file: [Errno 2] No such file or directory"),
        ("kernels", "the kernel counts of the row, the worker record and its kernel list differ"),
        ("audit", "the worker's library-free audit is not clean"),
    ],
)
def test_a_refused_freeze_names_the_first_library_in_any_number_of_processes(
    tmp_path, monkeypatch, kind, reason
):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    for label, layout in (("a", "NT"), ("b", "TT")):  # the second library and the last
        _damage(root, label, layout, kind)
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"a NN": "slow", "a NT": "slow"})  # the last one answers first
    serial = _refusal(root, None)
    assert serial.startswith(f"a NT: {reason}")
    for workers in (1, 2, 8):
        assert _refusal(root, workers) == serial, workers


@pytest.mark.parametrize("kind", ["record", "logic"])
def test_an_error_that_is_no_refusal_is_the_same_error_from_a_process(tmp_path, monkeypatch, kind):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    logic = Path(_row(root, "a", "NT")["logic_file"])
    if kind == "record":
        (logic.parent / "record_NT.json").write_text("[]")  # no record of a library
    else:
        logic.write_text("Solutions: [1, 2\n")  # not YAML
    result, sha256 = _sealed(root)
    raised = []
    for workers in (None, 3):
        with coverage.checking(workers), pytest.raises((AttributeError, yaml.YAMLError)) as error:
            freeze.freeze(root, result, sha256)
        raised.append((type(error.value), str(error.value)))
        assert not any((root / name).exists() for name in FILES)
    assert raised[0] == raised[1] and raised[0][1]


def test_a_check_process_that_dies_refuses_the_freeze(tmp_path, monkeypatch):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"a NN": "die"})
    assert _refusal(root, 3) == f"a NN: {DIED}"
    cases.steer(monkeypatch, {"b TN": "die"})
    with fakes.session(tmp_path) as active:
        reason = _refusal(root, 8)
    # The library named is the first, in order, that was left without an answer.
    assert re.fullmatch(rf"[ab] (NN|NT|TN|TT): {re.escape(DIED)}", reason)
    assert active.children and not any(c["complete"] for c in active.children.values())
    assert not active.violations
    # The death left nothing behind: the job freezes as its build froze it.
    cases.steer(monkeypatch, {})
    assert _refreeze(root, 3) == built


# --- a build -----------------------------------------------------------------------------------


def test_a_build_checks_its_libraries_on_its_budget_and_gives_the_same_job(
    tmp_path, monkeypatch, grants
):
    gated = []
    harness.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, 0, {"b NT": "raise"})
    gate = coverage.report

    def report(*arguments, **options):
        gated.append((sorted(options), getattr(coverage._CHECKING, "workers", None)))
        return gate(*arguments, **options)

    def build(name):
        return harness.build(tmp_path / name / "job", 3)

    monkeypatch.setattr(coverage, "report", report)
    serial = build("serial")
    # A job this small claims nothing: its files are checked in the build's process.
    assert grants == []
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    pooled = build("pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert pooled["freeze"]["libraries"] == 7 and pooled["timing"]["freeze_check"] == "verified"
    # The freeze claimed the build's slots, within its cap, and gave them back. (The
    # harness's gate reads no file. The same claim is stated around it, and its arguments
    # are the ones it always had.)
    (wanted, granted, held, after), (options, claim) = grants[0], gated[-1]
    assert len(grants) == 1 and wanted == 3 and 1 <= granted <= 3
    assert (held, after) == (granted, 0)
    assert claim.args[0] == 3 and isinstance(claim.func.__self__, budget_module.Budget)
    assert "workers" not in options
    assert getattr(coverage._CHECKING, "workers", None) is None  # stated for the build only
    stage = {entry["stage"]: entry for entry in pooled["timing"]["stages"]}["freeze"]
    assert stage["processes_started"] in (None, *range(1, granted + 1))
    before = {entry["stage"]: entry for entry in serial["timing"]["stages"]}["freeze"]
    assert before["processes_started"] in (None, 0)


def test_a_withdrawn_job_is_the_same_with_its_checks_on_the_budget(tmp_path, monkeypatch, grants):
    failures = {"a TN": "die"}  # a worker without an audit withdraws every library
    serial = _job(tmp_path, monkeypatch, failures=failures, name="serial")[1]
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    root, pooled = _job(tmp_path, monkeypatch, failures=failures, name="pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert all(row["logic_file"] is None for row in pooled["libraries"])
    assert pooled["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert "freeze" not in pooled and not any((root / name).exists() for name in FILES)
    assert grants == []  # no published library: nothing to check


def test_a_build_records_the_refusal_of_a_check_process(tmp_path, monkeypatch, grants):
    # Fake library workers, real check processes: the second library's record disagrees.
    fakes.install(monkeypatch, ("a", "b"), overrides={("a", "NT"): {"kernel_count": 3}}, arch=ARCH)
    serial = harness.build(tmp_path / "serial" / "job", 3)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    pooled = harness.build(tmp_path / "pooled" / "job", 3)
    reason = "a NT: the kernel counts of the row, the worker record and its kernel list differ"
    assert pooled["freeze"] == serial["freeze"] == {"status": "refused", "reason": reason}
    assert (
        pooled["verdict"]
        == serial["verdict"]
        == {
            "status": "failed",
            "reasons": [f"freeze: {reason}"],
        }
    )
    assert len(grants) == 1 and grants[0][2:] == [grants[0][1], 0]
    root = Path(pooled["out_dir"])
    assert not any((root / name).exists() for name in FILES)
    assert fakes.load(root / freeze.JOB)["freeze"] == pooled["freeze"]


# --- the gate ----------------------------------------------------------------------------------


def _case(layout, store="column"):
    scale = next(iter(mx.modes()))
    return mx.Case(MX_LABEL, layout, scale, scale, store, "column")


def _mx_row(case):
    passed = {"status": "pass", "reason": ""}
    return {"case": mx.case_id(case), "status": "served", "stage": None, "stages": {"api": passed}}


def test_the_mx_gate_is_the_same_in_any_number_of_processes(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, "candidates", lambda: {MX_LABEL: {"key": ["F8", "F8", "B", "S"]}})
    monkeypatch.setattr(mx, "artifact_problem", cases.artifact)
    root = tmp_path.resolve()
    served = [_case(layout) for layout in LAYOUTS] + [_case("TN", "swizzled")]
    found = {MX_LABEL: ([_mx_row(case) for case in served], {})}

    def library(case, name, arch=ARCH, outcome="accepted"):
        (root / name).write_text(f"ArchitectureName: {arch}\nSolutions: []\n")
        row = dict(type=MX_LABEL, layout=case.layout, mx=mx.case_id(case), outcome=outcome)
        return dict(row, logic_file=str(root / name))

    libraries = [
        library(served[0], "nn.yaml"),
        library(served[1], "nt.yaml", arch="another"),  # refused by the check
        dict(library(served[2], "tn.yaml"), logic_file=str(root / "nn.yaml")),  # the first's file
        library(served[3], "tt.yaml", outcome="failed"),  # not accepted: not checked
        library(mx.Case(MX_LABEL, "NN", None, None, "swizzled", "column"), "other.yaml"),
        library(served[4], "swizzled.yaml"),
    ]
    names = [mx.case_id(case) for case in served]
    cases.steer(monkeypatch, {names[0]: "slow"})  # the first library answers last
    serial = mx.section(ARCH, found, libraries, None, root)
    assert serial["covered"] == [names[0], names[4]]
    assert serial["uncovered"] == [
        {
            "case": names[1],
            "outcome": "accepted",
            "problem": f"logic file nt.yaml is not {ARCH}: ArchitectureName: another",
        },
        {
            "case": names[2],
            "outcome": "accepted",
            "problem": f"logic file shared with another library: {root / 'nn.yaml'}",
        },
        {"case": names[3], "outcome": "failed"},
    ]
    assert serial["reasons"][-1] == (
        f"MX library {libraries[4]['mx']}: not an MX case of the job's scope"
    )
    notes = tmp_path / "notes"
    notes.mkdir()
    cases.steer(monkeypatch, {names[0]: "slow", "notes": str(notes)})
    for workers in (1, 2, 6):
        with coverage.checking(workers):
            assert mx.section(ARCH, found, libraries, None, root) == serial, workers
        ran = _ran(notes)
        assert (ran == {os.getpid()}) if workers == 1 else (ran and os.getpid() not in ran)
    # The whole report is the same with its MX libraries checked in processes.
    report = coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found)
    assert report["mx"]["uncovered"] == serial["uncovered"] and _ran(notes) == {os.getpid()}
    with coverage.checking(3):
        assert coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found) == report
    assert os.getpid() not in _ran(notes)
    # A check process that dies fails the gate, naming the file it left unchecked.
    cases.steer(monkeypatch, {names[0]: "die"})
    with coverage.checking(3), pytest.raises(coverage.CheckDied, match="nn.yaml died before"):
        mx.section(ARCH, found, libraries, None, root)


# --- the parser of a logic file ----------------------------------------------------------------


def _documents(tmp_path):
    """Logic files as the generator's fixtures, the fake workers and the stub harness hold
    them."""
    files = sorted(FIXTURES.glob("*.yaml"))
    assert len(files) >= 5
    fake = tmp_path / "fake.yaml"
    fake.write_text(
        f"ArchitectureName: {ARCH}\nProblemType: {json.dumps(fakes.HEADER)}\nSolutions:\n"
        + "".join(f"- {json.dumps({'SolutionUID': fakes.uid('a', 'NN', i)})}\n" for i in range(2))
    )
    stub = tmp_path / "stub.yaml"
    stub.write_text(
        f"ArchitectureName: {ARCH}\nSolutions:\n- {{SolutionUID: 'stub-0a1b', a: 3, b: 0x1F}}\n"
        "- {SolutionUID: 7, a: 1.5e3, b: null, c: yes, d: 2026-12-25}\n"
    )
    return [*files, fake, stub]


def _pure(path):
    with open(path) as handle:
        return yaml.load(handle, Loader=yaml.SafeLoader)


def _loaded(path):
    with open(path) as handle:
        return coverage.load_yaml(handle)


def test_a_logic_file_parses_to_the_pure_loaders_objects(tmp_path, monkeypatch):
    files = _documents(tmp_path)
    expected = {path: repr(_pure(path)) for path in files}  # repr: values with their types
    assert all(len(text) > 40 for text in expected.values())  # none of them is empty
    # With libyaml where PyYAML has it, else this is the pure loader twice.
    assert {path: repr(_loaded(path)) for path in files} == expected
    monkeypatch.delattr(yaml, "CSafeLoader", raising=False)
    assert {path: repr(_loaded(path)) for path in files} == expected


def test_a_file_the_fast_parser_refuses_gets_the_pure_loaders_answer(tmp_path, monkeypatch):
    broken = tmp_path / "broken.yaml"
    broken.write_text("Solutions: [1, 2\nDefaultSolution: {a: 1\n")
    with pytest.raises(yaml.YAMLError) as pure:
        _pure(broken)
    for fast in (True, False):
        if not fast:
            monkeypatch.delattr(yaml, "CSafeLoader", raising=False)
        with pytest.raises(yaml.YAMLError) as found:
            _loaded(broken)
        assert type(found.value) is type(pure.value) and str(found.value) == str(pure.value)
    # The MX gate words a refusal with the loader's error: the same words either way.
    case = _case("TN")
    assert mx.solutions_problem(broken, case) == f"unreadable solutions: {pure.value}"[:200]


def test_the_mx_scale_layout_check_reads_the_same_with_either_parser(tmp_path, monkeypatch):
    case = _case("TN")
    allowed = mx.API["layouts"][mx.need(case)]
    assert allowed
    good, mixed, empty = (tmp_path / name for name in ("good.yaml", "mixed.yaml", "empty.yaml"))
    good.write_text(
        f"DefaultSolution: {{MXScaleFormat: {allowed[0]}}}\n"
        f"Solutions:\n- {{}}\n- {{MXScaleFormat: {allowed[-1]}}}\n"
    )
    mixed.write_text(f"Solutions:\n- {{MXScaleFormat: {allowed[0]}}}\n- {{MXScaleFormat: Odd}}\n")
    empty.write_text("Solutions: []\n")
    found = [mx.solutions_problem(path, case) for path in (good, mixed, empty)]
    assert found[0] is None and "MXScaleFormat ['Odd']" in found[1] and "nothing" in found[2]
    monkeypatch.delattr(yaml, "CSafeLoader", raising=False)
    assert [mx.solutions_problem(path, case) for path in (good, mixed, empty)] == found
