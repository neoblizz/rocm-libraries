# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Render Kintsugi run reports for offline inspection in a browser."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

from tensilelite.Kintsugi.parameters import tunable_parameter, tunable_parameters

from .schema import require

_TIMED = {"win": "Wins", "loss": "Losses", "unresolved": "Unresolved"}
_OUTCOMES = {**_TIMED, "skipped": "Skipped", "error": "Errors"}
_PLOT_HEIGHT = 240


def render_html(reports: Sequence[dict], *, title: str | None = None) -> str:
    """Return one self-contained document, preserving the order of the logic files."""
    require(reports, "expected at least one Kintsugi report")
    heading = escape(title or "Kernel edit report")
    articles = "\n".join(_article(report) for report in reports)
    files = "logic file" if len(reports) == 1 else "logic files"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{heading} · Kintsugi</title>
<style>{_STYLE}</style>
</head>
<body>
<header><div class="wrap bar">
  <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
    <rect width="34" height="34" rx="9" fill="#104843"/>
    <path d="M12 6v22m0-10 8-4 4-8m-7 10 3 7 6 5" fill="none" stroke="#f3cb82" stroke-width="2.5"/>
  </svg>
  <b>Kintsugi</b><span>hipBLASLt</span>
  <button type="button" id="print">Print report</button>
</div></header>
<main class="wrap">
  <div class="bar page-title"><h1>{heading}</h1><span>{len(reports):,} {files}</span></div>
  <p class="guide">An edit changes a runtime setting on the same kernel; negative time changes are faster,
     and only measured wins are exported.</p>
  {articles}
</main>
<div id="tooltip" role="tooltip" hidden></div>
<script>{_SCRIPT}</script>
</body>
</html>
"""


def _json_data(data) -> str:
    """Keep JSON in script data, even when a string contains an HTML end tag."""
    text = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return text.translate(str.maketrans({"<": r"\u003c", ">": r"\u003e", "&": r"\u0026"}))


def _text(value) -> str:
    return escape(str(value))


def _percent(value) -> str:
    return "—" if value is None else f"{value:+.2f}%"


def _change(edit) -> str:
    label = tunable_parameter(edit["param"]).label
    return f"{label} {edit['from']} → {edit['to']}"


def _shape(problem) -> str:
    return f"{problem['m']} × {problem['n']} × {problem['k']} · batch {problem['batch']}"


def _delta(baseline, edited) -> float:
    require(
        all(type(value) in (int, float) and value > 0 for value in (baseline, edited)),
        "expected positive timings",
    )
    delta = 100 * ((edited - baseline) / baseline)
    require(math.isfinite(delta), "invalid timing delta")
    return delta


@dataclass(frozen=True)
class _Result:
    candidate: dict
    record: dict

    @property
    def predicted(self):
        return self.candidate.get("expected_delta_pct")

    @property
    def installed_index(self):
        if self.record["verifier"] == "bench":
            incumbent = self.record.get("incumbent") or {}
            return incumbent.get("solution_index")
        return None

    @property
    def delta(self):
        return _delta(self.record["baseline_median_us"], self.record["edited_median_us"])

    @property
    def spread(self):
        pairs = self.record["pairs_us"]
        require(pairs, "expected paired timings")
        values = [_delta(pair["baseline"], pair["edited"]) for pair in pairs]
        return min(values), max(values)

    @property
    def unresolved_reason(self):
        """Explain an unresolved result without changing the recorded decision."""
        if self.record["decision"] != "unresolved":
            return ""
        status = self.record.get("timing_status") or {}
        if status.get("noisy"):
            return "Unstable"
        limit = self.record.get("max_spread_pct")
        if limit is None:
            return "Not reported"
        if 100 * max(self.record["sd_log"].values()) > limit:
            return "Unstable"
        return "Within noise"

    def tooltip(self, axis):
        edit = self.candidate["edit"]
        low, high = self.spread
        identity = f"File slot #{edit['solution_index']}"
        if self.installed_index is not None:
            identity += f" · Installed index #{self.installed_index}"
        outcome = self.record["decision"]
        if reason := self.unresolved_reason:
            outcome += f" ({reason})"
        return (
            f"{identity}\n{_change(edit)} · {_shape(edit['problem'])}\n"
            f"Predicted {_percent(self.predicted)} · {self.candidate['expected_backend']}\n"
            f"{axis} {_percent(self.delta)} · {outcome}\n"
            f"Pair range {_percent(low)} to {_percent(high)}"
        )


def _results(report):
    """Join by edit ID, never by queue position or by problem size."""
    candidates = {row["edit"]["id"]: row for row in report["candidates"]}
    require(len(candidates) == len(report["candidates"]), "duplicate candidate ID")
    groups = {"bench": [], "fixture": []}
    for record in report["measurements"]:
        require(record["verifier"] in groups, "unknown measurement verifier")
        require(record["decision"] in _OUTCOMES, "unknown measurement decision")
        candidate = candidates.pop(record["edit_id"], None)
        require(candidate is not None, "unknown or duplicate measurement edit ID")
        groups[record["verifier"]].append(_Result(candidate, record))
    return groups["bench"], groups["fixture"]


def _article(report):
    require(report.get("schema") == "kintsugi.report/1", "expected kintsugi.report/1")
    bench, previews = _results(report)
    sections = [_overview(report, bench, len(previews)), _graph(report)]
    if bench or not previews:
        sections.append(_analysis(report, bench, preview=False))
    if previews:
        sections.append(_analysis(report, previews, preview=True))
    return "<article>" + "\n".join(sections) + "</article>"


def _overview(report, bench, preview_count):
    path = report["source"]["logic_file"]
    units = report["compute_units"]
    hardware = f"{units} CUs" if units is not None else "CU count not specified"
    candidates = report["candidates"]
    legal = sum(row["edit"]["legal"] for row in candidates)
    predicted = sum(row.get("expected_delta_pct") is not None for row in candidates)
    counts = Counter(row.record["decision"] for row in bench)
    planning = {
        "Candidates": len(candidates),
        "Legal": legal,
        "Illegal": len(candidates) - legal,
        "Unresolved rows": len(report["unresolved"]),
        "Predicted": predicted,
        "Queued": len(report["queue"]),
        "File slots": len({row["edit"]["solution_index"] for row in candidates}),
    }
    outcomes = {
        "Measured": sum(counts[key] for key in _TIMED),
        **{label: counts[key] for key, label in _OUTCOMES.items()},
        "Exported": len(report["exported"]),
    }
    return f"""<section class="card overview">
      <div class="bar"><h2 title="{escape(path)}">{escape(path.rsplit('/', 1)[-1])}</h2>
        {_activity(bench, preview_count)}
        <span class="tag">{_text(report['arch'])}</span><span>{_text(hardware)}</span>
      </div>
      {_counts('Plan', planning)}{_counts('Bench', outcomes)}
      {_overlay(report)}
      {_stability_notice(bench)}
      {_environment(report.get('environment'))}
      {_parameters(candidates, path)}{_problem_type(report.get('problem_type'))}
      {_unresolved(report['unresolved'])}
    </section>"""


def _activity(bench, preview_count):
    tags = []
    if preview_count:
        unit = "preview" if preview_count == 1 else "previews"
        tags.append(f'<span class="tag preview">{preview_count:,} fixture {unit}</span>')
    relaunches = sum(row.record.get("relaunches", 0) for row in bench)
    if relaunches:
        unit = "relaunch" if relaunches == 1 else "relaunches"
        tags.append(f'<span class="tag">{relaunches:,} bench {unit}</span>')
    return "".join(tags)


def _counts(name, counts):
    items = "".join(
        f"<div><dt>{label}</dt><dd>{count:,}</dd></div>" for label, count in counts.items()
    )
    return f'<div class="metrics"><b>{name}</b><dl>{items}</dl></div>'


def _overlay(report):
    count = len(report["exported"])
    if not count:
        return ""
    unit = "row" if count == 1 else "rows"
    return f'<p class="overlay"><strong>{count:,} overlay {unit} exported</strong></p>'


def _stability_notice(bench):
    timed = (row.record for row in bench if row.record["decision"] in _TIMED)
    if any(record.get("max_spread_pct") is None for record in timed):
        return (
            '<p class="notice">Some timings have no recorded spread limit. '
            "Recheck those edits before relying on the results.</p>"
        )
    return ""


def _environment(environment):
    if not environment:
        return ""
    devices = [
        f"#{device['id']} · {device.get('name') or 'Unnamed device'}"
        for device in environment["devices"]
    ]
    arch = environment.get("gcn_arch_name") or "Unknown architecture"
    units = environment.get("compute_units")
    hardware = f"{arch} · {units} CUs" if units is not None else arch
    return f"""<details><summary>Measurement environment <span class="tag">{escape(hardware)}</span></summary>
      <dl class="metadata">
        <dt>Devices</dt><dd>{escape(', '.join(devices) or 'Not reported')}</dd>
        <dt>hipBLASLt build</dt><dd><code>{_text(environment.get('hipblaslt_build') or 'Not reported')}</code></dd>
        <dt>Bench SHA-256</dt><dd><code>{_text(environment['bench_sha256'])}</code></dd>
      </dl></details>"""


def _problem_type(problem_type):
    if not problem_type:
        return ""
    fields = []
    for key, value in sorted(problem_type.items()):
        if not isinstance(value, str):
            value = json.dumps(value, sort_keys=True, ensure_ascii=False)
        fields.append(f"<dt>{escape(key)}</dt><dd>{escape(value)}</dd>")
    return f'<details><summary>Problem type</summary><dl class="metadata">{"".join(fields)}</dl></details>'


def _parameters(candidates, path):
    counts = Counter(row["edit"]["param"] for row in candidates)
    tags, rows = [], []
    for param in tunable_parameters().values():
        tags.append(f'<span class="tag">{escape(param.label)} · {counts[param.name]:,}</span>')
        rows.append(
            f"<tr><th>{escape(param.name)} ({escape(param.label)})</th>"
            f"<td>{param.minimum}–{param.maximum}</td><td>{param.neutral}</td>"
            f"<td>{escape(param.description)}</td></tr>"
        )
    return f"""<details><summary>Tunable parameters {''.join(tags)}</summary>
      <div class="scroll"><table><thead><tr><th>Parameter</th><th>Range</th>
      <th>Neutral</th><th>Description</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
      <p>Logic file: <code>{escape(path)}</code></p></details>"""


def _unresolved(rows):
    if not rows:
        return ""
    groups = defaultdict(list)
    for row in rows:
        reasons = "; ".join(f"{key}: {value}" for key, value in sorted(row["reasons"].items()))
        groups[reasons].append(_text(row["exact_index"]))
    items = []
    for reasons, indices in groups.items():
        if len(indices) == 1:
            items.append(f"<p>Row {indices[0]} · {escape(reasons)}</p>")
        else:
            items.append(
                f"<details><summary>{len(indices):,} rows · {escape(reasons)}</summary>"
                f"Exact rows: {', '.join(indices)}</details>"
            )
    return f"""<details><summary>Unresolved rows</summary>
      <div class="scroll gaps">{''.join(items)}</div></details>"""


def _graph(report):
    """Show one exact row at a time. Most rows share the same few diagrams."""
    by_solution = defaultdict(dict)
    for candidate in report["candidates"]:
        edit = candidate["edit"]
        rows = by_solution[edit["solution_index"]]
        rows.setdefault(edit["exact_index"], []).append(candidate)
    heading = "<h3>Parameter graph</h3>"
    if not by_solution:
        return (
            f'<section class="card">{heading}{_empty("No candidate edits to inspect.")}</section>'
        )

    queue = {identifier: rank for rank, identifier in enumerate(report["queue"], 1)}
    diagrams = {}
    solutions = []
    for index, rows in sorted(by_solution.items()):
        solution = next(iter(rows.values()))[0]["edit"]
        problems = []
        for ordinal, candidates in rows.items():
            shape = _shape(candidates[0]["edit"]["problem"])
            diagram = _diagram([row["edit"] for row in candidates])
            problems.append(
                dict(
                    name=f"Row {ordinal} · {shape}",
                    diagram=diagrams.setdefault(diagram, len(diagrams)),
                    edits=[_edit_details(row, queue) for row in candidates],
                )
            )
        solutions.append(
            dict(
                index=index,
                name=solution["solution_name"],
                kernel=solution["kernel_name"],
                rows=problems,
            )
        )
    templates = "".join(f"<template>{diagram}</template>" for diagram in diagrams)
    return f"""<section class="card graph">
      <div class="bar">{heading}
        <label>Solution (file slot) <select class="solution"></select></label>
        <label>M × N × K <select class="problem"></select></label>
      </div>
      <div class="explorer">
        <div class="drawing"></div>
        <aside><h4></h4><p class="loss"></p><dl></dl></aside>
      </div>
      <p>Hover or focus a path for details. Click or press Enter to keep it selected.</p>
      <details><summary>Solution and kernel names</summary><code></code></details>
      {templates}
      <script class="graph-data" type="application/json">{_json_data(solutions)}</script>
    </section>"""


def _edit_details(candidate, queue):
    edit = candidate["edit"]
    fields = []
    if edit["id"] in queue:
        fields.append(("Queue", f"#{queue[edit['id']]}"))
    else:
        fields.append(("Queue", candidate.get("excluded") or "Not queued"))
    if not edit["runtime_expressible"]:
        fields.append(("Runtime", "No launch override"))
    if candidate.get("expected_delta_pct") is not None:
        delta = _percent(candidate["expected_delta_pct"])
        fields.append(("Expected", f"{delta} · {candidate['expected_backend']}"))
    elif not candidate["predictions"]:
        fields.append(("Expected", "No prediction"))
    for prediction in candidate["predictions"]:
        if prediction["backend"] == candidate.get("expected_backend"):
            continue
        text = prediction["status"]
        if text == "ok":
            text = _percent(prediction["predicted_delta_pct"])
        elif prediction.get("detail"):
            text += f" · {prediction['detail']}"
        fields.append((prediction["backend"], text))
    for name, (before, after) in sorted(edit["derived_changes"].items()):
        values = [
            json.dumps(value, sort_keys=True, ensure_ascii=False) for value in (before, after)
        ]
        fields.append((name, " → ".join(values)))
    return dict(
        title=f"{edit['param']} · {edit['from']} → {edit['to']}",
        reasons=edit["reject_reasons"],
        fields=fields,
    )


def _node(left, center, width, label, style=""):
    return (
        f'<rect class="node {style}" x="{left}" y="{center - 20}" width="{width}" height="40" rx="8"/>'
        f'<text x="{left + width // 2}" y="{center}" dy=".35em">{escape(label)}</text>'
    )


def _wire(start, top, end, bottom):
    mid = (start + end) // 2
    return f'<path class="wire" d="M{start} {top} C{mid} {top} {mid} {bottom} {end} {bottom}"/>'


def _diagram(edits):
    """Allocate a lane per edit; derived changes are parallel, not a dependency chain."""
    heights = [56 * max(1, len(edit["derived_changes"])) for edit in edits]
    header = 32
    root = header + sum(heights) // 2
    parts = [
        f'<svg viewBox="0 0 712 {header + sum(heights)}" role="group" aria-label="Edit paths">',
        '<g class="columns"><text x="60" y="18">Solution</text><text x="238" y="18">Tunable</text>',
        '<text x="456" y="18">Derived</text><text x="650" y="18">Candidate</text></g>',
        _node(2, root, 116, "Incumbent"),
    ]
    top = header
    for edit, height in zip(edits, heights):
        center = top + height // 2
        label = _change(edit)
        verdict = "Legal" if edit["legal"] else "Illegal"
        parts.extend(
            [
                f'<g role="button" tabindex="0" aria-label="{escape(label)}: {verdict}">',
                f'<rect x="144" y="{top}" width="560" height="{height}" fill="transparent"/>',
                _wire(118, root, 168, center),
                _node(168, center, 140, label),
            ]
        )
        for offset, name in enumerate(sorted(edit["derived_changes"])):
            middle = top + 28 + 56 * offset
            parts.extend(
                [
                    _wire(308, center, 358, middle),
                    _node(358, middle, 196, name if len(name) <= 21 else name[:20] + "…"),
                    _wire(554, middle, 600, center),
                ]
            )
        if not edit["derived_changes"]:
            parts.append(_wire(308, center, 600, center))
        parts.append(_node(600, center, 100, verdict, verdict.lower()))
        parts.append("</g>")
        top += height
    return "".join(parts) + "</svg>"


def _analysis(report, results, *, preview):
    notice = ""
    if preview:
        notice = (
            '<p class="notice"><strong>Fixture preview, not a measurement.</strong> '
            "These timings do not count toward bench results or exports.</p>"
        )
    timed = [row for row in results if row.record["decision"] in _TIMED]
    reason = ""
    if not report["candidates"]:
        reason = "No edit candidates in this logic file."
    elif not results:
        reason = "No benchmark results in this report."
    elif not timed:
        reason = "No timing pairs. See the skip reasons or errors below."
    return f"""<section class="analysis">
      {notice}
      <div class="charts">
        {_scatter(timed, reason, preview)}
        {_heatmap(timed, reason, preview)}
      </div>
      {_tables(results, reason, preview)}
    </section>"""


def _empty(reason):
    return f'<p class="empty">{reason}</p>'


def _legend(counts=None):
    labels = []
    for key, label in _TIMED.items():
        if counts is not None:
            label += f" · {counts[key]:,}"
        labels.append(f'<span class="{key}">{label}</span>')
    return "".join(labels)


def _scatter(results, reason, preview):
    axis = "Preview" if preview else "Measured"
    points = [row for row in results if row.predicted is not None]
    if not points:
        body = _empty(reason or "No completed timings with a corresponding prediction.")
    else:
        tips = [point.tooltip(axis) for point in points]
        ticks, logarithmic = _ticks(points)
        spacing = "Both axes use log spacing beyond ±1%. " if logarithmic else ""
        body = f"""<div class="legend">{_legend()}<span class="identity">y = x</span></div>
          {_plot(points, axis, ticks, logarithmic)}
          <p>{spacing}Negative is faster. Bars show the minimum and maximum paired time changes.
             <span class="hint">Use ← and → to inspect overlapping points.</span></p>
          <script type="application/json">{_json_data(tips)}</script>"""
    return f"""<section class="card scatter">
      <h3>Predicted vs. {axis.lower()} time</h3>{body}
    </section>"""


def _decades(limit):
    if limit <= 0:
        return []
    last = max(0, math.ceil(math.log10(limit)))
    return [10**power for power in range(last + 1)]


def _ticks(points):
    """Keep a percentage point visible when outliers would shrink it below one pixel."""
    values = [0]
    for point in points:
        values.extend((point.predicted, point.delta, *point.spread))
    low, high = min(values), max(values)
    if high - low > _PLOT_HEIGHT:
        negative = [-tick for tick in reversed(_decades(-low))]
        return negative + [0] + _decades(high), True
    if low == high:
        return [-2, -1, 0, 1, 2], False
    target = (high - low) / 5
    unit = 10 ** math.floor(math.log10(target))
    step = next(mult * unit for mult in (1, 2, 2.5, 5, 10) if mult * unit >= target)
    ticks = range(math.floor(low / step), math.ceil(high / step) + 1)
    return [tick * step for tick in ticks], False


def _plot(points, axis, ticks, logarithmic):
    def position(value):
        if logarithmic and abs(value) > 1:
            return math.copysign(1 + math.log10(abs(value)), value)
        return value

    start, end = position(ticks[0]), position(ticks[-1])

    def fraction(value):
        return (position(value) - start) / (end - start)

    def across(value):
        return f"{78 + 444 * fraction(value):.2f}"

    def up(value):
        return f"{264 - _PLOT_HEIGHT * fraction(value):.2f}"

    lines = []
    for tick in ticks:
        column, row = across(tick), up(tick)
        style = "grid" if tick else "zero"
        label = f"{tick // 1000}k" if abs(tick) >= 1000 else f"{tick:g}"
        lines.append(
            f'<path class="{style}" d="M{column} 12V276 M66 {row}H534"/>'
            f'<text x="{column}" y="294">{label}</text>'
            f'<text class="left" x="58" y="{row}" dy=".35em">{label}</text>'
        )
    marks = []
    for point in points:
        column, row = across(point.predicted), up(point.delta)
        low, high = map(up, point.spread)
        decision = point.record["decision"]
        marks.append(
            f'<g class="point {decision}" transform="translate({column} 0)" '
            f'role="img" aria-label="{decision}, {axis} {_percent(point.delta)}">'
            f'<path d="M-4 {low}h8 M0 {low}V{high} M-4 {high}h8"/>'
            f'<circle cy="{row}" r="5"/></g>'
        )
    return f"""<svg class="plot" viewBox="0 0 548 334" role="group" aria-label="Time changes in percent">
      {''.join(lines)}<path class="diagonal" d="M78 264L522 24"/>
      <text x="300" y="323">Predicted time change (%)</text>
      <text transform="translate(15 144) rotate(-90)">{axis} time change (%)</text>
      {''.join(marks)}
    </svg>"""


def _heatmap(results, reason, preview):
    title = "Shape heatmap · preview" if preview else "Shape heatmap"
    if not results:
        return f'<section class="card"><h3>{title}</h3>{_empty(reason)}</section>'

    combined = defaultdict(list)
    solutions = defaultdict(list)
    heights, widths = set(), set()
    for result in results:
        edit = result.candidate["edit"]
        heights.add(edit["problem"]["m"])
        widths.add(edit["problem"]["n"])
        combined[edit["param"]].append(result)
        solutions[edit["solution_index"], edit["param"]].append(result)
    maps = [_map_template("all", name, rows) for name, rows in sorted(combined.items())]
    maps.extend(_map_template(slot, name, rows) for (slot, name), rows in sorted(solutions.items()))
    wide = len(heights) > 8 or len(widths) > 13
    return f"""<section class="card heatmap{' wide' if wide else ''}">
      <div class="bar"><h3>{title}</h3>
        <label>Solution (file slot) <select class="slot"></select></label>
        <label>Parameter <select class="parameter"></select></label>
      </div>
      <div class="map"></div>
      <p>Cells count edits across K and batch. Colors show the share of each outcome.
         Blank positions have no timings. <span class="hint">Use ← and → to move between cells.</span></p>
      {''.join(maps)}
    </section>"""


def _map_template(slot, name, rows):
    """Keep exact cells available even when the initial view groups large axes."""
    cells = defaultdict(Counter)
    for row in rows:
        shape = row.candidate["edit"]["problem"]
        cells[shape["m"], shape["n"]][row.record["decision"]] += 1
    totals = Counter(row.record["decision"] for row in rows)
    parameter = tunable_parameter(name)
    heights = {height for height, _ in cells}
    widths = {width for _, width in cells}
    toggle = overview = ""
    if len(heights) > 16 or len(widths) > 24:
        bins = defaultdict(Counter)
        for (height, width), counts in cells.items():
            bins[height.bit_length(), width.bit_length()].update(counts)
        toggle = '<label><input type="checkbox" checked> Group sizes by powers of two</label>'
        overview = _matrix(bins, grouped=True)
    return f"""<template data-slot="{_text(slot)}" data-param="{escape(parameter.label)}">
      <div class="legend">{_legend(totals)}{toggle}</div>
      {overview}{_matrix(cells)}</template>"""


def _matrix(cells, *, grouped=False):
    """Only emit occupied cells, not the Cartesian product of the two axes."""

    def label(dimension):
        if grouped and dimension > 1:
            return f"{2 ** (dimension - 1)}–{2**dimension - 1}"
        return dimension

    heights = sorted({height for height, _ in cells})
    widths = sorted({width for _, width in cells})
    positions = {height: index for index, height in enumerate(heights, 2)}
    columns = {width: index for index, width in enumerate(widths, 2)}
    parts = ['<b class="corner">M ↓ N →</b>']
    for height, position in positions.items():
        parts.append(f'<b class="side" style="grid-area:{position}/1">{_text(label(height))}</b>')
    for width, column in columns.items():
        parts.append(f'<b class="top" style="grid-area:1/{column}">{_text(label(width))}</b>')
    for (height, width), counts in sorted(cells.items()):
        position = f"{positions[height]}/{columns[width]}"
        parts.append(_tile(label(height), label(width), position, counts))
    layout = "matrix dense" if len(widths) > 8 else "matrix"
    return f"""<div class="map-scroll {'grouped' if grouped else 'exact'}">
      <div class="{layout}" style="--columns:{len(widths)};--rows:{len(heights)}">
        {''.join(parts)}
      </div></div>"""


def _tile(height, width, position, counts):
    description = " · ".join(f"{label}: {counts[key]}" for key, label in _TIMED.items())
    bars = "".join(
        f'<i class="{key}" style="flex:{counts[key]}"></i>' for key in _TIMED if counts[key]
    )
    total = sum(counts.values())
    label = next(iter(counts)) if total == 1 else "edits"
    return (
        f'<div class="tile" role="img" style="grid-area:{position}" '
        f'aria-label="M {_text(height)} × N {_text(width)} · {description}">'
        f"{bars}<strong>{total:,}<span> {label}</span></strong></div>"
    )


def _tables(results, reason, preview):
    title = "Fixture preview, not a measurement" if preview else "Benchmark results"
    groups = []
    for decision, label in _OUTCOMES.items():
        rows = [row for row in results if row.record["decision"] == decision]
        if rows:
            groups.append(
                f'<details open><summary><span class="{decision}">{label}</span> · {len(rows):,}'
                f"</summary>{_table(rows, label, decision, preview)}</details>"
            )
    body = "".join(groups) or _empty(reason)
    return f'<section class="card results"><h3>{title}</h3>{_timing_guide(results)}{body}</section>'


def _timing_guide(results):
    limits = {
        row.record.get("max_spread_pct") for row in results if row.record["decision"] in _TIMED
    }
    if not limits:
        return ""
    guide = (
        "Baseline and edited times are medians. The percentage below each is the spread "
        "(sample standard deviation of log times × 100)."
    )
    if len(limits) == 1 and None not in limits:
        guide += f" Spread limit: {limits.pop():g}%."
    return f"<p>{guide}</p>"


def _table(rows, label, decision, preview):
    columns = ["File slot"]
    show_relaunches = not preview and any(row.record.get("relaunches") for row in rows)
    if not preview:
        columns.append("Probe index" if decision == "skipped" else "Installed index")
    if show_relaunches:
        columns.append("Relaunches")
    columns.extend(["M", "N", "K", "Batch", "Edit", "Predicted (%)"])
    if decision not in _TIMED:
        columns.append("Skip reason" if decision == "skipped" else "Error detail")
    else:
        columns.extend(
            [
                "Baseline (µs)",
                "Edited (µs)",
                "Preview (%)" if preview else "Measured (%)",
                "Bitwise",
            ]
        )
        if decision == "unresolved":
            columns.append("Reason")
    headings = "".join(f'<th scope="col"><button>{name}</button></th>' for name in columns)
    body = "".join(_table_row(row, show_relaunches) for row in rows)
    return f"""<div class="scroll"><table aria-label="{label}">
      <thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div>"""


def _number(value, text):
    return f'<td data-value="{_text(value) if value is not None else ""}">{text}</td>'


def _timing(record, series):
    median = record[f"{series}_median_us"]
    spread = record["sd_log"][series]
    time = f"{median:,.0f}" if median >= 1000 else f"{median:.4g}"
    return _number(median, f"{time}<small>{spread:.2%}</small>")


def _reason(row):
    reason = row.unresolved_reason
    detail = row.record.get("detail")
    if not detail:
        return f"<td>{reason}</td>"
    return (
        f'<td data-value="{reason}"><details><summary>{reason}</summary>'
        f'<p class="detail">{_text(detail)}</p></details></td>'
    )


def _table_row(row, show_relaunches):
    edit, record = row.candidate["edit"], row.record
    cells = [f"<td>#{_text(edit['solution_index'])}</td>"]
    if record["verifier"] == "bench":
        index = row.installed_index
        cells.append(_number(index, "—" if index is None else f"#{_text(index)}"))
    if show_relaunches:
        cells.append(f'<td>{_text(record.get("relaunches", 0))}</td>')
    cells.extend(f"<td>{_text(edit['problem'][key])}</td>" for key in ("m", "n", "k", "batch"))
    cells.append(f"<td>{escape(_change(edit))}</td>")
    cells.append(_number(row.predicted, _percent(row.predicted)))
    if record["decision"] not in _TIMED:
        cells.append(f'<td class="detail">{_text(record["detail"])}</td>')
    else:
        bitwise = {True: "Pass", False: "Fail", None: "—"}[record.get("bitwise_ok")]
        cells.extend(_timing(record, series) for series in ("baseline", "edited"))
        cells.append(_number(row.delta, _percent(row.delta)))
        cells.append(f"<td>{bitwise}</td>")
        if record["decision"] == "unresolved":
            cells.append(_reason(row))
    return "<tr>" + "".join(cells) + "</tr>"


_STYLE = """
:root {
  color-scheme: light dark;
  --paper: #fff; --bg: #f4f6f6; --ink: #152c32; --muted: #52666e; --line: #dce4e5;
  --accent: #105f5a; --tint: #e8f5f1; --gold: #91610f; --sand: #fdf4dd;
  --win: #00765f; --loss: #bb394b; --error: #88478b;
}
@media screen and (prefers-color-scheme: dark) {
  :root {
    --paper: #182427; --bg: #10191c; --ink: #f0f6f6; --muted: #abbfc5; --line: #34484d;
    --accent: #82dcca; --tint: #203f3e; --gold: #efbf74; --sand: #382e1d;
    --win: #6fdaba; --loss: #ff94a0; --error: #eb9de9;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 14px/1.5 system-ui, sans-serif;
       font-variant-numeric: tabular-nums; }
h1, h2, h3, h4, p, dl, dd { margin: 0; }
h1, h2, code, .detail { overflow-wrap: anywhere; }
h1 { font-size: 29px; letter-spacing: -.04em; line-height: 1.2; }
h2 { font-size: 18px; letter-spacing: -.02em; margin-right: auto; }
h3 { font-size: 17px; letter-spacing: -.015em; }
p, dt, .bar span { color: var(--muted); font-size: 13px; }
button, summary, select { cursor: pointer; color: inherit; font: inherit; }
button { background: transparent; border: 0; padding: 0; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.wrap { width: min(1200px, 94%); margin: auto; }
.bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
header { background: var(--paper); border-bottom: 1px solid var(--line); }
header .bar { height: 64px; gap: 10px; }
header b { font-size: 20px; letter-spacing: -.04em; }
header span { padding-left: 10px; border-left: 1px solid var(--line); }
#print { margin-left: auto; border: 1px solid var(--line); border-radius: 7px; padding: 6px 14px;
         font-size: 13px; color: var(--accent); font-weight: 600; }
#print:hover, tbody tr:hover { background: var(--tint); }
.page-title { margin: 30px 0 8px; justify-content: space-between; }
.guide { margin-bottom: 20px; font-size: 14px; }
article, .analysis { display: grid; gap: 18px; grid-template-columns: minmax(0, 1fr); }
article { margin-bottom: 40px; }
.card { padding: 20px 24px; border-radius: 14px; border: 1px solid var(--line); background: var(--paper); }
.bar .tag, .tag { color: var(--accent); background: var(--tint); padding: 3px 9px;
                  border-radius: 6px; font-size: 12px; font-weight: 600; }
.bar .preview { color: var(--gold); background: var(--sand); }
.overview .bar { padding-bottom: 16px; }
.metrics { display: grid; grid-template-columns: 80px 1fr; align-items: center;
           border-top: 1px solid var(--line); padding: 12px 0; }
.metrics b { font-size: 11px; text-transform: uppercase; letter-spacing: .1em; color: var(--accent); }
.metrics dl { display: grid; grid-template-columns: repeat(7, 1fr); }
.metrics dl div { padding-left: 16px; border-left: 1px solid var(--line); }
.metrics dd { font-size: 23px; line-height: 1.3; font-weight: 600; letter-spacing: -.03em; }
.overlay { background: var(--tint); color: var(--accent); border-radius: 8px;
           margin: 0 0 12px; padding: 10px 16px; font-size: 14px; }
details { border-top: 1px solid var(--line); font-size: 13px; }
summary { padding: 14px 0; font-weight: 600; }
summary .tag { margin-left: 6px; }
details:last-of-type:not([open]) summary { padding-bottom: 0; }
details p { padding-top: 12px; }
.gaps { overflow-wrap: anywhere; padding-bottom: 10px; }
.gaps details { border: 0; color: var(--muted); }
.gaps p, .gaps summary { padding: 6px 0; }
.metadata { display: grid; grid-template-columns: minmax(0, 26%) minmax(0, 1fr); gap: 6px 12px;
            padding-bottom: 12px; overflow-wrap: anywhere; }
.bar h3 { margin-right: auto; }
label { color: var(--muted); font-size: 13px; min-width: 0; }
select { background: var(--paper); border: 1px solid var(--line); border-radius: 7px;
         padding: 6px; color: var(--ink); max-width: 100%; }
.explorer { display: grid; grid-template-columns: minmax(0, 1fr) 31%; align-items: center;
            gap: 18px; margin: 16px 0; }
.drawing { overflow-x: auto; align-self: start; }
.drawing svg { display: block; min-width: 560px; width: 100%; }
.drawing text { text-anchor: middle; fill: var(--ink); font-weight: 600; }
.columns text { fill: var(--muted); font-size: 12px; }
.wire { fill: none; stroke: var(--line); stroke-width: 2; }
.node { fill: var(--bg); stroke: var(--line); }
.node.legal { fill: var(--tint); } .legal + text { fill: var(--accent); }
.node.illegal { fill: var(--sand); } .illegal + text { fill: var(--gold); }
.drawing [role=button] { cursor: pointer; }
.drawing .active :is(.wire, .node) { stroke: var(--accent); }
.drawing .active .illegal { stroke: var(--gold); }
aside { min-height: 160px; border-radius: 9px; padding: 16px; background: var(--bg); overflow-wrap: anywhere; }
aside p:empty { display: none; }
aside p, aside dl { margin-top: 8px; }
aside dl { display: grid; grid-template-columns: auto 1fr; gap: 5px 12px; font-size: 13px; }
.graph details { margin-top: 14px; }
.graph code { display: block; white-space: pre-wrap; }
.notice { padding: 12px 18px; border-radius: 8px; background: var(--sand); color: var(--gold); }
.overview .notice { margin-bottom: 12px; }
.empty { background: var(--bg); padding: 24px; text-align: center; border-radius: 8px; margin-top: 14px; }
.charts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.charts .card { display: flex; flex-direction: column; }
.charts p:not(.empty) { margin-top: auto; }
.heatmap:not(.wide) h3 { width: 100%; }
.map { display: flex; flex-direction: column; flex: 1; margin-bottom: 14px; }
.legend label { margin-left: auto; cursor: pointer; font-weight: 400; }
.legend input { accent-color: var(--accent); vertical-align: middle; }
.map-scroll { display: grid; flex: 1; min-height: 128px; max-height: 300px; overflow: auto;
              background: var(--bg); border-radius: 9px; }
.wide .map-scroll { max-height: 660px; }
.matrix { display: grid; place-content: center; gap: 4px; font-size: 12px; padding: 8px;
          grid-template-columns: max-content repeat(var(--columns), minmax(44px, 180px));
          grid-template-rows: 28px; grid-auto-rows: clamp(26px, 216px / var(--rows), 56px); }
.matrix.dense { grid-template-columns: max-content repeat(var(--columns), minmax(24px, 44px));
                grid-template-rows: max-content; gap: 3px; }
.dense .top { writing-mode: vertical-rl; transform: rotate(180deg); padding: 4px; }
.matrix b { align-content: center; text-align: center; background: var(--bg); position: sticky;
            box-shadow: 0 0 0 3px var(--bg); font-weight: 600; color: var(--muted); z-index: 1; }
.matrix .top, .corner { top: 0; }
.matrix .side, .corner { left: 0; padding-right: 6px; }
.matrix .corner { z-index: 2; grid-area: 1/1; }
.tile { display: flex; cursor: help; position: relative; border-radius: 5px;
        overflow: hidden; container-type: inline-size; }
.tile i { background: color-mix(in srgb, currentColor 18%, var(--paper)); border-bottom: 4px solid; }
.tile strong { display: block; position: absolute; inset: 0 0 4px; align-content: center; text-align: center; }
@container (width < 106px) { .tile strong span { display: none; } }
.tile:hover { outline: 2px solid var(--ink); outline-offset: 1px; }
.legend { display: flex; gap: 16px; flex-wrap: wrap; margin: 14px 0; font-size: 12px; font-weight: 600; }
.legend span::before { content: ''; display: inline-block; background: currentColor;
                       width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; }
.legend .identity::before { width: 17px; height: 3px; border-top: 2px dashed var(--muted);
                            border-radius: 0; background: none; }
.win { color: var(--win); } .loss { color: var(--loss); }
.unresolved { color: var(--gold); } .error { color: var(--error); }
.skipped { color: var(--muted); }
.plot { display: block; width: 100%; max-width: 620px; margin: 0 auto 12px; }
.plot text { fill: var(--muted); font-size: 13px; text-anchor: middle; }
.plot .left { text-anchor: end; }
.grid { stroke: var(--line); } .zero, .diagonal { stroke: var(--muted); stroke-opacity: .55; }
.diagonal { stroke-dasharray: 5 5; stroke-width: 1.5; }
.point { cursor: help; }
.point path { fill: none; stroke: currentColor; stroke-width: 1.5; }
.point circle { fill: currentColor; stroke: var(--paper); stroke-width: 1.5; }
.plot:has(.point:nth-of-type(100)) .point:not(:hover, :focus) { opacity: .65; }
.plot:has(.point:nth-of-type(100)) .point:not(:hover, :focus) circle { r: 3px; stroke-width: .5; }
.point:is(:hover, :focus) circle { stroke: var(--ink); r: 7px; }
#tooltip { position: fixed; pointer-events: none; width: max-content; max-width: min(340px, 96vw);
           background: var(--ink);
           color: var(--paper); padding: 12px 16px; border-radius: 9px; white-space: pre-line;
           font-size: 13px; overflow-wrap: anywhere; z-index: 2; }
.results h3, .results > p:not(.empty) { padding-bottom: 12px; }
.scroll { overflow: auto; max-height: 360px; }
table { width: 100%; border-spacing: 0; text-align: left; }
th, td { border-bottom: 1px solid var(--line); padding: 9px 10px; }
thead th { position: sticky; top: 0; background: var(--bg); color: var(--muted); }
.results table { white-space: nowrap; text-align: right; }
.results th { font-size: 12px; font-weight: 600; }
.results th button { white-space: normal; line-height: 1.3; text-align: inherit; }
.results tr > :is(:first-child, :last-child) { text-align: left; }
.results .detail { white-space: pre-wrap; max-width: 32em; }
.results td.detail { min-width: 16em; }
.results small { display: block; font-size: 12px; color: var(--muted); }
.results td details { border: none; }
.results td summary { padding: 0; color: var(--gold); }
.results td p { padding: 4px 0; }
th button::after { content: '\\a0↕'; } [aria-sort=ascending] button::after { content: '\\a0↑'; }
[aria-sort=descending] button::after { content: '\\a0↓'; }
@media screen and (max-width: 1150px) {
  .metrics dl div { padding-left: 8px; }
  .metrics dt { font-size: 12px; }
  th, td { padding: 8px 5px; }
}
@media screen and (max-width: 900px) {
  .metrics { grid-template-columns: 1fr; gap: 8px; }
  .metrics dl { grid-template-columns: repeat(4, 1fr); row-gap: 10px; }
  .card { padding: 16px; }
}
@media screen and (max-width: 985px) { .explorer, .charts { grid-template-columns: minmax(0, 1fr); } }
@media screen {
  .charts:has(.wide) { grid-template-columns: minmax(0, 1fr); }
  .map:has(:checked) .exact, .map:not(:has(:checked)) .grouped { display: none; }
}
@media screen and (min-width: 986px) {
  .charts:has(.wide) .scatter:has(.plot) {
    display: grid; grid-template-columns: 2fr 3fr; grid-template-rows: 1fr auto 1fr; column-gap: 24px;
  }
  .charts:has(.wide) .scatter:has(.plot) h3 { align-self: end; }
  .charts:has(.wide) .plot { grid-area: 1/2/4; margin: auto; }
  .charts:has(.wide) .scatter p:not(.empty) { margin: 0; }
}
@media print {
  :root { color-scheme: light; print-color-adjust: exact; }
  #print, #tooltip, .hint, .graph > p, .card > details:not([open]):not(:has(.tag)) { display: none; }
  body { background: white; font-size: 10pt; }
  header .bar { height: 44px; }
  .page-title { margin: 12px 0; }
  h1 { font-size: 18pt; }
  h2, h3 { font-size: 12pt; }
  p, label, dt, .bar span { font-size: 9pt; }
  .wrap { width: 100%; }
  article, .analysis { display: block; }
  article + article { break-before: page; }
  .card { padding: 10px; margin: 8px 0; break-inside: avoid; }
  .overview .bar { padding-bottom: 8px; }
  .metrics { grid-template-columns: 50px 1fr; padding: 8px 0; }
  .metrics dl div { padding-left: 6px; }
  .metrics dt { font-size: 8pt; }
  .metrics dd { font-size: 14pt; }
  summary { padding: 6px 0; }
  select { appearance: none; border: none; padding: 0; font-weight: 600; }
  .explorer { grid-template-columns: minmax(0, 1fr); gap: 8px; margin: 6px 0 0; }
  .drawing svg { min-width: 0; }
  aside, aside dl { display: flex; gap: 6px 12px; align-items: baseline; flex-wrap: wrap; }
  aside { min-height: 0; padding: 8px; }
  aside p, aside dl { margin: 0; }
  .charts { display: block; }
  .plot { max-width: 460px; }
  .legend { margin: 6px 0; }
  .legend label, .grouped + .exact { display: none; }
  .map:has(.grouped) .legend::after { content: 'Sizes grouped by powers of two'; margin-left: auto; }
  .map-scroll, .wide .map-scroll, .scroll { overflow: visible; max-height: none; }
  .results { break-inside: auto; }
  .results h3, .results summary, .notice { break-after: avoid; }
  th, td, .results th { padding: 4px 2px; font-size: 8pt; white-space: normal; }
  .results small, .results td summary, .results td p { font-size: 8pt; }
  thead th { position: static; }
  tr { break-inside: avoid; }
  th button::after { display: none; }
}
"""

_SCRIPT = """
"use strict";
document.getElementById("print").onclick = () => window.print();

const collator = new Intl.Collator("en", {numeric: true});
function sortTable(button) {
    const table = button.closest("table");
    const heading = button.closest("th");
    const ascending = heading.getAttribute("aria-sort") !== "ascending";
    table.querySelectorAll("th").forEach(cell => cell.removeAttribute("aria-sort"));
    heading.setAttribute("aria-sort", ascending ? "ascending" : "descending");
    const body = table.tBodies[0];
    const rows = Array.from(body.rows, row => {
        const cell = row.cells[heading.cellIndex];
        return {row, value: cell.dataset.value ?? cell.textContent};
    });
    rows.sort(({value: left}, {value: right}) => {
        if (!left || !right) return Number(!left) - Number(!right);
        const order = Number(left) - Number(right);
        return (ascending ? 1 : -1) * (Number.isNaN(order) ? collator.compare(left, right) : order);
    });
    body.replaceChildren(...rows.map(item => item.row));
}
for (const button of document.querySelectorAll("th button")) {
    button.onclick = () => sortTable(button);
}

const tooltip = document.getElementById("tooltip");
let anchor;
function hideTip() {
    anchor = null;
    tooltip.hidden = true;
}
function showTip(target, message) {
    anchor = target;
    tooltip.textContent = message;
    tooltip.hidden = false;
    positionTip();
}
function positionTip() {
    if (!anchor) return;
    const box = anchor.getBoundingClientRect();
    if (box.bottom < 0 || box.top > innerHeight) return hideTip();
    tooltip.style.left = Math.min(box.right + 12, innerWidth - tooltip.offsetWidth - 8) + "px";
    tooltip.style.top = Math.max(8, Math.min(box.top, innerHeight - tooltip.offsetHeight - 8)) + "px";
}
function bindMarks(chart, selector, tips) {
    const marks = chart.querySelectorAll(selector);
    let current = 0;
    for (const [index, mark] of marks.entries()) {
        if (tips) mark.setAttribute("aria-label", tips[index]);
        mark.tabIndex = index === 0 ? 0 : -1;
        mark.onmouseenter = () => showTip(mark, mark.getAttribute("aria-label"));
        mark.onfocus = () => {
            marks[current].tabIndex = -1;
            current = index;
            mark.tabIndex = 0;
            showTip(mark, mark.getAttribute("aria-label"));
        };
        mark.onblur = mark.onmouseleave = hideTip;
    }
    chart.onkeydown = event => {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
        event.preventDefault();
        const step = event.key === "ArrowLeft" ? -1 : 1;
        marks[(current + step + marks.length) % marks.length].focus();
    };
}
for (const plot of document.querySelectorAll(".scatter")) {
    const data = plot.querySelector("script");
    if (data) bindMarks(plot, ".point", JSON.parse(data.textContent));
}
window.addEventListener("scroll", positionTip, true);
window.addEventListener("keydown", event => { if (event.key === "Escape") hideTip(); });

for (const chart of document.querySelectorAll(".heatmap")) {
    const slot = chart.querySelector(".slot");
    const parameter = chart.querySelector(".parameter");
    const map = chart.querySelector(".map");
    const groups = new Map();
    for (const template of chart.querySelectorAll("template")) {
        const index = template.dataset.slot;
        if (!groups.has(index)) {
            slot.add(new Option(index === "all" ? "All solutions" : "#" + index, index));
            groups.set(index, []);
        }
        groups.get(index).push(template);
    }
    slot.onchange = () => {
        const maps = groups.get(slot.value);
        const previous = parameter.value;
        parameter.replaceChildren(...maps.map(item => {
            const name = item.dataset.param;
            return new Option(name, name, false, name === previous);
        }));
        parameter.onchange = () => {
            const template = maps[parameter.selectedIndex];
            map.replaceChildren(template.content.cloneNode(true));
            for (const matrix of map.querySelectorAll(".matrix")) {
                bindMarks(matrix, ".tile");
            }
        };
        parameter.onchange();
    };
    slot.onchange();
}

function inspect(graph, edit) {
    const panel = graph.querySelector("aside");
    panel.querySelector("h4").textContent = edit.title;
    panel.querySelector("p").textContent = edit.reasons.length ? "Rejected: " + edit.reasons.join(" · ") : "";
    const list = panel.querySelector("dl");
    list.replaceChildren();
    for (const [label, value] of edit.fields) {
        const key = document.createElement("dt");
        key.textContent = label;
        const detail = document.createElement("dd");
        detail.textContent = value;
        list.append(key, detail);
    }
}

function selectProblem(graph, row) {
    const layout = graph.querySelectorAll("template")[row.diagram];
    const drawing = graph.querySelector(".drawing");
    drawing.replaceChildren(layout.content.cloneNode(true));
    const paths = drawing.querySelectorAll("[role=button]");
    let selected = 0;
    function highlight(index) {
        paths.forEach((path, position) => {
            path.classList.toggle("active", position === index);
            path.setAttribute("aria-pressed", position === selected);
        });
        inspect(graph, row.edits[index]);
    }
    paths.forEach((path, index) => {
        path.onmouseenter = path.onfocus = () => highlight(index);
        path.onmouseleave = path.onblur = () => highlight(selected);
        path.onclick = () => {
            selected = index;
            highlight(selected);
        };
        path.onkeydown = event => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                path.onclick();
            }
        };
    });
    highlight(selected);
}

for (const graph of document.querySelectorAll(".graph")) {
    const solutions = JSON.parse(graph.querySelector(".graph-data").textContent);
    const solution = graph.querySelector(".solution");
    const problem = graph.querySelector(".problem");
    for (const item of solutions) solution.add(new Option("#" + item.index));
    solution.onchange = () => {
        const item = solutions[solution.selectedIndex];
        graph.querySelector("code").textContent = `Solution: ${item.name}\\nKernel: ${item.kernel}`;
        problem.replaceChildren(...item.rows.map(row => new Option(row.name)));
        problem.onchange = () => selectProblem(graph, item.rows[problem.selectedIndex]);
        problem.onchange();
    };
    solution.onchange();
}
"""
