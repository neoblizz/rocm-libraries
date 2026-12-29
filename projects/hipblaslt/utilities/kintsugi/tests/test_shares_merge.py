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
from kintsugi.advisor.zeroshot import (
    attest,
    budget,
    coverage,
    driver,
    freeze,
    provenance,
    scoring,
    shares,
)

from . import parallel_harness as harness
from . import test_forms as forms
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
HOST = {
    "toolchain": {"status": "ok", "sha256": "1" * 64, "fp8_encodings": ["ocp"]},
    "compiler": {"name": "the-compiler", "sha256": "2" * 64},
    "hip": "7.0.0",
    "generator": "3" * 64,
    "resources": "8" * 64,
    "sources": "4" * 64,
    "package": "5" * 64,
    "scorer": "6" * 64,
    "scorer_executable": "9" * 64,
    "profile": "7" * 64,
    "python": "3.12.0",
    "numpy": "2.0.0",
    "scipy": "1.14.0",
    "yaml": {"version": "6.0", "libyaml": True},
    "cpu": "stub cpu",
    "settings": {},
    "guard": {"deny_paths": [], "logic_root": None},
}
GUARDED = {"status": "guarded", "violations": 0}


def _host(monkeypatch, **parts):
    """Make this process the host ``HOST`` with ``parts`` changed."""
    found = json.loads(json.dumps(dict(HOST, **parts)))
    monkeypatch.setattr(shares, "fingerprint", lambda arch, job=None: dict(found))


@pytest.fixture(autouse=True)
def no_coverage_cache(monkeypatch):
    """No test here starts with a coverage cache, whatever the environment or an earlier
    test of this process set: a share and a merge refuse one."""
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", True)


@pytest.fixture
def stub(monkeypatch):
    """The stub generator over LABELS, in real library processes, on the host ``HOST``."""
    harness.install(monkeypatch, LABELS)
    _host(monkeypatch)


def _session(part, violations=0):
    """Leave in the share's directory the audit a session guard writes there that refused
    ``violations`` reads, and return what the driver's command then says of it."""
    refused = [{"path": f"/another-job/{number}.yaml"} for number in range(violations)]
    document = {
        "schema": "kintsugi.library-free-audit/1",
        "pid": os.getpid(),
        "violations": refused,
        "library_free": not refused,
    }
    data = (json.dumps(document, indent=1, sort_keys=True) + "\n").encode()
    (part.root / shares.AUDIT).write_bytes(data)
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "violations": violations,
        "library_free": not violations,
    }


def _share(job, share, of, arch=harness.ARCH, violations=0, guarded=True, **request):
    """Build one share of ``job`` as its own build does; its attempt and what it says.
    ``guarded``: its command ran under a session guard, which refused ``violations`` reads
    and left its audit in the share's directory; else it is a build under no guard."""
    part = shares.Share(job, share, of)
    part.reserve()
    driver.build_all(arch, job, workers=2, progress=lambda _: None, shares=part, **request)
    return part, part.finish(_session(part, violations) if guarded else None)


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


def _in(part, name):
    """The name, in the share's directory, of the file ``name`` of the job."""
    return f"{shares.TREE}/{part.job.name}/{name}"


def _record(part, library):
    """The record of a library of a share's outcome, as its worker returned it."""
    return coverage._decode(json.loads((part.root / library["record"]).read_text()))


def _special(path, arch=harness.ARCH):
    """The names on the way up from ``path`` that the generator's logic check reads: an
    ``Experimental`` component, and the first one that is the architecture's or a chip
    id's directory (``tensilelite/logic/run.py``, ``valid_chip_id.py``)."""
    parts = Path(path).parts[:-1]
    chip = re.compile(rf"{re.escape(arch)}(_(id)?[0-9a-fA-F]+)?")
    return "Experimental" in parts, next((p for p in reversed(parts) if chip.fullmatch(p)), None)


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


@pytest.mark.parametrize(
    "count, name", [(1, "job"), (2, "Experimental"), (3, f"{harness.ARCH}_id1a2b")]
)
def test_shares_and_their_merge_make_the_job_of_one_host(tmp_path, stub, count, name):
    single = harness.build(tmp_path / "single" / name, 12)
    job = tmp_path / "merged" / name
    parts = [_share(job, share, count) for share in range(1, count + 1)]
    # Each share holds every count-th library of the plan, and wrote into its own directory
    # only: the job is not there before the merge makes it.
    for share, (part, said) in enumerate(parts, 1):
        outcome = _outcome(part)
        tasks = [library["task"] for library in outcome["libraries"]]
        assert tasks == list(range(share - 1, 12, count)) and said["libraries"] == len(tasks)
        assert part.root.parent == tmp_path / "merged" / f"{name}.shares" / f"{share}-of-{count}"
        # The outcome lists every file the share's directory held when it was written (the
        # marks the stub leaves and the session audit too) and marks the libraries' own.
        there = {p.relative_to(part.root).as_posix() for p in part.root.rglob("*") if p.is_file()}
        assert set(outcome["files"]) == there - {shares.OUTCOME}
        assert {n for n, entry in outcome["files"].items() if entry["published"]} == {
            _in(part, written)
            for library in outcome["libraries"]
            for written in _record(part, library)["written"]
        }
        # The outcome holds no record: each is a file of the share, listed like the rest.
        assert [library["record"] for library in outcome["libraries"]] == [
            f"{shares.RECORDS}/{task}.json" for task in tasks
        ]
        assert {shares.AUDIT, *(library["record"] for library in outcome["libraries"])} < {
            n for n, entry in outcome["files"].items() if not entry["published"]
        }
        # A library is staged under the job's own name: what the generator's logic check
        # reads of the names above a file is what it reads in a build on one host.
        for staged in part.tree.rglob("*.yaml"):
            final = job / staged.relative_to(part.tree)
            assert _special(staged) == _special(final) == _special(single["out_dir"] + "/a/x.yaml")
    assert [path.name for path in (tmp_path / "merged").iterdir()] == [f"{name}.shares"]
    result = _merge(job, count)
    assert _comparable(result) == _comparable(single)
    assert result["verdict"] == single["verdict"]
    assert freeze.verify(job)["status"] == "verified"
    # The job says which attempt of each share it was made from, and of its host and its
    # session what their own files hold: the digest of the host's name, the audit's count.
    said = result["shards"]
    assert (said["schema"], said["shares"], said["mixed_cpus"]) == (shares.SCHEMA, count, False)
    assert len(said["fingerprint_sha256"]) == 64 and "fingerprint" not in said
    host = platform.node()
    for (part, done), listed in zip(parts, said["parts"]):
        assert (listed["nonce"], listed["outcome_sha256"]) == (part.nonce, done["outcome_sha256"])
        assert _outcome(part)["host"] == (host or None)
        assert listed["host_sha256"] == (
            hashlib.sha256(host.encode()).hexdigest() if host else None
        )
        audit = hashlib.sha256((part.root / shares.AUDIT).read_bytes()).hexdigest()
        assert listed["session"] == {"sha256": audit, "violations": 0, "library_free": True}
        assert (listed["complete"], listed["passed_over"]) == (1, [])
    assert sum(listed["libraries"] for listed in said["parts"]) == 12
    # What the freeze seals of the shares names no host and no directory.
    sealed = json.dumps(json.loads((job / "zero-shot-job.json").read_text())["shards"])
    assert str(tmp_path) not in sealed and "host" not in set(said["parts"][0]) - {"host_sha256"}
    assert not host or host not in sealed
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
    monkeypatch.setattr(fakes.Pool, "worker", fakes.Pool.worker)  # put back as it was, after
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
    died.reserve()
    died.tree.mkdir(parents=True)
    (died.tree / "left-by-a-killed-build.yaml").write_text("Solutions: []\n")
    refused(r"build again share 2 \(no complete attempt\) of 2")
    # A share of another plan, and one built by a host that differs.
    other, _ = _share(job, 2, 2, options={"seed": 7})
    refused(f"share 2 \\({other.nonce}: its outcome is of another plan, job or share\\)")
    # The same share with this plan's digest written into its outcome: its records still
    # say how they were built, and that is not what this plan gives its workers.
    relabelled = _outcome(other)
    relabelled["plan"] = _outcome(first)["plan"]
    (other.root / shares.OUTCOME).write_text(json.dumps(relabelled))
    refused("its record states other search settings than the plan gave its worker")
    _host(monkeypatch, cpu="another cpu", numpy="1.26.0")
    elsewhere, _ = _share(job, 2, 2)
    _host(monkeypatch)
    refused("it was built by a host that differs in cpu, numpy")
    refused("it was built by a host that differs in numpy", mixed_cpus=True)
    # A share built under no session guard is merged, and the verdict says what is missing;
    # one whose file changed after its outcome was written is not.
    good, _ = _share(job, 2, 2, guarded=False)
    logic = next(first.tree.rglob("*.yaml"))
    kept = logic.read_bytes()
    logic.write_bytes(kept + b"# changed\n")
    name = _in(first, logic.relative_to(first.tree).as_posix())
    refused(f"share 1 \\({first.nonce}: {name} is not the bytes its outcome states\\)")
    logic.write_bytes(kept)
    # Nor is one that holds a file its outcome does not list, of any kind and anywhere in
    # it, or lacks one it lists: the share is what it was when its outcome was written.
    for more in ("tree/more.yaml", _in(first, f"{logic.parent.name}/record_more.json"), "more.txt"):
        (first.root / more).write_text("a: 1\n")
        refused(f"share 1 \\({first.nonce}: {more} is in the share, and its outcome does not")
        (first.root / more).unlink()
    logic.rename(tmp_path / "away")
    refused(f"{name} is listed in its outcome and is not in the share")
    (tmp_path / "away").rename(logic)
    # Nor one a file of which has a second name, in another attempt or anywhere: it is not
    # that share's alone. A second name of the outcome itself inside the share, which its
    # writer leaves if it is killed before it removes the name it wrote under, is the outcome.
    for held in (logic, first.root / shares.OUTCOME):
        os.link(held, tmp_path / "another-name")
        refused(f"share 1 \\({first.nonce}: .*(has another name|has a name outside the share)")
        (tmp_path / "another-name").unlink()
    os.link(first.root / shares.OUTCOME, first.root / "tmp-of-the-outcome")
    notes = []
    result = driver.build_all(
        harness.ARCH,
        job,
        workers=2,
        progress=notes.append,
        attestation=lambda: dict(GUARDED),
        shares=shares.Merge(job, 2),
    )
    assert freeze.verify(job)["status"] == "verified"
    listed = result["shards"]["parts"][1]
    assert listed["nonce"] == good.nonce and listed["complete"] == 3
    before = sorted(part.nonce for part in (other, elsewhere) if part.nonce < good.nonce)
    assert listed["passed_over"] == [{"nonce": nonce} for nonce in before]
    # Why an attempt was passed over is told while the job is merged, and is not sealed.
    told = [note for note in notes if "is not taken" in note]
    assert len(told) == len(before) and all(
        f"attempt {nonce}" in " ".join(told) for nonce in before
    )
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
    logic = next(
        n for n, row in enumerate(kept["libraries"]) if _record(part, row).get("logic_file")
    )
    copy = part.root / kept["libraries"][logic]["record"]  # the record of that library
    original = copy.read_bytes()
    name = next(iter(_record(part, kept["libraries"][logic])["written"]))

    def refused(why, change=None, text=None, raw=None):
        """Change the outcome and that library's record (``change(outcome, record)``, in
        place, or a record it returns in place of it), or write ``text`` as the outcome or
        ``raw`` as the record's file; every digest the outcome lists agrees again."""
        outcome = json.loads(json.dumps(kept))
        record = coverage._decode(json.loads(original))
        other = change(outcome, record) if change else None
        data = raw or json.dumps(coverage._encode(record if other is None else other)).encode()
        copy.write_bytes(data)
        listed = outcome.get("files", {}).get(kept["libraries"][logic]["record"])
        if isinstance(listed, dict):
            listed["sha256"] = hashlib.sha256(data).hexdigest()
        path.write_text(json.dumps(outcome) if text is None else text)
        with pytest.raises(shares.ShareError, match=f"build again share 1 .*{why}"):
            _merge(job, 1)
        assert not job.exists()
        copy.write_bytes(original)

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
    refused("exactly the libraries of its share", lambda o, r: o["libraries"].pop() and None)
    refused("exactly the libraries of its share", lambda o, r: o.update(libraries={"task": 0}))
    refused(
        "exactly the libraries of its share",
        lambda o, r: o["libraries"][logic].update(record=f"{shares.RECORDS}/another.json"),
    )
    refused("is of another library", lambda o, r: r.update(type="another"))
    refused("is of another library", lambda o, r: [r])
    refused("the record of its library [0-9]+ cannot be read", raw=b"{no json")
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
    refused("states no sha256 for a file it names", lambda o, r: r["written"].update({name: "0"}))
    refused("its record is not the record file it wrote", lambda o, r: r.update(more="said"))
    # A row without the files a worker reports is taken only as the row a build writes for
    # a library whose worker died: not one that names a file to read, not one whose library
    # was written all the same.
    died = {"type": None, "layout": None, "outcome": "failed", "error": "worker: Dead: gone"}

    def row(o, r, **more):
        return dict(died, type=r["type"], layout=r["layout"], **more)

    worker = "names no files and is not the row of a library whose worker died"
    refused(worker, lambda o, r: r.pop("written") and None)
    refused(worker, lambda o, r: row(o, r, logic_file=str(tmp_path / "a-pipe"), outcome="accepted"))
    refused(worker, lambda o, r: row(o, r, library_free_audit={"library_free": True}))
    refused(worker, lambda o, r: row(o, r, error="it says"))
    refused("does not mark exactly the files its records name", row)
    # What a share says of its session is held to its session audit, never taken for it.
    session = "its outcome's word of its session is not what its session audit holds"
    refused(session, lambda o, r: o.update(session={"sha256": None}))
    refused(session, lambda o, r: o["session"].update(sha256="0" * 64))
    refused(session, lambda o, r: o["session"].update(violations=3, library_free=False))
    refused("does not list the files of the share", lambda o, r: o.pop("files") and None)
    refused("does not list the files of the share", lambda o, r: o["files"].update(more="0" * 64))
    refused(
        "does not mark exactly the files its records name",
        lambda o, r: o["files"][_in(part, name)].update(published=False),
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
    # Nor is the place of a share's attempts, or of a job's shares, a link to elsewhere:
    # nothing is read through one, and no share is made through one.
    for place in (part.root.parent, shares.home(job)):
        place.rename(tmp_path / "elsewhere")
        place.symlink_to(tmp_path / "elsewhere")
        with pytest.raises(shares.ShareError, match=r"build again share 1 \(no complete attempt"):
            _merge(job, 1)
        with pytest.raises(shares.ShareError, match="no directory of the share can be made"):
            shares.Share(job, 1, 1).reserve()
        place.unlink()
        (tmp_path / "elsewhere").rename(place)
    # As it was, the share is taken; what it says of its host is kept only if it is a name.
    kept["host"] = ["no", "name"]
    path.write_text(json.dumps(kept))
    assert not job.exists()
    result = _merge(job, 1)
    assert result["shards"]["parts"][0]["host_sha256"] is None
    assert freeze.verify(job)["status"] == "verified"


def test_an_audit_is_the_audit_of_the_library_its_record_names(tmp_path, stub):
    """The audits of two libraries change places, and the outcome is rewritten to list
    them so: every digest agrees, and each audit is of another process than its record
    names. And a share whose session refused a read cannot be said to be clean."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1, violations=1)
    kept = (part.root / shares.OUTCOME).read_bytes()
    outcome = json.loads(kept)
    rows = outcome["libraries"][:2]
    records = [_record(part, row) for row in rows]
    names = [next(n for n in record["written"] if n.startswith("audit/")) for record in records]
    files = [part.tree / name for name in names] + [part.root / row["record"] for row in rows]
    data = [file.read_bytes() for file in files]

    def digest(content):
        return hashlib.sha256(content).hexdigest()

    for file, row, record, name, other in zip(files, rows, records, names, data[1::-1]):
        file.write_bytes(other)
        record["written"][name] = outcome["files"][_in(part, name)]["sha256"] = digest(other)
        copy = json.dumps(coverage._encode(record)).encode()
        (part.root / row["record"]).write_bytes(copy)
        outcome["files"][row["record"]]["sha256"] = digest(copy)
    (part.root / shares.OUTCOME).write_text(json.dumps(outcome))
    with pytest.raises(shares.ShareError, match="is not the audit its record is of"):
        _merge(job, 1)
    for file, mine in zip(files, data):
        file.write_bytes(mine)
    said = json.loads(kept)
    said["session"].update(violations=0, library_free=True)
    (part.root / shares.OUTCOME).write_text(json.dumps(said))
    with pytest.raises(shares.ShareError, match="its outcome's word of its session is not"):
        _merge(job, 1)
    assert not job.exists()
    (part.root / shares.OUTCOME).write_bytes(kept)
    reasons = _merge(job, 1)["verdict"]["reasons"]
    assert "library-free: the session audit of share 1 recorded 1 violations" in reasons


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


def test_a_file_no_library_reported_is_in_the_job_as_on_one_host(tmp_path, monkeypatch):
    """A library that fails after it wrote a logic file leaves the file, in no record. On
    one host it is in the job, and the freeze refuses the job for it. A share lists it like
    any other file, the merge puts it into the job, and the freeze gives the same answer."""
    fakes.install(monkeypatch, labels=("a", "b"))
    _host(monkeypatch)
    layout = list(coverage._MATRIX[harness.ARCH][0]["layouts"])[0]
    failed = fakes.worker(overrides={("b", layout): {"outcome": "failed", "logic_file": None}})

    def leaving(arch, label, layout, out_dir, deny, options):
        record = failed(arch, label, layout, out_dir, deny, options)
        if record["outcome"] == "failed":
            Path(out_dir, driver.slug(label), "left.yaml").write_text("Solutions: []\n")
        return record

    monkeypatch.setattr(fakes.Pool, "worker", leaving)
    single = driver.build_all(
        harness.ARCH, tmp_path / "single", progress=lambda _: None, attestation=lambda: GUARDED
    )
    assert single["freeze"]["status"] == "refused" and "b/left.yaml" in single["freeze"]["reason"]
    monkeypatch.setattr(fakes.Pool, "worker", _staged(leaving))
    job = tmp_path / "job"
    for share in (1, 2):
        _share(job, share, 2)
    result = _merge(job, 2)
    assert (job / "b" / "left.yaml").read_text() == "Solutions: []\n"
    assert result["freeze"] == single["freeze"] and result["verdict"] == single["verdict"]

    def held(root):
        return sorted(p.relative_to(root).as_posix() for p in Path(root).rglob("*") if p.is_file())

    assert held(job) == held(tmp_path / "single")
    # What a tree may not hold is a file under a name the build itself writes in the job.
    other = tmp_path / "other"
    part = shares.Share(other, 1, 1)
    part.reserve()
    driver.build_all(harness.ARCH, other, progress=lambda _: None, shares=part)
    for name in ("scope.json", "freeze.json", "withdrawn-audit/kept.yaml"):
        (part.tree / name).parent.mkdir(exist_ok=True)
        (part.tree / name).write_text("{}\n")
    part.finish()
    with pytest.raises(shares.ShareError, match="has the name of a file the build itself writes"):
        _merge(other, 1)
    assert not other.exists()


def test_a_build_does_not_enter_a_directory_that_is_a_merge_s(tmp_path, stub, monkeypatch):
    """A job with shares beside it is their merge's to make. A build of that directory is
    refused where the directory is there (a merge has just made it, or was stopped there),
    and where it is not there the build makes it by one step that only one can take."""
    job = tmp_path / "job"
    _share(job, 1, 1)
    job.mkdir()  # as a merge has just made it
    with pytest.raises(shares.ShareError, match="has shares beside it"):
        harness.build(job, 2)
    assert list(job.iterdir()) == []
    job.rmdir()
    # Not there when the build looks, there when it makes it: another build's.
    real = os.path.lexists
    monkeypatch.setattr(os.path, "lexists", lambda path: Path(path) != job and real(path))
    job.mkdir()
    with pytest.raises(FileExistsError):
        harness.build(job, 2)
    monkeypatch.setattr(os.path, "lexists", real)
    assert list(job.iterdir()) == []
    job.rmdir()
    # The merge makes it, and after it no build goes on in it either.
    _merge(job, 1)
    kept = {path: path.stat().st_mtime_ns for path in job.rglob("*") if path.is_file()}
    with pytest.raises(shares.ShareError, match="has shares beside it"):
        harness.build(job, 2)
    assert {path: path.stat().st_mtime_ns for path in job.rglob("*") if path.is_file()} == kept


def test_the_session_of_every_share_counts_in_the_verdict(tmp_path, stub):
    job = tmp_path / "job"
    _share(job, 1, 3)
    _share(job, 2, 3, violations=2)
    _share(job, 3, 3, guarded=False)  # a build under no session guard
    result = _merge(job, 3)
    reasons = result["verdict"]["reasons"]
    assert "library-free: the session audit of share 2 recorded 2 violations" in reasons
    assert "library-free: share 3 states no session audit" in reasons
    assert not any("share 1" in reason for reason in reasons)
    assert [
        listed["session"] and listed["session"]["violations"]
        for listed in result["shards"]["parts"]
    ] == [0, 2, None]
    # An audit that is not the one the outcome lists, or is no audit: the share is not taken.
    other = tmp_path / "other"
    part, _ = _share(other, 1, 1)
    kept = (part.root / shares.AUDIT).read_bytes()
    (part.root / shares.AUDIT).write_text("{}\n")
    with pytest.raises(shares.ShareError, match=f"{shares.AUDIT} is not the bytes its outcome"):
        _merge(other, 1)
    outcome = _outcome(part)
    outcome["files"][shares.AUDIT]["sha256"] = hashlib.sha256(b"{}\n").hexdigest()
    (part.root / shares.OUTCOME).write_text(json.dumps(outcome))
    with pytest.raises(shares.ShareError, match=f"{shares.AUDIT} is no audit of a guard"):
        _merge(other, 1)
    # A word of a session without the audit it is of: not taken either.
    (part.root / shares.AUDIT).unlink()
    del outcome["files"][shares.AUDIT]
    (part.root / shares.OUTCOME).write_text(json.dumps(outcome))
    with pytest.raises(shares.ShareError, match="its outcome's word of its session is not"):
        _merge(other, 1)
    assert not other.exists() and kept
    # Whether a file was denied to the synthesis of a merged job cannot be shown from it.
    proven, why = attest.denied_to_synthesis(tmp_path / "data.csv", job, result)
    assert proven is False and "merged from shares" in why


def test_a_share_shares_no_cache_and_writes_no_outcome_a_merge_could_not_take(
    tmp_path, stub, monkeypatch
):
    job = tmp_path / "job"
    # The hosts of a job share nothing: a coverage cache inside the job or its shares is
    # refused, any other is switched off for the build and the processes it starts; and no
    # job lies inside the package every host reads to say what it is.
    for cache in (job / "cache", shares.home(job), shares.home(job) / "1-of-2" / "cache"):
        monkeypatch.setattr(coverage, "CACHE_DIR", cache)
        for make in (lambda: shares.Share(job, 1, 2), lambda: shares.Merge(job, 2)):
            with pytest.raises(shares.ShareError, match="the coverage cache .* lies inside"):
                make()
    for make in (lambda: shares.Share(job, 1, 2), lambda: shares.Merge(job, 2)):
        monkeypatch.setattr(coverage, "CACHE_DIR", tmp_path / "cache")
        monkeypatch.setenv(coverage.CACHE_ENV, str(tmp_path / "cache"))
        assert make().uncached == str(tmp_path / "cache")
        assert coverage._cache_dir() is None and coverage.CACHE_ENV not in os.environ
    with monkeypatch.context() as patch:
        patch.setattr(provenance, "PACKAGE", tmp_path)
        for make in (lambda: shares.Share(job, 1, 2), lambda: shares.Merge(job, 2)):
            with pytest.raises(shares.ShareError, match="lies inside the installed package"):
                make()
    # The shares given to a build are the shares of the directory it is given.
    with pytest.raises(ValueError, match="shares is of"):
        driver.build_all(harness.ARCH, tmp_path / "other", shares=shares.Merge(job, 1))
    assert not (tmp_path / "other").exists() and not job.exists()
    monkeypatch.setattr(coverage, "CACHE_DIR", tmp_path / "cache")
    part, notes = shares.Share(job, 1, 1), []
    part.reserve()
    driver.build_all(harness.ARCH, job, workers=2, progress=notes.append, shares=part)
    said = [note for note in notes if "do not use the coverage cache" in note]
    assert len(said) == 1 and f"{coverage.CACHE_ENV} is ignored" in said[0]
    assert not (tmp_path / "cache").exists()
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
    (part.root / "pipe").unlink()
    os.link(logic, tmp_path / "another-name")
    with pytest.raises(shares.ShareError, match="has another name: it is not this share's alone"):
        part.finish()
    (tmp_path / "another-name").unlink()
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
    part = shares.Share(tmp_path / "job", 2, 3)
    assert part.reserve() == tmp_path / "job.shares" / "2-of-3" / part.nonce
    assert part.tree == part.root / "tree" / "job" and not part.tree.exists()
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
    monkeypatch.setattr(shares, "_hip", lambda arch: "7.0.0")
    monkeypatch.setattr(shares, "_resources", lambda: "f" * 64)
    executable = tmp_path / "origami-score"
    executable.write_bytes(b"a scorer")
    executable.chmod(0o755)
    for name in list(os.environ):
        if name.startswith(("KINTSUGI_", "Tensile_", "TENSILE_")) or name in shares.GENERATOR_ENV:
            monkeypatch.delenv(name)
    monkeypatch.setenv("KINTSUGI_OPERAND_BUDGET_BYTES", "5")
    monkeypatch.setenv("KINTSUGI_SCORER", str(executable))
    # What the generator reads of the environment changes its kernels with one compiler.
    monkeypatch.setenv("ROCM_VERSION", "7.0.0")
    monkeypatch.setenv("Tensile_ASM_COMPILER_LAUNCHER", "ccache")
    monkeypatch.setenv("PATH_OF_NO_CONCERN", "elsewhere")
    for name in shares.host_settings():  # what one host may use changes no library
        monkeypatch.setenv(name, str(tmp_path / "cache") if name == coverage.CACHE_ENV else "9")
    assert set(shares.host_settings()) >= {
        budget.LIMIT_VARIABLE,
        budget.WORKER_MEMORY_VARIABLE,
        coverage.CACHE_ENV,
    }
    found = shares.fingerprint("gfxX")

    def digest(text):
        return hashlib.sha256(text.encode()).hexdigest()

    assert found == {
        "toolchain": {"status": "ok", "sha256": "a" * 64, "fp8_encodings": ["ocp"]},
        "compiler": compiler,
        "hip": "7.0.0",
        "generator": "b" * 64,
        "resources": "f" * 64,
        "sources": provenance.sources()["sha256"],
        "package": found["package"],
        "scorer": "c" * 64,
        "scorer_executable": hashlib.sha256(b"a scorer").hexdigest(),
        "profile": "d" * 64,
        "python": platform.python_version(),
        "numpy": found["numpy"],
        "scipy": found["scipy"],
        "yaml": found["yaml"],
        "cpu": shares.cpu_model(),
        # The digest of each value: an outcome shows no path or setting of the operator.
        "settings": {
            "KINTSUGI_OPERAND_BUDGET_BYTES": digest("5"),
            "KINTSUGI_SCORER": digest(str(executable)),
            "ROCM_VERSION": digest("7.0.0"),
            "Tensile_ASM_COMPILER_LAUNCHER": digest("ccache"),
        },
        "guard": {"deny_paths": [], "logic_root": None},
    }
    assert len(found["package"]) == 64 and found["numpy"] and found["scipy"] and found["cpu"]
    assert set(found["yaml"]) == {"version", "libyaml"} and found["yaml"]["version"]
    assert shares.differences(found, found) == []
    other = dict(found, cpu="another", scipy="0", settings={"KINTSUGI_SCORER": "elsewhere"})
    assert shares.differences(found, other) == [
        "cpu",
        "scipy",
        "settings: KINTSUGI_OPERAND_BUDGET_BYTES",
        "settings: KINTSUGI_SCORER",
        "settings: ROCM_VERSION",
        "settings: Tensile_ASM_COMPILER_LAUNCHER",
    ]
    assert "cpu" not in shares.differences(found, other, mixed_cpus=True)
    # Two models may differ where the merge allows it; a host that names none is no match.
    for unnamed in (None, ""):
        assert "cpu" in shares.differences(found, dict(found, cpu=unnamed), mixed_cpus=True)
        assert "cpu" in shares.differences(dict(found, cpu=unnamed), found, mixed_cpus=True)
    # What a guard denies is compared as the host resolves it: one text, two directories.
    monkeypatch.setenv("KINTSUGI_DENY_PATHS", os.pathsep.join(["logic", "/elsewhere/logic"]))
    monkeypatch.setenv("KINTSUGI_LOGIC_ROOT", "trees/logic")
    (tmp_path / "here").mkdir()
    (tmp_path / "there").mkdir()
    monkeypatch.chdir(tmp_path / "here")
    here = shares.fingerprint("gfxX")
    assert here["guard"] == {
        "deny_paths": sorted(
            [digest("/elsewhere/logic"), digest(str(tmp_path / "here" / "logic"))]
        ),
        "logic_root": digest(str(tmp_path / "here" / "trees" / "logic")),
    }
    assert str(tmp_path) not in json.dumps(here)  # no path of the operator, only digests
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
    # The package digest covers data files, not only the Python sources; what the generator
    # bundles beside its sources (its known-bugs list) is digested too, its sources apart.
    package = tmp_path / "package"
    (package / "logic").mkdir(parents=True)
    (package / "tests").mkdir()
    (package / "module.py").write_text("x = 1\n")
    (package / "logic" / "known_bugs.yaml").write_text("[]")
    monkeypatch.setattr(provenance, "PACKAGE", package)

    def resources():
        return shares._files_digest(package, lambda path: path.suffix in shares.RESOURCES)

    whole, beside = shares._package_digest(), resources()
    (package / "tests" / "data.yaml").write_text("{}")
    (package / "module.py").write_text("x = 2\n")
    assert shares._package_digest() != whole and resources() == beside
    whole = shares._package_digest()
    (package / "logic" / "known_bugs.yaml").write_text("[1]")
    assert shares._package_digest() != whole and resources() != beside


@needs_generator
@needs_scorer
def test_a_host_with_the_generator_and_the_scorer_states_every_part_of_itself():
    """The function itself with nothing replaced: what a share and a merge ask of a host."""
    from .test_budget_synthesis import ARCH

    found = shares.fingerprint(ARCH)
    assert sorted(name for name, value in found.items() if value is None) == []
    assert found == shares.fingerprint(ARCH)
    assert found["toolchain"]["status"] == "ok" and len(found["compiler"]["sha256"]) == 64


def test_an_outcome_stays_small_whatever_its_records_hold(tmp_path, monkeypatch):
    """Records of a few megabytes each, as the libraries of a real architecture have: the
    outcome names them and holds none, the merge reads each from its own file with the types
    its worker returned, and the job is the job of one host."""
    rounds = [(size, size + 1, size + 2, 1) for size in range(60000)]  # tuples, as in a record
    fakes.install(monkeypatch, labels=("a", "b"))
    _host(monkeypatch)
    layouts = list(coverage._MATRIX[harness.ARCH][0]["layouts"])
    large = {(label, layout): {"rounds": rounds} for label in "ab" for layout in layouts}
    monkeypatch.setattr(fakes.Pool, "worker", fakes.worker(overrides=large))
    single = driver.build_all(
        harness.ARCH, tmp_path / "single", progress=lambda _: None, attestation=lambda: GUARDED
    )
    monkeypatch.setattr(fakes.Pool, "worker", _staged(fakes.worker(overrides=large)))
    job = tmp_path / "job"
    parts = [_share(job, share, 2)[0] for share in (1, 2)]
    for part in parts:
        outcome = (part.root / shares.OUTCOME).read_bytes()
        copies = [part.root / library["record"] for library in json.loads(outcome)["libraries"]]
        assert len(outcome) < 20000 < 1000000 < max(copy.stat().st_size for copy in copies)
        assert b"__tuple__" not in outcome
        kept = [_record(part, library) for library in json.loads(outcome)["libraries"]]
        assert any(record.get("rounds") == rounds for record in kept)  # tuples, not lists
    result = _merge(job, 2)
    assert [(row["type"], row["layout"], row["outcome"]) for row in result["libraries"]] == [
        (row["type"], row["layout"], row["outcome"]) for row in single["libraries"]
    ]
    assert result["verdict"] == single["verdict"]
    assert (
        freeze.verify(job)["status"] == freeze.verify(tmp_path / "single")["status"] == "verified"
    )
    stored = json.loads((job / "a" / f"record_{layouts[0]}.json").read_text())
    assert len(stored["rounds"]) == 60000 and stored["rounds"][7] == [7, 8, 9, 1]
    # An outcome that would be larger than a merge reads is not written.
    late = shares.Share(tmp_path / "late", 1, 1)
    late.reserve()
    driver.build_all(harness.ARCH, tmp_path / "late", progress=lambda _: None, shares=late)
    monkeypatch.setattr(shares, "MOST_OUTCOME", 1000)
    with pytest.raises(shares.ShareError, match="more than the 1000 a merge reads: build the job"):
        late.finish()
    assert not (late.root / shares.OUTCOME).exists()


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
            shares.RECORDS,
            shares.TREE,
        ]
    # The merge is run from inside an earlier job beside this one, which its session guard
    # denies: what it opens of the shares is checked by its real path, not by a name taken
    # against the working directory, so it is refused nothing and its session stays clean.
    (tmp_path / "jobs" / "earlier" / "audit").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "jobs" / "earlier")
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
    # A coverage cache inside the job is refused before anything is made; one elsewhere is
    # ignored by a share and by a merge, which say so and write nothing there.
    cached = tmp_path / "cached" / "job"
    for where, said in ((cached / "cache", "lies inside"), (tmp_path / "cache", None)):
        for again in (["--share", "1/1"], ["--merge-shares", "1"]):
            monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
            monkeypatch.setenv(coverage.CACHE_ENV, str(where))
            if said:
                with pytest.raises(SystemExit) as stopped:
                    driver.main(["--arch", harness.ARCH, "--out", str(cached), *again])
                assert stopped.value.code == 2 and said in capsys.readouterr().err
                assert not (tmp_path / "cached").exists()
            else:
                assert driver.main(["--arch", harness.ARCH, "--out", str(cached), *again]) == 0
                assert f"{coverage.CACHE_ENV} is ignored" in capsys.readouterr().out
    assert freeze.verify(cached)["status"] == "verified" and not (tmp_path / "cache").exists()


def test_a_plain_build_makes_its_directory_itself_or_not_at_all(tmp_path, monkeypatch, capsys):
    """The command of a plain build finds no directory, and by the time it makes one
    another build (a merge of shares) has made it: the command does not enter it. An empty
    directory that was there before is taken as ever."""
    fakes.install(monkeypatch, labels=("a",))
    said = {"server": provenance.server_mode(True, [])}
    late, empty = tmp_path / "jobs" / "late", tmp_path / "jobs" / "empty"
    monkeypatch.setattr(provenance, "base", lambda **_: (late.mkdir(parents=True), said)[1])
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", harness.ARCH, "--out", str(late)])
    assert stopped.value.code == 2
    assert "was made by another build meanwhile" in capsys.readouterr().err
    assert list(late.iterdir()) == []
    monkeypatch.setattr(provenance, "base", lambda **_: said)
    empty.mkdir()
    assert driver.main(["--arch", harness.ARCH, "--out", str(empty)]) == 0
    assert freeze.verify(empty)["status"] == "verified"
    # An empty directory with shares beside it is their merge's: the command does not enter.
    taken = tmp_path / "jobs" / "taken"
    taken.mkdir()
    shares.home(taken).mkdir()
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", harness.ARCH, "--out", str(taken)])
    assert stopped.value.code == 2 and "has shares beside it" in capsys.readouterr().err
    assert list(taken.iterdir()) == []
