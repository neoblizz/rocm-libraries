#!/usr/bin/env python3
"""Usage: python3 polymorphic-tensile/tools/origami_ext/phase.py [phase.txt]"""

import json
import math
import statistics as stats
import sys
from pathlib import Path


def reduce_slots(path):
    lines = iter(path.read_text().splitlines())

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
                time = float(value)
                if label != f"slot {mib} {block} {slot} {mask}" or not math.isfinite(time) or time <= 0:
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
    default = Path(__file__).resolve().parents[2] / "graph/origami/phase.txt"
    print(json.dumps(reduce_slots(Path(sys.argv[1]) if len(sys.argv) > 1 else default), indent=2))
