#!/usr/bin/env python3
"""Usage: codex_review_k38.py R22 CELL38 R54 (offline validation only; no timing)."""

import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from codex_review_cell38 import check_k_coverage
from codex_review_library import bodies, changed, closure, digest, encoded, link, read as unpack, unbundle
from codex_review_panel3 import ARMS, COMMON, TIME_KEYS, check_fields, discovery, read
from codex_review_queue import require
from codex_review_real3 import build, observed
from codex_review_records import call, inputs, problem, schedule


SNAPSHOT = 'beff62f1aa7fc07f0d099f46e4ecb202cac81064d7b41863616c0ddf771ca631'
OLD = '418efcbb809416f9e71a9cf44ec82e009de8dd13f81bca82379644f945f76d34'
CASES = {'3801': 256, '3802': 512, '3803': 1024, '3800': 65536}
PIN_IDS = {'pre': ('0uR2w7Fosk8y', '0ubQdyQrYJxr', '0ubQdyQt3LGE', '0ubQdyQtYMZI'),
           'post': ('0uR2w7Fosk8y', '0ubQaPnwamDf', '0ubQaPnxswrY', '0ubQaPnzIjOe')}


def libraries(root, folder, work):
    post = build(folder / 'ids942.csv', 942)[38]
    old, new = folder / 'lib942_prefix', folder / 'lib942'
    require(digest(old) == OLD, 'old build')
    bundles = unpack(old / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
    bundle, = bundles.values()
    require(list(bundles) == [0], 'prefix scope')
    codes = unpack(old / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    before, after = [unpack(directory / f'{bundle}.dat.zlib')['solutions'] for directory in (old, new)]
    require(len(before) == len(after) == len(codes) == 4, 'incomplete library')
    actual = unbundle(old / f'{bundle}.co', 942, work)
    require(actual.keys() == {pin['kernel'] for pin in post.values()}, 'unexpected prefix exports')
    pre = {}
    for position, (arm, left, right) in enumerate(zip(ARMS, before, after, strict=True)):
        expected = {'index'} if arm == 'inc' else {'index', 'solutionUid'}
        require(changed(left, right) == expected, (arm, 'changed library metadata', changed(left, right)))
        require(codes[left['solutionUid']] == position == left['index'] and right['index'] == position + 12,
                (arm, 'index map'))
        key = left['kernelName']
        pre[arm] = dict(name=left['name'], kernel=key, index=str(position), uid=encoded(left['solutionUid']))
        text = (root / f'replay/942_38_{arm}.s').read_text()
        if arm != 'inc':
            for prefix, fixed, defective in [('s_mul_i32 s12, s[sgprStreamKLocalStart], ', '4096', '256'),
                                             ('s_mov_b32 s[sgprGlobalReadIncsA+0], ', '8192', '512')]:
                require(text.count(prefix + fixed) == 1, 'immediate')
                text = text.replace(prefix + fixed, prefix + defective)
        source = work / 'old.s'
        source.write_text(text)
        expected = bodies(link(source, work))[key]
        require(actual[key].startswith(expected) and len(actual[key]) - len(expected) < 256
                and not any(actual[key][len(expected):]), (arm, 'prefix code mismatch'))
    closure(942, 38, {('38', arm): row for arm, row in zip(ARMS, before, strict=True)})
    print('pre and post: matching symbols, re-linked pre code by reverting two A immediates on B,Q,S')
    return {'pre': pre, 'post': post}


def fields(data, arm, depth):
    expected = schedule(data[1]['38',], 942, arm, int(data[0]['38', arm]['occupancy']))
    if depth != 65536:
        expected.update(selected='116', final='116', totalItems='116', allocated='no',
                        required='0 (0 B)', ideal='0 (0 B)', given='0 (0 B)')
        if arm.startswith('sk4'):
            expected.update(skTiles='0', skSplit='1' if depth == 256 else '2', partials='no', dynamicPartialsSlots='0')
    return expected


def validation_failure(block, pin, norm):
    outside, = re.findall(r'allclose check failed for D of gemm 0: (\d+) of 118784 elements ', block)
    require(0 < int(outside) <= 118784 and block.count('norm check failed') == 1, 'failure count')
    require(f'batch 0 has norm_error {norm}, at or above the limit of 0.1' in block, 'wrong failure')
    require(f"for solution 0 of 1 (library index {pin['index']}, kernel {pin['kernel']})" in block, 'failure identity')
    require(block.count('2 --verify check(s) failed; exiting with code 2 (--verify_strict)') == 1, 'strict status')
    return int(outside)


def frame(root, folder, data, side, meta, command, compiled):
    label = meta['cell']
    depth = CASES[label]
    require(command == data[2][38].replace('-k 65536 ', f'-k {depth} '), 'problem')
    request = problem(command)
    check_fields(meta, dict(guard='fail-closed-v3', parser='paren-aware-v2', common=COMMON, env='',
                            status='checked (see *_valid per arm)'), 'protocol')
    text = (folder / f'logs/cell{label}.log').read_text()
    pins = observed(root, text, data, 38)
    require(pins == compiled, 'compiled identity')
    for position, arm in enumerate(ARMS):
        pin = pins[arm]
        require(pin['uid'] == PIN_IDS[side][position] and int(pin['index']) == position + 12 * (side == 'post'),
                'recorded index/UID')
        check_fields(meta, {arm + '_' + key: value for key, value in
                            dict(uid=pin['uid'], index=pin['index'], symbol=pin['kernel'], probe_ok=1, rc=0,
                                 kernel=data[0]['38', arm]['name'], n_summaries=int(arm != 'inc')).items()}, 'pin')
    preamble, *sections = text.split('## ')
    require(not preamble, 'unexpected text')
    actions = ['discover'] + [f'{stage} {arm}' for stage in ('summary', 'validate') for arm in ARMS]
    result = []
    for section, action in zip(sections, actions, strict=True):
        header, block = section.split('\n', 1)
        arm = action.split()[-1]
        validate = action.startswith('validate')
        failed = side == 'pre' and depth > 256 and arm != 'inc' and validate
        require(header == f'{action} rc={2 if failed else 0}', 'stage/exit')
        if action == 'discover':
            discovery(block, meta, 942, request, pins['inc'], [pins['inc']])
            continue
        expected = None
        if not validate and arm != 'inc':
            expected = fields(data, arm, depth)
            policy = 'StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue'
            values = dict(requested=policy, effective=policy, strategy='StreamK', sk_ran=1, summary_ok=1,
                          launched=pins[arm]['kernel'], launched_ok=1)
            values.update({key.split('(')[0]: value for key, value in expected.items()})
            check_fields(meta, {arm + '_' + key: value for key, value in values.items()}, 'dispatch')
        row = call(block, 942, pins[arm], request, validate, expected, failed)
        if validate:
            norm = row['norm_error']
            require(meta[arm + '_valid'] == ('FAIL' if failed else 'pass') and meta[arm + '_norm_error'] == norm,
                    'reference status')
            outside = validation_failure(block, pins[arm], norm) if failed else None
            result.append((norm, outside))
    require(len(result) == 4 and len(set(result[1:])) == 1, 'SK error disagreement')
    print(side, depth, 'grid', meta['sk3_final'], 'workspace', meta['sk3_given'], 'inc', result[0][0],
          'SK norm', result[1][0], 'failed elements' if result[1][1] else 'strict pass', result[1][1] or '')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('libraries', type=Path)
    args = parser.parse_args()
    require(digest(args.archive) == SNAPSHOT, 'changed device evidence')
    data = inputs(args.root, 942)
    with TemporaryDirectory() as work:
        compiled = libraries(args.root, args.libraries, Path(work))
    commands = [line.split('|') for line in (args.archive / 'cells38_ksweep.txt').read_text().splitlines()]
    require([line[0] for line in commands] == list(CASES), 'command order')
    results = {}
    for side in PIN_IDS:
        folder = args.archive / ('k38' + side)
        require(read(folder / 'timing.csv', TIME_KEYS) == [], 'not validation-only')
        records = read(folder / 'meta.csv')
        require([row['cell'] for row in records] == list(CASES), 'metadata order')
        for record, command in zip(records, commands, strict=True):
            results[side, record['cell']] = frame(args.root, folder, data, side, record, command[1], compiled[side])
    for label in CASES:
        before, after = results['pre', label], results['post', label]
        require(before[0] == after[0] and len(set(after)) == 1, 'displayed norms')
    check_k_coverage(512, 512, True)
    check_k_coverage(8192, 8192, False)
    print('72 calls, 32 validations, 9 before failures, 0 after; no bitwise or timing result')


if __name__ == '__main__':
    main()
