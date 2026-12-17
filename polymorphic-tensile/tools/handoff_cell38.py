#!/usr/bin/env python3
"""Usage: python3 -B tools/handoff_cell38.py PRIVATE_RUN > receipts.csv

Check three validation-only calls per (K, serialized solution) at the exact
product tip. Discard pointers, machine paths and the client's timing fields.
"""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from codex_review_library import bodies, link, read, unbundle
from detaxis.packet import uid_number
from feature_enable_p2 import _driver
from handoff_columns import require
from uso_col_parity import _ARG


PROJECT = Path(__file__).resolve().parents[1]
EDIT = PROJECT / 'graph/edits/codex-handoff9-refresh.json'
ARMS = ('inc', 'sk3', 'sk4', 'sk4_ws')
CLIENT = _driver()
POINTERS = {'a', 'b', 'c', 'd', 'Flags', 'ws', 'ws_d', 'dstD', 'Synchronizer'}


def solutions(root):
    library = root / 'library/gfx942'
    record = json.loads(EDIT.read_text())['measured_delta']['swizzle_gfx942']
    table, = library.glob('*_BB_BB_*.dat.zlib')
    image = table.with_suffix('').with_suffix('.co')
    require(sha256(table.read_bytes()).hexdigest() == record['solution_table_sha256'] and
            sha256(image.read_bytes()).hexdigest() == record['code_object_sha256'], 'unrecognized scoped library')
    entries = read(table)['solutions']
    require([entry['index'] for entry in entries] == list(range(len(ARMS))), 'solution order')
    mapping = read(library / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    require(len(mapping) == len(ARMS) and mapping == {entry['solutionUid']: entry['index'] for entry in entries},
            'wrong UID map')
    with TemporaryDirectory() as temp:
        work = Path(temp)
        linked = unbundle(image, 942, work)
        require(len(linked) == len(entries), 'wrong scoped image')
        digests = []
        for entry, tag in zip(entries, ('inc', 'edit', 'sk4', 'sk4_ws'), strict=True):
            code = linked[entry['kernelName']]
            assembled, = bodies(link(root / 'asm/src' / f'{tag}.s', work)).values()
            require(code.startswith(assembled) and len(code) - len(assembled) < 256 and not any(code[len(assembled):]),
                    'reassembled body differs from the bundled export')
            digests.append(sha256(assembled).hexdigest())
    for index, entry in enumerate(entries):
        size = entry['sizeMapping']
        expected = dict(macroTile=[16, 64, 1], depthU=256, workGroup=[16, 16, 1], staggerU=0,
                        matrixInstruction=[16, 16, 16, 1], globalSplitU=0 if index else -1,
                        tileProcessingStrategy='StreamK' if index else 'None',
                        workAssignment='DynamicWorkQueue' if index >= 2 else 'StaticGrid')
        require(all(size[key] == value for key, value in expected.items()), 'changed serialized recipe')
        yield entry, image.name, digests[index]


def packet(text, depth, index):
    split = 2 if depth == 65536 else 1
    groups = 116 * split
    geometry = f' l(256, 1, 1) x g({groups}, 1, 1) = ({256 * groups}, 1, 1)'
    require([line for line in text.splitlines() if line.startswith(' l(')] == [geometry] * 4, 'wrong grid')
    lines = [line for line in text.splitlines() if re.match(r'^\[\d+\.\.', line)]
    count = 41 if index else 36
    require(len(lines) == 4 * count and lines == lines[:count] * 4, 'missing or different relaunch packet')
    payload, fields = bytearray(), {}
    for line in lines[:count]:
        field = _ARG.fullmatch(line)
        require(field, 'malformed launch argument')
        start, end, name, raw, display = field.groups()
        value = bytes.fromhex(raw)
        require(int(start) == len(payload) and int(end) + 1 == len(payload) + len(value)
                and name not in fields, 'overlapping or missing field')
        fields[name] = int.from_bytes(value, 'little')
        if name in POINTERS:
            require(len(value) == 8 and fields[name] and display == hex(fields[name]), 'bad pointer')
            value = bytes(8)
        payload.extend(value)
    word = 0xc000 | (0 if index else split)
    expected = dict(gemm_count=1, internalArgs=word, internalArgs1=0x4c080006, numWorkGroups=groups,
                    size_0=16, size_1=7424, size_2=1, size_3=depth, strideA1=depth, strideB1=depth,
                    strideC1=16, strideD1=16, alpha=0x3f800000, beta=0)
    if index == 1:
        expected.update(itersPerTile=depth // 256, SKItersPerWG=depth // (256 * split), skGrid=groups, skTiles=116)
    if index >= 2:
        parts = min(depth // 256, 2)
        expected.update(ItersPerTile=depth // 256, SKItersPerWI=depth // (256 * parts), SKSplit=parts,
                        SKGrid=groups, SKTiles=116 if split == 2 else 0, TotalItems=groups)
    require(len(payload) == (212 if index else 192) and expected.items() <= fields.items(), 'wrong controls')
    return groups, f'{word:08x}', f'{fields["internalArgs1"]:08x}', sha256(payload).hexdigest()


def check(root, axis, depth, entry, image):
    index = entry['index']
    stem = root / axis / f'{depth}-{index}'
    text, errors = (stem.with_suffix(ext).read_text() for ext in ('.out', '.err'))
    require(stem.with_suffix('.rc').read_text() == '0' and 'post_bench_verify_iters' not in errors, 'strict failure')
    objects = [Path(line).name for line in text.splitlines() if line.startswith('loaded code object ')]
    require(objects == ['Kernels.so-000-gfx942.hsaco', image], 'unexpected code object')
    listings, problems = CLIENT.parse_listings_strict(text)
    listing, = listings
    require(not problems and listing['index'] == index and entry['solutionUid'] == uid_number(listing['uid']),
            'wrong solution')
    row, = CLIENT.parse_rows(text)
    shape = dict(grouped_gemm=0, batch_count=1, m=16, n=7424, k=depth, alpha=1, beta=0,
                 lda=depth, ldb=depth, ldc=16, ldd=16, rotating_buffer=0, bias_vector=0)
    require(all(row[key] == str(value) for key, value in shape.items()), 'wrong client problem')
    require((row['transA'], row['transB'], row['swizzle_a'], row['swizzle_b']) == ('T', 'N', '1', '0')
            and all(row[key] == 'bf16_r' for key in ('a_type', 'b_type', 'c_type', 'd_type'))
            and row['compute_type'] == 'f32_r' and 0 <= float(row['norm_error']) < 0.1, 'wrong precision or norm')
    modes = {key for key in ('row_uniform', 'col_uniform') if key in row}
    if axis == 'strict':
        require(not modes, 'expected HPL without a duplicate-axis check')
    else:
        direction, other = ('row', 'col') if axis == 'row' else ('col', 'row')
        prefix = direction + '_uniform'
        require(modes == {prefix} and
                (row[prefix], row[f'{prefix}_bad_{other}s'], row[f'{prefix}_first_{direction}']) ==
                ('pass', '0', '-1'), 'failed or vacuous duplicate-axis check')
    launch = packet(text, depth, index)
    if index:
        blocks = re.split(r'(?=^TensileLite::StreamK LAUNCH SUMMARY)', errors, flags=re.M)
        require(blocks[0] == '' and len(blocks) == 5 and len(set(blocks[1:])) == 1, 'summary drift')
        summary, problems = CLIENT.parse_sk_summary_strict(blocks[1])
        require(not problems and summary['effective'] == entry['sizeMapping']['workAssignment'] and
                summary['reduction'] == 'tree' and int(summary['final']) == launch[0] and
                int(summary['required'].split()[0]) == (950272 if depth == 65536 else 0), 'changed schedule')
    else:
        require(not errors, 'unexpected incumbent diagnostic')
    return (listing['uid'], *launch), row['norm_error']


def receipts(root):
    compiled = list(solutions(root))
    for depth in (256, 512, 1024, 65536):
        for index, (entry, image, digest) in enumerate(compiled):
            calls = [check(root, axis, depth, entry, image) for axis in ('strict', 'row', 'column')]
            require(len({binding for binding, _ in calls}) == 1, 'identity changed between fills')
            yield [depth, ARMS[index], index, *calls[0][0], digest, *(norm for _, norm in calls), 0, 0, 6]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    rows = list(receipts(parser.parse_args().root))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('K arm index uid groups internalArgs internalArgs1 normalized_packet_sha256 body_sha256 '
                    'hpl_norm row_norm column_norm row_bad_cols column_bad_rows matched_relaunches'.split())
    writer.writerows(rows)
