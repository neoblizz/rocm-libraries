#!/usr/bin/env python3
"""Usage: python3 -B tools/graph_viz/check_browser.py graph.html [--chromium PATH]"""

import argparse
import csv
import json
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

from generate import GRAPH_DIR, require


def read(name):
    return json.loads((GRAPH_DIR / name).read_text(encoding="utf-8"))


def check_map(page, source):
    page.select_option("#source", source)
    page.click("#all")
    graph = read(
        "graph-v2.json" if source == "core" else "edits/codex-graph-recovery.json"
    )
    nodes = {node["id"] for node in graph["nodes"]}
    edges = {edge["id"] for edge in graph["edges"]}
    if source == "core":
        base = read("param-graph.json")
        nodes.update(base["nodes"])
        edges.update(
            edge.get("id", f"v1:{edge['kind']}:{edge['src']}->{edge['dst']}")
            for edge in base["edges"]
        )
    for field, expected in (("node", nodes), ("edge", edges)):
        actual = page.locator(f"#network [data-{field}-id]").evaluate_all(
            """(items, field) => items.map(item => {
              const box = item.getBoundingClientRect();
              if (!box.width || !box.height || !Number(getComputedStyle(item).opacity)) return null;
              return item.getAttribute('data-' + field + '-id');
            })""",
            field,
        )
        require(
            set(actual) == expected and len(actual) == len(expected),
            f"missing or duplicate {source} {field}",
        )
    print(f"{source} SVG: {len(nodes)} nodes, {len(edges)} edges")
    page.click("#focus")


def check_patterns(page, source):
    page.click('[data-mode="patterns"]')
    select = page.locator("#pattern")
    options = select.locator("option").evaluate_all(
        "items => items.map(item => item.value)"
    )
    if source == "core":
        records = [read(path) for path in (GRAPH_DIR / "patterns").glob("*.json")]
    else:
        records = read("edits/codex-graph-recovery.json")["patterns"]
    require({item["id"] for item in records} == set(options), "incomplete pattern list")
    for record in records:
        key = record["id"]
        select.select_option(key)
        text = page.locator("#inspector").text_content()
        require(key in text and "Pattern record" in text, f"could not inspect {key}")
        visible = page.locator("#inspector").inner_text()
        if "qualification" in record:
            panel = record["qualification"]
            expected_text = [panel["result"], panel["source_commit"], *panel["sources"],
                             *record["limits"], *record["handoff"]["note"], *record["handoff"]["commits"]]
            if "verification" in record:
                expected_text.extend(record["verification"].values())
            if record.get("unpriced"):
                expected_text.append("Abstain · unpriced pattern")
                require("Replay matching trigger" not in visible, f"offered unpriced pattern: {key}")
            require(all(value in visible for value in expected_text)
                    and "No measured recovery recorded" not in visible, f"missing qualification: {key}")
            page.get_by_text("Measurements and controls", exact=True).click()
            require(json.loads(page.locator("#inspector details[open] pre").inner_text())
                    == panel["measurements"], f"wrong measurements: {key}")
        if "native_pattern" in record:
            target = record["native_pattern"]
            page.get_by_role("button", name=f"Open {target} →", exact=True).click()
            require(select.input_value() == target, f"wrong native adapter: {key}")
            select.select_option(key)
        expected = set(record.get("edge_ids", []))
        for role in ("trigger", "compensation"):
            if isinstance(record.get(role), dict):
                expected.update(record[role].get("edge_ids", []))
        links = page.locator("#links")
        require(links.is_visible() == bool(expected), f"wrong link mode: {key}")
        if not expected:
            continue
        actual = set()
        while True:
            visible = page.locator("#drawing [data-edge-id]").evaluate_all(
                "items => items.map(item => item.dataset.edgeId)"
            )
            require(visible and not actual.intersection(visible), f"stale page: {key}")
            actual.update(visible)
            next_page = page.locator('[aria-label="Next connections"]')
            if not next_page.count() or next_page.is_disabled():
                break
            next_page.click()
        require(actual == expected, f"wrong pattern links: {key}")
    if source == "core":
        select.select_option("graph-core-uso1-strip")
        require(page.locator("#drawing .edge").count() == 3, "missing strip links")
        page.locator("#drawing .edge text").first.click()
        page.get_by_role("button", name="← Back to pattern").click()
        page.click("#links")
        require(
            page.locator("#inspector h3", has_text="Measured recovery").is_visible(),
            "lost recovery",
        )
    print(f"{source} patterns: {len(options)}")
    page.click('[data-mode="explore"]')
    require(page.is_hidden("#links"), "pattern mode leaked into explore")
    require(page.get_attribute("#focus", "aria-pressed") == "true", "lost focus mode")


def search(page, query):
    page.fill("#search", query)
    page.press("#search", "Enter")


def check_controls(page):
    search(page, "StaggerU")
    edge = page.locator('[data-edge-id="perf:StaggerU->K_START_SPREAD"] text')
    edge.hover()
    tip = page.locator("#tooltip").inner_text()
    require(
        all(
            word in tip
            for word in ("Confidence", "Magnitude: +", "Provenance", "Regime")
        ),
        "missing tooltip evidence",
    )
    edge.click()
    require(
        "perf:StaggerU->K_START_SPREAD" in page.locator("#inspector").inner_text(),
        "edge not selected",
    )
    page.click('[data-family="perf"]')
    require(
        page.locator('[data-type="perf"]').count() == 0,
        "performance edges not filtered",
    )
    page.click('[data-family="perf"]')
    page.click('[data-mode="edit"]')
    require(
        page.input_value("#action") == "remove_node(StaggerU)", "wrong default edit"
    )
    require(
        page.locator('[data-type="constraint"][data-impact="possible"]').count(),
        "constraint reach not shown",
    )
    require(
        page.locator('[data-type="derivation"][data-impact="possible"]').count(),
        "derivation reach not shown",
    )
    require(
        page.locator('[data-type="substitution"][data-impact="possible"]').count(),
        "ranked compensations not highlighted",
    )
    for jump, title in (
        ("Recovery", "Compensating changes"),
        ("Accuracy", "Held-out accuracy"),
        ("Closure", "Forced closure"),
    ):
        page.get_by_role("button", name=jump, exact=True).click()
        heading = page.locator("#inspector h3", has_text=title)
        require(
            heading.evaluate("""item => {
                  const box = item.parentElement.getBoundingClientRect();
                  const label = item.getBoundingClientRect();
                  return label.top >= box.top - 1 && label.bottom <= box.bottom;
                }"""),
            f"missed section: {title}",
        )
    page.select_option("#operation", "rewire_edge")
    page.select_option("#action", "rewire_edge(StaggerUMapping,wg1)")
    page.select_option("#operation", "add_node")
    page.select_option("#action", "add_node(USO,mode=2)")
    require(
        page.locator(
            '[data-edge-id="clamp:USO2->StaggerUMapping"][data-impact="forced"]'
        ).count()
        == 1,
        "USO clamp not highlighted",
    )
    page.click("#filter-toggle")
    page.select_option("#filter-arch", "gfx942")
    page.select_option("#action", "add_node(WorkQueueStealing)")
    require(
        page.locator("#cell option").evaluate_all(
            "options => options.every(item => item.text.startsWith('gfx942'))"
        ),
        "wrong arch in filtered case list",
    )
    page.select_option("#filter-depth", "8192")
    page.select_option("#filter-arch", "gfx1201")
    page.select_option("#filter-dtype", "f64")
    require(
        "No matching cases" in page.locator("#inspector").inner_text(),
        "stale price on empty regime",
    )
    page.select_option("#source", "codex")
    page.click('[data-mode="patterns"]')
    page.click('[data-mode="edit"]')
    require(
        page.is_hidden("#links")
        and not page.locator(".metric").count()
        and page.locator('[data-node-id="StaggerU"]').count(),
        "stale graph or price after switching to an empty regime",
    )
    page.click("#filters button")
    page.select_option("#operation", "remove_node")
    page.select_option("#action", "remove_node(StreamK)")
    require(
        page.locator(".metric strong").first.inner_text() == "Abstain",
        "refusal displayed as a price",
    )
    with (GRAPH_DIR / "measurements.csv").open(encoding="utf-8", newline="") as stream:
        kring = next(
            row for row in csv.DictReader(stream) if row["case"] == "codegen_kring"
        )
    search(page, kring["mid"])
    require(
        page.locator(".metric strong").first.inner_text() == "Abstain",
        "partial KRing price shown as parity",
    )
    search(page, "mdb59259d62")
    text = page.locator("#inspector").inner_text()
    require(
        "Predicted vs Q" in text and "incumbent A" in text,
        "queue and historical anchors conflated",
    )
    search(page, "m114750c2de")
    require(
        "No matched score" in page.locator("#inspector").inner_text(),
        "grid mismatch given a score",
    )
    page.set_viewport_size({"width": 390, "height": 820})
    require(
        page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
        "page overflows on mobile",
    )
    print(
        "Search, hover, filters, edit/rewire, closure, anchors, abstentions and mobile width: OK"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument(
        "--chromium", default=shutil.which("chromium") or shutil.which("google-chrome")
    )
    args = parser.parse_args()
    source = args.html.resolve(strict=True).as_uri()
    errors, requests = [], []

    def intercept(route):
        if route.request.url == source and route.request.resource_type == "document":
            route.continue_()
        else:
            requests.append(route.request.resource_type)
            route.abort()

    with sync_playwright() as api:
        browser = api.chromium.launch(
            executable_path=args.chromium,
            headless=True,
            args=["--disable-gpu", "--disable-background-networking"],
        )
        context = browser.new_context(
            offline=True,
            service_workers="block",
            viewport={"width": 1440, "height": 920},
        )
        context.route("**/*", intercept)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(error.name))
        page.on(
            "console",
            lambda entry: errors.append(entry.type) if entry.type == "error" else None,
        )
        page.set_default_timeout(8000)
        page.goto(source)
        for graph in ("codex", "core"):
            check_map(page, graph)
            check_patterns(page, graph)
        check_controls(page)
        browser.close()
    require(
        not errors and not requests,
        f"page errors={errors}, unexpected resource types={requests}",
    )
    print("No browser errors or requests outside the local document")


if __name__ == "__main__":
    main()
