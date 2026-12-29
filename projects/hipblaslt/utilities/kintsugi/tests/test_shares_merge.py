# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A job built as shares and merged (``shares.py``) is the job one host builds.

Each share is built by ``driver.build_all`` in this process, with the stub generator and real
library processes (``parallel_harness``) or the CPU fakes, as a build on its own host would
build it; the merge then makes the job.
"""

import hashlib
import json
import os
import platform
import re
import shutil
import sys
import types
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import budget, coverage, driver, freeze, provenance, scoring, shares

from . import parallel_harness as harness
from . import test_forms as forms
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
HOST = {
    "toolchain": {"status": "ok", "sha256": "1" * 64, "fp8_encodings": ["ocp"]},
    "compiler": {"name": "the-compiler", "sha256": "2" * 64},
    "generator": "3" * 64,
    "sources": "4" * 64,
    "package": "5" * 64,
    "scorer": "6" * 64,
    "profile": "7" * 64,
    "python": "3.12.0",
    "numpy": "2.0.0",
    "scipy": "1.14.0",
    "cpu": "stub cpu",
    "settings": {},
    "guard": {"deny_paths": [], "logic_root": None},
}
CLEAN = {"violations": 0, "library_free": True}  # what a session without violations states
SEALED = hashlib.sha256((json.dumps(CLEAN) + "\n").encode()).hexdigest()  # of its audit
GUARDED = {"status": "guarded", "violations": 0}


def _host(monkeypatch, **parts):
    """Make this process the host ``HOST`` with ``parts`` changed."""
    found = json.loads(json.dumps(dict(HOST, **parts)))
    monkeypatch.setattr(shares, "fingerprint", lambda arch, job=None: dict(found))


@pytest.fixture
def stub(monkeypatch):
    """The stub generator over LABELS, in real library processes, on the host ``HOST``."""
    harness.install(monkeypatch, LABELS)
    _host(monkeypatch)


def _share(job, share, of, arch=harness.ARCH, session=CLEAN, audit=True, **request):
    """Build one share of ``job`` as its own build does; its attempt and what it says.
    ``session``: what its session guard recorded, with the ``audit`` it leaves in the share's
    directory, as the driver's command leaves it; None for a build under no guard."""
    part = shares.Share(job, share, of)
    part.reserve()
    driver.build_all(arch, job, workers=2, progress=lambda _: None, shares=part, **request)
    if session is not None and audit:
        (part.root / shares.AUDIT).write_text(json.dumps(session) + "\n")
        digest = hashlib.sha256((part.root / shares.AUDIT).read_bytes()).hexdigest()
        session = dict(session, sha256=digest)
    return part, part.finish(session)


def _merge(job, of, arch=harness.ARCH, mixed_cpus=False, **request):
    merge = shares.Merge(job, of, mixed_cpus=mixed_cpus)
    return driver.build_all(
        arch,
        job,
        workers=2,
        progress=lambda _: None,
        attestation=lambda: dict(GUARDED),
        shares=merge,
        **request,
    )


def _comparable(result):
    """``harness.comparable`` of a job without what only a merged one has: the ``shards``
    section of its record."""
    found = harness.comparable(result, across_workers=True)
    found["result"].pop("shards", None)
    found["zero-shot-job.json"].pop("shards", None)
    return found


def _outcome(part):
    return json.loads((part.root / shares.OUTCOME).read_text())


def _staged(fake):
    """A fake worker as one that honours its stage, the way ``driver._worker`` does: it
    writes under the stage and names the job's paths."""

    def run(arch, label, layout, out_dir, deny, options):
        stage = options.get("stage")
        if not stage:
            return fake(arch, label, layout, out_dir, deny, options)
        plain = {name: value for name, value in options.items() if name != "stage"}
        record = fake(arch, label, layout, stage, deny, plain)
        written = record.pop("written")
        record = driver._renamed(record, str(Path(stage)), str(out_dir))
        name = f"{driver.slug(label)}/record_{driver._tag(layout, options.get('mx'))}.json"
        data = (json.dumps(record, indent=1, default=str) + "\n").encode()
        Path(stage, name).write_bytes(data)
        return dict(record, written=dict(written, **{name: hashlib.sha256(data).hexdigest()}))

    return run


# --- the job of one host ---------------------------------------------------------------------


@pytest.mark.parametrize("count", [1, 2, 3])
def test_shares_and_their_merge_make_the_job_of_one_host(tmp_path, stub, count):
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "merged" / "job"
    parts = [_share(job, share, count) for share in range(1, count + 1)]
    # Each share holds every count-th library of the plan, and wrote into its own directory
    # only: the job is not there before the merge makes it.
    for share, (part, said) in enumerate(parts, 1):
        outcome = _outcome(part)
        tasks = [library["task"] for library in outcome["libraries"]]
        assert tasks == list(range(share - 1, 12, count)) and said["libraries"] == len(tasks)
        assert part.root.parent == tmp_path / "merged" / "job.shares" / f"{share}-of-{count}"
        # The outcome lists every file the share's directory held when it was written (the
        # marks the stub leaves and the session audit too) and marks the libraries' own.
        there = {p.relative_to(part.root).as_posix() for p in part.root.rglob("*") if p.is_file()}
        assert set(outcome["files"]) == there - {shares.OUTCOME}
        assert {name for name, entry in outcome["files"].items() if entry["published"]} == {
            f"{shares.TREE}/{name}"
            for library in outcome["libraries"]
            for name in library["record"]["written"]
        }
        assert {shares.AUDIT} < {
            n for n, entry in outcome["files"].items() if not entry["published"]
        }
    assert [path.name for path in (tmp_path / "merged").iterdir()] == ["job.shares"]
    result = _merge(job, count)
    assert _comparable(result) == _comparable(single)
    assert result["verdict"] == single["verdict"]
    assert freeze.verify(job)["status"] == "verified"
    # The job says which attempt of each share it was made from, and which host built it.
    said = result["shards"]
    assert (said["schema"], said["shares"], said["mixed_cpus"]) == (shares.SCHEMA, count, False)
    for (part, done), listed in zip(parts, said["parts"]):
        assert (listed["nonce"], listed["outcome_sha256"]) == (part.nonce, done["outcome_sha256"])
        assert listed["host"] == (platform.node() or None) == _outcome(part)["host"]
        assert listed["session"] == _outcome(part)["session"] == dict(CLEAN, sha256=SEALED)
        assert (listed["complete"], listed["passed_over"]) == (1, [])
    assert sum(listed["libraries"] for listed in said["parts"]) == 12
    # Nothing of the shares is in the job, and the shares are as they were.
    assert not (job / "shards").exists() and not list(job.glob("*.shares"))
    assert all((part.root / shares.OUTCOME).is_file() for part, _ in parts)


@needs_generator
def test_the_merge_builds_the_late_forms_as_one_host_does(tmp_path, monkeypatch):
    """Synthesis drops the epilogue two forms were left to: a build on one host plans them
    again after its first libraries and builds each a library of its own. The shares build
    the first libraries, and the merge builds the late ones."""
    names = ("Activation", "UseBias=1", "OutputAmaxD")
    rows = [forms.scoped(forms.F16, name) for name in names]
    forms.install(monkeypatch, rows, epilogue=False)
    _host(monkeypatch)
    single = forms.build(tmp_path, "single", variants=["epilogue", "amax"])
    monkeypatch.setattr(fakes.Pool, "worker", _staged(fakes.Pool.worker))
    job = tmp_path / "job"
    request = {"variants": ["epilogue", "amax"]}
    for share in (1, 2):
        _share(job, share, 2, arch=forms.ARCH, **request)
    result = _merge(job, 2, arch=forms.ARCH, **request)

    def view(found):
        root = Path(found["out_dir"])
        return {
            "libraries": [
                (lib["type"], lib["layout"], lib["outcome"]) for lib in found["libraries"]
            ],
            "forms": found["coverage"]["forms"],
            "verdict": found["verdict"],
            "written": sorted(found["written"]),
            "files": sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()),
        }

    assert view(result) == view(single)
    late = [lib["type"] for lib in result["libraries"] if lib["layout"] == "TN"][2:]
    assert sorted(late) == [f"{forms.F16}+Activation", f"{forms.F16}+UseBias=1"]
    assert sum(listed["libraries"] for listed in result["shards"]["parts"]) == 3  # the first pass
    assert (
        freeze.verify(job)["status"] == freeze.verify(tmp_path / "single")["status"] == "verified"
    )


# --- what is refused, and what a share that died costs ---------------------------------------


def test_a_job_is_merged_only_from_whole_shares_of_its_own_plan(tmp_path, stub, monkeypatch):
    job = tmp_path / "merged" / "job"
    first, _ = _share(job, 1, 2)

    def refused(why, **settings):
        with pytest.raises(shares.ShareError, match=why):
            _merge(job, 2, **settings)
        assert not job.exists()  # nothing was created

    # A share that was never built, and one whose build died: a directory without an outcome
    # is never read.
    refused(r"build again share 2 \(no complete attempt\) of 2")
    died = shares.Share(job, 2, 2)
    (died.reserve() / shares.TREE).mkdir()
    (died.tree / "left-by-a-killed-build.yaml").write_text("Solutions: []\n")
    refused(r"build again share 2 \(no complete attempt\) of 2")
    # A share of another plan, and one built by a host that differs.
    other, _ = _share(job, 2, 2, options={"seed": 7})
    refused(f"share 2 \\({other.nonce}: its outcome is of another plan, job or share\\)")
    _host(monkeypatch, cpu="another cpu", numpy="1.26.0")
    elsewhere, _ = _share(job, 2, 2)
    _host(monkeypatch)
    refused("it was built by a host that differs in cpu, numpy")
    refused("it was built by a host that differs in numpy", mixed_cpus=True)
    # A share without a word of its session is merged, and the verdict says what is missing;
    # one whose file changed after its outcome was written is not.
    good, _ = _share(job, 2, 2, session=None)
    logic = next(first.tree.rglob("*.yaml"))
    kept = logic.read_bytes()
    logic.write_bytes(kept + b"# changed\n")
    name = logic.relative_to(first.tree).as_posix()
    refused(f"share 1 \\({first.nonce}: tree/{name} is not the bytes its outcome states\\)")
    logic.write_bytes(kept)
    # Nor is one that holds a file its outcome does not list, of any kind and anywhere in
    # it, or lacks one it lists: the share is what it was when its outcome was written.
    for more in ("tree/more.yaml", f"tree/{logic.parent.name}/record_more.json", "more.txt"):
        (first.root / more).write_text("a: 1\n")
        refused(f"share 1 \\({first.nonce}: {more} is in the share, and its outcome does not")
        (first.root / more).unlink()
    logic.rename(tmp_path / "away")
    refused(f"tree/{name} is listed in its outcome and is not in the share")
    (tmp_path / "away").rename(logic)
    result = _merge(job, 2)
    assert freeze.verify(job)["status"] == "verified"
    listed = result["shards"]["parts"][1]
    assert listed["nonce"] == good.nonce and listed["complete"] == 3
    before = sorted(part.nonce for part in (other, elsewhere) if part.nonce < good.nonce)
    assert [passed["nonce"] for passed in listed["passed_over"]] == before
    assert "library-free: share 2 states no session audit" in result["verdict"]["reasons"]
    assert not any("share 1" in reason for reason in result["verdict"]["reasons"])
    # A job is made once: neither a merge nor a share is taken for a job that exists.
    sealed = {path: path.read_bytes() for path in job.rglob("*") if path.is_file()}
    with pytest.raises(shares.ShareError, match="exists: a job is made once"):
        shares.Merge(job, 2)
    with pytest.raises(shares.ShareError, match="exists"):
        shares.Share(job, 1, 2).reserve()
    assert {path: path.read_bytes() for path in job.rglob("*") if path.is_file()} == sealed


def test_an_outcome_is_held_to_the_files_such_a_library_writes(tmp_path, stub):
    """One complete share, and its outcome rewritten to state one thing no share of this
    plan states: each time the merge names the share with the reason and creates nothing."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    path = part.root / shares.OUTCOME
    kept = json.loads(path.read_bytes())
    logic = next(n for n, row in enumerate(kept["libraries"]) if row["record"].get("logic_file"))
    name = next(iter(kept["libraries"][logic]["record"]["written"]))

    def refused(why, change=None, text=None):
        outcome = json.loads(json.dumps(kept))
        if change:
            change(outcome, outcome["libraries"][logic]["record"])
        path.write_text(json.dumps(outcome) if text is None else text)
        with pytest.raises(shares.ShareError, match=f"build again share 1 .*{why}"):
            _merge(job, 1)
        assert not job.exists()

    refused("its outcome is not one JSON object", text="[1, 2")
    refused("a key is given twice", text='{"share": 1, "share": 1}')
    refused("of another plan, job or share", text="[]")
    refused("of another plan, job or share", lambda o, r: o.update(share=2))
    refused("of another plan, job or share", lambda o, r: o.update(plan="0" * 64))
    refused(
        f"it was built for the job '{tmp_path}/other': every host must resolve the job to one "
        f"path, and this one resolves it to {job}",
        lambda o, r: o.update(job=str(tmp_path / "other")),
    )
    refused("built by a host that differs in compiler", lambda o, r: o.update(fingerprint=None))
    refused("exactly the libraries of its share", lambda o, r: o["libraries"].pop())
    refused("exactly the libraries of its share", lambda o, r: o.update(libraries={"task": 0}))
    refused("is of another library", lambda o, r: r.update(type="another"))
    refused("is of another library", lambda o, r: o["libraries"][logic].update(record=[r]))
    refused(
        "does not name the audit of its library in the job",
        lambda o, r: r["library_free_audit"].update(file=str(tmp_path / "audit.json")),
    )
    refused(
        "which is no logic file of its library",
        lambda o, r: r.update(logic_file=str(job / "elsewhere" / Path(r["logic_file"]).name)),
    )
    refused(
        "does not name exactly the files of its library",
        lambda o, r: r["written"].update({"more/more.yaml": "0" * 64}),
    )
    refused("does not name exactly the files of its library", lambda o, r: r.pop("written"))
    refused("states no sha256 for a file it names", lambda o, r: r["written"].update({name: "0"}))
    refused("its record is not the record file it wrote", lambda o, r: r.update(more="said"))
    refused("no violation count of its session", lambda o, r: o.update(session={"sha256": None}))
    refused(
        "session audit is not the file its outcome lists",
        lambda o, r: o["session"].update(sha256="0" * 64),
    )
    refused("does not list the files of the share", lambda o, r: o.pop("files"))
    refused("does not list the files of the share", lambda o, r: o["files"].update(more="0" * 64))
    refused(
        "does not mark exactly the files its records name",
        lambda o, r: o["files"][f"tree/{name}"].update(published=False),
    )
    refused(
        "does not mark exactly the files its records name",
        lambda o, r: o["files"][shares.AUDIT].update(published=True),
    )
    # A file that is a link, or under a link, is not a file of the share.
    path.write_text(json.dumps(kept))
    file = part.tree / name
    (tmp_path / "kept").write_bytes(file.read_bytes())
    file.unlink()
    file.symlink_to(tmp_path / "kept")
    with pytest.raises(shares.ShareError, match=f"{name} cannot be read"):
        _merge(job, 1)
    file.unlink()
    file.write_bytes((tmp_path / "kept").read_bytes())
    file.parent.rename(tmp_path / "moved")
    file.parent.symlink_to(tmp_path / "moved")
    with pytest.raises(shares.ShareError, match="is in the share, and its outcome does not list"):
        _merge(job, 1)
    file.parent.unlink()
    (tmp_path / "moved").rename(file.parent)
    # A pipe in place of a file keeps no merge waiting, and an attempt is its own directory.
    file.unlink()
    os.mkfifo(file)
    with pytest.raises(shares.ShareError, match=f"{name} is not a file"):
        _merge(job, 1)
    file.unlink()
    file.write_bytes((tmp_path / "kept").read_bytes())
    part.root.rename(tmp_path / "attempt")
    part.root.symlink_to(tmp_path / "attempt")
    with pytest.raises(shares.ShareError, match="it is no directory of its own"):
        _merge(job, 1)
    part.root.unlink()
    (tmp_path / "attempt").rename(part.root)
    # As it was, the share is taken; what it says of its host is kept only if it is a name.
    kept["host"] = ["no", "name"]
    path.write_text(json.dumps(kept))
    assert not job.exists()
    result = _merge(job, 1)
    assert result["shards"]["parts"][0]["host"] is None
    assert freeze.verify(job)["status"] == "verified"


def test_a_share_that_changes_under_the_merge_ends_it(tmp_path, stub, monkeypatch):
    """Checked whole, then changed before it is copied: nothing enters the job with bytes
    its record does not state. The merge ends and says what to do; what it made is no job."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    logic = next(part.tree.rglob("*.yaml"))
    kept, make = logic.read_bytes(), shares.Merge.make

    def changed(self, how):
        make(self)
        how()

    for how in (lambda: logic.write_bytes(kept + b"# later\n"), logic.unlink):
        monkeypatch.setattr(shares.Merge, "make", lambda self, how=how: changed(self, how))
        name = logic.relative_to(part.tree).as_posix()
        said = f"{re.escape(name)} of share 1 changed while the job was merged: remove"
        with pytest.raises(shares.ShareError, match=said):
            _merge(job, 1)
        # What it made is taken for a job by nothing: it has no job record and is not
        # frozen, and neither a merge nor a share goes on in it.
        assert job.is_dir() and not (job / "zero-shot-job.json").exists()
        assert not (job / name).exists() and freeze.verify(job)["status"] == "not frozen"
        with pytest.raises(shares.ShareError, match="exists"):
            shares.Share(job, 1, 1).reserve()
        monkeypatch.setattr(shares.Merge, "make", make)
        logic.write_bytes(kept)
        with pytest.raises(shares.ShareError, match="exists: a job is made once"):
            _merge(job, 1)
        shutil.rmtree(job)
    assert freeze.verify(Path(_merge(job, 1)["out_dir"]))["status"] == "verified"


def test_the_session_of_every_share_counts_in_the_verdict(tmp_path, stub):
    job = tmp_path / "job"
    _share(job, 1, 3)
    _share(job, 2, 3, session={"violations": 2, "library_free": False})
    _share(job, 3, 3, audit=False)  # a count, and no audit it is the count of
    reasons = _merge(job, 3)["verdict"]["reasons"]
    assert "library-free: the session audit of share 2 recorded 2 violations" in reasons
    assert "library-free: share 3 states no session audit" in reasons
    assert not any("share 1" in reason for reason in reasons)
    # An audit that is not the one the outcome states: the share is not taken.
    other = tmp_path / "other"
    part, _ = _share(other, 1, 1)
    (part.root / shares.AUDIT).write_text("{}\n")
    with pytest.raises(shares.ShareError, match=f"{shares.AUDIT} is not the bytes its outcome"):
        _merge(other, 1)
    assert not other.exists()


def test_a_share_writes_no_cache_into_the_job_and_no_record_json_cannot_hold(
    tmp_path, stub, monkeypatch
):
    job = tmp_path / "job"
    for inside in (job / "cache", shares.home(job), shares.home(job) / "1-of-2" / "cache"):
        monkeypatch.setattr(coverage, "_cache_dir", lambda inside=inside: inside)
        for make in (lambda: shares.Share(job, 1, 2), lambda: shares.Merge(job, 2)):
            with pytest.raises(shares.ShareError, match="the coverage cache .* lies inside"):
                make()
    monkeypatch.setattr(coverage, "_cache_dir", lambda: tmp_path / "cache")  # beside them
    part = shares.Share(job, 1, 1)
    monkeypatch.setattr(coverage, "_cache_dir", lambda: None)
    part.reserve()
    driver.build_all(harness.ARCH, job, workers=2, progress=lambda _: None, shares=part)
    part.records[0][1]["left"] = {1, 2}
    with pytest.raises(shares.ShareError, match="a record of the share cannot be written"):
        part.finish()
    del part.records[0][1]["left"]
    # Nor is an outcome written over a library's file that is not what its worker reported,
    # or over anything in the share that is no file.
    logic = next(part.tree.rglob("*.yaml"))
    kept = logic.read_bytes()
    logic.write_bytes(kept + b"# later\n")
    with pytest.raises(shares.ShareError, match="is not the file its library reported writing"):
        part.finish()
    logic.write_bytes(kept)
    (part.root / "link").symlink_to(logic)
    with pytest.raises(shares.ShareError, match="link cannot be read"):
        part.finish()
    (part.root / "link").unlink()
    os.mkfifo(part.root / "pipe")
    with pytest.raises(shares.ShareError, match="pipe is not a file"):
        part.finish()
    assert not (part.root / shares.OUTCOME).exists() and not job.exists()
    with pytest.raises(shares.ShareError, match=r"build again share 1 \(no complete attempt\)"):
        _merge(job, 1)


def test_a_share_is_named_k_of_n(tmp_path):
    assert shares.parse("2/3") == (2, 3) and shares.parse("1/1") == (1, 1)
    for wrong in ("0/2", "3/2", "2", "a/b", "1/0", "-1/2", "1/2/3", ""):
        with pytest.raises(ValueError, match="a share is K/N"):
            shares.parse(wrong)
    assert shares.home(tmp_path / "job") == tmp_path / "job.shares"
    (tmp_path / "other.shares").write_text("no directory\n")
    with pytest.raises(shares.ShareError, match="no directory of the share can be made"):
        shares.Share(tmp_path / "other", 1, 2).reserve()
    with pytest.raises(ValueError):
        shares.Share(tmp_path / "job", 3, 2)
    with pytest.raises(ValueError):
        shares.Merge(tmp_path / "job", 0)


# --- what a host is ----------------------------------------------------------------------------


def test_the_fingerprint_states_every_part_and_none_may_be_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, "toolchain_digest", lambda arch: "a" * 64)
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: {"ocp"})
    monkeypatch.setattr(coverage, "generator_digest", lambda: "b" * 64)
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: "c" * 64)
    monkeypatch.setattr(coverage, "profile_digest", lambda arch: "d" * 64)
    monkeypatch.setattr(scoring, "probe_native", lambda arch=None: {"available": True})
    resolved, compiler = shares._compiler, {"name": "the-compiler", "sha256": "e" * 64}
    monkeypatch.setattr(shares, "_compiler", lambda: compiler)
    for name in list(os.environ):
        if name.startswith("KINTSUGI_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("KINTSUGI_OPERAND_BUDGET_BYTES", "5")
    monkeypatch.setenv("KINTSUGI_SCORER", "/somewhere/origami-score")
    for name in shares.host_settings():  # what one host may use changes no library
        monkeypatch.setenv(name, str(tmp_path / "cache") if name == coverage.CACHE_ENV else "9")
    assert set(shares.host_settings()) >= {
        budget.LIMIT_VARIABLE,
        budget.WORKER_MEMORY_VARIABLE,
        coverage.CACHE_ENV,
    }
    found = shares.fingerprint("gfxX")
    assert found == {
        "toolchain": {"status": "ok", "sha256": "a" * 64, "fp8_encodings": ["ocp"]},
        "compiler": compiler,
        "generator": "b" * 64,
        "sources": provenance.sources()["sha256"],
        "package": found["package"],
        "scorer": "c" * 64,
        "profile": "d" * 64,
        "python": platform.python_version(),
        "numpy": found["numpy"],
        "scipy": found["scipy"],
        "cpu": shares.cpu_model(),
        # The digest of each value: an outcome shows no path or setting of the operator.
        "settings": {
            "KINTSUGI_OPERAND_BUDGET_BYTES": hashlib.sha256(b"5").hexdigest(),
            "KINTSUGI_SCORER": hashlib.sha256(b"/somewhere/origami-score").hexdigest(),
        },
        "guard": {"deny_paths": [], "logic_root": None},
    }
    assert len(found["package"]) == 64 and found["numpy"] and found["scipy"] and found["cpu"]
    assert shares.differences(found, found) == []
    other = dict(found, cpu="another", scipy="0", settings={"KINTSUGI_SCORER": "elsewhere"})
    assert shares.differences(found, other) == [
        "cpu",
        "scipy",
        "settings: KINTSUGI_OPERAND_BUDGET_BYTES",
        "settings: KINTSUGI_SCORER",
    ]
    assert "cpu" not in shares.differences(found, other, mixed_cpus=True)
    # What a guard denies is compared as the host resolves it: one text, two directories.
    monkeypatch.setenv("KINTSUGI_DENY_PATHS", os.pathsep.join(["logic", "/elsewhere/logic"]))
    monkeypatch.setenv("KINTSUGI_LOGIC_ROOT", "trees/logic")
    (tmp_path / "here").mkdir()
    (tmp_path / "there").mkdir()
    monkeypatch.chdir(tmp_path / "here")
    here = shares.fingerprint("gfxX")
    assert here["guard"] == {
        "deny_paths": sorted(["/elsewhere/logic", str(tmp_path / "here" / "logic")]),
        "logic_root": str(tmp_path / "here" / "trees" / "logic"),
    }
    monkeypatch.chdir(tmp_path / "there")
    assert shares.differences(here, shares.fingerprint("gfxX")) == [
        "guard: deny_paths",
        "guard: logic_root",
    ]
    monkeypatch.delenv("KINTSUGI_DENY_PATHS")
    monkeypatch.delenv("KINTSUGI_LOGIC_ROOT")
    # The compiler is the file the generator's loader resolves, through its links.
    real = tmp_path / "bin" / "clang-99"
    real.parent.mkdir()
    real.write_bytes(b"a compiler")
    (tmp_path / "the-driver").symlink_to(real)
    loader = types.ModuleType("tensilelite.Kintsugi.logic_loader")
    loader.ToolchainDefaults = types.SimpleNamespace(CXX_COMPILER="the-driver")
    loader.validateToolchain = lambda name: str(tmp_path / name)
    generator = types.ModuleType("tensilelite.Kintsugi")
    generator.logic_loader = loader
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, "tensilelite", types.ModuleType("tensilelite"))
        patch.setitem(sys.modules, "tensilelite.Kintsugi", generator)
        patch.setitem(sys.modules, "tensilelite.Kintsugi.logic_loader", loader)
        assert resolved() == {
            "name": "clang-99",
            "sha256": hashlib.sha256(b"a compiler").hexdigest(),
        }
    # A part that cannot be read, a scorer that is not there or does not answer for the
    # architecture: no host could be compared with this one, and it builds nothing.
    assert shares.fingerprint("gfxX")["scorer"] == "c" * 64
    monkeypatch.setattr(scoring, "probe_native", lambda arch=None: {"available": False})
    assert shares.fingerprint("gfxX")["scorer"] is None
    monkeypatch.setattr(scoring, "probe_native", lambda arch=None: {"available": True})
    monkeypatch.setattr(coverage, "generator_digest", lambda: None)
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: "unavailable")
    monkeypatch.setattr(coverage, "profile_digest", lambda arch: 1 / 0)
    for part in (shares.Share(tmp_path / "job", 1, 1), shares.Merge(tmp_path / "job", 1)):
        with pytest.raises(shares.ShareError, match="cannot state its generator, profile, scorer:"):
            part.plan("gfxX", {"types": []}, [])
    assert not (tmp_path / "job").exists() and not shares.home(tmp_path / "job").exists()
    # The package digest covers data files, not only the Python sources, and nothing of a
    # job, of its shares or of a cache that lies inside the package.
    package = tmp_path / "package"
    (package / "data").mkdir(parents=True)
    (package / "module.py").write_text("x = 1\n")
    (package / "data" / "table.json").write_text("{}")
    monkeypatch.setattr(provenance, "PACKAGE", package)
    before = shares._package_digest()
    (package / "job.shares" / "1-of-1").mkdir(parents=True)
    (package / "job.shares" / "1-of-1" / "outcome.json").write_text("{}")
    assert shares._package_digest([package / "job", package / "job.shares"]) == before
    assert shares._package_digest() != before
    (package / "data" / "table.json").write_text("[]")
    assert shares._package_digest([package / "job.shares"]) != before


@needs_generator
@needs_scorer
def test_a_host_with_the_generator_and_the_scorer_states_every_part_of_itself():
    """The function itself with nothing replaced: what a share and a merge ask of a host."""
    from .test_budget_synthesis import ARCH

    found = shares.fingerprint(ARCH)
    assert sorted(name for name, value in found.items() if value is None) == []
    assert found == shares.fingerprint(ARCH)
    assert found["toolchain"]["status"] == "ok" and len(found["compiler"]["sha256"]) == 64


# --- the command line --------------------------------------------------------------------------


def test_the_driver_cli_builds_shares_and_merges_them(tmp_path, monkeypatch, capsys):
    fakes.install(monkeypatch, labels=("a", "b"))
    monkeypatch.setattr(fakes.Pool, "worker", _staged(fakes.Pool.worker))
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    _host(monkeypatch)
    out = tmp_path / "jobs" / "job"
    common = ["--arch", harness.ARCH, "--out", str(out)]
    for wrong, said in (
        ([*common, "--share", "3/2"], "a share is K/N"),
        ([*common, "--share", "1/2", "--merge-shares", "2"], "give one"),
        ([*common, "--merge-shares", "0"], "1 or more"),
        ([*common, "--mixed-cpus"], "needs --merge-shares"),
        ([*common, "--merge-shares", "2"], r"build again share 1 \(no complete attempt\), 2"),
    ):
        with pytest.raises(SystemExit) as stopped:
            driver.main(wrong)
        assert stopped.value.code == 2 and said.replace("\\", "") in capsys.readouterr().err, wrong
    assert not (tmp_path / "jobs").exists()  # a refused command created nothing
    assert driver.main([*common, "--share", "1/2"]) == 0
    assert "SHARE 1/2: 4 libraries in " in capsys.readouterr().out
    assert driver.main([*common, "--share", "2/2", "--workers", "1"]) == 0
    assert [path.name for path in (tmp_path / "jobs").iterdir()] == ["job.shares"]
    for share in (1, 2):
        (root,) = (tmp_path / "jobs" / "job.shares" / f"{share}-of-2").iterdir()
        outcome = json.loads((root / shares.OUTCOME).read_text())
        # Its session audit is its own, in its own directory, and the outcome seals it.
        audit = (root / shares.AUDIT).read_bytes()
        assert outcome["session"] == {
            "sha256": hashlib.sha256(audit).hexdigest(),
            "violations": 0,
            "library_free": True,
        }
        assert sorted(path.name for path in root.iterdir()) == [
            shares.AUDIT,
            shares.OUTCOME,
            shares.TREE,
        ]
    assert driver.main([*common, "--merge-shares", "2"]) == 0
    assert "\nCOMPLETE: 8 libraries" in capsys.readouterr().out
    assert (
        freeze.verify(out)["status"] == "verified" and (out / "library-free-audit.json").is_file()
    )
    record = json.loads((out / "zero-shot-job.json").read_text())
    assert [part["share"] for part in record["shards"]["parts"]] == [1, 2]
    assert record["library_free"]["session"]["violations"] == 0
    # The job exists: no share and no merge is taken for it any more.
    for again in (["--share", "1/2"], ["--merge-shares", "2"]):
        with pytest.raises(SystemExit) as stopped:
            driver.main([*common, *again])
        assert stopped.value.code == 2 and "a job is made once" in capsys.readouterr().err
    assert freeze.verify(out)["status"] == "verified"
