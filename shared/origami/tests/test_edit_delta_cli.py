"""Usage: python3 test_edit_delta_cli.py <build>/origami-score"""

import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def encoded(payload):
    return (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def edit(param, direction):
    row = {
        "solution_index": 17,
        "solution_name": "fixture-solution",
        "kernel_name": "fixture-kernel",
        "problem": {"m": 2048, "n": 512, "batch": 1, "k": 1024},
        "param": param,
        "from": 4,
        "to": 1,
        "direction": direction,
        "legal": True,
        "runtime_expressible": True,
        "code_object_sha256": None,
        "reject_reasons": [],
        "derived_changes": {},
        "active_signature": "f" * 64,
    }
    return dict(row, id=hashlib.sha256(encoded(row)).hexdigest())


class ScoreContract(unittest.TestCase):
    def setUp(self):
        self.document = {
            "schema": "optgraph.edits/1",
            "arch": "gfx942",
            "source": {
                "logic_file": "edit_delta.yaml",
                "logic_sha256": hashlib.sha256(
                    (FIXTURES / "edit_delta.yaml").read_bytes()
                ).hexdigest(),
                "tensilelite_git": "0" * 40,
            },
            "edits": [edit("GlobalSplitU", "removal"), edit("WorkGroupMapping", "change")],
            "equivalence": [],
        }

    def invoke(self, *args, expected=0):
        completed = subprocess.run(
            [self.scorer, "--repo-root", FIXTURES, *args],
            input=encoded(self.document),
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(completed.returncode, expected, completed.stderr)
        if expected:
            self.assertEqual(completed.stdout, b"")
        return completed.stdout

    def test_round_trip(self):
        first = self.invoke()
        self.assertEqual(first, self.invoke())
        result = json.loads(first)
        self.assertEqual(first, encoded(result))
        self.assertEqual(result["schema"], "optgraph.scores/1")
        self.assertEqual(set(result["backends"]), {"origami-analytical", "formocast"})
        for info in result["backends"].values():
            self.assertGreater(info["eval_ms_median"], 0)
            self.assertTrue(info["accuracy_ref"])
        self.assertEqual(
            [(row["edit_id"], row["backend"]) for row in result["scores"]],
            [
                (item["id"], name)
                for item in self.document["edits"]
                for name in sorted(result["backends"])
            ],
        )
        for row in result["scores"]:
            self.assertEqual(row["status"], "ok", row)
            self.assertGreater(row["base_us"], 0)
            self.assertGreater(row["edit_us"], 0)
            self.assertTrue(math.isfinite(row["predicted_delta_pct"]))
            self.assertAlmostEqual(
                row["predicted_delta_pct"], 100 * (row["edit_us"] / row["base_us"] - 1)
            )
        simulated = json.loads(self.invoke("--backend", "formocast"))["scores"]
        self.assertEqual(
            simulated, [row for row in result["scores"] if row["backend"] == "formocast"]
        )
        self.assertEqual(simulated[0]["base_us"], simulated[1]["base_us"])
        self.assertNotEqual(simulated[0]["edit_us"], simulated[1]["edit_us"])
        self.assertTrue(all(row["predicted_delta_pct"] != 0 for row in simulated))

    def test_refusals_are_per_edit(self):
        for invalid in (
            {"legal": False},
            {"param": "DepthU"},
            {"solution_index": 18},
            {"from": 8},
            {"kernel_name": "other"},
            {"to": 0},
            {"to": 65537},
            {"to": True},
        ):
            with self.subTest(invalid=invalid):
                self.document["edits"][0] = {**edit("GlobalSplitU", "removal"), **invalid}
                refused, valid = json.loads(self.invoke("--backend", "formocast"))["scores"]
                self.assertEqual(refused["status"], "unsupported")
                self.assertTrue(refused["detail"])
                self.assertIsNone(refused["predicted_delta_pct"])
                self.assertEqual(valid["status"], "ok")

    def test_bad_provenance_and_schema(self):
        self.document["source"]["logic_sha256"] = "a" * 64
        self.invoke(expected=2)
        self.document["schema"] = "optgraph.edits/2"
        self.invoke(expected=5)


if __name__ == "__main__":
    ScoreContract.scorer = sys.argv.pop(1)
    unittest.main()
