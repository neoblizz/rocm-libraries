#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 -m pytest polymorphic-tensile/tools/test_fe_guard.py -q   (or run it directly)

Fail-closed tests for the feature-enable bench driver (bench/remote/fe2_run.py) and
reducer (tools/feature_enable_p2.py analyze), CPU only, against the WORKING TREE.

The mock hipblaslt-bench replays REAL output: tools/fixtures/fe3_cell11_gfx942.log is
one guarded run of cell 11 on an MI300X node (incumbent, sk3 = StaticGrid, sk4 and
sk4_ws = DynamicWorkQueue without / with work stealing; launch summaries, listings
and --verify_strict rows exactly as the bench and host printed them). Scenarios
perturb that output and must never enable an edit, while the unperturbed run must:

  * the eight mocks the phase-2 guard accepted (codex-review round 33), now on the
    real schema: wrong timed UID, zero final grid, wrong tile count, unknown DP
    status, ambiguous timing, zero iters, negative block, contradictory counts;
  * phase-3 additions: missing UID, two launch summaries, a DynamicWorkQueue arm
    that reported static or contradicted itself, an arm without a frozen
    prediction, malformed / extra / foreign timing records, missing identity,
    duplicate meta records, one cell measured in two runs;
  * codex-review-2's corruption harness (tools/codex_review_fe2.py on its review
    branch, rounds 13-14: summary, validation, timing, saved-record and framing
    corruptions of a real cell-11 log, tools/fixtures/fe2_cell11_r20_gfx942.log),
    when that branch is available locally;
  * codex-review-2's four-arm harnesses, with the reviewer's local r22 panel:
    30 dynamic faults and 5 position designs (rounds 25/26), 18 protocol faults
    (round 30), 30 damaged frames of a positive S cell decision and a pure
    slot-position effect (rounds 37/40, tools/codex_review_joint.py).

The phase-2 mock of tools/codex_review_guard.py (two-column result rows, partial
launch summaries) is no longer a valid bench response: the driver now requires
the real schema, so it is refused as a whole and not run here.
"""

from contextlib import contextmanager, redirect_stdout
import csv
from functools import partial
import importlib
import importlib.util
from io import StringIO
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PT = HERE.parent
FIXTURES = HERE / "fixtures"
sys.path.insert(0, str(HERE))
import codex_review_guard as crg  # noqa: E402


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem + "_worktree", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DRIVER = _load(PT / "bench/remote/fe2_run.py")
REDUCER = _load(HERE / "feature_enable_p2.py")


def _rows(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def _write(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _blocks(text):
    """{'discover': body, 'summary sk3': body, 'validate inc': body, ...}."""
    out = {}
    for part in text.split("## ")[1:]:
        head, _, body = part.partition("\n")
        out[head.rsplit(" rc=", 1)[0]] = body
    return out


SUMMARY = "TensileLite::StreamK LAUNCH SUMMARY"


def _split_streams(body):
    """(stdout, stderr) of one logged call: the driver logs stdout then stderr, and
    stderr holds the launch summary when there is one."""
    if SUMMARY in body:
        so, se = body.split(SUMMARY, 1)
        return so.rstrip("\n") + "\n", SUMMARY + se.rstrip("\n") + "\n"
    return body.rstrip("\n") + "\n", ""


# ---------------------------------------------------------------------------
# the real-schema mock (one guarded MI300X run of cell 11)
# ---------------------------------------------------------------------------

FX = _blocks((FIXTURES / "fe3_cell11_gfx942.log").read_text())
ARM_OF = {}
for _arm in ("inc", "sk3", "sk4", "sk4_ws"):
    _so, _ = _split_streams(FX[f"summary {_arm}"])
    _l, = DRIVER.parse_listings(_so)
    ARM_OF[_l["index"]] = dict(_l, arm=_arm)
INDEX = {v["arm"]: k for k, v in ARM_OF.items()}
LATENCY = {"inc": 100.0, "sk3": 80.0, "sk4": 75.0, "sk4_ws": 70.0}
FLOPS = 2.0 * 2 * 512 * 25600            # cell 11: m=2, n=512, k=25600


def _retime(stdout, us):
    """The same output with the row's us / Gflops / GB/s for a latency of `us`."""
    lines = stdout.splitlines()
    h = next(i for i, line in enumerate(lines) if DRIVER.HEADER_LINE.match(line))
    keys = DRIVER.HEADER_LINE.match(lines[h]).group(2).split(",")
    row = dict(zip(keys, DRIVER.split_csv(lines[h + 1].strip())))
    traffic = float(row["hipblaslt-GB/s"]) * float(row["us"])
    row.update({"hipblaslt-Gflops": f"{FLOPS / (us * 1e3):.6g}",
                "hipblaslt-GB/s": f"{traffic / us:.6g}", "us": f"{us:g}"})
    lines[h + 1] = "    " + ",".join(row.values())
    return "\n".join(lines) + "\n"


def _edit_summary(se, **fields):
    for k, v in fields.items():
        if v is None:
            se, n = re.subn(rf"^    {k}\s*=.*\n", "", se, flags=re.M)
        else:
            se, n = re.subn(rf"^(    {k}\s*= ).*$", rf"\g<1>{v}", se, flags=re.M)
        assert n == 1, k
    return se


def real_bench(command, env=None, timeout=900, *, scenario, timed_calls):
    if "all" in command:
        so, se = _split_streams(FX["discover"])
        arm = "inc"
    else:
        idx = int(command[command.index("--solution_index") + 1])
        if idx not in ARM_OF:
            return 2, "", "no such solution", 0
        arm = ARM_OF[idx]["arm"]
        if "--verify_strict" in command:
            so, se = _split_streams(FX[f"validate {arm}"])
        else:
            so, se = _split_streams(FX[f"summary {arm}"])
            if not (env and env.get("TENSILE_DB")):
                se = ""
    iters = int(command[command.index("-i") + 1])
    timed = iters not in (1, 20) and "--verify_strict" not in command
    if iters == 20 or timed:
        so = _retime(so, LATENCY[arm])
    if timed:
        timed_calls[arm] = timed_calls.get(arm, 0) + 1
    first_timed = timed and timed_calls[arm] == 1
    if scenario == "missing UID":
        so = re.sub(r"^\s*--Solution UID:.*\n", "", so, flags=re.M)
    if scenario == "wrong timed UID" and first_timed and arm == "sk3":
        so = so.replace(ARM_OF[INDEX["sk3"]]["uid"], "0uWRONG")
    if scenario == "ambiguous timing" and first_timed and arm == "sk3":
        so += so.replace("[0]:", "[1]:")
    if se:
        if scenario == "zero final grid" and arm == "sk3":
            se = _edit_summary(se, final="0")
        if scenario == "wrong tile count" and arm == "sk3":
            se = _edit_summary(se, tiles="9")
        if scenario == "unknown DP status" and arm == "sk3":
            se = _edit_summary(se, dpOnly=None)
        if scenario == "two summaries" and arm == "sk4_ws":
            se += se
        if scenario == "dynamic arm ran static" and arm == "sk4_ws":
            se = se.replace("EffectiveWorkAssignment=DynamicWorkQueue",
                            "EffectiveWorkAssignment=StaticGrid")
            se = _edit_summary(se, isDynamic="no")
        if scenario == "dynamic arm not dynamic" and arm == "sk4_ws":
            se = _edit_summary(se, isDynamic="no")
    return 0, so, se, 0


#: scenario -> arms the guard may enable (everything else must be kept)
EXPECTED = {
    "positive control": {"sk3", "sk4", "sk4_ws"},
    # the eight phase-2 accepts, real schema
    "wrong timed UID": set(),
    "zero final grid": {"sk4", "sk4_ws"},
    "wrong tile count": {"sk4", "sk4_ws"},
    "unknown DP status": {"sk4", "sk4_ws"},
    "ambiguous timing": set(),
    "zero iters": set(),
    "negative block": set(),
    "contradictory counts": set(),
    # phase 3
    "missing UID": set(),
    "two summaries": {"sk3", "sk4"},
    "dynamic arm ran static": {"sk3", "sk4"},
    "dynamic arm not dynamic": {"sk3", "sk4"},
    "no frozen prediction for the new arm": {"sk3", "sk4"},
    "malformed timing record": set(),
    "extra arm record": set(),
    "timing row with another UID": set(),
    "missing identity": set(),
    "duplicate meta record": set(),
    "measured in two runs": set(),
}


def _frozen_cell11(scenario):
    rows = _rows(PT / "data/feature_enable_p3_frozen_gfx942.csv")
    fr = next(r for r in rows if r["cell"] == "11")
    if scenario == "no frozen prediction for the new arm":
        fr = {k: v for k, v in fr.items() if not k.endswith("_sk4_ws")}
    return fr


def run_case(root, scenario):
    frozen = _frozen_cell11(scenario)
    _write(root / "frozen.csv", [frozen])
    names = [ARM_OF[INDEX[a]]["name"] for a in ("inc", "sk3", "sk4", "sk4_ws")]
    man_cell = 12 if scenario == "missing identity" else 11
    _write(root / "manifest.csv", [dict(cell=man_cell, out_file="mock.yaml", inc_built_index=0,
                                        sk3_built_index=1, sk4_built_index=2,
                                        sk4_ws_built_index=3)])
    _write(root / "names.csv", [dict(file="mock.yaml", index_in_file=i, name=n)
                                for i, n in enumerate(names)])
    arguments, reason = REDUCER.bench_args(frozen)
    assert not reason
    cells = root / "cells.txt"
    cells.write_text(f"11|{' '.join(arguments)}||{names[0]}|MT16x64x256|{names[1]}||"
                     f"sk4={names[2]}|sk4_ws={names[3]}\n")
    out = root / scenario.replace(" ", "_")
    argv = ["mock", "--cells", str(cells), "--bench", "no-bench", "--out-dir", str(out)]
    bench = partial(real_bench, scenario=scenario, timed_calls={})
    with (patch.object(sys, "argv", argv), patch.object(DRIVER, "run", side_effect=bench),
          patch.object(DRIVER.time, "sleep"), redirect_stdout(StringIO())):
        DRIVER.main()
    timing = out / "timing.csv"
    slots = _rows(timing) if timing.exists() and timing.stat().st_size else []
    record, = _rows(out / "meta.csv")
    if scenario == "zero iters":
        _write(timing, [dict(s, iters=0) for s in slots])
    if scenario == "negative block":
        _write(timing, [dict(slots[1], block=-1, us=10000), *slots])
    if scenario == "contradictory counts":
        _write(out / "meta.csv", [dict(record, n_timings=8, n_timings_expected=16)])
    if scenario == "malformed timing record":
        _write(timing, [dict(slots[0], us="abc")] + slots[1:])
    if scenario == "extra arm record":
        _write(timing, slots + [dict(slots[1], arm="sk9", block=0, pos=99)])
    if scenario == "timing row with another UID":
        _write(timing, [dict(slots[1], uid="0uWRONG")] + [s for i, s in enumerate(slots) if i != 1])
    if scenario == "missing identity":
        _write(out / "meta.csv", [{k: v for k, v in record.items() if not k.endswith("_kernel")}])
    if scenario == "duplicate meta record":
        _write(out / "meta.csv", [record, dict(record, sk4_ws_final="0")])
    runs = [out]
    if scenario == "measured in two runs":
        shutil.copytree(out, root / "second_run")
        runs.append(root / "second_run")
    # the fixture's four compiled identities are the trusted --ids table (round 64)
    ids = root / "ids.csv"
    _write(ids, [{k: ARM_OF[INDEX[a]][k] for k in ("index", "uid", "name", "kernel")}
                 for a in ("inc", "sk3", "sk4", "sk4_ws")])
    args = SimpleNamespace(frozen=root / "frozen.csv", names=root / "names.csv", logic_dir=root,
                           run=runs, validate=[], min_floor=.01, min_blocks=4,
                           out=out / "result.csv", ids=[ids])
    with redirect_stdout(StringIO()):
        REDUCER.cmd_analyze(args)
    return record, _rows(args.out)


def test_real_schema_positive_and_every_corruption():
    wrong = []
    with tempfile.TemporaryDirectory() as d:
        for scenario, expected in EXPECTED.items():
            record, result = run_case(Path(d), scenario)
            enabled = {r.get("arm") for r in result if r.get("guard") == "enable"}
            if enabled != expected:
                wrong.append((scenario, record.get("status"), sorted(enabled),
                              [(r.get("arm"), r.get("verdict")) for r in result]))
            if scenario == "positive control":
                assert record["status"] == "measured", record["status"]
                by_arm = {r["arm"]: r for r in result}
                assert by_arm["sk4_ws"]["edit_effective"] == "DynamicWorkQueue"
                assert by_arm["sk3"]["edit_effective"] == "StaticGrid"
                assert float(by_arm["sk4_ws"]["inc_mean_us"]) == 100
                assert float(by_arm["sk4_ws"]["edit_mean_us"]) == 70
            if scenario == "missing identity":
                assert all("identity" in (r.get("verdict") or "") for r in result), result
    assert not wrong, wrong


# ---------------------------------------------------------------------------
# codex-review-2's corruption harness (review branch), when available
# ---------------------------------------------------------------------------

REVIEW_REF = "origin/pt/codex-review-2"


def _reviewer_harness():
    tmp = Path(tempfile.mkdtemp(prefix="fe2_review_"))
    for f in ("codex_review_fe2.py", "codex_review_queue.py"):
        r = subprocess.run(["git", "show", f"{REVIEW_REF}:polymorphic-tensile/tools/{f}"],
                           capture_output=True, text=True, cwd=PT)
        if r.returncode:
            return None
        (tmp / f).write_text(r.stdout)
    sys.path.insert(0, str(tmp))
    try:
        return importlib.import_module("codex_review_fe2")
    finally:
        sys.path.remove(str(tmp))


def test_reviewer_fe2_corruptions_all_refused_positive_enabled():
    fe2 = _reviewer_harness()
    if fe2 is None:
        try:
            import pytest
            pytest.skip(f"{REVIEW_REF} not available")
        except ImportError:
            print(f"SKIP: {REVIEW_REF} not available")
            return
    log = (FIXTURES / "fe2_cell11_r20_gfx942.log").read_text()
    enabled, total = [], 0
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        frozen, = [r for r in crg.table(fe2.BASE, "data/feature_enable_p2_frozen_gfx942.csv")
                   if r["cell"] == "11"]
        measured, = [r for r in crg.table(fe2.BASE, "data/feature_enable_p2_measured_gfx942.csv")
                     if r["cell"] == "11"]
        names = [measured[k] for k in ("inc_kernel", "edit_kernel")]
        crg.write_rows(root / "frozen.csv", [frozen])
        crg.write_rows(root / "manifest.csv", [dict(cell=11, out_file="mock.yaml",
                                                    inc_built_index=0, sk3_built_index=1)])
        crg.write_rows(root / "names.csv", [dict(file="mock.yaml", index_in_file=i, name=n)
                                            for i, n in enumerate(names)])
        args, error = REDUCER.bench_args(frozen)
        assert not error and args
        (root / "cells.txt").write_text(
            f"11|{' '.join(args)}||{names[0]}|MT16x64x256|{names[1]}|\n")
        reducer = _Bound(REDUCER, root)  # --ids from the positive run (round 64)
        assert fe2.scenario(DRIVER, reducer, root, log, frozen, names, ("positive", "pass"))
        groups = [fe2.CASES, fe2.FRAMING, getattr(fe2, "BINDINGS", {})]
        for cases in groups:
            for source, tests in cases.items():
                for case in tests:
                    total += 1
                    if fe2.scenario(DRIVER, reducer, root, log, frozen, names, (source, case)):
                        enabled.append(f"{source}:{case}")
    # 32 static + 13 framing (+ 13 bindings: probes, saved identities, A/A order)
    want = 45 + sum(len(v) for v in groups[2].values())
    assert total == want and not enabled, (total, enabled)


R22 = Path.home() / "pt-data" / "codex-review-2" / "r22"


@contextmanager
def _review_tools(*needed, patch_source=None):
    """The review branch's tools/ (git archive) on sys.path, its codex_review_*
    modules swapped in for this branch's and restored after, GIT_DIR set for its
    `git show` calls; yields the tools dir, or None (skip) when the branch, a
    needed file or the reviewer's local r22 panel is missing. patch_source maps a
    file name to a function applied to its text before import."""
    tmp = Path(tempfile.mkdtemp(prefix="fe3_review_"))
    arch = subprocess.run(f"git archive --prefix=polymorphic-tensile/tools/ {REVIEW_REF}:polymorphic-tensile/tools | tar -xf - -C {tmp}",
                          shell=True, cwd=PT.parent, capture_output=True)
    tools = tmp / "polymorphic-tensile" / "tools"
    if arch.returncode or not R22.exists() or not all((tools / f).exists() for f in needed):
        yield None
        return
    for f, fn in (patch_source or {}).items():
        (tools / f).write_text(fn((tools / f).read_text()))
    git_dir = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=PT,
                             capture_output=True, text=True).stdout.strip()
    saved = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE")}
    os.environ.update(GIT_DIR=git_dir, GIT_WORK_TREE=str(PT.parent))
    sys.path.insert(0, str(tools))
    # the reviewer's modules, not this branch's older copies of some of them
    mine = {k: sys.modules.pop(k) for k in list(sys.modules) if k.startswith("codex_review_")}
    try:
        yield tools
    finally:
        sys.path.remove(str(tools))
        for k in [k for k in sys.modules if k.startswith("codex_review_")]:
            del sys.modules[k]
        sys.modules.update(mine)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _skip(why):
    try:
        import pytest
        pytest.skip(why)
    except ImportError:
        print("SKIP:", why)


def _working_tree(folder, revision, source):
    """Stand-in for the reviewer's `load(folder, revision, source)`: this
    branch's working-tree file instead of a committed revision."""
    return _load(PT / source)


class _Bound:
    """The reducer with analyze --ids fixed, for harnesses whose subject is not
    identity: enable evidence needs --ids since round 64. The table is a compiled
    one (the reviewer's independent r54 build table) or is written once from the
    harness's first, positive run and never changed, so a later identity swap is
    still refused. The identity contract itself is
    test_reviewer_anchor_contradictions_refused."""

    def __init__(self, reducer, folder, table=None):
        self._reducer, self._fixed = reducer, table
        self._table = Path(folder) / "trusted_ids.csv"

    def __getattr__(self, name):
        return getattr(self._reducer, name)

    def cmd_analyze(self, args):
        if not getattr(args, "ids", None):
            if self._fixed is None and not self._table.exists():
                # meta's <arm>_kernel is the solution name, <arm>_symbol the kernel
                meta, = _rows(Path(args.run[0]) / "meta.csv")
                arms = [k[:-4] for k, v in meta.items() if k.endswith("_uid") and v
                        and f"{k[:-4]}_index" in meta and f"{k[:-4]}_symbol" in meta]
                _write(self._table, [dict(index=meta[f"{a}_index"], uid=meta[f"{a}_uid"],
                                          name=meta[f"{a}_kernel"], kernel=meta[f"{a}_symbol"])
                                     for a in arms])
            args.ids = [self._fixed or self._table]
        return self._reducer.cmd_analyze(args)


def _bound_tree(folder, table=None):
    """_working_tree with the reducer wrapped in _Bound."""
    def load(where, revision, source):
        module = _working_tree(where, revision, source)
        return _Bound(module, folder, table) if source.endswith("feature_enable_p2.py") else module
    return load


def test_reviewer_joint_cell_decisions_refused():
    """codex-review-2 rounds 37 and 40 (tools/codex_review_joint.py): a cell-11
    mock run through this driver and reducer whose positive selects S (sk4_ws;
    S/A -40%, S/Q -25%), and 30 damaged frames of it -- Q failed, unprobed,
    unvalidated, off its path or bound to another UID; payloads without a result,
    with failure text, a wrong K, name or norm; a downgraded or missing producer
    version; extra failed sections, reordered slots, a duplicate CSV column --
    none of which may select S; and a timing that depends only on the slot
    position, which must not enable Q."""
    with _review_tools("codex_review_joint.py") as tools:
        if tools is None:
            return _skip("review branch, codex_review_joint.py or its r22 panel not available")
        joint = importlib.import_module("codex_review_joint")
        panel3 = importlib.import_module("codex_review_panel3")
        r54 = R22.parent / "r54" / "ids942.csv"  # compiled identities (round 64: --ids)
        if not r54.exists():
            return _skip("the reviewer's r54 compiled identity table is not available")
        with tempfile.TemporaryDirectory() as d, redirect_stdout(StringIO()) as out, \
                patch.object(joint, "load", _bound_tree(d, r54)), patch.object(panel3, "load", _bound_tree(d, r54)):
            damaged = joint.challenge(R22, "WORKTREE", Path(d))
        with tempfile.TemporaryDirectory() as d, redirect_stdout(StringIO()), \
                patch.object(joint, "load", _bound_tree(d, r54)), patch.object(panel3, "load", _bound_tree(d, r54)):
            positional = joint.challenge(R22, "WORKTREE", Path(d), position=True)
    text = out.getvalue()
    assert "cell_enable=sk4_ws" in text and "of 30 []" in text, text[-2000:]
    assert not damaged and not positional, (damaged, positional, text[-2000:])


def test_reviewer_protocol_faults_refused():
    """codex-review-2 round 30 (tools/codex_review_dynamic.py --protocol): 18
    protocol faults of the four-arm cell 11 mock (impossible allclose pairs, CPU
    time and rate, leading dimension, swizzle, rotating buffer, GPU timer, GB/s,
    zero / overflowing / colliding UIDs, a grid above the items, partials bytes
    vs slots, ...) must not enable S. Local change to the harness: a solution
    index past the four-arm panel answers rc=1 (not listed), as a real bench
    does, instead of aborting the harness -- the driver probes past a refused
    listing."""
    def tolerate(src):
        old = "        require(37 <= index <= 40 and command[0] == 'mock', 'not a bound mock call')\n"
        assert old in src
        return src.replace(old, "        if not 37 <= index <= 40:\n"
                                 "            return 1, '', 'no solution at this index\\n', 0\n"
                                 "        require(command[0] == 'mock', 'not a bound mock call')\n")
    with _review_tools("codex_review_dynamic.py",
                       patch_source={"codex_review_dynamic.py": tolerate}) as tools:
        if tools is None:
            return _skip("review branch, codex_review_dynamic.py or its r22 panel not available")
        dyn = importlib.import_module("codex_review_dynamic")
        if not hasattr(dyn, "PROTOCOL"):
            return _skip("this review revision has no --protocol cases")
        panel, report = R22 / "panel", R22 / "replay" / "report.csv"
        dyn.check_snapshot(panel, report)
        text = (FIXTURES / "fe2_cell11_r20_gfx942.log").read_text()
        blocks = dict(part.split(" rc=0\n", 1) for part in text.split("## ")[1:])
        rows = dyn.keyed(dyn.csv_rows(report), "arch", "cell", "arm")
        pins = {arm: rows["942", "11", arm] for arm in dyn.ARMS}
        frozen, = [r for r in dyn.table(dyn.FREEZE, "data/feature_enable_p3_frozen_gfx942.csv")
                   if r["cell"] == "11"]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            dyn.write_rows(root / "frozen.csv", [frozen])
            reducer = _Bound(REDUCER, root)  # --ids from the positive run (round 64)
            with redirect_stdout(StringIO()):
                dyn.run_case(root, panel, DRIVER, reducer, blocks, pins, "positive")
                faults = [c for c in dyn.PROTOCOL
                          if dyn.run_case(root, panel, DRIVER, reducer, blocks, pins, c)]
    assert len(dyn.PROTOCOL) == 18 and not faults, faults


def test_reviewer_dynamic_faults_and_designs_refused():
    """codex-review-2 round 25/26 (tools/codex_review_dynamic.py on the review
    branch): 30 single faults of a four-arm SK4 run of cell 11 and five synthetic
    position designs; none may enable S (sk4_ws), the positive must. Needs the
    reviewer's local r22 panel (not in git); skipped without it."""
    with _review_tools("codex_review_dynamic.py") as tools:
        if tools is None:
            return _skip("review branch or its r22 panel not available")
        dyn = importlib.import_module("codex_review_dynamic")
        panel, report = R22 / "panel", R22 / "replay" / "report.csv"
        dyn.check_snapshot(panel, report)
        text = (FIXTURES / "fe2_cell11_r20_gfx942.log").read_text()
        blocks = dict(part.split(" rc=0\n", 1) for part in text.split("## ")[1:])
        rows = dyn.keyed(dyn.csv_rows(report), "arch", "cell", "arm")
        pins = {arm: rows["942", "11", arm] for arm in dyn.ARMS}
        frozen, = [r for r in dyn.table(dyn.FREEZE, "data/feature_enable_p3_frozen_gfx942.csv")
                   if r["cell"] == "11"]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            dyn.write_rows(root / "frozen.csv", [frozen])
            reducer = _Bound(REDUCER, root)  # --ids from the positive run (round 64)
            with redirect_stdout(StringIO()):
                dyn.run_case(root, panel, DRIVER, reducer, blocks, pins, "positive")
                faults = [c for c in [*dyn.FIELDS, *dyn.OTHERS]
                          if dyn.run_case(root, panel, DRIVER, reducer, blocks, pins, c)]
                designs = [c for c in dyn.DESIGNS
                           if dyn.run_case(root, panel, DRIVER, reducer, blocks, pins, c)]
    assert len(dyn.FIELDS) + len(dyn.OTHERS) == 30
    assert not faults and not designs, (faults, designs)


# ---------------------------------------------------------------------------
# unit checks of the parsers
# ---------------------------------------------------------------------------

IDS942 = Path.home() / "pt-data" / "feature-enable-p3" / "ids942_compiled.csv"


def test_reviewer_anchor_contradictions_refused():
    """codex-review-2 rounds 56, 64 and 65 (tools/codex_review_anchor.py): variants
    of a positive cell-11 frame with the compiled MI300X identities (S/Q -25%).

    * compiled (--ids, the reviewer's independent r54 table): all 25 refused, the
      positive enables S. They are the seven direct contradictions (failure text
      before the first section or after the last slot, a deleted or wrong-K
      discovery row, meta summary ideal/forceDPOnly/source unlike the log), the
      external ones (--cells disagreeing with the embedded args on K, transpose,
      type, swizzle; a repeated or wrong-arch frozen row; an unknown or
      zero-padded producer version), the rest, and the three coordinated identity
      swaps that are consistent through transcript, meta and slots.
    * boundaries (round 65): 8 malformed private --ids tables (missing entry,
      other kernel, conflicting pair, an index or UID that is not one to one in
      its file plus the matching wrong log, other name, ragged row, repeated
      header); all refused, the positive still enables S.
    * log-only (no --ids, round 64): the positive itself is not enabled, guard
      "keep incumbent (faster, but identity is log-only: pass --ids)"; the
      reviewer's harness, which requires S there, stops with "positive decision"."""
    r54 = R22.parent / "r54" / "ids942.csv"
    results = {}
    for mode in ("compiled", "boundaries", "log-only"):
        with _review_tools("codex_review_anchor.py") as tools:
            if tools is None or not r54.exists():
                return _skip("review branch, codex_review_anchor.py or its r22/r54 data not available")
            anchor = importlib.import_module("codex_review_anchor")
            panel3 = importlib.import_module("codex_review_panel3")
            with patch.object(anchor, "load", _working_tree), patch.object(panel3, "load", _working_tree), \
                    tempfile.TemporaryDirectory() as d, redirect_stdout(StringIO()) as out:
                try:
                    anchor.challenge(Path(d), R22, "WORKTREE", r54, compiled=mode == "compiled",
                                     boundaries=mode == "boundaries")
                except ValueError as error:
                    assert mode == "log-only" and str(error) == "positive decision", (mode, error)
                    with open(Path(d) / "report.csv", newline="") as fh:
                        steal = next(r for r in csv.DictReader(fh) if r["arm"] == "sk4_ws")
                    results[mode] = (steal["identity_binding"], steal["guard"], steal["cell_enable"])
                    continue
        text = out.getvalue()
        assert mode != "log-only" and "S enabled with -25% S/Q" in text, (mode, text[-1500:])
        results[mode] = re.search(r"S enabled (\d+) / (\d+) (\[.*\])", text).groups()
    assert results == {"compiled": ("0", "25", "[]"), "boundaries": ("0", "8", "[]"),
                       "log-only": ("log-only", "keep incumbent (faster, but identity is log-only: "
                                    "pass --ids)", "inc")}, results


def test_ids_table_one_to_one_per_file():
    """analyze --ids tables (codex-review-2 round 65), self-contained: each file is
    well formed and one to one on its own; scoped builds may overlap across
    files; a pair naming two kernels or two names conflicts anywhere."""
    head = "index,uid,name,kernel\n"
    good = head + "24,0uA1,nA,kA\n27,0uB2,nB,kB\n24,0uA1,nA,kA\n"
    bad = {"repeated header": "index,uid,uid,name,kernel\n24,0u1,0uA1,nA,kA\n",
           "ragged row": good + "27,0uB2,nB,kB,extra\n",
           "index names two UIDs": good + "24,0uZ9,nA,kA\n",
           "UID names two indices": good + "13,0uB2,nB,kB\n",
           "pair names two kernels": good + "27,0uB2,nB,kOther\n",
           "pair names two names": good + "27,0uB2,nOther,kB\n",
           "non-decimal index": head + "2.5,0uA1,nA,kA\n",
           "malformed UID": head + "24,uid,nA,kA\n",
           "empty kernel": head + "24,0uA1,nA,\n",
           "no kernel column": "index,uid,name\n24,0uA1,nA\n"}
    with tempfile.TemporaryDirectory() as d:
        def table(*texts):
            paths = []
            for i, text in enumerate(texts):
                paths.append(Path(d) / f"ids{i}.csv")
                paths[-1].write_text(text)
            return REDUCER._load_ids(paths)
        assert REDUCER._load_ids([]) is None
        # another build may reuse index 24 for another UID (pre/post-fix libraries)
        assert [t for _, t in table(good, head + "24,0uC3,nC,kC\n")] == [
            {("24", "0uA1"): ("kA", "nA"), ("27", "0uB2"): ("kB", "nB")}, {("24", "0uC3"): ("kC", "nC")}]
        # a name given by one build applies to the pair in a build without names
        assert [t for _, t in table(good, "index,uid,kernel\n27,0uB2,kB\n")][1] == {("27", "0uB2"): ("kB", "nB")}
        accepted = []
        for label, text in [*bad.items(), ("cross-file kernel conflict", None)]:
            try:
                table(text) if text else table(good, head + "27,0uB2,nB,kOther\n")
            except SystemExit:
                continue
            accepted.append(label)
    assert not accepted, accepted


def test_one_build_witnesses_a_run():
    """analyze --ids (codex-review-2 round 71), self-contained: every arm of one run must be
    in ONE build table. Complementary fragments, or two builds that each swap a different
    pair of indices, hold every identity only as a union and are refused; a full build
    next to an overlapping or a scoped other build still witnesses the run."""
    arms = {"inc": ("24", "0uA1", "kA", "nA"), "sk3": ("25", "0uB2", "kB", "nB"),
            "sk4": ("26", "0uC3", "kC", "nC"), "sk4_ws": ("27", "0uD4", "kD", "nD")}
    bind = {a: dict(zip(("index", "uid", "kernel", "name"), v)) for a, v in arms.items()}

    def text(rows):
        return "index,uid,kernel,name\n" + "".join(",".join(r) + "\n" for r in rows)

    def swap(x, y):
        ix, iy = arms[x][0], arms[y][0]
        return [(dict([(ix, iy), (iy, ix)]).get(r[0], r[0]),) + r[1:] for r in arms.values()]

    full, other = list(arms.values()), [("40", "0uE5", "kE", "nE")]
    cases = {"one build": ([full, other], True),
             "full build next to an overlapping swapped one": ([full, swap("inc", "sk3")], True),
             "complementary fragments": ([full[:2], full[2:]], False),
             "disjoint index swaps": ([swap("sk4", "sk4_ws"), swap("inc", "sk3")], False),
             "reverse index swaps": ([swap("inc", "sk3"), swap("sk4", "sk4_ws")], False),
             "one build without S": ([swap("sk4", "sk4_ws"), other], False)}
    wrong = []
    with tempfile.TemporaryDirectory() as d:
        for label, (tables, ok) in cases.items():
            paths = []
            for i, rows in enumerate(tables):
                paths.append(Path(d) / f"{i}.csv")
                paths[-1].write_text(text(rows))
            witnesses, bad = REDUCER._id_witnesses(REDUCER._load_ids(paths), bind)
            if (bool(witnesses) and not bad) != ok:
                wrong.append((label, witnesses, bad))
            if ok and witnesses != [str(paths[0])]:
                wrong.append((label, "witness", witnesses))
    assert not wrong, wrong


def _frame_rows(kind, mutation=None):
    """A synthetic profiler frame of the pinned symbol below (cold 1 + hot 3 trace
    dispatches, or one 16-counter dispatch), 14 workgroups of 256 threads."""
    sym = "Cijk_Alik_Bljk_S_B_UserArgs_MT64x64x16_MI16x16x1_SN_WG16_16_1_WGM8"
    helper, fill = "Cijk_SS_PostGSU2_VW4", "__amd_rocclr_fillBufferAligned"
    if kind == "trace":
        rows = [dict(Agent_Id="Agent 2", Queue_Id="2", Stream_Id="1", Dispatch_Id=str(2 * i + 2),
                     Kernel_Name=sym, Start_Timestamp=str(1000 + 4000 * i),
                     End_Timestamp=str(2000 + 4000 * i), Workgroup_Size_X="256",
                     Workgroup_Size_Y="1", Workgroup_Size_Z="1", Grid_Size_X=str(256 * 14),
                     Grid_Size_Y="1", Grid_Size_Z="1") for i in range(4)]
        side = dict(rows[0], Queue_Id="1", Stream_Id="0", Dispatch_Id="1", Kernel_Name=fill)
        helpers = [dict(r, Dispatch_Id=str(int(r["Dispatch_Id"]) + 1), Kernel_Name=helper)
                   for r in rows]
    else:
        names = [f"PT_C_X{q}" for q in range(8)] + [f"PT_W_X{q}" for q in range(8)]
        waves = [7, 7, 7, 7, 7, 7, 7, 7]  # 14 workgroups x 4 waves
        rows = [dict(Dispatch_Id="5", Agent_Id="Agent 9", Queue_Id="2", Grid_Size=str(256 * 14),
                     Workgroup_Size="256", Kernel_Name=sym, Counter_Name=n,
                     Counter_Value=str(waves[q % 8] if n.startswith("PT_W") else 100))
                for q, n in enumerate(names)]
        side = dict(rows[0], Dispatch_Id="1", Queue_Id="1", Kernel_Name=fill)
        helpers = [dict(r, Dispatch_Id="6", Kernel_Name=helper) for r in rows]
    if mutation == "side kernel on another queue":
        rows = [side] + rows
    if mutation == "one helper per GEMM":
        rows = rows + helpers
    if mutation == "helper missing after one GEMM":
        rows = rows + helpers[1:] if kind == "trace" else rows + helpers + [
            dict(h, Dispatch_Id="7") for h in helpers]
    if mutation == "unexpected Cijk kernel":
        rows = rows + [dict(r, Dispatch_Id="99", Kernel_Name="Cijk_unexpected") for r in rows[:1]]
    if mutation == "helper on another queue":
        rows = rows + [dict(h, Queue_Id="1") for h in helpers]
    if mutation == "mixed queue":
        rows[0] = dict(rows[0], Queue_Id="3")
    if mutation == "mixed agent":
        rows[-1] = dict(rows[-1], Agent_Id="Agent 3")
    if mutation == "workgroup and grid doubled":
        for r in rows:
            for c in ("Grid_Size", "Workgroup_Size", "Grid_Size_X", "Workgroup_Size_X"):
                if c in r:
                    r[c] = str(2 * int(r[c]))
            if r.get("Counter_Name", "").startswith("PT_W"):
                r["Counter_Value"] = str(2 * int(r["Counter_Value"]))
    if mutation == "two-dimensional grid":
        for r in rows:
            r.update(Grid_Size_X=str(256 * 7), Grid_Size_Y="2")
    if mutation == "blank Dispatch_Id":
        rows[-1] = dict(rows[-1], Dispatch_Id="")
    return sym, rows


def test_profiler_frame_rules_self_contained():
    """Profiler contract v8 (codex-review-2 round 65) without the reviewer's data:
    a known side kernel on another queue and one PostGSU helper after each GEMM are
    accepted; an unexpected Cijk kernel, a helper missing or on another queue,
    mixed queues or agents, the workgroup and grid doubled at the same ratio, a
    two-dimensional grid and a blank Dispatch_Id are refused."""
    xcc = _load(PT / "bench" / "remote" / "fe3_xcc.py")
    dev = _load(PT / "bench" / "remote" / "fe3_devtime.py")
    names = [f"PT_C_X{q}" for q in range(8)] + [f"PT_W_X{q}" for q in range(8)]
    good = (None, "side kernel on another queue", "one helper per GEMM")
    refused = {"trace": ["unexpected Cijk kernel", "helper missing after one GEMM",
                         "helper on another queue", "mixed queue", "mixed agent",
                         "workgroup and grid doubled", "two-dimensional grid", "blank Dispatch_Id"],
               "counters": ["unexpected Cijk kernel", "helper missing after one GEMM",
                            "helper on another queue", "mixed queue", "mixed agent",
                            "workgroup and grid doubled", "blank Dispatch_Id"]}
    wrong = []
    with tempfile.TemporaryDirectory() as d:
        for kind in ("trace", "counters"):
            for mutation in good + tuple(refused[kind]):
                sym, rows = _frame_rows(kind, mutation)
                path = Path(d) / f"{kind}.csv"
                cols = []
                for r in rows:
                    cols += [c for c in r if c not in cols]
                _write(path, [{c: r.get(c, "") for c in cols} for r in rows])
                if kind == "trace":
                    bad, res = dev.check_trace(path, {"symbol": sym}, 1, 3, 14, None)
                else:
                    bad, res = xcc.check_counters(path, {"symbol": sym}, names, 14, None)
                if (not bad) != (mutation in good):
                    wrong.append((kind, mutation, bad))
                if mutation is None and kind == "trace":
                    assert res[0] == 14 and res[1] == [1000, 1000, 1000], res
    assert not wrong, wrong


R48 = Path.home() / "pt-data" / "codex-review-2" / "r48"


def test_reviewer_profiler_frames_refused():
    """codex-review-2 round 50 (tools/codex_review_prof3.py): the profiling drivers
    bench/remote/fe3_xcc.py and fe3_devtime.py, fed a mock rocprofv3 that replays
    real synthetic-111 logs and counters, must exit nonzero on all 23 damaged
    frames: wrong grid, a mutually matching but wrong symbol, missing pin, wrong
    UID, nonzero return, failure text, wrong shape; for xcc a missing, repeated or
    non-finite counter and a second GEMM; for devtime a missing or extra hot
    dispatch, a negative duration, a repeated dispatch, a NaN host time. The
    positive frames still print the full arm order with the right units.
    Two local changes to the harness, both forced by the v7 contract: fe3_xcc.py
    now needs --meta (the symbol pin; the harness passes its meta row), and the
    devtime positive replays the cap-14 sample, because the cap-14 meta's timed
    launch had 14 workgroups and v7 refuses the 304-workgroup sample as a
    different launch. The reviewer's later revision (round 64) makes both changes
    itself; the adaptation applies only to a harness that still lacks them.

    Round 65 (--boundaries) adds 11 frames: an unexpected extra Cijk dispatch,
    mixed queues, mixed agents, grid and workgroup totals doubled at the same ratio
    (also doubled XCC waves), and for the trace a blank Dispatch_Id and grid or
    workgroup Y dimensions that keep the totals. All must be refused too: every
    kernel besides the pin must be a known side kernel or one PostGSU helper after
    each GEMM, on the GEMM's agent/queue/stream; the workgroup must be the symbol's
    _WG product; launches are one-dimensional; Dispatch_Ids are positive integers."""
    def adapt(src):
        old = "        args += ['--args', request, '--cap', '14', '--counter', 'SQ_INSTS_MFMA']\n"
        if "load_meta" not in src and old in src:
            src = src.replace(old, old + "        write_rows(directory / 'meta_xcc.csv', [meta])\n"
                                         "        args += ['--meta', str(directory / 'meta_xcc.csv')]\n")
        old = "    prefix = 'G14' if profile == 'xcc' else 'G304'\n"
        return src.replace(old, "    prefix = 'G14'\n")
    with _review_tools("codex_review_prof3.py", patch_source={"codex_review_prof3.py": adapt}) as tools:
        if tools is None or not R48.exists():
            return _skip("review branch, codex_review_prof3.py or the reviewer's r22/r48 data not available")
        prof3 = importlib.import_module("codex_review_prof3")
        if prof3.digest(R48 / "xcc1") != prof3.ARCHIVE or prof3.digest(R48 / "caps") != prof3.CAPS_V5:
            return _skip("the reviewer's r48 archive changed")
        request = prof3.inputs(R22, 942)[2][11].replace("-m 2 -n 512 -k 25600 ", "-m 304 -n 1024 -k 16384 ")
        accepted, bounds = [], getattr(prof3, "BOUNDARIES", {})
        with tempfile.TemporaryDirectory() as d, patch.object(prof3, "load", _working_tree):
            folder = Path(d)
            for key, tests in prof3.TESTS.items():
                driver = prof3.load(folder, "WORKTREE", f"bench/remote/fe3_{key}.py")
                params = driver, key, folder, R48, request
                prof3.run(*params, "positive")  # raises unless the full positive frame prints
                accepted += [f"{key}:{t}" for t in tests + bounds.get(key, []) if not prof3.run(*params, t)[0]]
    assert sum(len(v) for v in prof3.TESTS.values()) == 23 and not accepted, accepted
    assert not bounds or sum(len(v) for v in bounds.values()) == 11, bounds


def test_cells_file_rejects_malformed_edit_columns():
    for line, err in (("11|-m 1||inc|MT|sk3||bad column", "malformed"),
                      ("11|-m 1||inc|MT|sk3||sk3=other", "duplicate"),
                      ("11|-m 1||inc|MT|sk3||inc=other", "duplicate"),
                      ("11|-m 1||inc|MT|sk3||sk4_ws=k", "")):
        assert err in DRIVER.parse_cell_line(line)[-1] if err else not DRIVER.parse_cell_line(line)[-1]


def test_check_call_on_real_output():
    so, se = _split_streams(FX["validate sk4_ws"])
    rec = ARM_OF[INDEX["sk4_ws"]]
    want = {k: rec[k] for k in ("index", "name", "uid", "kernel")}
    args, _ = REDUCER.bench_args(_frozen_cell11("positive control"))
    problem, missing = DRIVER.problem_from_args(args)
    assert not missing
    us, why = DRIVER.check_call(0, so, want, err=se, problem=problem, validate=True)
    assert us and not why, why
    lines = so.splitlines()
    header = next(x for x in lines if x.startswith("[0]"))
    bad = {
        "second UID line": so.replace("--Solution name:", "--Solution UID:   0u1\n    --Solution name:"),
        "decimal index": re.sub(r"(--Solution index: \d+)", r"\g<1>.5", so),
        "second header": so + header.replace("[0]", "[1]") + "\n",
        "duplicate column": so.replace("hipblaslt-GB/s", "us", 1),
        "failed allclose": re.sub(r",[0-9.e+-]+,[0-9.e+-]+$", ",failed,failed", so, count=1,
                                  flags=re.M),
        "foreign kernel": re.sub(r"--kernel name:\s*\S+", "--kernel name:    stale", so),
    }
    for what, out in bad.items():
        assert out != so, what
        assert DRIVER.check_call(0, out, want, err=se, problem=problem, validate=True)[0] is None, what
    assert DRIVER.check_call(0, so, want, err="norm check failed for D of gemm 0\n",
                             problem=problem, validate=True)[0] is None
    assert DRIVER.check_call(0, so, want, err=se, problem=dict(problem, k="1"),
                             validate=True)[0] is None
    assert DRIVER.check_call(0, so, dict(want, uid=""), err=se, problem=problem)[0] is None


def test_complex_compute_type_is_compared_canonically():
    want, missing = DRIVER.problem_from_args(
        "-m 4 -n 4 -k 4 --a_type f64_c --b_type f64_c --c_type f64_c --d_type f64_c "
        "--compute_type f64_c".split())
    assert not missing and want["compute_type"] == "f64_r"
    assert DRIVER.problem_from_args("-m 4 -n 4 -k 4 --a_type f32_c --b_type f32_c --c_type f32_c "
                                    "--d_type f32_c --compute_type f32_c".split())[0][
        "compute_type"] == "f32_r"


def test_real_summaries_parse_and_contradictions_are_found():
    for arm in ("sk3", "sk4", "sk4_ws"):
        _, se = _split_streams(FX[f"summary {arm}"])
        fields, problems = DRIVER.parse_sk_summary_strict(se)
        assert not problems and not DRIVER.summary_problems(fields), (arm, problems)
    _, se = _split_streams(FX["summary sk4_ws"])
    for k, v in (("skSplit", "7"), ("totalItems", "95"), ("given", "0 (0 B)"),
                 ("selected", "77"), ("workspaceDPFallback", "yes"), ("partials", "no"),
                 ("dynamicPartialsSlots", "1"), (r"numQueues\(NUM_XCD\)", None)):
        bad = _edit_summary(se, **{k: v})
        fields, problems = DRIVER.parse_sk_summary_strict(bad)
        assert problems or DRIVER.summary_problems(fields), (k, v)
    assert DRIVER.parse_sk_summary_strict(se + "    final = 0\n")[1]
    assert DRIVER.parse_sk_summary_strict(se + "    EffectiveWorkAssignment=StaticGrid\n")[1]


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except AssertionError as e:
                failures += 1
                print("FAIL", name, str(e)[:3000])
    sys.exit(1 if failures else 0)
