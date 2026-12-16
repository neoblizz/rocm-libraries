#!/usr/bin/env python3
"""Usage: panels.py predict | stage | check. See notes/codex-remap.md before using the private library."""

import argparse
import difflib
import hashlib
import math
import os
import re
import shutil
import subprocess
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import msgpack


if not __debug__:
    raise RuntimeError("verification requires Python assertions; do not use -O")


SESSION = os.environ.get("REMAP_SESSION", "codex-remap")
assert SESSION in ("codex-remap", "codex-remap-r2")
BUILD = Path.home() / "pt-build" / SESSION
DATA = Path.home() / "pt-data" / SESSION
DENSE = BUILD / "release/Tensile"
PANEL = BUILD / "panel"
SOURCE = BUILD / "release/tensilelite-generator/python"
GAP = 256
PERIOD = 4096
UNITS = 64


@dataclass(frozen=True)
class Case:
    rows: int
    tokens: int
    depth: int
    index: int
    height: int
    width: int
    unroll: int
    symbol_hash: str


QUERY = Case(4096, 128, 4096, 739, 64, 64, 64, "72f43b314e54497c")
CASES = {
    "q128": QUERY,
    "down128": Case(4096, 128, 14336, 739, 64, 64, 64, QUERY.symbol_hash),
    "gate128": Case(14336, 128, 4096, 601, 64, 128, 64, "c5473801e0016719"),
    "gate512": Case(14336, 512, 4096, 784, 256, 256, 32, "b2b072161be9260d"),
}


def solutions(root):
    (record,) = (root / "library/gfx1201").glob("*SAB*.dat.zlib")
    library = msgpack.unpackb(zlib.decompress(record.read_bytes()), strict_map_key=False)
    result = {item["index"]: item for item in library["solutions"]}
    for case in CASES.values():
        item = result[case.index]
        mapping = item["sizeMapping"]
        key = item["kernelName"]
        assert hashlib.sha256(key.encode()).hexdigest().startswith(case.symbol_hash)
        assert mapping["macroTile"] == [case.height, case.width, 1]
        assert mapping["depthU"] == case.unroll and mapping["globalSplitU"] == 1
        assert mapping["workGroupMapping"] == 8 and mapping["staggerUMapping"] == 0
        assert mapping["staggerU"] == 32 and 2 * case.unroll << mapping["staggerStrideShift"] == GAP
        assert "_PGR2_" in key and "_WGMXCC1" in key
    return {case.index: result[case.index] for case in CASES.values()}


def tile_order(across, bands, wgm=8):
    for band in range(0, bands, wgm):
        height = min(wgm, bands - band)
        for serial in range(across * height):
            yield serial // height, band + serial % height


def model(case, groups_per_unit=1, period=PERIOD):
    across, bands = case.rows // case.height, case.tokens // case.width
    assert across * case.height == case.rows and bands * case.width == case.tokens
    steps, tail = divmod(case.depth, case.unroll)
    assert tail == 0 and steps >= 32 * GAP // (2 * case.unroll)
    assert 2 * case.depth % period == 0 and 32 * GAP % period == 0
    order = list(tile_order(across, bands))
    assert len(set(order)) == across * bands == len(order)
    for tile, _ in order:
        base = tile * case.height * case.depth * 2
        assert base % period == 0
        for step in range(steps):
            logical = step * case.unroll * 2
            rotated = (logical + (tile % 32) * GAP) % (2 * case.depth)
            assert (base + logical + tile * GAP - rotated) % period == 0
    capacity = UNITS * groups_per_unit
    total = excess = 0
    spreads = []
    for start in range(0, len(order), capacity):
        cohort = order[start : start + capacity]
        panels = {tile for tile, _ in cohort}
        columns = {column for _, column in cohort}
        counts = Counter(tile * GAP % period for tile in panels)
        spreads.append(len(counts))
        weight = len(panels) * case.height * case.depth
        activation = len(columns) * case.width * case.depth
        output = len(cohort) * case.height * case.width
        total += weight + activation + output
        excess += weight * (2 / steps) * (len(panels) / max(counts.values()) - 1)
    slowdown = excess / total
    return len(order) / UNITS, steps, spreads, 100 * slowdown, -100 * slowdown / (1 + slowdown)


def predict():
    for name, case in CASES.items():
        for resident in (1, 2):
            density, steps, spread, off, recovery = model(case, resident)
            print(f"{name} {resident} WG/CU: {density:g} tiles/CU, {steps} steps, "
                  f"A phases on=panel={spread} vs off=1; off/on {off:+.2f}%, "
                  f"panel/on +0.00%, panel/off {recovery:+.2f}%")


def stage():
    names = sorted(item["kernelName"] for item in solutions(DENSE).values())
    destination = BUILD / "panel-python"
    shutil.copytree(SOURCE, destination, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    writer = destination / "tensilelite/KernelWriterAssembly.py"
    source = writer.read_text()
    marker = '      moduleLoadGeneralBatch.add(scalarMultiply64Bpe(tileStart, tileStart, tP["bpeGR"], stmp, "tileStart"))'
    assert source.count(marker) == 1
    insertion = f'''      if tc == "A" and self.states.kernelName in {tuple(names)!r}:
        moduleLoadStridedBatch.add(SLShiftLeftB32(dst=sgpr(stmp), src=sgpr("WorkGroup0"), shiftHex={int(math.log2(GAP))}))
        moduleLoadStridedBatch.add(SAddU32(dst=sgpr("SrdA+0"), src0=sgpr("SrdA+0"), src1=sgpr(stmp)))
        moduleLoadStridedBatch.add(SAddCU32(dst=sgpr("SrdA+1"), src0=sgpr("SrdA+1"), src1=0))
'''
    writer.write_text(source.replace(marker, insertion + marker))
    print(f"Staged {len(names)} private panel symbols. Never load this library with ordinary dense A.")


def normalize(text):
    labels = {}
    return re.sub(r"label_[A-Za-z0-9_]+", lambda match: labels.setdefault(match[0], f"LBL{len(labels)}"), text)


def loop_counts(assembly):
    body = assembly.split("label_LoopBeginL:\n", 1)[1].split("// restart LoopL", 1)[0]
    instructions = re.findall(r"^[a-z].*$", body, re.M)
    steps = body.count("// dec counterL")
    scalar = sum(line.startswith("s_") for line in instructions)
    wrap = sum("// Is this the wrapIter?" in line or "sgprWrapU" in line for line in instructions)
    assert steps and wrap == 6 * steps
    return f"main loop: {steps} steps, {len(instructions)} instructions, {scalar} scalar, {wrap} wrap checks/selects"


def unbundle(root):
    (bundle,) = (root / "library/gfx1201").glob("*SAB*.co")
    artifact = root / "selected.hsaco"
    subprocess.run(["/opt/rocm/llvm/bin/clang-offload-bundler", "--type=o", f"--input={bundle}",
                    "--targets=hipv4-amdgcn-amd-amdhsa--gfx1201", "--unbundle", f"--output={artifact}"], check=True)
    return artifact.read_bytes()


def check():
    expected = {item["kernelName"] for item in solutions(DENSE).values()}
    assert solutions(DENSE) == solutions(PANEL)
    roots = (DENSE, BUILD / "control", PANEL)
    directories = [root / "build_tmp" / root.name.upper() / "assembly" for root in roots]
    print(*directories, sep="\n")
    entries = [{path.name for path in folder.glob("*.s")} for folder in directories]
    assert entries[0] and entries[0] == entries[1] == entries[2]
    changed = set()
    for name in sorted(entries[0]):
        contents = [(folder / name).read_text() for folder in directories]
        if contents[0] == contents[1] == contents[2]:
            continue
        before, again, after = map(normalize, contents)
        assert before == again, f"baseline not reproducible: {name}"
        if before == after:
            continue
        symbol = re.search(r"^\.globl (\S+)", before, re.M)[1]
        assert symbol in expected
        diff = list(difflib.unified_diff(before.splitlines(), after.splitlines(), name, name, lineterm=""))
        print(*diff, sep="\n")
        inserted = [line[1:].split("//")[0].strip() for line in diff[2:] if line.startswith("+")]
        assert not any(line.startswith("-") for line in diff[2:]) and len(inserted) == 5
        temp = re.fullmatch(r"s_lshl_b32 (s\d+), s\[sgprWorkGroup0\], (?:8|0x8)", inserted[0])[1]
        assert inserted[1:] == [
            "s_wait_alu depctr_sa_sdst(0)",
            "s_delay_alu instid0(SALU_CYCLE_1)",
            f"s_add_u32 s[sgprSrdA+0], s[sgprSrdA+0], {temp}",
            "s_addc_u32 s[sgprSrdA+1], s[sgprSrdA+1], 0",
        ]
        print(name, loop_counts(contents[2]))
        changed.add(symbol)
    assert changed == expected
    print(f"Assembly files: {len(entries[0])}; control differences: 0; panel differences: {len(changed)}")
    objects = [unbundle(root) for root in roots]
    assert objects[0] == objects[1] != objects[2]
    print("Linked gfx1201 payload matches control and differs from panel.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = {"stage": stage, "predict": predict, "check": check}
    parser.add_argument("command", choices=commands)
    commands[parser.parse_args().command]()
