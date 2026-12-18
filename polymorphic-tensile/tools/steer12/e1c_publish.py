#!/usr/bin/env python3
"""Usage: python3 -B tools/steer12/e1c_publish.py --checkpoint DIR --score SCORE.json --meta-launch FILE --meta-after FILE
          --lanes LANES.txt --output graph/claude-steer-12/e1c-result.json

Publishes the E1c result without private stdout or host details: the frozen scorer's JSON (summary and per-row sign
records), plus a digest manifest of the evidence that stays private (each row's journal, receipt and ten slot logs),
the launch and after metadata digests and power/SKU, and each lane's exit code and row counts (LANES.txt holds
"lane exit_code complete refused" lines taken from the pool's lane logs).
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    for name in ("--checkpoint", "--score", "--meta-launch", "--meta-after", "--lanes", "--output"):
        ap.add_argument(name, required=True)
    args = ap.parse_args()
    root = Path(args.checkpoint)
    score = json.loads(Path(args.score).read_bytes())
    evidence = {}
    for path in sorted((root / "records").glob("*.json")):
        record = json.loads(path.read_bytes())
        receipt = root / "slots" / (str(record.get("edit_id")) + ".json")
        logs = sorted((root / "slots" / path.stem).glob("*.log"), key=lambda p: int(p.name.split("-")[0]))
        evidence[path.stem] = {
            "record_sha256": sha(path.read_bytes()),
            "receipt_sha256": sha(receipt.read_bytes()) if receipt.is_file() else None,
            "logs_sha256": [sha(p.read_bytes()) for p in logs],
        }
    manifest = json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
    meta = {}
    for name, path in (("launch", args.meta_launch), ("after", args.meta_after)):
        raw = Path(path).read_bytes()
        data = json.loads(raw)
        meta[name] = {"sha256": sha(raw), "time": data["time"], "sku": data["sku"], "skus_uniform": data["skus"] == [data["sku"]] * 8,
                      "power_cap_w": data["power_cap_w"]}
    lanes = []
    for line in Path(args.lanes).read_text().split("\n"):
        if line.strip():
            lane, code, complete, refused = line.split()
            lanes.append({"lane": int(lane), "exit": int(code), "complete": int(complete), "refused": int(refused)})
    result = {
        "schema": "steer12.e1c-result/1",
        "prereg": "polymorphic-tensile/graph/claude-steer-12/e1c-freeze.json",
        "summary": score["summary"],
        "rows": score["rows"],
        "lanes": lanes,
        "meta": meta,
        "evidence": {"rows": len(evidence), "manifest_sha256": sha(manifest), "per_row": evidence,
                     "note": "journals, receipts and exact slot stdout stay private (Track C design); digests only"},
    }
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"rows": len(evidence), "manifest_sha256": sha(manifest)[:16], **score["summary"]}, sort_keys=True))


if __name__ == "__main__":
    main()
