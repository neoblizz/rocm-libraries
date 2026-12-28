# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Helper processes of a zero-shot library: the same certificates, counters and records with
any number of them, and what a dead, failing, denied or cancelled helper does. The helpers are
real spawned processes; the generator is a stub, and TensileLite's where it is available."""

import json
import multiprocessing
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from kintsugi.advisor import jobs
from kintsugi.advisor.zeroshot import driver, guard, helpers
from kintsugi.advisor.zeroshot import oracle as oracle_module

from . import helper_cases as cases
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

ARCH = "gfx1201"


def batch():
    """Genomes with refusals, digest ties and repeats; the first ones answer last."""
    genomes = [{"x": x, "sleep": 0.05 if x < 6 else 0.0} for x in range(1, 41)]
    return genomes + [{"x": 4, "sleep": 0.05}, {"x": 9, "sleep": 0.0}, {"x": 11, "twin": True}]


def view(certificates):
    return [(c.legal, c.reasons, c.state, c.digest, c.genome) for c in certificates]


def _alive(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (OSError, IndexError):
        return False
    return state != "Z"


# --- the same results for any number of helpers ----------------------------------------------


@pytest.mark.parametrize("count", (1, 2, 4))
def test_derivation_is_the_same_with_any_number_of_helpers(count):
    plain = cases.stub_oracle()
    expected = view(plain.derive_many(batch()))
    more = batch()[30:] + [{"x": x} for x in range(41, 60)] + [{"x": 41}]
    pool = helpers.HelperPool(count)
    try:
        shared = cases.stub_oracle()
        shared.use_helpers(pool)
        found = shared.derive_many(batch())
        assert view(found) == expected
        assert found[3] is found[40]  # a repeated genome is one cached certificate
        # cached, repeated and new genomes together
        assert view(shared.derive_many(more)) == view(plain.derive_many(more))
    finally:
        report = pool.close()
    assert (shared.derived, shared.codegens) == (plain.derived, plain.codegens)
    assert list(shared.cache) == list(plain.cache)
    # helpers return what synthesis reads: no Solution crosses the process boundary
    assert any(c.legal and c.solution is None for c in shared.cache.values())
    assert report["clean"] and [row["exit"] for row in report["helpers"]] == [0] * count


def test_a_single_uncached_genome_is_derived_by_the_owner():
    pool = helpers.HelperPool(1)
    try:
        shared = cases.stub_oracle()
        shared.use_helpers(pool)
        found = shared.derive_many([{"x": 1}, {"x": 1}])
    finally:
        pool.close()
    assert found[0] is found[1] and found[0].solution is not None and shared.derived == 1


def test_the_owner_keeps_first_genome_wins_and_per_occurrence_refusals():
    np = pytest.importorskip("numpy")
    from kintsugi.advisor.zeroshot import synth

    def library(pool):
        """``Synthesis.add`` on the stub generator: the owner's bookkeeping, nothing else."""
        state = object.__new__(synth.Synthesis)
        state.mode, state.instruction, state.pins, state.train = "mac", None, {}, []
        state.kernels, state.index, state.refused, state.refusals = [], {}, 0, {}
        state.lat = state.adm = state.util = np.zeros((0, 0))
        state.params = lambda genomes, instruction: [dict(genome) for genome in genomes]
        state._utility = lambda new, sizes: (np.ones((len(new), 1)),) * 3
        state.oracle = cases.stub_oracle()
        if pool is not None:
            state.oracle.use_helpers(pool)
        rows = [state.add(batch()), state.add(batch()[20:] + [{"x": x} for x in range(41, 60)])]
        kernels = [(c.digest, c.genome_compact) for c in state.kernels]
        return rows, kernels, state.index, state.refused, state.refusals, state.oracle.derived

    pool = helpers.HelperPool(3)
    try:
        shared = library(pool)
    finally:
        pool.close()
    plain = library(None)
    assert shared == plain
    # x=4 and the later x=11 derive one state: the first genome names the kernel
    assert {"x": 4, "sleep": 0.05} in [genome for _, genome in plain[1]]
    assert {"x": 11, "twin": True} not in [genome for _, genome in plain[1]]
    # every refused occurrence counts: x=9 twice in the first batch and once in the second
    assert plain[4]["x=9: a multiple of 3"] == 3


def test_large_calls_and_results_keep_their_order():
    pool = helpers.HelperPool(2)
    try:
        pool.install("echo", cases.echo, 1)
        values = [str(number) * 40000 for number in range(12)]  # each above AHEAD_BYTES
        found = pool.map("echo", values)
    finally:
        pool.close()
    assert len(values[0]) > helpers.AHEAD_BYTES
    assert [value for value, _ in found] == values and len({pid for _, pid in found}) == 2


# --- failures --------------------------------------------------------------------------------


def test_a_helper_that_dies_fails_the_batch_and_the_audit(tmp_path):
    owner = guard.LibraryFree(allowed_roots=[tmp_path], log_path=tmp_path / "audit" / "a_NN.json")
    pool = helpers.HelperPool(2, guard=owner)
    shared = cases.stub_oracle()
    shared.use_helpers(pool)
    genomes = [{"x": 1, "die": True}] + [{"x": x, "sleep": 0.01} for x in range(2, 30)]
    with pytest.raises(helpers.HelperError, match="died while computing"):
        shared.derive_many(genomes)
    assert not shared.cache  # no result of a failed batch is kept
    with pytest.raises(helpers.HelperError, match="takes no more work"):
        shared.derive_many([{"x": 1}, {"x": 2}])
    report = pool.close()
    assert sorted(row["exit"] for row in report["helpers"]) == [0, 3] and not report["clean"]
    audit = helpers.fold({"violations": 0, "library_free": True}, report)
    assert audit["library_free"] is False and len(audit["helpers"]) == 2


def test_a_helper_function_that_raises_fails_the_batch():
    pool = helpers.HelperPool(1)
    try:
        shared = cases.stub_oracle()
        shared.use_helpers(pool)
        with pytest.raises(helpers.HelperError, match="helper 1 .* failed: RuntimeError: boom"):
            shared.derive_many([{"x": 1, "boom": True}, {"x": 2}])
    finally:
        report = pool.close()
    assert report["clean"]  # the helper itself ran to its end
    pool = helpers.HelperPool(1)
    try:
        pool.install("broken", cases.broken)
        with pytest.raises(helpers.HelperError, match="set-up failed: ValueError: no set-up"):
            pool.map("broken", [1, 2])
        with pytest.raises(ValueError, match="no helper function"):
            helpers.HelperPool(1).map("missing", [1])
    finally:
        pool.close()


def test_helpers_run_under_the_owner_rules_and_leave_audits(tmp_path):
    earlier = tmp_path / "earlier"
    earlier.mkdir()
    (earlier / "library.yaml").write_text("x: 1\n")
    job = tmp_path / "job"
    job.mkdir()
    (job / "notes.txt").write_text("abc")
    owner = guard.LibraryFree(
        denied_roots=[earlier], allowed_roots=[job], log_path=job / "audit" / "a_NN.json"
    )
    pool = helpers.HelperPool(2, guard=owner)
    pool.install("size", cases.reader)
    assert pool.map("size", [str(job / "notes.txt")] * 4) == [3] * 4
    report = pool.close()
    assert report["clean"] and pool.close() == report
    for row in report["helpers"]:
        audit = json.loads(Path(row["audit"]["file"]).read_text())
        assert audit["library_free"] is True and audit["pid"] == row["pid"]
        assert audit["denied_roots"] == owner.denied and audit["allowed_roots"] == owner.allowed
        assert str(job / "notes.txt") in audit["paths"]
    names = sorted(path.name for path in (job / "audit").iterdir())
    assert names == ["a_NN.helper-1.json", "a_NN.helper-2.json"]

    pool = helpers.HelperPool(1, guard=owner)
    pool.install("size", cases.reader)
    with pytest.raises(helpers.HelperError, match="may not read"):
        pool.map("size", [str(earlier / "library.yaml")])
    report = pool.close()
    assert report["helpers"][0]["exit"] == 0 and not report["clean"]
    audit = helpers.fold({"violations": 0, "library_free": True}, report)
    assert audit["violations"] == 1 and audit["library_free"] is False


def test_an_unstarted_pool_is_clean_and_a_guard_needs_an_audit_path(tmp_path):
    assert helpers.HelperPool(2).close() == {"expected": 2, "helpers": [], "clean": True}
    with pytest.raises(ValueError, match="audit path"):
        helpers.HelperPool(1, guard=guard.LibraryFree(allowed_roots=[tmp_path]))
    with pytest.raises(ValueError, match="at least one"):
        helpers.HelperPool(0)


# --- cancellation ----------------------------------------------------------------------------


def test_cancellation_stops_the_helpers_and_waits_for_them():
    deadline = time.monotonic() + 0.3
    pool = helpers.HelperPool(3, cancelled=lambda: time.monotonic() > deadline)
    shared = cases.stub_oracle()
    shared.use_helpers(pool)
    with pytest.raises(jobs.Cancelled):
        shared.derive_many([{"x": x, "sleep": 0.05} for x in range(1, 201)])
    report = pool.close()
    assert [row["exit"] for row in report["helpers"]] == [0, 0, 0]
    assert not any(_alive(row["pid"]) for row in report["helpers"])


OWNER = """
import os
from kintsugi.advisor.zeroshot import helpers
from kintsugi.tests import helper_cases as cases

if __name__ == "__main__":
    pool = helpers.HelperPool(2)
    pool.install("echo", cases.echo, 2)
    print(*sorted({pid for _, pid in pool.map("echo", range(8))}), flush=True)
    os._exit(0)  # no close: the helpers must notice by themselves
"""


def test_helpers_exit_when_their_owner_goes_away(tmp_path):
    script = tmp_path / "owner.py"
    script.write_text(OWNER)
    done = subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        timeout=120,
        env=dict(os.environ, PYTHONPATH=os.pathsep.join(path for path in sys.path if path)),
    )
    assert done.returncode == 0, done.stderr
    pids = [int(pid) for pid in done.stdout.split()]
    assert len(pids) == 2
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and any(_alive(pid) for pid in pids):
        time.sleep(0.1)
    assert not any(_alive(pid) for pid in pids)


def test_the_cancellation_event_reaches_library_workers():
    context = multiprocessing.get_context("spawn")
    event = context.Event()
    start = {"initializer": driver._start_worker, "initargs": (event,)}
    with ProcessPoolExecutor(max_workers=1, mp_context=context, **start) as pool:
        assert pool.submit(cases.stopped).result(120) is False
        with pytest.raises(KeyError), driver._stop_on_error(event):
            raise KeyError("the job was cancelled")
        assert pool.submit(cases.stopped).result(120) is True


# --- the driver ------------------------------------------------------------------------------


def _stub_synthesis(monkeypatch, seen):
    """Replace ``synth.synthesize`` with one that derives a stub batch through its helpers."""
    from kintsugi.advisor.zeroshot import synth

    def synthesize(arch, label, layout, out_dir, *, progress, seed=0, **options):
        seen.append(options)
        shared = cases.stub_oracle()
        if "helpers" in options:
            shared.use_helpers(options["helpers"])
        if seed == 2:
            monkeypatch.setattr(driver, "_CANCELLED", multiprocessing.get_context("spawn").Event())
            driver._CANCELLED.set()
        found = shared.derive_many([{"x": 1, "die": seed == 1}] + [{"x": x} for x in range(2, 30)])
        progress("derived")
        return {"type": label, "layout": layout, "outcome": "accepted", "digests": view(found)}

    monkeypatch.setattr(synth, "synthesize", synthesize)


def test_a_worker_counts_its_helpers_in_the_library_audit(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    seen = []
    _stub_synthesis(monkeypatch, seen)
    out = tmp_path / "job"
    plain = driver._worker("stub", "a->a/a", "NN", str(out), [], {})
    assert "helpers" not in seen[0] and "helpers" not in plain["library_free_audit"]

    record = driver._worker("stub", "a->a/a", "NT", str(out), [], {"helpers": 2})
    audit = record["library_free_audit"]
    assert record["outcome"] == "accepted" and record["digests"] == plain["digests"]
    assert audit["library_free"] is True and audit["violations"] == 0
    assert [row["exit"] for row in audit["helpers"]] == [0, 0]
    files = sorted(path.name for path in (out / "audit").glob("a_a_a_NT*"))
    assert files == ["a_a_a_NT.helper-1.json", "a_a_a_NT.helper-2.json", "a_a_a_NT.json"]
    assert [Path(row["audit"]["file"]).name for row in audit["helpers"]] == files[:2]

    failed = driver._worker("stub", "a->a/a", "TN", str(out), [], {"helpers": 2, "seed": 1})
    assert failed["outcome"] == "failed" and failed["error"].startswith("HelperError: helper 1")
    assert failed["library_free_audit"]["library_free"] is False
    assert sorted(row["exit"] for row in failed["library_free_audit"]["helpers"]) == [0, 3]


def test_a_cancelled_job_stops_its_running_and_unstarted_libraries(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    _stub_synthesis(monkeypatch, [])
    out = tmp_path / "job"
    running = driver._worker("stub", "a->a/a", "NN", str(out), [], {"helpers": 2, "seed": 2})
    assert running["outcome"] == "failed" and running["error"].startswith("Cancelled")
    helper_rows = running["library_free_audit"]["helpers"]
    assert [row["exit"] for row in helper_rows] == [0, 0]
    assert not any(_alive(row["pid"]) for row in helper_rows)
    unstarted = driver._worker("stub", "b->b/b", "NN", str(out), [], {"helpers": 2})
    assert unstarted["error"] == "cancelled" and not (out / "b_b_b").exists()


def test_build_all_gives_every_library_its_helpers(tmp_path, monkeypatch):
    fakes.install(monkeypatch)
    plain, seen = fakes.Pool.worker, []

    def worker(*arguments):
        seen.append(arguments[-1])
        return plain(*arguments)

    monkeypatch.setattr(fakes.Pool, "worker", worker)
    guarded = {"attestation": lambda: {"status": "guarded", "violations": 0}}
    for bad in (-1, 1.5, "2"):
        with pytest.raises(ValueError, match="helpers must be"):
            driver.build_all(ARCH, tmp_path / "bad", helpers=bad)
    assert not (tmp_path / "bad").exists()
    default = driver.build_all(ARCH, tmp_path / "default", **guarded)
    assert not any("helpers" in options for options in seen) and "helpers" not in default["options"]
    del seen[:]
    shared = driver.build_all(ARCH, tmp_path / "shared", helpers=3, **guarded)
    assert seen and all(options["helpers"] == 3 for options in seen)
    assert shared["verdict"] == default["verdict"] and default["verdict"]["status"] == "complete"


def test_the_cli_takes_a_helper_count(tmp_path, capsys):
    with pytest.raises(SystemExit):
        driver.main(["--arch", ARCH, "--out", str(tmp_path / "job"), "--helpers", "-1"])
    assert "--helpers must not be negative" in capsys.readouterr().err


def test_the_pool_names_no_architecture():
    source = Path(helpers.__file__).read_text(encoding="utf-8")
    assert not re.search(r"gfx\d", source)


# --- TensileLite's generator -----------------------------------------------------------------


def _mi_candidates():
    """Parameters as ``Synthesis.add`` passes them: seed genomes (TensileLite refuses some of
    them) and two repeats."""
    from kintsugi.advisor.zeroshot import synth

    seeds = synth.seed_genomes("mi")
    return [synth.mi_params(genome, [16, 16, 16, 1]) for genome in seeds[::40] + seeds[:2]]


@needs_generator
def test_helpers_derive_what_the_owner_derives_without_probing(monkeypatch):
    from tensilelite.Kintsugi import logic_loader

    problem = oracle_module.problem_type("f16->f16/f32", "NN")
    plain = oracle_module.Oracle(ARCH, problem)
    expected = view(plain.derive_many(_mi_candidates()))
    assert any(c.legal for c in plain.cache.values())
    assert any(not c.legal for c in plain.cache.values())

    shared = oracle_module.Oracle(ARCH, problem)
    pool = helpers.HelperPool(2)
    try:
        shared.use_helpers(pool)
        assert view(shared.derive_many(_mi_candidates())) == expected
    finally:
        report = pool.close()
    assert report["clean"]
    assert (shared.derived, shared.codegens) == (plain.derived, plain.codegens)
    assert list(shared.cache) == list(plain.cache)
    # a helper's certificate has no Solution; the assembler check derives it, uncounted
    remote = next(c for c in shared.cache.values() if c.legal and c.solution is None)
    assert shared.assembles(remote) is None and remote.solution is not None
    assert (shared.derived, shared.codegens) == (plain.derived, plain.codegens)

    # what a helper is given is enough: its oracle never asks the assembler
    def probe(arch):
        raise AssertionError("a helper probed the assembler")

    monkeypatch.setattr(logic_loader, "_toolchain", probe)
    derive = oracle_module._helper(
        oracle_module.Oracle,
        ARCH,
        shared.requested_type,
        (shared.assembler, shared.capabilities),
        shared._isa_data,
    )
    first = next(index for index, item in enumerate(expected) if item[0])
    genome = _mi_candidates()[first]
    legal, reasons, state, digest, codegens = derive(genome)
    assert (legal, reasons, state, digest, genome) == expected[first] and codegens == 1


def _library(out, label, layout, rounds, pool):
    """One small library and what must not depend on helpers: its record without times, paths
    and solution UIDs, and its logic file with the UIDs masked."""
    from kintsugi.advisor.zeroshot import synth

    out.mkdir()
    with guard.LibraryFree(allowed_roots=[out]) as active:
        record = synth.synthesize(
            ARCH,
            label,
            layout,
            out,
            progress=lambda _message: None,
            helpers=pool,
            generations=2,
            offspring=8,
            targets={"hole_rounds": rounds},
        )
    assert not active.violations and record["outcome"] == "accepted", record.get("validation")
    text = Path(record["logic_file"]).read_text()
    uids = [kernel.pop("solution_uid") for kernel in record["kernels"]]
    assert len(set(uids)) == len(uids) and all(str(uid) in text for uid in uids)
    for volatile in ("elapsed_s", "logic_file"):
        record.pop(volatile)
    record["validation"].pop("sha256")  # covers the solution UIDs
    record["build_check"].pop("tail")  # the checker's progress bar prints a rate
    record = json.loads(json.dumps(record, default=str).replace(str(out), "OUT"))
    return record, re.sub(r"SolutionUID: \S+", "SolutionUID: X", text)


@needs_generator
@needs_scorer
@pytest.mark.parametrize(
    "label, layout, mode, rounds",
    [("f16->f16/f32", "NN", "mi", 1), ("f32->f32/f32", "NT", "mac", 0)],
)
def test_a_library_is_the_same_with_helpers(tmp_path, monkeypatch, label, layout, mode, rounds):
    from kintsugi.advisor.zeroshot import synth

    full = synth.seed_genomes
    monkeypatch.setattr(synth, "seed_genomes", lambda mode: full(mode)[::48])  # a short search
    pool = helpers.HelperPool(2)
    try:
        shared, shared_logic = _library(tmp_path / "shared", label, layout, rounds, pool)
    finally:
        report = pool.close()
    plain, plain_logic = _library(tmp_path / "plain", label, layout, rounds, None)
    assert report["clean"] and len(report["helpers"]) == 2
    assert plain["seeding"]["mode"] == mode and plain["generator_derivations"] > 30
    differ = sorted(key for key in set(plain) | set(shared) if plain.get(key) != shared.get(key))
    assert not differ
    assert shared_logic == plain_logic
