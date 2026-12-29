# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""A job built as shares and merged (``shares.py``) is the job one host builds.

Each share is built by ``driver.build_all`` in this process, with the stub generator and real
library processes (``parallel_harness``) or the CPU fakes, as a build on its own host would
build it; the merge then makes the job.
"""

import hashlib
import json
import platform
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, freeze, provenance, shares

from . import parallel_harness as harness
from . import test_forms as forms
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator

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
        tasks = [library["task"] for library in _outcome(part)["libraries"]]
        assert tasks == list(range(share - 1, 12, count)) and said["libraries"] == len(tasks)
        assert part.root.parent == tmp_path / "merged" / "job.shares" / f"{share}-of-{count}"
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
    refused(f"share 1 \\({first.nonce}: {name} is not the bytes its record states\\)")
    logic.write_bytes(kept)
    # Nor is one that holds a file its outcome does not name: no worker reported writing it.
    for more in (first.tree / "more.yaml", first.root / "more.txt"):
        more.write_text("a: 1\n")
        refused(f"{more.name} is in the share, and its outcome does not name it")
        more.unlink()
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
    with pytest.raises(shares.ShareError, match="its session audit is not the bytes"):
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
