#!/usr/bin/env python3
"""Usage: python3 polymorphic-tensile/tools/origami_ext/phase.py [phase.txt]"""

import hashlib
import json
import math
import re
import statistics as stats
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "graph/edits/codex-origami-ext-phase.json"
RECORD_SHA = "35c8db531d9c5c97e45e2a6f7058620c410d91e007e525fd8b1095df98362876"


def parse_time(value):
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)\.[0-9]{9}", value, flags=re.ASCII):
        raise ValueError("non-canonical event time")
    time = float(value)
    if not math.isfinite(time) or time <= 0:
        raise ValueError("invalid event time")
    milliseconds, = struct.unpack("<f", struct.pack("<f", time * 16 / 1000))
    if f"{milliseconds * 1000 / 16:.9f}" != value:
        raise ValueError("not a float event duration")
    return time


def reduce_slots(path):
    publication = RECORD.read_bytes()
    if hashlib.sha256(publication).hexdigest() != RECORD_SHA:
        raise ValueError("unbound phase record")
    evidence = json.loads(publication)["measured_delta"]
    source = Path(__file__).with_suffix(".cpp").read_bytes()
    if hashlib.sha256(source).hexdigest() != evidence["source_sha256"]:
        raise ValueError("unbound probe source")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != evidence["slots_sha256"]:
        raise ValueError("unbound phase acquisition")
    lines = iter(raw.decode("ascii").splitlines())

    def expect(text):
        if next(lines, None) != text:
            raise ValueError(f"missing or out of order: {text}")

    expect("device gfx1201 32 70226015 70226015 2520000 1259000 8388608")
    result = {}
    for mib in (32, 256):
        for mask in (0, 31):
            expect(f"verified {mib} {mib * 32} {mask} {mib * 8192}")
        spread, aligned, noise = [], [], []
        for block in range(9):
            readings = {0: [], 31: []}
            for slot in range(4):
                mask = 0 if (slot in (1, 2)) != bool(block % 2) else 31
                label, value = next(lines, "").rsplit(" ", 1)
                time = parse_time(value)
                if label != f"slot {mib} {block} {slot} {mask}":
                    raise ValueError("incomplete or malformed timing")
                readings[mask].append(time)
            spread.append(stats.mean(readings[31]))
            aligned.append(stats.mean(readings[0]))
            noise.append(abs(readings[31][1] / readings[31][0] - 1))
        ratios = [post / pre for post, pre in zip(aligned, spread, strict=True)]
        effect = stats.median(ratios) - 1
        floor = max(stats.stdev(ratios), stats.median(noise))
        result[mib] = dict(spread_us=stats.median(spread), aligned_us=stats.median(aligned),
                           spread_sd_us=stats.stdev(spread), aligned_sd_us=stats.stdev(aligned),
                           median_null=stats.median(noise), sd=stats.stdev(ratios),
                           delta=effect, admitted=effect if effect > floor else 0.0)
    expect("complete")
    expect("idle")
    if next(lines, None) is not None:
        raise ValueError("unexpected records")
    return result


if __name__ == "__main__":
    default = ROOT / "graph/origami/phase.txt"
    print(json.dumps(reduce_slots(Path(sys.argv[1]) if len(sys.argv) > 1 else default), indent=2))
