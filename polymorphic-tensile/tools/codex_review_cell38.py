#!/usr/bin/env python3
"""Usage: ROCISA_BACKEND=rocisa PYTHONPATH=<build>/tensilelite/rocisa codex_review_cell38.py [--log cell38.log] [--expect-defect].

CPU-only address audit. The log option checks the historical failure, not a new GPU result.
"""

import argparse
import csv
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from codex_review_queue import read_table, require


def generate(root, generator):
    import feature_enable_p2 as phase

    if generator:
        phase.fe.TL = generator.resolve(strict=True)
    phase.fe._setup_generator_paths()
    import tensilelite
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map

    require(phase.fe.TL.resolve() in Path(tensilelite.__file__).resolve().parents, 'wrong generator import')
    row, = [item for item in read_table('p2_frozen') if item['cell'] == '38']
    keys = 'M N B K solution mt0 mt1 depthu tiles iters gsu_eff sk_grid'.split()
    require([int(row[key]) for key in keys] == [16, 7424, 1, 65536, 603, 16, 64, 256, 116, 256, 2, 232], 'pin')
    frozen = root / 'one.csv'
    with frozen.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    phase.cmd_mklogic(argparse.Namespace(frozen=frozen, variant=['sk3'], out_dir=root))
    problem, arch, states = phase.fe.load_states(root / ('PTFE_' + row['file']))
    require(arch == 'gfx942' and states[0]['SolutionUID'] == '0uR2w7Fosk8y', 'source identity')
    require(problem['SwizzleTensorA'] and not problem['SwizzleTensorB'], 'swizzle')
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    for arm, state in zip(('inc', 'edit'), states, strict=True):
        solution, assembly = emit_asm(isa, assembler, phase.fe.edited_params(state, problem, None))
        require(solution['Valid'] and solution['DirectToVgprA'] and solution['StaggerU'] == 0, 'load path')
        require((solution['MatrixInstM'], solution['DepthU']) == (16, 256), 'MI or unroll')
        require(solution['GlobalSplitU'] == (-1 if arm == 'inc' else 0), 'GSU')
        require(not phase._assemble(assembly, arch), 'assembler')
        (root / f'{arm}.s').write_text(assembly)


def verify_old_log(path, incumbent, edit):
    text = path.read_text()
    base, = re.findall(r'^\.globl (\w+)$', incumbent, re.M)
    changed, = re.findall(r'^\.globl (\w+)$', edit, re.M)
    require(base != changed, 'symbol collision')
    require(re.findall(r'--Solution index:\s*(\d+)\s+--Solution UID:\s*(\w+)\s+--Solution name:\s*\w+\s+'
                       r'--kernel name:\s*(\w+)', text) == [('19', '0uR2w7Fosk8y', base)], 'discovery')
    require(re.findall(r"LAUNCH SUMMARY  kernel='(\w+)'", text) == [changed], 'edit symbol')
    require(re.findall(r'library index (\d+), kernel (\w+)', text) == [('20', changed)], 'failure identity')
    require(re.findall(r'## validate (\w+) rc=(\d+)', text) == [('inc', '0'), ('sk3', '2')], 'wrong validation')
    for field, expected in [('EffectiveWorkAssignment', 'StaticGrid'), ('final', '232'), ('tiles', '116'),
                            ('skTiles', '116'), ('partials', 'yes'), ('dpOnly', 'no'), ('required', '950272')]:
        require(re.findall(rf'\b{field}\s*=\s*(\w+)', text) == [expected], field)
    print('Historical static launch: 116 tiles, 232 groups; incumbent rc=0, edit rc=2. No validation UID inference.')


def incorrect(start_bytes, step_bytes):
    return [iteration for iteration in range(256)
            if (iteration // 128 * 128 * start_bytes + iteration % 128 * step_bytes) != 8192 * iteration]


def check_k_coverage(start_bytes, step_bytes, defective):
    """Invert the client's [K/32,4,16,8] BF16 layout for each logical A read."""
    for depth, old_extent in ((256, 256), (512, 272), (1024, 304), (65536, 4336)):
        extents = []
        for part_size in sorted({depth, max(256, depth // 2)}):
            seen = [bytearray(depth) for _ in range(16)]
            wrong = 0
            for logical in range(depth):
                part, within = divmod(logical, part_size)
                iteration, local = divmod(within, 256)
                origin = part * (part_size // 256) * start_bytes + iteration * step_bytes
                block, lane = divmod(local, 8)
                for row, touched in enumerate(seen):
                    address = origin + 2 * ((block * 16 + row) * 8 + lane)
                    group, offset = divmod(address, 256)
                    actual_row, byte = divmod(offset, 16)
                    actual = group * 8 + byte // 2
                    require(actual_row == row and byte % 2 == 0 and actual < depth, 'A row or bounds')
                    touched[actual] = 1
                    wrong += actual != logical
            extent = old_extent if defective else depth
            require(all(touched == b'\1' * extent + b'\0' * (depth - extent) for touched in seen), 'K coverage')
            require(wrong == (16 * (depth - 256) if defective else 0), 'wrong source positions')
            extents.append(extent)
        print(f'K={depth} distinct A positions per row={extents[0]} (one or two equal parts where possible)')


def check(root, args):
    incumbent = (root / 'inc.s').read_text()
    edit = (root / 'edit.s').read_text()
    if args.against:
        from codex_review_sk4 import normalize

        prior = normalize((args.against / 'edit.s').read_text())
        require(normalize(incumbent) == normalize((args.against / 'inc.s').read_text()), 'incumbent changed')
        before = ['s_mul_i32 s12, s[sgprStreamKLocalStart], 256', 's_mov_b32 s[sgprGlobalReadIncsA+0], 512']
        after = ['s_mul_i32 s12, s[sgprStreamKLocalStart], 4096', 's_mov_b32 s[sgprGlobalReadIncsA+0], 8192']
        changes = [(left.split('//')[0].strip(), right.split('//')[0].strip())
                   for left, right in zip(prior.splitlines(), normalize(edit).splitlines(), strict=True) if left != right]
        require(changes == list(zip(before, after, strict=True)), 'not just the two A instructions')
        print('Normalized incumbent unchanged, exactly two expected A immediate changes')
    if args.log:
        verify_old_log(args.log, incumbent, edit)
    require(re.findall(r's_mul_i32 s\d+, (\d+), s\[sgprGSUSumIdx\]', incumbent) == ['4096', '256'], 'inc start')
    require(re.findall(r's_mov_b32 s\[sgprGlobalReadIncs([AB])\+0\], (\d+)', incumbent) ==
            [('A', '8192'), ('B', '512')], 'inc step')
    require([int(value) for value in re.findall(r'^\.set constStride[AB]L, (\d+)$', edit, re.M)] == [1, 1], 'stride')
    starts = re.findall(r's_mul_i32 s\d+, s\[sgprStreamKLocalStart\], (\d+)[^\n]*\n'
                        r's_mul_hi_u32 s\d+, s\d+, constStride([AB])L', edit)
    require([operand for _, operand in starts] == ['A', 'B'], 'start operands')
    start_a, start_b = [int(value) * 2 for value, _ in starts]
    steps = re.findall(r's_mov_b32 s\[sgprGlobalReadIncs([AB])\+0\], (\d+)', edit)
    require([operand for operand, _ in steps] == ['A', 'B'], 'step operands')
    step_a, step_b = [int(value) for _, value in steps]
    require(start_b == step_b == 512, 'unexpected B scaling')
    require([len(incorrect(8192, 8192)), len(incorrect(512, 8192)), len(incorrect(8192, 512))] ==
            [0, 128, 254], 'counterfactual')
    bad = incorrect(start_a, step_a)
    print('A/B start bytes per iteration', start_a, start_b, 'step bytes', step_a, step_b)
    print('second A start', 128 * start_a, 'expected', 1048576, 'wrong A window origins', len(bad), '/ 256')
    if args.expect_defect:
        require((start_a, step_a) == (512, 512) and bad == list(range(1, 256)), 'not the archived defect')
    else:
        require(not bad, 'bad swizzled A origins')
    check_k_coverage(start_a, step_a, args.expect_defect)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path)
    parser.add_argument('--expect-defect', action='store_true')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--assembly', type=Path, help='reuse inc.s and edit.s rather than generating them')
    source.add_argument('--generator', type=Path, help='trusted projects/hipblaslt/tensilelite snapshot')
    parser.add_argument('--against', type=Path, help='require the exact delta from these old inc.s and edit.s')
    args = parser.parse_args()
    if args.assembly:
        check(args.assembly, args)
    else:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            generate(root, args.generator)
            check(root, args)


if __name__ == '__main__':
    main()
