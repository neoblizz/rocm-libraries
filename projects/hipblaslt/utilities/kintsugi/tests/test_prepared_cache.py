# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A prepared coverage cache: read and never written, filled by the driver's prepare step, and
read by a build that then probes nothing and gives the job a build without a cache gives.

The probes are stand-ins that count their calls: one problem type served in every layout, its
form rows and, where a test names them, the MX cases of a type. The jobs are those of the CPU
fakes; the last test builds with the stub processes of ``parallel_harness``. CPU only.
"""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, guard, identity, mx, provenance, shapes
from kintsugi.advisor.zeroshot import stages as stages_module

from . import parallel_harness as harness
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_mx_command import PRE, verdict

ARCH = harness.ARCH
LABEL = "b"
TABLE = {LABEL: {"key": ["S"] * 4}}
PROBES = {"types": len(fakes.LAYOUTS), "forms": 1, "mx": 1}  # of one enumeration of the target
SCALED = mx.Case(LABEL, "TN", PRE, PRE, mx.COLUMN, mx.COLUMN)  # an MX case with a library
KERNEL = {
    "instruction": [16, 16, 128, 1],
    "pins": {"UseSubtileImpl": True},
    "probe": {"wt0": 4},
    "lattice": {"m": 1, "n": 1, "k": 32},
}
FAILED = {"status": "error", "served": False, "reason": "toolchain: the assembler did not start"}


def fresh(monkeypatch):
    """Forget what this process probed, read or prepared, as a new process has."""
    for module, name in (
        (coverage, "_MATRIX"),
        (coverage, "_VARIANTS"),
        (coverage, "_VARIANT_OWNERS"),
        (coverage, "_MX"),
        (mx, "_MATRIX"),
    ):
        monkeypatch.setattr(module, name, {})
    monkeypatch.setattr(coverage, "_SPENT", set())


def probes_said(said):
    """The progress lines of a command's output that say a probe ran."""
    return [line for line in said.splitlines() if line.startswith(("probing ", "no "))]


def mx_cases(status="excluded", **evidence):
    """What ``mx._label_rows`` gives for ``LABEL``: one case that needs no library."""
    stage = None if status == "served" else "generation"
    row = verdict(mx.plain_case(LABEL, "NN"), status, stage, "no kernel", **evidence)
    return [row], {"refused by the API": 3}


def mx_library():
    """The same with a served scaled case beside it: the job builds its library from the
    kernel the probe found."""
    served = verdict(SCALED)
    passed = {"status": "pass", "reason": "", "kernel": KERNEL}
    served["stages"] = dict(served["stages"], generation=passed)
    rows, refused = mx_cases()
    return [*rows, served], refused


def snapshot(directory):
    """Every file and directory below ``directory``: its bytes, and which file it is."""
    found = {}
    for path in sorted(Path(directory).rglob("*")):
        facts = path.stat()
        content = path.read_bytes() if path.is_file() else None
        found[path.relative_to(directory).as_posix()] = (content, facts.st_ino, facts.st_mtime_ns)
    return found


def kinds(directory):
    """The kinds of the cache entries in ``directory``, sorted."""
    return sorted(path.name.partition("-")[0] for path in Path(directory).glob("*.json"))


@pytest.fixture
def target(tmp_path, monkeypatch):
    """A made-up target with counted probes, no cache, and the job fakes for ``LABEL``.

    ``calls`` counts the probes, ``keys`` replaces a part of the cache key, ``verdicts``
    changes the probe's answer for a layout, ``mx`` names the MX labels with what their
    probe gives, and ``cache`` is a directory apart from any job.
    """
    found = SimpleNamespace(
        calls=dict.fromkeys(PROBES, 0),
        keys={},
        verdicts={},
        mx={},
        cache=tmp_path / "plan" / "cache",
    )

    def probe(arch, label, layout="NN"):
        found.calls["types"] += 1
        answer = {
            "type": label,
            "layout": layout,
            "key": TABLE[label]["key"],
            "status": "served",
            "served": True,
            "reason": "r",
            "origami_scoreable": True,
        }
        return dict(answer, **found.verdicts.get(layout, {}))

    def variants(arch, rows, workers=1, progress=None):
        found.calls["forms"] += 1
        forms = []
        for row in rows:  # a form is probed in the layouts the matrix serves
            served = [
                name for name, verdict in row["layouts"].items() if verdict["status"] == "served"
            ]
            forms.append(
                {
                    "type": row["type"],
                    "variant": "v",
                    "class": "c",
                    "layouts": dict.fromkeys(served, "refused"),
                    "reasons": dict.fromkeys(served, "r"),
                    "status": "refused",
                }
            )
        return forms

    def label_rows(arch, label):
        found.calls["mx"] += 1
        return found.mx[label]

    fakes.install(monkeypatch, labels=(LABEL,), arch=ARCH)  # the pool, the worker and the gate
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    monkeypatch.setattr(coverage, "preflight", lambda arch: None)
    monkeypatch.setattr(coverage, "candidates", lambda: TABLE)
    monkeypatch.setattr(coverage, "layouts", lambda label: fakes.LAYOUTS)
    monkeypatch.setattr(coverage, "probe", probe)
    monkeypatch.setattr(coverage, "_same_kernel", lambda *args: None)
    monkeypatch.setattr(coverage, "variants", variants)
    monkeypatch.setattr(coverage, "asm_caps", lambda arch: {"HasX": True})
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"OCP"}))
    for part in ("scorer", "generator", "source"):  # the profile's digest is the real one
        monkeypatch.setattr(
            coverage, f"{part}_digest", lambda *arch, part=part: found.keys.get(part, part)
        )
    monkeypatch.setattr(mx, "labels", lambda: tuple(found.mx))
    monkeypatch.setattr(mx, "_label_rows", label_rows)
    monkeypatch.setenv(mx.WORKERS_ENV, "1")
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")  # a probe process sets it where it is unset
    monkeypatch.setattr(stages_module, "_PRODUCED", {})
    # set_cache_dir has no undo: its settings are put back after the test. No cache until a
    # test names one, whatever the environment says.
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", True)
    monkeypatch.setattr(coverage, "CACHE_READ_ONLY", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    fresh(monkeypatch)
    return found


def probed(target, times):
    """Whether the target was enumerated ``times`` times so far, the MX cases only if a test
    named an MX label."""
    wanted = {name: times * count for name, count in PROBES.items() if name != "mx" or target.mx}
    return {name: target.calls[name] for name in wanted} == wanted


def edited(path, change):
    """Rewrite a cache record with ``change`` applied to it: valid JSON, other rows."""
    record = json.loads(path.read_text())
    change(record)
    path.write_text(json.dumps(record))


# --- the switch -------------------------------------------------------------------------------


def test_a_cache_that_is_only_read_is_used_and_never_written(target, tmp_path, monkeypatch):
    coverage.set_cache_dir(target.cache)
    rows, forms = coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    assert probed(target, 1) and kinds(target.cache) == ["matrix", "variants"]
    held = snapshot(target.cache)
    # A hit is used: nothing is probed, and the rows are the ones that were probed.
    coverage.set_cache_dir(target.cache, read_only=True)
    fresh(monkeypatch)
    assert coverage.matrix(ARCH) == rows and coverage.variant_rows(ARCH) == forms
    assert probed(target, 1) and snapshot(target.cache) == held
    # A miss (the entries are another source tree's) is probed, and stored nowhere.
    target.keys["source"] = "another tree"
    fresh(monkeypatch)
    assert coverage.matrix(ARCH) == rows and coverage.variant_rows(ARCH) == forms
    assert probed(target, 2) and snapshot(target.cache) == held
    # The same miss in a cache that may be written is kept: the switch alone stopped it.
    coverage.set_cache_dir(target.cache)
    fresh(monkeypatch)
    coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    assert probed(target, 3) and len(kinds(target.cache)) == 4
    # An entry that cannot be used is probed again and left as it is.
    (spoiled,) = (path for path in target.cache.glob("matrix-*.json") if path.name in held)
    spoiled.write_text("{not json")
    del target.keys["source"]
    held = snapshot(target.cache)
    coverage.set_cache_dir(target.cache, read_only=True)
    fresh(monkeypatch)
    assert coverage.matrix(ARCH) == rows and target.calls["types"] == 4 * PROBES["types"]
    assert spoiled.read_text() == "{not json" and snapshot(target.cache) == held
    # A directory that is not there is not made.
    coverage.set_cache_dir(tmp_path / "absent" / "cache", read_only=True)
    fresh(monkeypatch)
    assert coverage.matrix(ARCH) == rows and coverage.variant_rows(ARCH) == forms
    assert not (tmp_path / "absent").exists()
    # The switch is the call's: naming a directory again without it writes again.
    coverage.set_cache_dir(tmp_path / "absent" / "cache")
    assert coverage.CACHE_READ_ONLY is False
    fresh(monkeypatch)
    coverage.matrix(ARCH)
    assert kinds(tmp_path / "absent" / "cache") == ["matrix"]


def test_the_operand_memory_setting_is_part_of_the_key(target, monkeypatch):
    """A probe without a usable operand budget answers "gap": rows probed under one setting
    are not another's."""
    coverage.set_cache_dir(target.cache)
    rows = coverage.matrix(ARCH)
    held = snapshot(target.cache)
    coverage.set_cache_dir(target.cache, read_only=True)
    for setting in (str(8 << 30), None):
        if setting is None:
            monkeypatch.delenv(shapes.MEMORY_SETTING)
        else:
            monkeypatch.setenv(shapes.MEMORY_SETTING, setting)
        before = target.calls["types"]
        fresh(monkeypatch)
        assert coverage.matrix(ARCH) == rows
        assert target.calls["types"] == before + PROBES["types"], setting  # a miss
    assert snapshot(target.cache) == held
    monkeypatch.setenv(shapes.MEMORY_SETTING, str(16 << 30))  # the setting of the entry
    fresh(monkeypatch)
    before = target.calls["types"]
    assert coverage.matrix(ARCH) == rows and target.calls["types"] == before


@needs_generator
def test_the_mx_cases_follow_the_switch(target, monkeypatch):
    target.mx[LABEL] = mx_cases()
    coverage.set_cache_dir(target.cache)
    found = mx.matrix(ARCH)
    assert found == {LABEL: target.mx[LABEL]} and target.calls["mx"] == 1
    assert kinds(target.cache) == ["mx"]
    held = snapshot(target.cache)
    coverage.set_cache_dir(target.cache, read_only=True)
    fresh(monkeypatch)
    assert mx.matrix(ARCH) == found and target.calls["mx"] == 1  # read, not probed
    target.keys["generator"] = "another generator"
    fresh(monkeypatch)
    assert mx.matrix(ARCH) == found and target.calls["mx"] == 2  # probed, not stored
    assert snapshot(target.cache) == held
    # The probe processes of a larger listing store their own label's rows: they are given
    # the cache directory only where it may be written.
    handed = []

    def pooled(arch, label, cache_dir, rules):
        handed.append(cache_dir)
        return target.mx[label], None

    monkeypatch.setattr(mx, "ProcessPoolExecutor", fakes.Pool)
    monkeypatch.setattr(fakes.Pool, "worker", pooled)
    target.mx.update({name: ([], {}) for name in ("c", "d")})
    fresh(monkeypatch)
    assert list(mx.matrix(ARCH, workers=2)) == [LABEL, "c", "d"]
    assert handed == [None] * 3 and snapshot(target.cache) == held
    coverage.set_cache_dir(target.cache)
    fresh(monkeypatch)
    mx.matrix(ARCH, workers=2)
    assert handed[3:] == [target.cache] * 3
    # Such a process, given none, stores nothing, whatever cache its environment names.
    monkeypatch.setenv(coverage.CACHE_ENV, str(target.cache))
    fresh(monkeypatch)
    assert mx._pooled(ARCH, LABEL, None, None) == (target.mx[LABEL], None)
    assert snapshot(target.cache) == held


@needs_generator
def test_an_mx_entry_is_used_only_as_the_rows_that_were_probed(target, monkeypatch):
    """The record of a type's MX cases carries the digest of the rows as they were probed,
    in the cache's own encoding: an entry that would read back otherwise is never written,
    and one that was changed since is a miss."""
    coverage.set_cache_dir(target.cache)
    # The record is plain JSON, where a tuple reads back as a list: such rows are not stored.
    target.mx[LABEL] = mx_cases(quotes=("a rule", "its source"))
    assert mx.matrix(ARCH)[LABEL] == target.mx[LABEL] and not target.cache.exists()
    target.mx[LABEL] = mx_library()
    fresh(monkeypatch)
    found = mx.matrix(ARCH)
    (entry,) = target.cache.iterdir()
    assert json.loads(entry.read_text())["rows_sha256"] == mx._digest(*target.mx[LABEL])
    fresh(monkeypatch)
    assert mx.matrix(ARCH) == found and target.calls["mx"] == 2  # a hit
    # Still one JSON object of this key and label, without the case that needs a library: a
    # build would plan a job without it. The digest is not the rows': the type is probed.
    stored = entry.read_bytes()
    edited(entry, lambda record: record["rows"].pop())
    assert len(mx._unpack(json.loads(entry.read_text()))[0]) == 1 and mx._load(ARCH, LABEL) is None
    coverage.set_cache_dir(target.cache, read_only=True)
    fresh(monkeypatch)
    assert mx.matrix(ARCH) == found and target.calls["mx"] == 3
    assert len(mx.plans(mx.matrix(ARCH))) == 1
    # A record without the digest (an earlier format) is a miss too, and so is one whose
    # reason was reworded.
    for change in (
        lambda record: record.pop("rows_sha256"),
        lambda record: record["rows"][0].__setitem__(3, "another reason"),
    ):
        entry.write_bytes(stored)
        assert mx._load(ARCH, LABEL) == found[LABEL]
        edited(entry, change)
        assert mx._load(ARCH, LABEL) is None


# --- the prepare step -------------------------------------------------------------------------


def states(report):
    return {entry["name"]: entry["state"] for entry in report["entries"]}


@needs_generator
def test_prepare_fills_the_cache_once_and_checks_what_a_build_would_read(target, monkeypatch):
    target.mx[LABEL] = mx_library()
    coverage.set_cache_dir(target.cache)
    report = coverage.prepare(ARCH)
    assert probed(target, 1) and report["complete"] is True
    assert report["arch"] == ARCH and report["directory"] == str(target.cache)
    assert states(report) == dict.fromkeys(("matrix", "variants", f"mx {LABEL}"), "written")
    assert [entry["rows"] for entry in report["entries"]] == [1, 1, 2]
    assert sorted(entry["file"] for entry in report["entries"]) == sorted(
        path.name for path in target.cache.iterdir()
    )
    assert kinds(target.cache) == ["matrix", "mx", "variants"]
    assert coverage.CACHE_READ_ONLY is False  # only while it probed
    # Prepared again, by another process: nothing is probed, and nothing is written.
    held = snapshot(target.cache)
    fresh(monkeypatch)
    again = coverage.prepare(ARCH)
    assert probed(target, 1) and again["complete"] is True
    assert set(states(again).values()) == {"kept"} and snapshot(target.cache) == held
    # Not again in the process that prepared, whatever it holds in memory: what is published
    # is what one process probed under one key.
    with pytest.raises(coverage.CoverageError, match="in a new process"):
        coverage.prepare(ARCH)
    # It writes: a cache that is only read, or none, cannot be prepared.
    coverage.set_cache_dir(target.cache, read_only=True)
    with pytest.raises(coverage.CoverageError, match="that this process may write"):
        coverage.prepare(ARCH)
    coverage.set_cache_dir(None)
    with pytest.raises(coverage.CoverageError, match="that this process may write"):
        coverage.prepare(ARCH)
    assert probed(target, 1) and snapshot(target.cache) == held


@needs_generator
def test_prepare_publishes_no_entry_that_could_not_stand_in_for_the_probes(target, monkeypatch):
    coverage.set_cache_dir(target.cache)
    # MX verdicts that would not read back as probed (a tuple), then a tool failure among
    # them, which is no fact about the target: neither is published.
    for cases in (mx_cases(quotes=("a rule", "its source")), mx_cases("error")):
        target.mx[LABEL] = cases
        fresh(monkeypatch)
        report = coverage.prepare(ARCH)
        assert report["complete"] is False and states(report)[f"mx {LABEL}"] == "missing"
        assert kinds(target.cache) == ["matrix", "variants"]
    assert states(report) == {"matrix": "kept", "variants": "kept", f"mx {LABEL}": "missing"}
    # With verdicts that survive, the same cache becomes complete.
    target.mx[LABEL] = mx_cases()
    fresh(monkeypatch)
    report = coverage.prepare(ARCH)
    assert report["complete"] is True and states(report)[f"mx {LABEL}"] == "written"
    # A matrix with a tool failure is not published: every build would keep the failure
    # after the tool has recovered. Nor are the form rows, probed in the layouts it serves.
    target.keys["source"] = "another tree"
    target.verdicts["TT"] = FAILED
    fresh(monkeypatch)
    before = kinds(target.cache)
    report = coverage.prepare(ARCH)
    assert report["complete"] is False
    assert states(report) == {"matrix": "missing", "variants": "missing", f"mx {LABEL}": "written"}
    assert kinds(target.cache) == sorted([*before, "mx"])
    # Where a build that writes the cache left both, they are named and not taken.
    fresh(monkeypatch)
    failing, lacking = coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    assert failing[0]["status"] == "error" and "TT" not in lacking[0]["layouts"]
    fresh(monkeypatch)
    report = coverage.prepare(ARCH)
    assert report["complete"] is False
    assert states(report) == {"matrix": "failed", "variants": "orphan", f"mx {LABEL}": "kept"}
    # The tool recovers and the matrix is removed. The form rows of the failed matrix are
    # still not taken: they lack the layout it did not serve.
    files = {entry["name"]: target.cache / entry["file"] for entry in report["entries"]}
    files["matrix"].unlink()
    target.verdicts.clear()
    fresh(monkeypatch)
    report = coverage.prepare(ARCH)
    assert report["complete"] is False
    assert states(report) == {"matrix": "written", "variants": "orphan", f"mx {LABEL}": "kept"}
    files["variants"].unlink()
    fresh(monkeypatch)
    report = coverage.prepare(ARCH)
    assert report["complete"] is True
    assert states(report) == {"matrix": "kept", "variants": "written", f"mx {LABEL}": "kept"}
    fresh(monkeypatch)
    assert "TT" in coverage.variant_rows(ARCH)[0]["layouts"]  # what a build reads now
    # An entry that was changed since it was written is probed again and replaced.
    probes = dict(target.calls)
    edited(mx._cache_file(ARCH, LABEL)[0], lambda record: record["rows"].pop())
    fresh(monkeypatch)
    report = coverage.prepare(ARCH)
    assert report["complete"] is True and target.calls == dict(probes, mx=probes["mx"] + 1)
    assert states(report) == {"matrix": "kept", "variants": "kept", f"mx {LABEL}": "written"}


def test_prepare_publishes_nothing_of_a_run_in_which_the_guard_refused_a_read(
    target, tmp_path, monkeypatch
):
    library = tmp_path / "denied" / "library.yaml"
    library.parent.mkdir()
    library.write_text("Solutions: []\n")
    target.mx[LABEL] = ([], {})

    def reads(arch, label):
        try:  # as a probe does, the stand-in turns the refusal into its answer
            open(library).close()
        except PermissionError:
            pass
        return target.mx[label]

    monkeypatch.setattr(mx, "_label_rows", reads)
    coverage.set_cache_dir(target.cache)
    with fakes.session(tmp_path) as active:
        with pytest.raises(coverage.CoverageError, match="refused a read while") as refused:
            coverage.prepare(ARCH)
    assert str(library) in str(refused.value) and "nothing is published" in str(refused.value)
    assert [violation["path"] for violation in active.violations] == [str(library)]
    # The types and the forms were probed cleanly before the refusal: nothing was written
    # all the same, and the MX cases probed meanwhile are forgotten.
    assert target.calls["types"] == PROBES["types"] and not target.cache.exists()
    assert ARCH not in coverage._MX and ARCH not in mx._MATRIX
    assert coverage.CACHE_READ_ONLY is False
    # Not again in this process, which may hold more of the refused run than those rows.
    monkeypatch.setattr(mx, "_label_rows", lambda arch, label: target.mx[label])
    with pytest.raises(coverage.CoverageError, match="in a new process"):
        coverage.prepare(ARCH)
    assert not target.cache.exists()
    # A new process, without the refusal, probes everything and publishes it.
    fresh(monkeypatch)
    with fakes.session(tmp_path) as active:
        report = coverage.prepare(ARCH)
    assert report["complete"] is True and active.violations == []
    assert set(states(report).values()) == {"written"}
    assert target.calls["types"] == 2 * PROBES["types"]
    held = snapshot(target.cache)
    # A read refused while the entries are published: none of this run's is kept, and the
    # entries that were there stay.
    store = mx._store

    def storing(arch, label, rows, refusals):
        if coverage.cache_writable():  # the prepare step's own call, not a probe's
            try:
                open(library).close()
            except PermissionError:
                pass
        store(arch, label, rows, refusals)

    monkeypatch.setattr(mx, "_store", storing)
    target.keys["scorer"] = "another scorer"
    fresh(monkeypatch)
    with fakes.session(tmp_path):
        with pytest.raises(coverage.CoverageError, match="were published") as refused:
            coverage.prepare(ARCH)
    assert str(library) in str(refused.value) and snapshot(target.cache) == held


# --- the driver's command line ----------------------------------------------------------------


def run(*arguments):
    return driver.main(["--arch", ARCH, *map(str, arguments)])


@needs_generator
def test_the_driver_prepares_the_cache_and_builds_nothing(target, tmp_path, monkeypatch, capsys):
    def build(*arguments, **options):
        raise AssertionError("the prepare step built a job")

    monkeypatch.setattr(driver, "build_all", build)
    target.mx[LABEL] = mx_cases()
    assert run("--coverage-cache", target.cache, "--prepare", "--workers", 1) == 0
    said = capsys.readouterr().out.splitlines()
    assert said[-4] == f"PREPARED: {ARCH} in {target.cache}: 3 entries (3 written)"
    listed = [
        re.fullmatch(r"  written  ((matrix|variants|mx)-[\w.+-]+\.json): 1 (.*)", line)
        for line in said[-3:]
    ]
    assert [found[3] for found in listed] == ["problem types", "form rows", f"MX cases of {LABEL}"]
    assert sorted(found[1] for found in listed) == sorted(p.name for p in target.cache.iterdir())
    assert kinds(target.cache) == ["matrix", "mx", "variants"] and probed(target, 1)
    assert [path.name for path in tmp_path.iterdir()] == ["plan"]  # nothing beside the cache
    assert guard.active() is None and coverage.CACHE_READ_ONLY is False
    # Again, as another process: every entry is there, and the command says so.
    held = snapshot(target.cache)
    fresh(monkeypatch)
    assert run("--coverage-cache", target.cache, "--prepare", "--workers", 1) == 0
    assert f"{target.cache}: 3 entries (3 kept)" in capsys.readouterr().out
    assert probed(target, 1) and snapshot(target.cache) == held
    # The cache may be the one the environment names.
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.setenv(coverage.CACHE_ENV, str(tmp_path / "named" / "cache"))
    fresh(monkeypatch)
    assert run("--prepare", "--workers", 1) == 0
    assert "3 entries (3 written)" in capsys.readouterr().out
    assert kinds(tmp_path / "named" / "cache") == ["matrix", "mx", "variants"]
    # A cache that would not stand in for the probes is not a prepared one: exit 1.
    target.mx[LABEL] = mx_cases("error")
    target.keys["source"] = "another tree"
    fresh(monkeypatch)
    assert run("--coverage-cache", target.cache, "--prepare", "--workers", 1) == 1
    said = capsys.readouterr()
    assert f"NOT PREPARED: {ARCH} in {target.cache}: 3 entries (2 written, 1 missing)" in said.out
    assert "probes what it does not hold" in said.err


def test_the_cache_options_are_refused_where_they_cannot_hold(
    target, tmp_path, monkeypatch, capsys
):
    def refused(*arguments):
        with pytest.raises(SystemExit) as usage:
            run(*arguments)
        assert usage.value.code == 2
        return capsys.readouterr().err

    job = tmp_path / "jobs" / "job"
    assert "the following arguments are required: --out" in refused()
    assert "it takes --arch, --coverage-cache and --workers, not --out, --type" in refused(
        "--prepare", "--coverage-cache", target.cache, "--out", job, "--type", LABEL
    )
    assert "not --read-only-cache" in refused(
        "--prepare", "--coverage-cache", target.cache, "--read-only-cache"
    )
    assert f"--prepare needs --coverage-cache or {coverage.CACHE_ENV}" in refused("--prepare")
    assert "--read-only-cache needs --coverage-cache" in refused("--out", job, "--read-only-cache")
    assert "is no directory, so nothing was prepared there" in refused(
        "--out", job, "--coverage-cache", target.cache, "--read-only-cache"
    )
    assert "the worker limit must be a positive integer" in refused(
        "--prepare", "--coverage-cache", target.cache, "--workers", -2
    )
    # A job and a cache inside one another: the job would be written into the cache, or the
    # cache would be part of the job.
    for out, cache in ((target.cache / "job", target.cache), (job, job / "cache")):
        assert "lie inside one another" in refused("--out", out, "--coverage-cache", cache)
    # A directory beside the job is an earlier job to the build's guard: every read of it
    # would be refused. The command says so before it makes anything.
    beside = tmp_path / "jobs" / "cache"
    beside.mkdir(parents=True)
    said = refused("--out", job, "--coverage-cache", beside)
    assert f"--coverage-cache {beside}: the library-free guard of this command refuses" in said
    assert f"inside the denied library root {beside}" in said
    # A directory the guard denies as it is written, wherever its link leads.
    logic, elsewhere = tmp_path / "logic", tmp_path / "elsewhere"
    logic.mkdir()
    elsewhere.mkdir()
    (logic / "link").symlink_to(elsewhere)
    monkeypatch.setenv("KINTSUGI_LOGIC_ROOT", str(logic))
    for command in (["--out", job], ["--prepare"]):
        said = refused(*command, "--coverage-cache", logic / "link")
        assert f"--coverage-cache {logic / 'link'}: the library-free guard" in said
        assert f"inside the denied library root {logic}" in said
    (logic / "sub").mkdir()
    (tmp_path / "way").symlink_to(logic / "sub")
    said = refused("--out", job, "--coverage-cache", tmp_path / "way" / ".." / "cache")
    assert f"inside the denied library root {logic}" in said  # where it leads: logic/cache
    monkeypatch.delenv("KINTSUGI_LOGIC_ROOT")
    # The cache the environment names is held to the same rule once it is to be read only.
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.setenv(coverage.CACHE_ENV, str(beside))
    said = refused("--out", job, "--read-only-cache")
    assert f"{coverage.CACHE_ENV} {beside}: the library-free guard" in said
    assert not job.exists() and not target.cache.exists() and not list(beside.iterdir())
    assert not list(elsewhere.iterdir())
    assert not any(target.calls.values()) and coverage.CACHE_READ_ONLY is False


def test_a_build_that_names_no_cache_uses_the_environment_s_as_before(
    target, tmp_path, monkeypatch, capsys
):
    """The cache options change nothing for a command that gives none of them: the cache
    the environment names is read and written, and no rule of the command looks at it."""
    named = tmp_path / "jobs" / "cache"  # beside the job, and not there yet
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.setenv(coverage.CACHE_ENV, str(named))
    assert run("--out", tmp_path / "jobs" / "job") == 0
    assert "\nCHECKS PASSED: 4 libraries" in capsys.readouterr().out
    assert probed(target, 1) and kinds(named) == ["matrix", "variants"]
    assert coverage.CACHE_DIR is None and coverage.CACHE_READ_ONLY is False


def job_of(directory):
    """A job that the command line built, as it must agree with another build of the same
    request (``parallel_harness.comparable``), without the audit of its session: that one
    lists what the process opened, the cache's entries or the probes' files."""
    found = harness.comparable(json.loads((directory / "zero-shot-job.json").read_text()))
    del found["library-free-audit.json"]
    # The harness builds no MX library: it masks the hashes of the published base libraries,
    # which follow the job's path, and these are the same hashes of the MX ones.
    for item in found["freeze.json"]["mx_published"]:
        item.update(dict.fromkeys(("sha256", "record_sha256", "audit_sha256"), "<volatile>"))
    return found


@needs_generator
def test_a_build_reads_a_prepared_cache_without_probing_or_writing(
    target, tmp_path, monkeypatch, capsys
):
    target.mx[LABEL] = mx_library()
    handed, plain = [], fakes.Pool.worker

    def worker(arch, label, layout, out_dir, deny, options):
        handed.append((label, layout, dict(options)))  # what the library's process is given
        return plain(arch, label, layout, out_dir, deny, options)

    monkeypatch.setattr(fakes.Pool, "worker", worker)
    # A build that probes: four base libraries and the library of the served MX case.
    assert run("--out", tmp_path / "probing" / "job") == 0
    said = capsys.readouterr().out
    assert "\nCHECKS PASSED: 5 libraries" in said and probes_said(said) and probed(target, 1)
    planned = list(handed)
    assert [given.get("mx", {}).get("case") for _, _, given in planned].count(
        mx.case_id(SCALED)
    ) == 1
    probing = job_of(tmp_path / "probing" / "job")
    fresh(monkeypatch)
    assert run("--coverage-cache", target.cache, "--prepare", "--workers", 1) == 0
    held = snapshot(target.cache)
    assert probed(target, 2) and probes_said(capsys.readouterr().out)
    for name, options in (("read", ["--read-only-cache"]), ("kept", [])):
        fresh(monkeypatch)
        handed.clear()
        out = tmp_path / name / "job"
        assert run("--out", out, "--coverage-cache", target.cache, *options) == 0
        said = capsys.readouterr().out
        assert "\nCHECKS PASSED: 5 libraries" in said and not probes_said(said)
        assert probed(target, 2) and snapshot(target.cache) == held, name
        # Every library's process is given what the probing build gave it: the same
        # libraries in the same order, the MX library with the same kernel plan.
        assert handed == planned
        job = json.loads((out / "zero-shot-job.json").read_text())
        produced = job["timing"]["discovery"]
        assert [produced[kind]["computed"] for kind in ("matrix", "variants")] == [False, False]
        session = job["library_free"]["session"]
        assert session["status"] == "guarded" and session["violations"] == 0
        assert str(target.cache) not in session["deny_roots"] + session["allowed_roots"]
        audit = json.loads((out / "library-free-audit.json").read_text())
        assert sorted(p for p in audit["paths"] if p.startswith(str(target.cache))) == sorted(
            str(path) for path in target.cache.iterdir()
        )
        # And the job is the probing build's: its record, every library record and logic
        # file, the scope and the freeze.
        reading = job_of(out)
        assert sorted(reading) == sorted(probing)
        for part in reading:
            assert reading[part] == probing[part], (name, part)
    # Entries of another source tree are not this build's: it probes, says so, and with the
    # switch the directory still holds what the prepare step left, to the byte.
    target.keys["source"] = "another tree"
    fresh(monkeypatch)
    out = tmp_path / "other" / "job"
    assert run("--out", out, "--coverage-cache", target.cache, "--read-only-cache") == 0
    said = capsys.readouterr().out
    for kind in ("matrix", "variants"):
        assert f"no {kind} of {ARCH} in the coverage cache: probing" in said
    assert f"probing the MX cases of {LABEL} on {ARCH}" in said
    assert probed(target, 3) and snapshot(target.cache) == held
    job = json.loads((out / "zero-shot-job.json").read_text())
    assert job["timing"]["discovery"]["matrix"]["computed"] is True
    assert guard.active() is None


@needs_generator
def test_a_job_planned_from_a_prepared_cache_is_the_job_planned_from_probes(
    target, tmp_path, monkeypatch
):
    target.mx[LABEL] = mx_cases()
    harness.install(monkeypatch, (LABEL,))  # the libraries: stub synthesis in spawned processes
    fresh(monkeypatch)
    probing = harness.build(tmp_path / "probing" / "job", 2)
    assert probed(target, 1) and probing["verdict"]["status"] == "checks_passed"
    fresh(monkeypatch)
    coverage.set_cache_dir(target.cache)
    assert coverage.prepare(ARCH)["complete"] is True and probed(target, 2)
    held = snapshot(target.cache)
    fresh(monkeypatch)
    coverage.set_cache_dir(target.cache, read_only=True)
    reading = harness.build(tmp_path / "reading" / "job", 2)
    assert probed(target, 2) and snapshot(target.cache) == held
    # The rows a build plans from are those it would have probed, so everything it plans,
    # builds, gates and seals is the same: the result, each record and logic file, the freeze.
    for name in ("served_types", "not_served", "scope", "mx_libraries"):
        assert reading[name] == probing[name], name
    assert harness.comparable(reading) == harness.comparable(probing)
    compared = identity.compare(Path(probing["out_dir"]), Path(reading["out_dir"]))
    assert compared["identical"] is True, compared["differences"]
    assert compared["verdicts"] == ["checks_passed", "checks_passed"]
