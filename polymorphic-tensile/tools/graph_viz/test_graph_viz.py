#!/usr/bin/env python3
"""Usage: python3 -B tools/graph_viz/test_graph_viz.py [-v]  (standard library, CPU only)."""

import base64
import csv
import hashlib
import io
from html import unescape
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

import generate
import p3_record
from replay import P3, core, row_cell, topology_sha256, without

ROOT = generate.GRAPH_DIR
RATING = generate.RATING
QUEUE = set(core.MECH_EDGES["QUEUE"])
KRING = "perf:KRing->SCALAR_LOOP_OVERHEAD"
SPLIT = "add_node(SummationSplit,g=2,GSUC=0,GA=2)"
# The M2 split witness (codex-review-4 R32): m2-f16-2048x128x11008 as tools/graph_mag2_fill.py
# graph_cell builds it from data/graph_mag2_m2_{set,probe}_gfx1201.csv, priced at the frozen
# graph/graph-mag2-p3-constants.json p3_constants. USO=1 with g=2 against the shipped kernel
# moves GRID_FILL by -ln 2; an overlay without perf:GRID_FILL->TIME cuts that term.
M2_KEY = "m2-f16-2048x128x11008"
M2_CELL = {
    "arch": "gfx1201", "dtype": "f16", "transA": "T", "transB": "N", "layoutA": "natural",
    "M": 2048, "N": 128, "K": 11008, "batch": 1, "MT0": 256, "MT1": 256, "DU": 32, "SU": 32,
    "shift": 2, "mapping": 0, "WGM": 8, "bpe_d": 2, "PGR": 2, "resident_wg": 32, "wg_waves": 16,
}  # fmt: skip
M2_EDIT = "add_node(USO,mode=1);" + SPLIT


def downgrade(graph):
    """The schema-1 twin of a schema-2 param graph: the same edges without id and rating."""
    old = json.loads(json.dumps(graph))
    old["schema"] = 1
    for edge in old["edges"]:
        for field in RATING:
            edge.pop(field, None)
    return old


def strip_metadata(payload):
    """A payload without the fields a metadata-only update may change, keys in one order."""
    data = json.loads(json.dumps(payload, sort_keys=True))
    for edge in data["base"]["edges"]:
        edge.pop("confidence", None)
        edge.pop("confidence_basis", None)
    data["base"].pop("schema")
    data["graph"]["overlay_of"].pop("sha256_16")
    for name in ("param-graph.json", "graph-v2.json", P3):
        data["sha256"].pop(name)
    return data


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def live_graph():
    return core.Graph(ROOT / "graph-v2.json", ROOT / "param-graph.json")


def price(cell, edit, graph, constants=None):
    constants = constants or core.load_constants(ROOT / "constants-v2.json")
    return core.predict(
        dict(cell),
        core.parse_edit(edit),
        k=constants,
        base_us=cell.get("base_us"),
        graph=graph,
    )


def m2_constants():
    prior = {name: item["value"] for name, item in core.PRIOR_CONSTANTS.items()}
    return prior | read("graph-mag2-p3-constants.json")["p3_constants"]


def term_sum(result):
    return math.fsum(term["dlog"] for term in result["structured"]["priced_terms"])


def as_json(value):
    return json.loads(json.dumps(value, allow_nan=False))


class Document(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.sources = []
        self.scripts = {}
        self.script = None
        self.policy = ""
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "script":
            self.script = attrs.get("id", "viewer")
            if self.script in self.scripts:
                raise ValueError("duplicate script")
            self.scripts[self.script] = ""
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]
        if (
            tag in ("base", "iframe", "object", "embed")
            or attrs.get("http-equiv", "").lower() == "refresh"
        ):
            self.sources.append(tag)
        for name, value in attributes:
            if name.startswith("on") or name in (
                "src",
                "href",
                "srcset",
                "action",
                "formaction",
                "ping",
                "poster",
                "xlink:href",
            ):
                self.sources.append((name, value))

    def handle_data(self, text):
        if self.script is not None:
            self.scripts[self.script] += text

    def handle_endtag(self, tag):
        if tag == "script":
            self.script = None


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = generate.render(generate.build_payload())
        cls.document = Document(cls.page)
        cls.payload = json.loads(cls.document.scripts["graph-data"])

    def test_schema_and_provenance_round_trip(self):
        payload = self.payload
        self.assertEqual(payload["graph"], read("graph-v2.json"))
        self.assertEqual(payload["graph"]["schema"], core.SCHEMA_V2)
        base = read("param-graph.json")
        self.assertIn(base["schema"], generate.PARAM_GRAPH)
        for edge in base["edges"]:
            derived = f"v1:{edge['kind']}:{edge['src']}->{edge['dst']}"
            if base["schema"] == 1:
                edge["id"] = derived
            self.assertEqual(edge["id"], derived)
            if base["schema"] == 2:
                self.assertIn(edge["confidence"], generate.CONFIDENCE)
        self.assertEqual(payload["base"], base)
        codex = read("edits/codex-graph-recovery.json")
        codex["evidence"]["join"] = codex["evidence"]["join"].replace(
            "raw file:lines", "raw paths and line numbers"
        )
        self.assertEqual(payload["codex"], codex)
        self.assertEqual(
            payload["patterns"],
            [read(path) for path in sorted((ROOT / "patterns").glob("*.json"))],
        )
        for name, digest in payload["sha256"].items():
            self.assertEqual(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest, name
            )
        self.assertEqual(
            payload["evaluator"],
            hashlib.sha256(Path(core.__file__).read_bytes()).hexdigest(),
        )

    def test_graph_ids_and_crosswalk(self):
        payload = self.payload
        overlay = payload["graph"]
        base = payload["base"]
        nodes = set(base["nodes"]) | {node["id"] for node in overlay["nodes"]}
        edges = [edge["id"] for edge in base["edges"] + overlay["edges"]]
        self.assertEqual(nodes, set(core.Graph().nodes))
        self.assertEqual(len(edges), len(set(edges)))
        for edge in overlay["edges"]:
            self.assertIn(edge["source"], nodes)
            self.assertIn(edge["target"], nodes)
        for ids in payload["crosswalk"]["nodes"].values():
            self.assertTrue(set(ids) <= nodes)
        self.assertTrue(set(payload["crosswalk"]["edges"].values()) <= set(edges))
        self.assertEqual(payload["crosswalk"]["nodes"]["Latency"], ["TIME"])
        self.assertNotIn("Grid", payload["crosswalk"]["nodes"])

    def test_replay_every_control_edit_and_proposal(self):
        graph, constants = core.Graph(), core.load_constants()
        self.assertEqual(self.payload["constants"], constants)
        with (ROOT / "measurements.csv").open(encoding="utf-8", newline="") as stream:
            ledger = {row["mid"]: row for row in csv.DictReader(stream)}
        actions, patterns, remaining = set(), set(), set(ledger)
        for item in self.payload["cases"]:
            row = item["row"]
            mid = row["mid"]
            if "control_mid" in row:
                control = ledger[row["control_mid"]]
                for key in ("meas_pct", "meas_min_pct", "n", "coverage", "noise_pct"):
                    self.assertEqual(row[key], "", key)
            else:
                remaining.remove(mid)
                control = ledger[mid]
                self.assertEqual(control, row)
            base, trace, refused = core.apply_edit(
                row_cell(control), core.parse_edit(control["base_edit"]), graph
            )
            expected = core.predict(
                base, core.parse_edit(row["edit"]), k=constants, graph=graph
            )
            self.assertEqual(
                as_json([base, trace, refused]),
                [item["base"], item["base_closure"], item["base_refusals"]],
                mid,
            )
            self.assertEqual(as_json(expected), item["prediction"], mid)
            self.assertEqual(core.regime(base)["occupancy"], item["occupancy"])
            actions.add(row["edit"])
            if not item["abstain"] and not item["flags"]:
                self.assertTrue(item["menus"], mid)
            for axis, menu in item["menus"].items():
                options = dict(graph=graph, k=constants, requirement=axis)
                price = core.compensate(base, row["edit"], **options)
                self.assertEqual(price["trigger_pred_pct"], expected["delta_pct"], mid)
                for section in ("ranked", "excluded"):
                    for entry in price[section]:
                        entry.pop("paths", None)
                    self.assertEqual(menu[section], as_json(price[section]), mid)
                offers = core.pattern_lookup(base, row["edit"], **options)
                for offer in offers:
                    for key in ("costs", "path", "measured"):
                        offer.pop(key, None)
                    if offer["proposable"]:
                        patterns.add(offer["pattern"])
                self.assertEqual(menu["patterns"], as_json(offers), mid)
        self.assertFalse(remaining)
        self.assertIn("graph-core-uso1-col-rewire", patterns)
        for edit in (
            "remove_node(StaggerU)",
            "add_node(USO,mode=2)",
            "rewire_edge(StaggerUMapping,wg0)",
            "add_node(WorkQueueStealing)",
        ):
            self.assertIn(edit, actions)
        for impact in self.payload["impacts"].values():
            self.assertEqual(impact["reach"], sorted(graph.reach(impact["roots"])))

    def test_live_term_cut_reprices_without_rewriting_history(self):
        graph = read("graph-v2.json")
        term = "REDUCTION_TRAFFIC"
        target = f"perf:{term}->TIME"
        graph["edges"] = [edge for edge in graph["edges"] if edge["id"] != target]
        graph["counts"]["edge:perf"] -= 1
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory)
            for name in {Path(key).parts[0] for key in self.payload["sha256"]}:
                if name != "graph-v2.json":
                    (snapshot / name).symlink_to(ROOT / name)
            (snapshot / "graph-v2.json").write_text(json.dumps(graph), encoding="utf-8")
            cut = generate.build_payload(snapshot)
        self.assertEqual(cut["held"], self.payload["held"])
        self.assertEqual(cut["folds"], self.payload["folds"])
        changed = 0
        for before, after in zip(self.payload["cases"], cut["cases"], strict=True):
            self.assertEqual(before["row"], after["row"])
            if before["prediction"]["delta_pct"] != after["prediction"]["delta_pct"]:
                self.assertIn(term, after["prediction"]["cut_terms"])
                changed += 1
        self.assertGreater(changed, 0)

    def test_historical_identity_and_abstentions(self):
        held = self.payload["held"]
        with (ROOT / "eval/predictions.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            for row in csv.DictReader(stream):
                if row["usable"] != "1":
                    continue
                forecast = held[row["mid"]]
                for arm in ("anchored", "structure"):
                    self.assertEqual(forecast[arm], float(row[f"loco_{arm}_pct"]))
        cases = {item["row"]["mid"]: item for item in self.payload["cases"]}
        for item in cases.values():
            if (
                item["row"]["case"] == "codegen_kring"
                or item["prediction"]["delta_pct"] is None
            ):
                self.assertTrue(item["abstain"])
                self.assertFalse(item["menus"])
            if item["row"]["case"] == "kernel_substitution":
                self.assertFalse(item["menus"])
        self.assertIsNone(cases["example:remove-streamk"]["prediction"]["delta_pct"])
        self.assertNotEqual(
            cases["mdb59259d62"]["prediction"]["delta_pct"],
            held["mdb59259d62"]["anchored"],
        )
        for entry in held.values():
            if not entry["matched"]:
                self.assertNotEqual(entry["launched_grid"], entry["priced_grid"])
                self.assertNotIn("anchored_error_pp", entry)

    def test_partial_prices_are_flagged_and_abstain(self):
        edges = {edge["id"] for edge in self.payload["graph"]["edges"]}
        partial = 0
        for item in self.payload["cases"]:
            structured = item["prediction"]["structured"]
            mid = item["row"]["mid"]
            self.assertEqual(structured["schema"], core.PREDICT_SCHEMA, mid)
            self.assertTrue(set(structured["mechanism_edge_ids"]) <= edges, mid)
            text = any("unpriced" in path for path, _ in item["prediction"]["paths"])
            self.assertEqual(bool(structured["unpriced_nodes"]), text, mid)
            if structured["partial"]:
                partial += 1
                self.assertTrue(item["abstain"], mid)
                self.assertFalse(item["menus"], mid)
            if structured["unpriced_nodes"]:
                self.assertEqual(
                    item["abstain"],
                    "Unpriced path · the partial model sum is not an end-to-end price",
                    mid,
                )
                self.assertEqual(
                    [node["node"] for node in structured["unpriced_nodes"]],
                    ["SCALAR_LOOP_OVERHEAD"],
                )
            if item["row"]["case"] == "codegen_kring":
                self.assertTrue(structured["partial"], mid)
        self.assertGreater(partial, 0)
        kring = core.predict(
            self.payload["cases"][0]["base"], core.parse_edit("add_node(KRing)")
        )["structured"]
        self.assertTrue(kring["partial"])
        self.assertIn("perf:KRing->SCALAR_LOOP_OVERHEAD", kring["mechanism_edge_ids"])

    def test_checked_in_overlay_is_current(self):
        """graph/graph-v2.json is what tools/graph_core.py builds today: a stale overlay
        silently cuts a newer TIME term (codex-review-4 R30, R32)."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "graph-v2.json"
            core.build_graph(str(path))
            self.assertEqual(
                path.read_bytes(),
                (ROOT / "graph-v2.json").read_bytes(),
                "graph/graph-v2.json is stale: run tools/graph_viz/rebuild.sh",
            )

    def test_grid_fill_witness(self):
        """A nonzero GRID_FILL term through the checked-in overlay equals the compiled price;
        the same overlay without perf:GRID_FILL->TIME prices what the stale overlay did.
        """
        constants, overlay = m2_constants(), read("graph-v2.json")
        live = price(M2_CELL, M2_EDIT, live_graph(), constants)
        compiled = price(M2_CELL, M2_EDIT, None, constants)
        self.assertEqual(live["delta_pct"], compiled["delta_pct"])
        self.assertAlmostEqual(live["delta_pct"], -47.789463, places=5)
        self.assertEqual(live["cut_terms"], [])
        fill = [
            term
            for term in live["structured"]["priced_terms"]
            if term["mechanism"] == "GRID_FILL"
        ]
        self.assertEqual(len(fill), 1)
        self.assertAlmostEqual(fill[0]["dlog"], -math.log(2), places=9)
        self.assertIn("perf:GRID_FILL->TIME", live["structured"]["mechanism_edge_ids"])
        stale = dict(
            overlay,
            edges=[
                edge
                for edge in overlay["edges"]
                if edge["id"] != "perf:GRID_FILL->TIME"
            ],
        )
        cut = price(M2_CELL, M2_EDIT, stale, constants)
        self.assertEqual(cut["cut_terms"], ["GRID_FILL"])
        self.assertAlmostEqual(cut["delta_pct"], 4.421074, places=5)
        self.assertNotIn(
            "perf:GRID_FILL->TIME", cut["structured"]["mechanism_edge_ids"]
        )
        self.assertIn("perf:GRID_FILL->TIME", cut["structured"]["cut_edge_ids"])

    def test_grid_fill_witness_is_the_m2_cell(self):
        data = ROOT.parent / "data"
        tables = [
            data / f"graph_mag2_m2_{kind}_gfx1201.csv" for kind in ("set", "probe")
        ]
        try:
            import graph_mag2_fill
        except ImportError:
            graph_mag2_fill = None
        if graph_mag2_fill is None or not all(path.is_file() for path in tables):
            self.skipTest("the M2 tables are not in this snapshot")
        rows = []
        for path in tables:
            with path.open(encoding="utf-8", newline="") as stream:
                rows.append(
                    next(
                        row
                        for row in csv.DictReader(stream)
                        if row["cell_id"] == M2_KEY
                    )
                )
        self.assertEqual(graph_mag2_fill.graph_cell(*rows), M2_CELL)

    def test_unpriced_feature_both_directions(self):
        """KRing is reached without a price whether an edit switches it on or off, alone or
        with priced changes (R32); a pure unknown is told apart from a numerical zero.
        """
        graph = live_graph()
        cases = {item["row"]["mid"]: item for item in self.payload["cases"]}
        base = cases["m18d5e5c734"]["base"]
        on = price(base, "add_node(KRing)", graph)
        ring = on["edited"]
        self.assertTrue(ring["kring"])
        results = {
            "on": on,
            "off": price(ring, "remove_node(KRing)", graph),
            "off with USO removal": price(
                ring, "remove_node(KRing);remove_node(USO)", graph
            ),
            "off with a split": price(ring, "remove_node(KRing);" + SPLIT, graph),
            "on with a split": price(base, "add_node(KRing);" + SPLIT, graph),
        }
        for label, result in results.items():
            record = result["structured"]
            with self.subTest(edit=label):
                self.assertEqual(
                    [node["node"] for node in record["unpriced_nodes"]],
                    ["SCALAR_LOOP_OVERHEAD"],
                )
                self.assertIn(KRING, record["mechanism_edge_ids"])
                self.assertTrue(record["partial"])
                op = "add_node" if label.startswith("on") else "remove_node"
                self.assertIn(
                    (f"{op}(KRing) -> SCALAR_LOOP_OVERHEAD -> TIME (unpriced: 0)", 0.0),
                    result["paths"],
                )
                self.assertAlmostEqual(term_sum(result), result["dlog"], places=12)
        for label in ("on", "off", "off with USO removal"):
            record = results[label]["structured"]
            self.assertTrue(record["unpriced"], label)
            self.assertEqual(record["priced_terms"], [], label)
            self.assertEqual(results[label]["delta_pct"], 0.0, label)
        zero = price(ring, "remove_node(USO)", graph)
        self.assertEqual(zero["delta_pct"], 0.0)
        self.assertFalse(
            zero["structured"]["partial"] or zero["structured"]["unpriced"]
        )
        for label, cell in (("off with a split", ring), ("on with a split", base)):
            alone = price(cell, SPLIT, graph)
            record = results[label]["structured"]
            self.assertFalse(record["unpriced"], label)
            self.assertFalse(alone["structured"]["partial"], label)
            self.assertNotEqual(alone["delta_pct"], 0.0, label)
            self.assertEqual(results[label]["delta_pct"], alone["delta_pct"], label)
            self.assertEqual(
                record["priced_terms"], alone["structured"]["priced_terms"], label
            )

    def test_stealing_toggles_name_the_queue_edges(self):
        """Every priced edit that switches stealing on or off names the QUEUE edges, with zero
        dlog (R32, R44); structural queue cycles compose; a cut edge is not linked (R45).
        """
        toggles = 0
        for item in self.payload["cases"]:
            result = item["prediction"]
            if result["dlog"] is None or bool(item["base"].get("WQS")) == bool(
                result["edited"].get("WQS")
            ):
                continue
            toggles += 1
            record = result["structured"]
            self.assertLessEqual(QUEUE, set(record["mechanism_edge_ids"]))
            queue = [
                t["dlog"] for t in record["priced_terms"] if t["mechanism"] == "QUEUE"
            ]
            self.assertEqual(queue, [0.0], item["row"]["mid"])
            self.assertAlmostEqual(term_sum(result), result["dlog"], places=12)
        self.assertEqual(toggles, 54)
        graph, overlay = live_graph(), read("graph-v2.json")
        cut = dict(
            overlay,
            edges=[e for e in overlay["edges"] if e["id"] != "perf:QUEUE_ATOMIC->TIME"],
        )
        rows = [
            item["row"]
            for item in self.payload["cases"]
            if item["row"]["edit_id"] in ("ws_SQ", "p3_SQ")
        ]
        self.assertEqual(len(rows), 27)
        for row in rows:
            original = {k: v for k, v in row_cell(row).items() if k != "base_us"}
            first = price(original, row["base_edit"], graph)
            forward = price(first["edited"], row["edit"], graph)
            reverse = price(forward["edited"], "remove_node(WorkQueueStealing)", graph)
            direct = price(original, row["base_edit"] + ";" + row["edit"], graph)
            with self.subTest(mid=row["mid"]):
                for result in (forward, reverse, direct):
                    self.assertLessEqual(
                        QUEUE, set(result["structured"]["mechanism_edge_ids"])
                    )
                    self.assertFalse(result["structured"]["partial"])
                self.assertEqual(
                    core._sk_key(reverse["edited"]), core._sk_key(first["edited"])
                )
                self.assertLess(abs(forward["dlog"] + reverse["dlog"]), 1e-11)
                self.assertLess(
                    abs(first["dlog"] + forward["dlog"] - direct["dlog"]), 1e-11
                )
                step = price(first["edited"], row["edit"], cut)
                self.assertIn("QUEUE_ATOMIC", step["cut_terms"])
                self.assertAlmostEqual(step["dlog"], 0.0, places=12)
                for result in (
                    step,
                    price(original, row["base_edit"] + ";" + row["edit"], cut),
                ):
                    record = result["structured"]
                    self.assertNotIn(
                        "perf:QUEUE_ATOMIC->TIME", record["mechanism_edge_ids"]
                    )
                    self.assertIn("perf:QUEUE_ATOMIC->TIME", record["cut_edge_ids"])
                    self.assertIn("QUEUE_ATOMIC", record["cut_terms"])
        on = forward["edited"]
        anchored = dict(on, base_us=float(rows[0]["base_us"] or 1.0))
        refused = price(anchored, "remove_node(StreamK)", graph)
        self.assertIsNone(refused["dlog"])
        self.assertEqual(refused["structured"]["priced_terms"], [])
        self.assertTrue(refused["structured"]["unpriced"])

    def test_metadata_only_update_changes_no_price(self):
        """Old inputs (schema-1 param graph, keyless P3 record) and new ones replay alike."""
        base = read("param-graph.json")
        self.assertEqual(base["schema"], 2)
        old_base = json.dumps(downgrade(base), indent=1, sort_keys=True).encode()
        overlay = read("graph-v2.json")
        overlay["overlay_of"]["sha256_16"] = hashlib.sha256(old_base).hexdigest()[:16]
        record = (ROOT / P3).read_bytes()
        old_record = p3_record.frozen_bytes(record)
        self.assertNotEqual(old_record, record)
        manifest = generate.EVIDENCE.read_text(encoding="utf-8").replace(
            hashlib.sha256(record).hexdigest(), hashlib.sha256(old_record).hexdigest()
        )
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory)
            for path in ROOT.iterdir():
                if path.name not in ("param-graph.json", "graph-v2.json", "edits"):
                    (snapshot / path.name).symlink_to(path)
            (snapshot / "edits").mkdir()
            for path in (ROOT / "edits").iterdir():
                if path.name != Path(P3).name:
                    (snapshot / "edits" / path.name).symlink_to(path)
            (snapshot / P3).write_bytes(old_record)
            (snapshot / "param-graph.json").write_bytes(old_base)
            (snapshot / "graph-v2.json").write_text(
                json.dumps(overlay), encoding="utf-8"
            )
            (snapshot / "evidence.sha256").write_text(manifest, encoding="utf-8")
            with patch.object(generate, "EVIDENCE", snapshot / "evidence.sha256"):
                old = generate.build_payload(snapshot)
        self.assertEqual(old["base"]["schema"], 1)
        self.assertFalse(
            any(set(RATING[1:]) & set(edge) for edge in old["base"]["edges"])
        )
        new, before = strip_metadata(self.payload), strip_metadata(old)
        for key in new:
            self.assertEqual(before[key], new[key], key)
        self.assertEqual(
            [
                [item["abstain"], item["prediction"]["delta_pct"], list(item["menus"])]
                for item in old["cases"]
            ],
            [
                [item["abstain"], item["prediction"]["delta_pct"], list(item["menus"])]
                for item in self.payload["cases"]
            ],
        )
        self.assertEqual(generate.render(before), generate.render(new))

    def test_offline_document(self):
        self.assertEqual(self.document.sources, [])
        self.assertEqual(set(self.document.scripts), {"graph-data", "viewer"})
        script = self.document.scripts["viewer"]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        for policy in (
            "default-src 'none'",
            "connect-src 'none'",
            f"script-src 'sha256-{digest}'",
        ):
            self.assertIn(policy, self.document.policy)
        decoded = unquote(unescape(self.page)).replace("\\/", "/")
        self.assertNotRegex(
            decoded,
            r"(?i)\b(?:https?|file|ftps?|wss?|javascript|mailto)\s*:|[=\s\"'`(,:]//[\w\[]",
        )
        self.assertNotRegex(
            script,
            r"\b(?:fetch|open|WebSocket|XMLHttpRequest|sendBeacon|EventSource|import|Worker)\s*\(",
        )
        self.assertNotRegex(self.page, r"(?i)@import\b|\burl\s*\(")

    def test_hostile_text_is_inert(self):
        payload = {"text": "</script><img src=x onerror=alert(0)>&"}
        document = Document(generate.render(payload))
        self.assertEqual(json.loads(document.scripts["graph-data"]), payload)
        self.assertFalse(document.sources)
        for prefix in ("https:", "", "file:"):
            with self.assertRaisesRegex(ValueError, "external URL"):
                generate.render({"uri": prefix + "/" * 2 + "invalid"})


class RefusalTests(unittest.TestCase):
    def test_substituted_evidence_is_refused(self):
        original = Path.read_bytes

        def changed(path):
            content = original(path)
            if path == ROOT / target:
                if path.suffix == ".csv":
                    rows = list(csv.DictReader(io.StringIO(content.decode())))
                    mutate(next(row for row in rows if row["mid"] == "mf202b41990"))
                    output = io.StringIO()
                    writer = csv.DictWriter(output, fieldnames=rows[0])
                    writer.writeheader()
                    writer.writerows(rows)
                    return output.getvalue().encode()
                record = json.loads(content)
                mutate(record)
                return json.dumps(record).encode()
            return content

        for target, mutate in (
            (
                "edits/graph-core-retro-su-removal.json",
                lambda record: record["edits"][0]["predictions"][0].update(
                    pred_anchored_pct=999.125
                ),
            ),
            (
                "eval/folds.json",
                lambda record: record[1]["arms"]["anchored"]["model"].update(
                    spearman=1
                ),
            ),
            (
                "eval/p3_heldout.json",
                lambda record: record["rows"][0].update(valid=False),
            ),
            (
                "patterns/graph-core-uso1-strip.json",
                lambda record: record["measured_recovery"][0].update(
                    median_recovery_vs_trigger_pct=99
                ),
            ),
            (
                "constants-v2.json",
                lambda record: record["constants"]["rho0"].update(value=3),
            ),
            ("measurements.csv", lambda record: record.update(base_us="999999.125")),
            ("measurements.csv", lambda record: record.update(solution="999999")),
            ("measurements.csv", lambda record: record.update(noise_pct="98.25")),
        ):
            with self.subTest(file=target), patch.object(
                Path, "read_bytes", changed
            ), self.assertRaisesRegex(ValueError, "unverified evidence"):
                generate.build_payload()

    def test_unknown_versions_and_missing_references(self):
        original = generate.Inputs.text

        def mutated(inputs, name):
            text = original(inputs, name)
            if name == target:
                record = json.loads(text)
                mutate(record)
                return json.dumps(record)
            return text

        for target, mutate in (
            (
                "graph-v2.json",
                lambda record: record.update(schema="polymorphic-tensile/graph-v2/4"),
            ),
            ("param-graph.json", lambda record: record.update(schema=3)),
            ("param-graph.json", lambda record: record.update(schema="2")),
            ("param-graph.json", lambda record: record.update(schema=True)),
            (
                "edits/codex-graph-recovery.json",
                lambda record: record.update(schema_version="codex.delta/2"),
            ),
            (
                "patterns/graph-core-uso1-strip.json",
                lambda record: record.update(schema="unknown"),
            ),
            (
                "edits/graph-core-retro-su-removal.json",
                lambda record: record.update(schema="unknown"),
            ),
            (
                "edits/graph-core-p3-frozen.json",
                lambda record: record.update(schema_version=1),
            ),
            (
                "edits/graph-core-p3-frozen.json",
                lambda record: record.update(
                    schema="polymorphic-tensile/graph-core-p3-frozen/2"
                ),
            ),
            (
                "edits/graph-core-p3-frozen.json",
                lambda record: record["predictions"][0].update(pred_anchored_pct=7.125),
            ),
            ("constants-v2.json", lambda record: record.update(schema="unknown")),
            (
                "graph-v2.json",
                lambda record: record["edges"][0].update(target="missing"),
            ),
            (
                "graph-v2.json",
                lambda record: record["edges"].append(record["edges"][0]),
            ),
            (
                "graph-v2.json",
                lambda record: record["overlay_of"].update(sha256_16="stale"),
            ),
            (
                "edits/graph-core-retro-su-removal.json",
                lambda record: record["edits"][0].update(edit=""),
            ),
        ):
            with self.subTest(file=target), patch.object(
                generate.Inputs, "text", mutated
            ), self.assertRaises(ValueError):
                generate.build_payload()

    def test_param_graph_ids_and_ratings_fail_closed(self):
        original = generate.Inputs.text

        def mutated(inputs, name):
            text = original(inputs, name)
            if name == "param-graph.json":
                record = json.loads(text)
                mutate(record["edges"])
                return json.dumps(record)
            return text

        def duplicate(edges):
            edges[-1] = dict(edges[0])

        for message, mutate in (
            ("missing v1 edge id", lambda edges: edges[0].pop("id")),
            ("duplicate v1 edge id", duplicate),
            ("is not", lambda edges: edges[0].update(id="v1:constraint:a->b")),
            ("invalid confidence", lambda edges: edges[0].update(confidence="certain")),
            ("invalid confidence", lambda edges: edges[0].pop("confidence")),
            ("invalid confidence", lambda edges: edges[0].update(confidence_basis=" ")),
            ("invalid confidence", lambda edges: edges[0].update(confidence=None)),
        ):
            with self.subTest(message=message), patch.object(
                generate.Inputs, "text", mutated
            ), self.assertRaisesRegex(ValueError, message):
                generate.build_payload()

        def downgraded(inputs, name):
            text = original(inputs, name)
            if name == "param-graph.json":
                record = json.loads(text)
                record["schema"] = 1
                return json.dumps(record)
            return text

        with patch.object(generate.Inputs, "text", downgraded), self.assertRaisesRegex(
            ValueError, "schema-1 edge with schema-2 fields"
        ):
            generate.build_payload()

    def test_graph_additions_ledger_fails_closed(self):
        """Records are checked against today's overlay minus the ledger's additions, which
        must be the historical topology the records were written against (R30, R41)."""
        original = generate.Inputs.text
        option_b = "edits/graph-core-retro-option-b.json"
        stored = read(option_b)["edits"][0]["edge_ids"][0]
        overlay = read("graph-v2.json")
        stale = "stale graph references: graph-v2.json minus graph-additions.json has"

        def mutated(inputs, name):
            text = original(inputs, name)
            if name == target:
                data = json.loads(text)
                mutate(data)
                return json.dumps(data)
            return text

        def entry(ledger, commit="a203ffda77e"):
            return next(
                item for item in ledger["additions"] if item["commit"] == commit
            )

        def forge(ledger):
            """Re-derive the historical block, so only the records can catch the change."""
            ids = [
                {item for entry in ledger["additions"] for item in entry[kind]}
                for kind in ("nodes", "edges")
            ]
            past = without(overlay, *ids)
            ledger["historical"].update(
                nodes=len(past["nodes"]),
                edges=len(past["edges"]),
                topology_sha256=topology_sha256(past),
            )

        def hide(ledger):
            entry(ledger)["edges"].remove("perf:SummationSplit->GRID_FILL")

        def hidden_and_forged(ledger):
            hide(ledger)
            forge(ledger)

        def claims_stored(ledger):
            entry(ledger)["edges"].append(stored)
            forge(ledger)

        def first_action(record):
            return record["edits"][0]

        ledger_cases = (
            (stale, hide),
            (stale, lambda ledger: ledger["additions"].pop(0)),
            (stale, lambda ledger: ledger["historical"].update(nodes=79)),
            (stale, lambda ledger: ledger["historical"].update(edges=207)),
            (
                stale,
                lambda ledger: ledger["historical"].update(topology_sha256="0" * 64),
            ),
            ("stale graph references: " + option_b, hidden_and_forged),
            ("lists an id that edits/graph-core-retro-", claims_stored),
            (
                "perf:Bogus->TIME is absent from graph-v2.json",
                lambda ledger: entry(ledger)["edges"].append("perf:Bogus->TIME"),
            ),
            (
                "BOGUS is absent from graph-v2.json",
                lambda ledger: entry(ledger)["nodes"].append("BOGUS"),
            ),
            (
                "duplicate id perf:GRID_FILL->TIME",
                lambda ledger: entry(ledger, "368b0573440")["edges"].append(
                    "perf:GRID_FILL->TIME"
                ),
            ),
            (
                "duplicate commit",
                lambda ledger: ledger["additions"].append(dict(entry(ledger))),
            ),
            (
                "duplicate commit",
                lambda ledger: entry(ledger).update(commit="4b7f69db69d"),
            ),
            (
                "unsupported schema",
                lambda ledger: ledger.update(
                    schema="polymorphic-tensile/graph-additions/2"
                ),
            ),
            ("malformed graph-additions.json", lambda ledger: ledger.pop("doc")),
            ("malformed graph-additions.json", lambda ledger: ledger.update(note="")),
            (
                "malformed graph-additions.json",
                lambda ledger: ledger.update(additions={}),
            ),
            (
                "malformed graph-additions.json",
                lambda ledger: ledger.update(records="graph/edits/*.json"),
            ),
            ("malformed graph-additions.json", lambda ledger: ledger.pop("historical")),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(
                    path="graph/param-graph.json"
                ),
            ),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(commit="HEAD"),
            ),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(sha256="0" * 63),
            ),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(nodes=True),
            ),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(edges=0),
            ),
            (
                "malformed .* historical",
                lambda ledger: ledger["historical"].update(note=""),
            ),
            ("malformed .* entry", lambda ledger: entry(ledger).pop("what")),
            ("malformed .* entry", lambda ledger: entry(ledger).update(commit="HEAD")),
            (
                "malformed .* entry",
                lambda ledger: entry(ledger).update(edges="perf:GRID_FILL->TIME"),
            ),
            ("malformed .* entry", lambda ledger: entry(ledger).update(nodes=[1])),
            (
                "malformed .* entry",
                lambda ledger: entry(ledger).update(nodes=[], edges=[]),
            ),
        )
        record_cases = (
            (
                "stale graph references: " + option_b,
                lambda record: first_action(record)["edge_ids"].pop(0),
            ),
            (
                "stale graph references: " + option_b,
                lambda record: first_action(record)["edge_ids"].append(
                    "perf:Bogus->TIME"
                ),
            ),
            (
                f"graph-additions.json: lists an id that {option_b} stores",
                lambda record: first_action(record)["edge_ids"].append(
                    "perf:SummationSplit->GRID_FILL"
                ),
            ),
        )
        for target, cases in (
            ("graph-additions.json", ledger_cases),
            (option_b, record_cases),
        ):
            for message, mutate in cases:
                with self.subTest(file=target, message=message), patch.object(
                    generate.Inputs, "text", mutated
                ), self.assertRaisesRegex(ValueError, message):
                    generate.build_payload()

        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory)
            for path in ROOT.iterdir():
                if path.name != "graph-additions.json":
                    (snapshot / path.name).symlink_to(path)
            with self.assertRaisesRegex(ValueError, "missing graph-additions.json"):
                generate.build_payload(snapshot)

    def test_duplicate_or_malformed_evidence_pins_are_refused(self):
        """One well-formed line per file in evidence.sha256 (codex-review-4 R42)."""
        manifest = generate.EVIDENCE.read_text(encoding="utf-8")
        first = manifest.splitlines()[0]
        digest, name = first.split("  ")
        conflicting = ("0" if digest[0] != "0" else "1") + digest[1:]
        for message, text in (
            ("duplicate evidence pin: " + name, f"{conflicting}  {name}\n" + manifest),
            ("duplicate evidence pin: " + name, manifest + first + "\n"),
            ("malformed evidence pin", manifest + f"{digest} {name}\n"),
            ("malformed evidence pin", manifest + f"{digest[:-1]}  {name}\n"),
            ("malformed evidence pin", manifest + "\n"),
        ):
            with tempfile.TemporaryDirectory() as directory:
                pins = Path(directory) / "evidence.sha256"
                pins.write_text(text, encoding="utf-8")
                with self.subTest(message=message), patch.object(
                    generate, "EVIDENCE", pins
                ), self.assertRaisesRegex(ValueError, message):
                    generate.build_payload()

    def test_p3_record_accepts_only_the_schema_key(self):
        record = (ROOT / P3).read_bytes()
        frozen = p3_record.frozen_bytes(record)
        self.assertEqual(hashlib.sha256(frozen).hexdigest(), p3_record.FREEZE_SHA256)
        self.assertEqual(p3_record.frozen_bytes(frozen), frozen)
        self.assertEqual(p3_record.add_schema(frozen), record)
        self.assertTrue(p3_record.same_record(frozen.decode(), record.decode()))
        line = p3_record.SCHEMA_LINE
        data = json.loads(record)
        for label, bad in (
            ("other value", record.replace(b"frozen/1", b"frozen/2", 1)),
            (
                "key last",
                b"{"
                + record[len(b"{" + line) :].rstrip()[:-1]
                + b',\n "schema": "'
                + p3_record.SCHEMA.encode()
                + b'"\n}\n',
            ),
            (
                "price",
                record.replace(b'"pred_anchored_pct": ', b'"pred_anchored_pct": 1', 1),
            ),
            ("whitespace", record + b"\n"),
            ("duplicate key", b"{" + line + record[1:]),
            ("compact", json.dumps(data).encode()),
            ("second key", record.replace(line, line + b'\n "note": "",', 1)),
        ):
            with self.subTest(case=label):
                self.assertNotEqual(bad, record)
                with self.assertRaises(ValueError):
                    p3_record.frozen_bytes(bad)
                self.assertFalse(p3_record.same_record(frozen.decode(), bad.decode()))

    def test_missing_graph_does_not_build_one(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                generate.build_payload(directory)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
