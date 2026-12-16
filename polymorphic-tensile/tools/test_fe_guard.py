#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 -m pytest polymorphic-tensile/tools/test_fe_guard.py -q   (or run it directly)

Fail-closed tests for the feature-enable bench driver (bench/remote/fe2_run.py) and
reducer (tools/feature_enable_p2.py analyze), CPU only, with a mock hipblaslt-bench:

  * the codex-review guard scenarios (tools/codex_review_guard.py exact_cases, which
    include the eight mocks the phase-2 guard accepted: wrong timed UID, zero final
    grid, wrong tile count, unknown DP status, ambiguous timing, zero iters,
    negative block, contradictory counts), run against the WORKING TREE;
  * phase-3 additions: missing UID, two launch summaries, malformed and extra
    timing records, a DynamicWorkQueue (work-stealing) arm that ran static or not
    dynamic, a new arm without a frozen prediction, missing identity, and the
    positive controls for the static and the dynamic arm.
"""

from contextlib import redirect_stdout
import csv
from functools import partial
import importlib.util
from io import StringIO
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PT = HERE.parent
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


# ---------------------------------------------------------------------------
# 1. the reviewer's scenarios, against the working tree
# ---------------------------------------------------------------------------

def test_reviewer_scenarios_all_decided_as_expected():
    log = StringIO()
    with tempfile.TemporaryDirectory() as d, redirect_stdout(log):
        root = Path(d)
        results = [crg.driver_case(DRIVER, root, no_time) for no_time in (True, False)]
        results += list(crg.exact_cases(DRIVER, REDUCER, root, "HEAD"))
    assert len(results) == 26, log.getvalue()
    assert sum(results) == 0, log.getvalue()


# ---------------------------------------------------------------------------
# 2. phase-3 scenarios: three arms (inc, sk3 static, sk4_ws dynamic queue)
# ---------------------------------------------------------------------------

ARMS = {99: ("mock_inc", "uid99", 100.0), 100: ("mock_sk3_SU32_WGM8", "uid100", 80.0),
        101: ("mock_sk4ws_WGM8", "uid101", 70.0)}


def p3_bench(command, env=None, timeout=900, *, scenario):
    index = 99 if "all" in command else int(command[command.index("--solution_index") + 1])
    if index not in ARMS:
        return 2, "", "no such solution", 0
    name, uid, us = ARMS[index]
    if scenario == "missing UID":
        uid = ""
    info = ""
    if "--print_kernel_info" in command:
        info = (f"--Solution index: {index}\n" + (f"--Solution UID:   {uid}\n" if uid else "")
                + f"--Solution name:  {name}\n--kernel name:    {name}\n")
    row = f"[0]:hipblaslt-Gflops,us,norm_error\n1000,{us},0\n"
    if env and env.get("TENSILE_DB") and index != 99:
        dynamic = index == 101
        eff = "DynamicWorkQueue" if dynamic and scenario != "dynamic arm ran static" else "StaticGrid"
        fields = dict(selected=96 if not dynamic else 8, final=96 if not dynamic else 8, tiles=8,
                      skTiles=8 if not dynamic else 0, dpOnly="no",
                      partials="yes" if not dynamic else "no",
                      isDynamic="yes" if eff == "DynamicWorkQueue"
                      and scenario != "dynamic arm not dynamic" else "no")
        summary = (f"TensileLite::StreamK LAUNCH SUMMARY  kernel='{name}'\n"
                   f"  TileProcessingStrategy=StreamK WorkAssignment=X EffectiveWorkAssignment={eff}\n"
                   + "".join(f"    {k} = {v}\n" for k, v in fields.items()))
        if scenario == "two summaries":
            summary += summary
        return 0, row + info, summary, 0
    return 0, row + info, "", 0


#: scenario -> arms the guard may enable (everything else must be kept)
P3_EXPECTED = {
    "p3 positive control": {"sk3", "sk4_ws"},
    "missing UID": set(),
    "two summaries": set(),
    "dynamic arm ran static": {"sk3"},
    "dynamic arm not dynamic": {"sk3"},
    "no frozen prediction for the new arm": {"sk3"},
    "malformed timing record": set(),
    "extra arm record": set(),
    "timing row with another UID": set(),
    "missing identity": set(),
    "duplicate meta record": set(),
    "measured in two runs": set(),
}


def _p3_case(root, scenario):
    frozen = next(r for r in crg.table("HEAD", "data/feature_enable_p2_frozen_gfx942.csv")
                  if r["cell"] == "11")
    if scenario != "no frozen prediction for the new arm":
        frozen = dict(frozen, delta_best_sk4_ws="-0.9", delta_worst_sk4_ws="0.1",
                      predicted_delta_sk4_ws="-0.5", decision_sk4_ws="candidate")
    _write(root / "frozen.csv", [frozen])
    man_cell = 12 if scenario == "missing identity" else 11
    _write(root / "manifest.csv", [dict(cell=man_cell, out_file="mock.yaml", inc_built_index=0,
                                        sk3_built_index=1, sk4_ws_built_index=2)])
    _write(root / "names.csv", [dict(file="mock.yaml", index_in_file=i, name=ARMS[99 + i][0])
                                for i in range(3)])
    arguments, reason = REDUCER.bench_args(frozen)
    assert not reason
    tile = "MT{mt0}x{mt1}x{depthu}".format(**frozen)
    cells = root / "cells.txt"
    cells.write_text(f"11|{' '.join(arguments)}||mock_inc|{tile}|{ARMS[100][0]}||"
                     f"sk4_ws={ARMS[101][0]}\n")
    out = root / scenario.replace(" ", "_")
    argv = ["mock", "--cells", str(cells), "--bench", "no-bench", "--out-dir", str(out)]
    with (patch.object(sys, "argv", argv),
          patch.object(DRIVER, "run", side_effect=partial(p3_bench, scenario=scenario)),
          patch.object(DRIVER.time, "sleep"), redirect_stdout(StringIO())):
        DRIVER.main()
    timing = out / "timing.csv"
    slots = _rows(timing) if timing.exists() and timing.stat().st_size else []
    if scenario == "malformed timing record":
        _write(timing, [dict(slots[0], us="abc")] + slots[1:])
    if scenario == "extra arm record":
        _write(timing, slots + [dict(slots[1], arm="sk9", block=0, pos=9)])
    if scenario == "timing row with another UID":
        _write(timing, [dict(slots[1], uid="uid777")] + [s for i, s in enumerate(slots) if i != 1])
    if scenario == "missing identity":
        record, = _rows(out / "meta.csv")
        _write(out / "meta.csv", [{k: v for k, v in record.items() if not k.endswith("_kernel")}])
    if scenario == "duplicate meta record":
        record, = _rows(out / "meta.csv")
        _write(out / "meta.csv", [record, dict(record, sk4_ws_final="0")])
    runs = [out]
    if scenario == "measured in two runs":
        import shutil
        shutil.copytree(out, root / "second_run")
        runs.append(root / "second_run")
    args = SimpleNamespace(frozen=root / "frozen.csv", names=root / "names.csv", logic_dir=root,
                           run=runs, validate=[], min_floor=.01, min_blocks=4,
                           out=out / "result.csv")
    with redirect_stdout(StringIO()):
        REDUCER.cmd_analyze(args)
    return _rows(args.out)


def test_phase3_scenarios_fail_closed():
    wrong = []
    with tempfile.TemporaryDirectory() as d:
        for scenario, expected in P3_EXPECTED.items():
            result = _p3_case(Path(d), scenario)
            enabled = {r.get("arm") for r in result if r.get("guard") == "enable"}
            if enabled != expected:
                wrong.append((scenario, sorted(enabled), [r.get("verdict") for r in result]))
            if scenario == "missing identity":
                assert all("identity" in (r.get("verdict") or "") for r in result), result
            if scenario == "p3 positive control":
                ws, = [r for r in result if r.get("arm") == "sk4_ws"]
                assert ws["edit_effective"] == "DynamicWorkQueue" and ws["pred_decision"] == "candidate"
    assert not wrong, wrong


def test_cells_file_rejects_malformed_edit_columns():
    for line, err in (("11|-m 1||inc|MT|sk3||bad column", "malformed"),
                      ("11|-m 1||inc|MT|sk3||sk3=other", "duplicate"),
                      ("11|-m 1||inc|MT|sk3||inc=other", "duplicate"),
                      ("11|-m 1||inc|MT|sk3||sk4_ws=k", "")):
        assert err in DRIVER.parse_cell_line(line)[-1] if err else not DRIVER.parse_cell_line(line)[-1]


def test_check_call_requires_one_row_one_listing_and_the_uid():
    want = {"index": 7, "name": "k_SU32", "uid": "0uABC"}
    one = "--Solution index: 7\n--Solution UID:   0uABC\n--Solution name:  k_SU32\n"
    row = "[0]:hipblaslt-Gflops,us\n1000,12.5\n"
    assert DRIVER.check_call(0, row + one, want) == (12.5, "")
    assert DRIVER.check_call(0, row + one.replace("0uABC", "0uXYZ"), want)[0] is None
    assert DRIVER.check_call(0, row + one.replace("--Solution UID:   0uABC\n", ""), want)[0] is None
    assert DRIVER.check_call(0, row + one + one, want)[0] is None
    assert DRIVER.check_call(0, row + one + row, want)[0] is None
    assert DRIVER.check_call(0, row.replace("12.5", "0") + one, want)[0] is None
    assert DRIVER.check_call(2, row + one, want)[0] is None
    assert DRIVER.check_call(0, row + one, dict(want, uid=""))[0] is None


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except AssertionError as e:
                failures += 1
                print("FAIL", name, str(e)[:2000])
    sys.exit(1 if failures else 0)
