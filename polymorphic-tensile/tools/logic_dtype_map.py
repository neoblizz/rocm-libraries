#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: logic_dtype_map.py [--arch gfx1201] [--logic-root PATH] [--format table|csv|json]

Decode every shipped TensileLite logic file's ProblemType into the hipblaslt-bench
arguments that reproduce it (--a_type/--b_type/--c_type/--d_type/--compute_type,
transA/transB).

Why this exists: the type code embedded in the logic *filename*
(`gfx1201_Cijk_Alik_Bljk_<CODE>_...`) cannot be parsed reliably.

  * `F8B8SS` -> DataTypeA == DataTypeB == Float8BFloat8 (A is fp8, B is bf8),
    DestDataType f32.
  * `F8B8S`  -> DataTypeA == DataTypeB == Float8 (A and B are BOTH fp8),
    DestDataType BFloat8. The "B8" is the *output* type, not B's input type.
  * `B8BH` and `B8BS` have byte-identical ProblemType dicts on gfx1201.

So the only sound source is the ProblemType dict inside the YAML.

DataTypeEnum ordinals come from the nanobind binding order in
projects/hipblaslt/tensilelite/rocisa/rocisa/src/enum.cpp:44-70.
The combined Float8BFloat8 / BFloat8Float8 enums mean (A-half, B-half) in that
order -- see ContractionProblemPredicates.hpp:1500-1516.
"""

import argparse
import glob
import json
import os
import re
import sys

import yaml

# rocisa::DataType ordinals -- enum.cpp:44-70 (declaration order == value order).
DATATYPE_ENUM = [
    "Float", "Double", "ComplexFloat", "ComplexDouble", "Half", "Int8x4",
    "Int32", "BFloat16", "Int8", "Int64", "XFloat32",
    "Float8_fnuz", "BFloat8_fnuz", "Float8BFloat8_fnuz", "BFloat8Float8_fnuz",
    "Float8", "BFloat8", "Float8BFloat8", "BFloat8Float8",
    "Float6", "BFloat6", "Float4", "E8", "E5M3", "Int4",
]

# hipblaslt-bench --a_type/--b_type/... spellings.
# Table: library/src/amd_detail/include/hipblaslt_type_strings.hpp:19-52.
BENCH_TYPE = {
    "Float": "f32_r",
    "Double": "f64_r",
    "Half": "f16_r",
    "BFloat16": "bf16_r",
    "Int8": "i8_r",
    "Int32": "i32_r",
    "Float8": "f8_r",            # OCP E4M3  -> HIP_R_8F_E4M3
    "BFloat8": "bf8_r",          # OCP E5M2  -> HIP_R_8F_E5M2
    "Float8_fnuz": "f8_fnuz_r",
    "BFloat8_fnuz": "bf8_fnuz_r",
}

# A combined input enum splits into (A-half, B-half).
# ContractionProblemPredicates.hpp:1500-1516.
COMBINED = {
    "Float8BFloat8": ("Float8", "BFloat8"),
    "BFloat8Float8": ("BFloat8", "Float8"),
    "Float8BFloat8_fnuz": ("Float8_fnuz", "BFloat8_fnuz"),
    "BFloat8Float8_fnuz": ("BFloat8_fnuz", "Float8_fnuz"),
}

# hipblaslt-bench --compute_type spellings (hipblaslt_type_strings.hpp:62-67).
BENCH_COMPUTE = {"Float": "f32_r", "Double": "f64_r", "Int32": "i32_r"}

DEFAULT_LOGIC_ROOT = (
    "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
)

FIELDS = [
    "arch", "family", "file", "name_code", "a_type", "b_type", "c_type", "d_type",
    "compute_type", "transA", "transB", "enum_A", "enum_B", "enum_D", "enum_compute",
    "mixed_ab", "bench_expressible",
]


def enum_name(v):
    if v is None:
        return None
    if isinstance(v, str):
        return v
    if 0 <= v < len(DATATYPE_ENUM):
        return DATATYPE_ENUM[v]
    return f"<unknown:{v}>"


def problem_type(path):
    """Return the ProblemType dict from a logic YAML.

    The logic files are a top-level YAML sequence whose 5th entry (index 4) is the
    Two formats ship side by side in the same directory:

      A. a top-level YAML *sequence* whose 5th entry (index 4) is the ProblemType,
         emitted as a block mapping (`- Activation: true` / `  DataTypeA: 17` / ...);
      B. a top-level YAML *mapping* with an explicit `ProblemType:` key
         (e.g. gfx1201/Equality/gfx1201_Cijk_Alik_Bljk_S_B_Bias_HA_S_SAV_UserArgs.yaml).

    In both the solutions that follow are tens of MB, so parsing the whole document
    costs minutes per file. Slice out just the ProblemType block and parse that.
    """
    block, in_block = [], False
    with open(path) as fh:
        for line in fh:
            if not in_block:
                # Format B: an explicit `ProblemType:` key at column 0.
                if line.startswith("ProblemType:"):
                    in_block = True
                    continue
                # Format A: the first top-level item that opens a *block* mapping,
                # i.e. `- Key: value`. Skip flow-style entries
                # (`- {MinimumRequiredVersion: ...}`, `- [Device 73f0]`) and plain
                # scalars (`- gfx1201`).
                if line.startswith("- ") and line[2] not in "{[" and re.match(r"- \w+:", line):
                    in_block = True
                    block.append("  " + line[2:])
                continue
            # End of the block: any line that starts at column 0 (format B's next
            # key, or format A's next sequence item).
            if line[:1] not in (" ", "\t", "\n", ""):
                break
            block.append(line)
    if not block:
        return None
    doc = yaml.safe_load("".join(block))
    if isinstance(doc, dict) and "DataTypeA" in doc:
        return doc
    return None


def decode(path, arch, family):
    pt = problem_type(path)
    if pt is None:
        return None
    ea, eb = enum_name(pt.get("DataTypeA")), enum_name(pt.get("DataTypeB"))
    ed, ec = enum_name(pt.get("DestDataType")), enum_name(pt.get("ComputeDataType"))

    # Split a combined fp8/bf8 input enum into its per-operand halves.
    mixed = False
    a_half, b_half = ea, eb
    if ea in COMBINED:
        a_half = COMBINED[ea][0]
        mixed = True
    if eb in COMBINED:
        b_half = COMBINED[eb][1]
        mixed = True

    a_t, b_t = BENCH_TYPE.get(a_half), BENCH_TYPE.get(b_half)
    d_t = BENCH_TYPE.get(ed)
    cp = BENCH_COMPUTE.get(ec)
    row = {
        "arch": arch,
        "family": family,
        "file": os.path.basename(path),
        "name_code": os.path.basename(path).split("_")[4],
        "a_type": a_t, "b_type": b_t, "c_type": d_t, "d_type": d_t,
        "compute_type": cp,
        # TransposeA/B are bools in the ProblemType; 'T' means the operand is transposed.
        "transA": "T" if pt.get("TransposeA") else "N",
        "transB": "T" if pt.get("TransposeB") else "N",
        "enum_A": ea, "enum_B": eb, "enum_D": ed, "enum_compute": ec,
        "mixed_ab": mixed,
        "bench_expressible": all(x is not None for x in (a_t, b_t, d_t, cp)),
    }
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default="gfx1201")
    ap.add_argument("--logic-root", default=DEFAULT_LOGIC_ROOT)
    ap.add_argument("--format", default="table", choices=["table", "csv", "json"])
    ap.add_argument("--unique-codes", action="store_true",
                    help="one row per distinct (name_code, transA, transB)")
    args = ap.parse_args()

    root = os.path.join(args.logic_root, args.arch)
    if not os.path.isdir(root):
        sys.exit(f"no such logic dir: {root}")

    rows = []
    for family in sorted(os.listdir(root)):
        fdir = os.path.join(root, family)
        if not os.path.isdir(fdir):
            continue
        for p in sorted(glob.glob(os.path.join(fdir, "*.yaml"))):
            r = decode(p, args.arch, family)
            if r:
                rows.append(r)

    if args.unique_codes:
        seen, uniq = set(), []
        for r in rows:
            k = (r["name_code"], r["transA"], r["transB"])
            if k not in seen:
                seen.add(k)
                uniq.append(r)
        rows = uniq

    if args.format == "json":
        json.dump(rows, sys.stdout, indent=2)
    elif args.format == "csv":
        import csv
        w = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    else:
        hdr = ("code", "tA", "tB", "a_type", "b_type", "d_type", "cmp", "mixed")
        print("%-10s %-3s %-3s %-11s %-11s %-9s %-7s %s" % hdr)
        for r in rows:
            print("%-10s %-3s %-3s %-11s %-11s %-9s %-7s %s" % (
                r["name_code"], r["transA"], r["transB"], r["a_type"], r["b_type"],
                r["d_type"], r["compute_type"], "YES" if r["mixed_ab"] else ""))


if __name__ == "__main__":
    main()
