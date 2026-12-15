#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: staggeru_selfcheck.py [--data DIR] [--arch ARCH ...]

Cross-check the outputs of the StaggerU survey tools against each other.

Every bug found while building these tools had the same shape: partial data that
still produces a plausible-looking number. Nothing errored, nothing was empty,
the percentage just quietly described a subset. Three of them shipped briefly:

  1. the problem-size tables index solutions by POSITION, not by the SolutionIndex
     field (sparse global ids in the logic-corpus files) -- dropped ~15% of
     gfx1170/gfx1171 entries;
  2. "SFCWGM:" inside a solution is followed by "  - [1, 1]" lines that match the
     "- [solutionIndex, efficiency]" pattern -- added two phantom size entries per
     solution;
  3. older logic files carry only a unified "DataType:" with no DataTypeA/DataTypeB
     -- on gfx1103 that silently removed 76% of the arch's entries from the
     classifier while it still printed a confident percentage.

All three were caught by reconciling counts between independently written parsers,
not by reading code. This script makes those reconciliations executable so a future
change to any of the tools cannot reintroduce the same class of error unnoticed.

Invariants checked, per arch:

  A. staggeru_stats.py and staggeru_effective.py agree on the number of shipped
     problem-size entries, and on how many land on a StaggerU != 0 solution:
         stats "entries -> SU!=0" == inert + active + unknown-on-a-staggered-solution
     The last term exists because staggeru_stats.py needs only the solution's StaggerU
     while staggeru_effective.py also needs its DepthU and stride shift, so a handful of
     entries (4, on gfx1150) are countable by one and not the other.
     (Two independently written parsers over the same files; caught bugs 1 and 2.)
  B. staggeru_classify.py sees exactly the "active" entries staggeru_effective.py
     counted -- it must classify the whole non-inert set, not a subset.
  C. The classifier's partition of the active set is exact and disjoint:
         Class 1 + Class 2 + not-evaluable == active
     (caught bug 3, which showed up as not-evaluable ballooning.)
  D. Class 3 is a subset of Class 2, and the not-evaluable bucket's per-reason
     breakdown sums to its total.

Run the three survey tools first; this only reads their JSON outputs. Exit 0 if
every invariant holds, 1 otherwise.
"""

import argparse
import json
import os
import sys
from pathlib import Path

RDNA = ["gfx1103", "gfx1150", "gfx1151", "gfx1152", "gfx1153", "gfx1170", "gfx1171",
        "gfx1200", "gfx1201", "navi31", "navi32", "navi33"]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path,
                    default=Path(os.path.expanduser("~/pt-data/staggeru")))
    ap.add_argument("--arch", action="append", default=None)
    args = ap.parse_args()

    stats_p = args.data / "per_arch.json"
    eff_p = args.data / "effective_per_arch.json"
    if not stats_p.exists() or not eff_p.exists():
        sys.exit(f"missing {stats_p} or {eff_p}; run staggeru_stats.py and "
                 f"staggeru_effective.py first")
    stats = json.loads(stats_p.read_text())
    eff = json.loads(eff_p.read_text())

    archs = args.arch or RDNA
    failures = []
    checked = 0

    for a in archs:
        if a not in eff:
            print(f"skip {a}: not in effective_per_arch.json", file=sys.stderr)
            continue
        e = eff[a]
        shipped = e["staggered_solution_entries"]
        inert, active = e["entries_inert"], e["entries_active"]

        # A. the two independent parsers agree on the entry counts
        if a in stats:
            s = stats[a]
            if s["map_entries"] != e["entries"]:
                failures.append(f"{a} A: stats map_entries={s['map_entries']} != "
                                f"effective entries={e['entries']}")
            unk_stag = e.get("entries_unknown_on_staggered", 0)
            if s["map_entries_su_nonzero"] != shipped + unk_stag:
                failures.append(f"{a} A: stats entries->SU!=0={s['map_entries_su_nonzero']} "
                                f"!= inert+active {shipped} + unknown-on-staggered {unk_stag}")

        cls_p = args.data / f"classify_{a}.json"
        if not cls_p.exists():
            print(f"note {a}: no classify_{a}.json, skipping B-D", file=sys.stderr)
            continue
        c = json.loads(cls_p.read_text())
        c1, c2, c3 = (c["class1_no_stagger"], c["class2_stagger"],
                      c["class3_mapping_disagrees"])
        nev = c["skipped_missing_inputs"]

        # B. the classifier saw the whole active set
        if c["active_entries"] != active:
            failures.append(f"{a} B: classify active={c['active_entries']} != "
                            f"effective active={active}")
        # C. exact, disjoint partition of the active set
        if c1 + c2 + nev != active:
            failures.append(f"{a} C: C1 {c1} + C2 {c2} + notEval {nev} "
                            f"= {c1+c2+nev} != active {active}")
        # D. internal consistency
        if c3 > c2:
            failures.append(f"{a} D: class3 {c3} > class2 {c2}")
        why_sum = sum(c.get("not_evaluated_why", {}).values())
        if c.get("not_evaluated_why") and why_sum != nev:
            failures.append(f"{a} D: not_evaluated_why sums to {why_sum} != {nev}")
        checked += 1

        frac = 100.0 * (inert + c1) / shipped if shipped else 0.0
        warn = f"  [{100.0*nev/shipped:.1f}% not evaluable]" if nev else ""
        print(f"{a:10s} shipped={shipped:>8d} inert={inert:>7d} C1={c1:>7d} C2={c2:>7d} "
              f"excluded={frac:5.1f}%{warn}")

    print()
    if failures:
        print(f"FAIL — {len(failures)} invariant violation(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"OK — all invariants hold across {checked} arch(es).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
