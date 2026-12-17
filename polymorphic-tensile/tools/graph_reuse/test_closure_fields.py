#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 -m pytest -q tools/graph_reuse/test_closure_fields.py   (from polymorphic-tensile/)

Fail-closed tests for tools/graph_reuse/closure_fields.py (codex-review-5 R89, R96): the
registered E audit passes on the committed inputs; outcome columns cannot change it; every
malformed structural input named in R96 (and the column, ID and manifest cases) is refused for
its own reason, not merely by the digest pin.
"""
import csv
import io
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import closure_fields as cf  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
MAN = "graph/eval/graph-mag2-split.csv"
MEAS = os.path.join(ROOT, "graph/measurements.csv")
MID = "m33ecfeb12f"                      # first E ledger row, as in R96


def load(path):
    with open(path, newline="") as f:
        r = csv.reader(f)
        hdr = next(r)
        return hdr, [row for row in r]


def write(path, hdr, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(hdr)
        w.writerows(rows)


class ClosureFields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(ROOT)
        cls.hdr, cls.rows = load(MEAS)
        cls.tmp = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, hdr=None, rows=None, man=MAN, **kw):
        path = MEAS
        if hdr is not None:
            path = os.path.join(self.tmp.name, "m.csv")
            write(path, hdr, rows)
        out = io.StringIO()
        code = cf.run(man, path, out=out, **kw)
        return code, out.getvalue()

    def mutated(self, col, value, mid=MID):
        i = self.hdr.index(col)
        rows = [list(r) for r in self.rows]
        k = self.hdr.index("mid")
        hit = [r for r in rows if r[k] == mid]
        self.assertEqual(len(hit), 1)
        hit[0][i] = value
        return self.hdr, rows

    def test_registered_audit_passes(self):
        code, out = self.run_tool(strip_check=True)
        self.assertEqual(code, 0, out)
        self.assertIn("counted 305 of 305", out)
        self.assertIn("strip-check: table from structural columns only is identical", out)

    def test_outcome_columns_cannot_matter(self):
        rows = [list(r) for r in self.rows]
        for col in ("meas_pct", "meas_min_pct", "base_us", "noise_pct", "noise_kind", "n",
                    "coverage", "valid", "exclude", "tags", "note"):
            i = self.hdr.index(col)
            for r in rows:
                r[i] = ""
        hdr = self.hdr + ["extra_outcome_column"]
        rows = [r + ["12.5"] for r in rows]
        code, out = self.run_tool(hdr, rows)
        self.assertEqual(code, 0, out)
        self.assertIn("counted 305 of 305", out)

    def assertRefused(self, code, out, reason):
        self.assertEqual(code, 1, out)
        self.assertIn(reason, out)

    def test_r96_noninteger_mt0(self):
        for v in ("128.5", "bogus"):
            code, out = self.run_tool(*self.mutated("MT0", v))
            self.assertRefused(code, out, f"MT0={v!r} is not an integer")

    def test_r96_unknown_arch(self):
        code, out = self.run_tool(*self.mutated("arch", "noarch"))
        self.assertRefused(code, out, "unknown arch 'noarch'")

    def test_r96_unknown_case(self):
        code, out = self.run_tool(*self.mutated("case", "noise"))
        self.assertRefused(code, out, "unknown case 'noise'")

    def test_r96_blank_edit(self):
        code, out = self.run_tool(*self.mutated("edit", ""))
        self.assertRefused(code, out, "required field edit is blank")

    def test_unparsable_edit(self):
        code, out = self.run_tool(*self.mutated("edit", "remove_node("))
        self.assertRefused(code, out, "unparsable edit")

    def test_manifest_disagreement(self):
        code, out = self.run_tool(*self.mutated("K", "4096"))
        self.assertRefused(code, out, "K='4096' disagrees with manifest '8192'")

    def test_missing_and_duplicate_columns(self):
        i = self.hdr.index("MT1")
        hdr = self.hdr[:i] + self.hdr[i + 1:]
        rows = [r[:i] + r[i + 1:] for r in self.rows]
        code, out = self.run_tool(hdr, rows)
        self.assertRefused(code, out, "missing columns ['MT1']")
        hdr = self.hdr + ["MT0"]
        rows = [r + ["64"] for r in self.rows]
        code, out = self.run_tool(hdr, rows)
        self.assertRefused(code, out, "duplicate columns ['MT0']")

    def test_duplicate_measurement_id(self):
        k = self.hdr.index("mid")
        dup = [r for r in self.rows if r[k] == MID]
        code, out = self.run_tool(self.hdr, self.rows + dup)
        self.assertRefused(code, out, f"duplicate measurement id {MID}")

    def test_manifest_completeness(self):
        k = self.hdr.index("mid")
        rows = [r for r in self.rows if r[k] != MID]
        code, out = self.run_tool(self.hdr, rows)
        self.assertRefused(code, out, f"missing {MID}")

    def test_unpinned_manifest_needs_diagnostic(self):
        hdr, rows = load(MAN)
        path = os.path.join(self.tmp.name, "manifest.csv")
        write(path, hdr, rows)
        code, out = self.run_tool(man=path)
        self.assertRefused(code, out, "no pinned digest")
        code, out = self.run_tool(man=path, diagnostic=True)
        self.assertEqual(code, 0, out)
        self.assertIn("not an authoritative audit", out)

    def test_pin_catches_a_valid_shaped_change(self):
        # a structurally valid, manifest-consistent change (a field the manifest does not carry)
        code, out = self.run_tool(*self.mutated("WGM", "4"))
        self.assertRefused(code, out, "projected digest differs from the pinned")


if __name__ == "__main__":
    unittest.main()
