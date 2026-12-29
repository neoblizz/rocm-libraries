# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The support table of a zero-shot job: what it built for each data type and transpose.

One row per data type of TensileLite's typed-GEMM table, written ``input->output/compute``
(``f8xb8``: A is f8 and B is b8; ``xf32``: TF32 math), and one cell per transpose pair
(transA transB: NN NT TN TT, and NC CN TC CT CC of a complex type). A cell is one of
``STATES``. A data type with MX cases (a block scale mode or a swizzled storage order on A
or B) also has one MX cell per transpose that counts the libraries of those cases.

``matrix`` reads nothing but a job record, so it gives the table of a record written before
the table existed too. ``driver.build_all`` stores it in the record as ``support_matrix``;
``lines`` is its text, which the record carries as ``text``. The table holds no path and no
time: two builds of one request have the same one.

Usage: ``python -m kintsugi.advisor.zeroshot.support JOB [--json]`` prints the table of a job
directory, of its ``zero-shot-job.json`` or of a saved ``kintsugi_job`` answer.
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

KEY = "support_matrix"  # of the table in a job record
LAYOUTS = ("NN", "NT", "TN", "TT", "NC", "CN", "TC", "CT", "CC")
PLAIN_LAYOUTS = LAYOUTS[:4]
# What a cell says, in the order a reader asks: is there a library, could there be one.
STATES = {
    "certified": "a library was written, TensileLite's loader accepts it, and it passed its "
    "certificate",
    "built": "a library was written and TensileLite's loader accepts it; it did not pass its "
    "certificate",
    "failed": "requested and supported, but the job has no accepted library file for it",
    "not_requested": "TensileLite supports it on the architecture; the request left it out",
    "not_supported": "TensileLite generates no kernel for it on the architecture, or the "
    "hipBLASLt API cannot request it",
    "undetermined": "the support check did not settle whether TensileLite has a kernel for it",
}
WRITTEN = ("certified", "built")
_PLAIN_MX = "none+none column/column"  # the tail of an MX case id that is the base problem
WIDTH = 100  # of a wrapped list in the text


def _library_state(row, rejected):
    """``certified``, ``built`` or ``failed`` of a library row of the job. ``rejected``: the
    job's gate found a problem with the file, so the gate does not count the library."""
    if row.get("outcome") != "accepted" or not row.get("logic_file") or rejected:
        return "failed"
    return "certified" if row.get("certificate_passes") is True else "built"


def _library_cell(row, rejected=False):
    state = _library_state(row, rejected)
    return (
        {"state": state, "kernels": row.get("kernels") or 0}
        if state in WRITTEN
        else {"state": state}
    )


def _probed_state(status, requested):
    """The state of a (data type, transpose) without a library, from its coverage status."""
    if status == "served":
        return "failed" if requested else "not_requested"
    return "not_supported" if status == "excluded" else "undetermined"


def _problems(entries, name):
    """The ``name`` of each entry of a gate's uncovered list that states a problem."""
    return {
        tuple(entry[key] for key in name)
        for entry in entries or ()
        if isinstance(entry, dict) and entry.get("problem") and all(key in entry for key in name)
    }


def _mx_parts(case):
    """``(data type, transpose, tail)`` of an MX case id, or None for anything else."""
    parts = case.split(" ", 2) if isinstance(case, str) else ()
    return tuple(parts) if len(parts) == 3 else None


def _mx_cells(job, gate, in_scope):
    """``{data type: {transpose: cell}}`` of the job's MX cases: per transpose, how many
    cases TensileLite supports and how many of them have a library."""
    mx = gate.get("mx") if isinstance(gate.get("mx"), dict) else {}
    required = mx.get("required")
    required = set(required) if isinstance(required, list) else None
    rejected = {name for (name,) in _problems(mx.get("uncovered"), ("case",))}
    cells = {}

    def cell(label, layout):
        return cells.setdefault(label, {}).setdefault(
            layout,
            {
                "cases": 0,
                "certified": 0,
                "built": 0,
                "failed": 0,
                "not_requested": 0,
                "undetermined": 0,
                "kernels": 0,
            },
        )

    seen = set()
    for row in job.get("mx_libraries") or ():
        parts = _mx_parts(row.get("mx"))
        if parts is None or row["mx"] in seen:
            continue
        seen.add(row["mx"])
        found = cell(parts[0], parts[1])
        state = _library_state(row, row["mx"] in rejected)
        found["cases"] += 1
        if state in WRITTEN:
            found["built"] += 1
            found["certified"] += state == "certified"
            found["kernels"] += row.get("kernels") or 0
        else:
            found["failed"] += 1
    for case in mx.get("served") or ():
        parts = _mx_parts(case)
        if parts is None or parts[2] == _PLAIN_MX or case in seen:
            continue
        seen.add(case)
        found = cell(parts[0], parts[1])
        found["cases"] += 1
        wanted = case in required if required is not None else in_scope(parts[0])
        found["failed" if wanted else "not_requested"] += 1
    for name in ("gaps", "inconclusive", "errors"):
        for entry in mx.get(name) or ():
            parts = _mx_parts(entry.get("case") if isinstance(entry, dict) else None)
            if parts is not None and parts[2] != _PLAIN_MX:
                cell(parts[0], parts[1])["undetermined"] += 1
    return cells


def matrix(job):
    """The support table of a zero-shot job record, from the record alone.

    ``rows`` holds every data type the job's coverage lists, the supported ones first, each in
    TensileLite's table order, then one row per problem-type variant the job built a library
    of (``data type+Key=value``: only the transposes with a library of its own have a cell).
    A row no transpose of which is supported carries the ``reason``; a single unsupported or
    undetermined cell of another row carries its own. ``libraries`` counts the job's
    libraries, MX ones included. ``text`` is ``lines`` of the table.
    """
    scope = job.get("scope") if isinstance(job.get("scope"), dict) else {}
    names = None if scope.get("all_types") or not scope.get("types") else set(scope["types"])

    def in_scope(label):
        return names is None or label in names

    gate = job.get("coverage") if isinstance(job.get("coverage"), dict) else {}
    rejected = _problems(gate.get("uncovered"), ("type", "layout"))
    forms = gate.get("forms") if isinstance(gate.get("forms"), dict) else {}
    rejected |= _problems(forms.get("uncovered"), ("type", "layout"))
    libraries = {}
    for row in job.get("libraries") or ():
        libraries.setdefault((row.get("type"), row.get("layout")), row)
    mx_cells = _mx_cells(job, gate, in_scope)
    rows = []
    for probed in [*(job.get("served_types") or ()), *(job.get("not_served") or ())]:
        label, verdicts = probed.get("type"), probed.get("layouts") or {}
        cells = {}
        for layout in sorted(verdicts, key=_column):
            verdict = verdicts[layout] if isinstance(verdicts[layout], dict) else {}
            library = libraries.pop((label, layout), None)
            if library is not None:
                cells[layout] = _library_cell(library, (label, layout) in rejected)
                continue
            state = _probed_state(verdict.get("status"), in_scope(label))
            cells[layout] = {"state": state}
            if state in ("not_supported", "undetermined") and verdict.get("reason"):
                cells[layout]["reason"] = verdict["reason"]
        row = {"data_type": label, "cells": cells}
        if cells and all(cell["state"] == "not_supported" for cell in cells.values()):
            # One reason for the row: its own, which is that of its first such transpose.
            row["reason"] = probed.get("reason") or next(iter(cells.values())).get("reason", "")
            for cell in cells.values():
                cell.pop("reason", None)
        if label in mx_cells:
            row["mx"] = mx_cells.pop(label)
        rows.append(row)
    variants = {}
    for (label, layout), library in libraries.items():  # of no probed data type: the variants
        cells = variants.setdefault(label, {})
        cells[layout] = _library_cell(library, (label, layout) in rejected)
    rows += [
        {
            "data_type": label,
            "cells": dict(sorted(cells.items(), key=lambda item: _column(item[0]))),
        }
        for label, cells in variants.items()
    ]
    rows += [{"data_type": label, "cells": {}, "mx": cells} for label, cells in mx_cells.items()]
    used = {layout for row in rows for layout in row["cells"]}
    mx_used = {layout for row in rows for layout in row.get("mx") or ()}
    table = {
        "arch": job.get("arch"),
        "columns": sorted(used, key=_column),
        "mx_columns": sorted(mx_used, key=_column),
        "states": dict(STATES),
        "rows": rows,
        "libraries": _counts(rows),
    }
    table["text"] = lines(table)
    return table


def _column(layout):
    return LAYOUTS.index(layout) if layout in LAYOUTS else len(LAYOUTS)


def _counts(rows):
    """How many libraries the rows hold: requested, written (``built``, the certified ones
    included), certified and failed, and the kernels of the written ones."""
    counts = {"requested": 0, "built": 0, "certified": 0, "failed": 0, "kernels": 0}
    for row in rows:
        for cell in row["cells"].values():
            if cell["state"] in WRITTEN:
                counts["built"] += 1
                counts["certified"] += cell["state"] == "certified"
                counts["kernels"] += cell["kernels"]
            elif cell["state"] == "failed":
                counts["failed"] += 1
        for cell in (row.get("mx") or {}).values():
            for name in ("built", "certified", "failed", "kernels"):
                counts[name] += cell[name]
    counts["requested"] = counts["built"] + counts["failed"]
    return counts


def of(job):
    """The table a job record carries, or ``matrix`` of a record written without one."""
    found = job.get(KEY)
    return found if isinstance(found, dict) and isinstance(found.get("rows"), list) else matrix(job)


# --- text --------------------------------------------------------------------------------------


def _cell_text(cell):
    if cell is None:
        return "-"
    words = cell["state"].replace("_", " ")
    return f"{words} {cell['kernels']}" if "kernels" in cell else words


def _mx_state(cell):
    """The one state an MX cell is shown with: ``certified`` when every library written for
    its cases is, else ``built`` when one was written, else what its cases without one are."""
    if cell["built"]:
        return "certified" if cell["certified"] == cell["built"] else "built"
    return next((name for name in ("failed", "not_requested") if cell[name]), "undetermined")


def _mx_text(cell):
    """``built 5/7 (350)``: 5 of the 7 cases TensileLite supports have a library, of 350
    kernels in all. Cases whose support check did not settle are counted apart."""
    if cell is None:
        return "-"
    state = _mx_state(cell)
    if state == "undetermined":
        return f"{cell['undetermined']} undetermined"
    text = f"{state.replace('_', ' ')} {cell['built']}/{cell['cases']}"
    if cell["built"]:
        text += f" ({cell['kernels']})"
    return text + (f", {cell['undetermined']} undetermined" if cell["undetermined"] else "")


def _grid(first, columns, rows):
    """Left-aligned columns, two spaces apart: a header line, then one line per row."""
    table = [[first, *columns], *([label, *texts] for label, texts in rows)]
    widths = [max(len(line[index]) for line in table) for index in range(len(columns) + 1)]
    return [
        "  ".join(text.ljust(width) for text, width in zip(line, widths)).rstrip() for line in table
    ]


def _wrapped(text):
    return textwrap.wrap(text, WIDTH, subsequent_indent="  ", break_on_hyphens=False)


def lines(table):
    """The table as text lines: a count line, the grid of every data type with a transpose
    that is not unsupported, the conjugate transposes of the complex ones, the MX cells, the
    data types without a supported transpose as one list, and what each word used means."""
    arch, counts, rows = table.get("arch") or "job", table["libraries"], table["rows"]
    out = [
        f"{arch}: {counts['built']} of {counts['requested']} libraries built "
        f"({counts['certified']} certified), {counts['failed']} failed; "
        f"{counts['kernels']} kernels"
    ]
    unsupported = [row["data_type"] for row in rows if "reason" in row and "mx" not in row]
    shown = [row for row in rows if row["cells"] and row["data_type"] not in unsupported]
    plain = [layout for layout in table["columns"] if layout in PLAIN_LAYOUTS]
    other = [layout for layout in table["columns"] if layout not in PLAIN_LAYOUTS]

    def grid(columns, chosen):
        return _grid(
            "data type",
            columns,
            [(r["data_type"], [_cell_text(r["cells"].get(c)) for c in columns]) for r in chosen],
        )

    if shown and plain:
        out.append(
            "Libraries by data type (input->output/compute) and transA transB, with kernel counts:"
        )
        out += grid(plain, shown)
    conjugate = [row for row in shown if any(layout in row["cells"] for layout in other)]
    if conjugate:
        out.append("Complex data types, conjugate transposes (C: transposed and conjugated):")
        out += grid(other, conjugate)
    scaled = [row for row in rows if row.get("mx")]
    if scaled:
        columns = table["mx_columns"]
        out += _wrapped(
            "MX libraries (a block scale mode or a swizzled storage order on A or B): libraries "
            "built / cases TensileLite supports, with their kernel count:"
        )
        out += _grid(
            "data type",
            [f"MX {layout}" for layout in columns],
            [(row["data_type"], [_mx_text(row["mx"].get(c)) for c in columns]) for row in scaled],
        )
    if unsupported:
        out += _wrapped(
            f"Not supported by TensileLite on {arch} in any transpose ({len(unsupported)} data "
            "types): " + ", ".join(unsupported)
        )
    used = {cell["state"] for row in shown for cell in row["cells"].values()}
    used |= {_mx_state(cell) for row in scaled for cell in row["mx"].values()}
    used |= {
        "undetermined" for row in scaled for cell in row["mx"].values() if cell["undetermined"]
    }
    for state, meaning in table["states"].items():
        if state in used:
            out += _wrapped(f"{state.replace('_', ' ')}: {meaning}")
    if any(row["cells"].get(layout) is None for row in shown for layout in plain):
        out.append("-: a problem-type variant without a library of its own for this transpose")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.support",
        description="Print the support table of a zero-shot job: what it built for each data "
        "type and transpose.",
    )
    parser.add_argument(
        "job",
        type=Path,
        help="a job directory, its zero-shot-job.json, or a saved kintsugi_job answer",
    )
    parser.add_argument("--json", action="store_true", help="print the table as JSON")
    args = parser.parse_args(argv)
    path = args.job / "zero-shot-job.json" if args.job.is_dir() else args.job
    try:
        job = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(job, dict) and isinstance(job.get("result"), dict):
            job = job["result"]  # a kintsugi_job answer, as the client saves it
        if not isinstance(job, dict) or job.get("source") != "zero-shot":
            raise ValueError("not a zero-shot job record")
        table = matrix(job)
    except (OSError, ValueError, AttributeError, TypeError, KeyError) as error:
        print(f"support: {path}: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(json.dumps(table, indent=1) if args.json else "\n".join(table["text"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
