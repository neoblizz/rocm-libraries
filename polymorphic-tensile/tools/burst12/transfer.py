"""Usage: masked python3 -B -m burst12.transfer screen|availability|draw|prices|verify (C32, no device)."""

from collections import Counter
import sys

from burst11.receipts import git
from burst12 import equality, profile
from burst12.equality import IDENTITY, KIT, PUBLIC, hashes
from graph_origami.evidence import encode, parse, require, sha, unique
from perfwave9 import schedule, trace
from perfwave9.panel import compact
from sk11.packets import ARMS, UINT, check_call, decode, magic


STRATA = ('tree', 'parallel')
AXES = (*IDENTITY, 'problem')
CU = 256
SEEDS = dict(draw=1209501, order=1209502, repeat=1209503, tree=1209504, parallel=1209505)
BRANCH = 'origin/pt/codex-burst12'


def check_pair(row, arms, objects):
    """Verify both complete normalized wire images independently of the emitted packet text."""
    rows, cols, batch, depth = row['shape']
    height, width, step = row['macro']
    tiles = -(-rows // height) * -(-cols // width)
    iters = -(-depth // step)
    split = row['parts']
    recipe, capability = row['recipe'], row['internal']
    size = recipe['size']
    require(batch == 1 and row['frame'] and row['assignment'] in ('Hybrid', 'StaticGrid')
            and row['reduction'] in STRATA and 1 < split <= 8 and iters == row['iters']
            and tiles * split == row['grid'] <= CU and row['workspace'] == row['grid'] * height * width * 4
            and row['even'] == (iters % split == 0) and set(arms) == set(ARMS), 'not a P6.2 split')
    require(row['packed'] == 212 and row['segment'] == 216 and size['LocalSplitU'] == 1
            and size['globalAccumulation'] == size['workspaceSizePerElemC'] == 4 and size['globalSplitU'] == 0
            and size['clusterDim'] == [1, 1] and not size['adaptiveGemm'] and not size['useSubtileImpl']
            and size['CUOccupancy'] > 0 and size['waveNum'] * size['WavefrontSize'] == row['threads']
            and capability['perTileExtraIters'] and not capability['gsu'] and capability['version'] == 3
            and capability['staggerU'] == row['writable_su'] and not recipe['swizzleA'] and not recipe['swizzleB']
            and size['workGroupMappingXCCGroup'] == -1 and CU % size['workGroupMappingXCC'] == 0, 'unsupported main')
    lda = depth if recipe['transA'] == 'T' else rows
    ldb = cols if recipe['transB'] == 'T' else depth
    wgm = size['workGroupMapping'] or 6
    traversal = CU << 22 | size['workGroupMappingXCC'] << 16 | (wgm & 0xffff)
    strides = [rows, rows * cols]
    helper = None
    for arm in ARMS:
        item = arms[arm]
        parts = split if arm == 'S' else 1
        parallel = parts > 1 and row['reduction'] == 'parallel'
        grid = tiles * parts
        budget = 256 << 20 if arm == 'S' else 0
        require(item['flags'] == '111111' and item['uid'] == row['uid'] and item['pick'] == row['index']
                and item['gsu'] == 0 and item['grid'] == grid and item['budget'] == budget
                and item['workspace'] == (row['workspace'] if budget else 0) <= budget
                and item['reduction'] == ('parallel' if parallel else 'tree')
                and len(item['launches']) == 1 + parallel, 'wrong endpoint')
        header = [1, 0, traversal, grid, rows, cols, 1, depth, 1, 0, 2, 0, lda, rows * depth % UINT,
                  ldb, cols * depth % UINT, 0 if parallel else 6, 0]
        slots = [iters, *magic(iters), iters // parts, grid, parts if parallel else tiles]
        tail = [0x3f800000, 0, 4 if budget else 0, 0] + [4 if parallel else 3, 0] * 2 + strides * 2 + [0] * 17
        check_call(item['launches'][0], row['symbol'], grid, row['threads'], header + slots + tail)
        if parallel:
            helper = item['launches'][1]['symbol']
            abi = objects['helper_symbols'].get(helper, {})
            require(abi.get('packed') == 128 and abi['segment'] == 384, 'unbound conversion')
            vector = 1 if rows * cols <= 2048 else 4 if rows % 4 == 0 else 2 if rows % 2 == 0 else 1
            groups = -(-(rows * cols) // (256 * vector))
            post = [3, 0, 4, 0, 3, 0] + [0] * 4 + [0x3f800000] + [0] * 4 + strides * 3 + [0, rows, cols, 1, parts] + [0] * 6
            check_call(item['launches'][1], helper, groups, 256, post)
    return dict(row, arms=arms, tiles=tiles, wgm=wgm, helper=helper, code_object=objects['main'],
                helper_object=objects['helper'] if helper else None)


def inputs():
    folder, receipt = profile.cpu('m12-packets')
    require(receipt['cpu_only'] and not receipt['returncode'] and receipt['node_sha256'] == profile.binding()['node_sha256'],
            'masked solver binding')
    files = hashes(folder / 'files.sha256')
    sources = hashes(folder / 'sources.sha256')
    host = hashes(folder / 'objects.sha256')
    require(all(profile.sha(folder / name) == digest for name, digest in files.items())
            and all(profile.sha(folder / name) == digest == profile.sha(KIT / 'release' / name)
                    for name, digest in sources.items()), 'unverified solver bytes')
    build = parse((PUBLIC / 'equality-build.json').read_bytes())
    records, rows = [], []
    for number, proof in build.items():
        aliases = (KIT / (number + '.identities')).read_bytes()
        records.extend(parse(aliases))
        candidates = parse((KIT / (number + '.candidates')).read_bytes())
        query = ''.join(equality.query(row) for row in candidates).encode()
        require(proof['aliases'] == sha(aliases) and proof['host'] == host and sha(query) == proof['inputs']
                and query == (KIT / 'queries' / (number + '.in')).read_bytes()
                and query == (folder / f'reports/{number}.in').read_bytes(), 'query or build changed')
        first = (folder / f'reports/{number}.packets').read_bytes()
        require(first == (folder / f'reports/{number}.again').read_bytes()
                and all(not (folder / f'reports/{number}.{suffix}').read_bytes() for suffix in ('diagnostics', 'second')),
                'inconsistent solves')
        pairs = unique(decode(line) for line in first.decode().splitlines())
        require(list(pairs) == [(row['id'], arm) for row in candidates for arm in ARMS], 'unpaired solves')
        for row in candidates:
            arms = {arm: pairs[row['id'], arm] for arm in ARMS}
            rows.append(check_pair(row, arms, proof['objects']))
    require(len(records) == 5037 and len(rows) == len({row['id'] for row in rows}) == 428, 'frame drift')
    proof = dict(job=receipt['id'], receipt=profile.sha(folder / 'receipt.json'), sources=sources, files=files,
                 host=host, builds=profile.sha(PUBLIC / 'equality-build.json'), source=profile.sha(PUBLIC / 'equality-sources.json'),
                 candidates=sha(compact(rows)), records=sha(compact(records)))
    return records, rows, proof


def expand(sets, records):
    """Exclude whole connected components, including bridges via non-candidate solutions."""
    while True:
        count = sum(map(len, sets.values()))
        for row in records:
            if any(row[key] in sets[key] for key in IDENTITY):
                for key in IDENTITY:
                    sets[key].add(row[key])
        if sum(map(len, sets.values())) == count:
            return


def excluded(records):
    source = PUBLIC.parent / 'gfx950-11'
    files = {name: (source / (name + '.json')).read_bytes() for name in ('exposed', 'ga4-exposed', 'aliases')}
    aliases = parse(files['aliases'])['by_body']
    sets = {key: set() for key in AXES}
    for name in ('exposed', 'ga4-exposed'):
        for item in parse(files[name])['identities']:
            linked = aliases[item['body']]
            require(all(linked[key] == item[key] for key in ('numeric_uid', 'symbol')), 'different aliases')
            sets['problem'].update(item['problems'])
            row = dict(item, numeric_uid=str(int(item['numeric_uid'])), code=linked['code'])
            for key in IDENTITY:
                sets[key].add(row[key])
    require(len(aliases) == 56 and all(len(sets[key]) == 56 for key in IDENTITY)
            and len(sets['problem']) == 348, 'P5a masks changed')
    expand(sets, records)
    proof = dict(manifests={key: sha(data) for key, data in files.items()},
                 closure={key: dict(n=len(axis), sha256=sha(compact(sorted(axis)))) for key, axis in sets.items()})
    return sets, proof


def screen():
    records, rows, proof = inputs()
    blocked, masks = excluded(records)
    reasons = {}
    for row in rows:
        require(all(row[key] for key in AXES) and str(int(row['numeric_uid'])) == row['numeric_uid'], 'missing identity')
        for key in AXES:
            if row[key] in blocked[key]:
                reasons[row['id']] = 'exposed_' + key
                break
    available = [row for row in rows if row['id'] not in reasons]
    counts = {key: Counter(row[key] for row in available) for key in AXES}
    for row in available:
        for key in AXES:
            if counts[key][row[key]] > 1:
                reasons[row['id']] = 'duplicate_' + key
                break
    admitted = {row['id']: row for row in available if row['id'] not in reasons}
    detail = {}
    for row in rows:
        detail[row['id']] = dict({key: row[key] for key in (*AXES, 'reduction', 'file', 'assignment', 'helper')},
                                 proof=sha(compact(row)), refusal=reasons.get(row['id']))
    summary = {}
    for kind in STRATA:
        cohort = [row for row in rows if row['reduction'] == kind]
        files = Counter(row['file'] for row in admitted.values() if row['reduction'] == kind)
        summary[kind] = dict(frame=len(cohort), files=files, capped=sum(min(count, 12) for count in files.values()),
                             reasons=Counter(reasons.get(row['id'], 'accepted') for row in cohort))
    return admitted, dict(summary=summary, masks=masks, proof=proof, rows=detail)


def availability():
    from burst12 import rates95

    hardware = rates95.hardware()
    rows, report = screen()
    checked = (PUBLIC / 'equality-screen.json').read_bytes()
    require(checked == encode(report), 'different CPU frame')
    results = {}
    ready = {}
    for key, row in rows.items():
        bill = rates95.pair(row)
        reason = bill.get('abstain')
        if reason is None:
            ready[key] = row
        results[key] = dict(file=row['file'], reduction=row['reduction'], refusal=reason, hints=row['hints'],
                            endpoints=bill['endpoints'] if reason else None)
    summary = {}
    for kind in STRATA:
        files = Counter(row['file'] for row in ready.values() if row['reduction'] == kind)
        summary[kind] = dict(files=files, capped=sum(min(count, 12) for count in files.values()),
                             outcome=Counter(row['refusal'] or 'priced' for row in results.values() if row['reduction'] == kind))
    return ready, dict(screen=sha(checked), hardware=hardware, rows=results, summary=summary)


def command(row):
    rows, cols, batch, depth = row['shape']
    dtype, right, output = row['dtype'].split('/')
    require(dtype == right and batch == 1, 'unsupported command')
    case = dict(row, cell=dict(M=rows, N=cols, K=depth, batch=batch, dtype=dtype), out=output)
    ends = {}
    for arm in ARMS:
        item = row['arms'][arm]
        main, *post = item['launches']
        ends[arm] = dict(mode=1, force=0, wgm=0, mask=3, launches=[dict(main, space=item['workspace']), *post])
    result = schedule.command(case, ends, ['ST'])
    name, parsed, pairs = trace.decode(result)
    require(name == row['id'] and list(parsed) == list(ARMS) and pairs == ['ST'], 'unregistered comparison')
    for arm, (identity, space, launches, mask) in parsed.items():
        item = row['arms'][arm]
        require(mask == 3 and int(space) == item['workspace'] and identity.split() == [
            arm, str(row['index']), row['numeric_uid'], row['symbol']]
            and launches == ['PACK ' + ' '.join(map(str, [arm, index, call['symbol'], call['sha'], call['groups'], call['width']]))
                             for index, call in enumerate(item['launches'])], 'incorrect command or packets')
    return result


def ordered(values, method, group):
    return sorted(values, key=lambda value: sha(f'{SEEDS[method]}|{group}|{value}'.encode()))


def selection(ready):
    firsts, repeats, detail = [], [], {}
    for kind in STRATA:
        cases = {key: row['file'] for key, row in ready.items() if row['reduction'] == kind}
        order = ordered({'file:' + path for path in cases.values()}, 'draw', kind)
        files = {value[5:]: ordered([key for key, path in cases.items() if value == 'file:' + path], 'draw', kind)
                 for value in order}
        chosen = [bucket[index] for index in range(12) for bucket in files.values() if len(bucket) > index][:48]
        repeat = ordered(chosen, 'repeat', kind)[:(len(chosen) + 3) // 4]
        firsts.extend(chosen)
        repeats.extend(repeat)
        counts = Counter(cases[key] for key in chosen)
        detail[kind] = dict(files=counts, file_order=list(files), available=len(cases), count=len(chosen),
                            repeat=len(repeat), descriptive_only=len(chosen) < 32 or len(counts) < 5)
    require(all(len({ready[key][name] for key in firsts}) == len(firsts) for name in AXES), 'reused case')
    return ordered(firsts, 'order', 'all'), ordered(repeats, 'repeat', 'all'), detail


def frozen(name):
    path = 'polymorphic-tensile/graph/burst12/' + name
    raw = (PUBLIC / name).read_bytes()
    registry = parse(git('show', BRANCH + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(git('show', BRANCH + ':' + path) == raw and registry[path]['sha256'] == sha(raw), 'release not pushed')
    return parse(raw), sha(raw)


def draw():
    ready, report = availability()
    raw = (PUBLIC / 'equality-availability.json').read_bytes()
    require(raw == encode(report), 'availability changed')
    first, repeat, detail = selection(ready)
    rows = {key: ready[key] for key in first}
    jobs = {key: dict(release=row['file'], command=command(row)) for key, row in rows.items()}
    return dict(schema='burst12/transfer/1', binding=profile.binding(), seeds=SEEDS, first=first, repeat=repeat,
                summary=detail, rows=rows, jobs=jobs, jobs_sha256=sha(compact(jobs)), availability=sha(raw),
                primary='C32 per native S reduction; F0 minus zero; no pooled rescue; descriptive below 32 or five files',
                blocks=8, warm=4, hot=48, flags=dict(uso=1, gsu=0, queue=False, sm_target=0))


def prices():
    from burst12 import rates95

    plan, digest = frozen('equality-draw.json')
    require(plan == draw(), 'different release or draw')
    bills = {key: rates95.pair(row) for key, row in plan['rows'].items()}
    require(all(price['F0'] is not None for price in bills.values()), 'registered abstention: stop')
    return dict(schema='burst12/transfer-f0/1', draw=digest, jobs=plan['jobs_sha256'], hardware=rates95.hardware(),
                rows=bills, predicted='Origami fixup(T) - fixup(S); signed percentage 100(T/S - 1); zero baseline')


def main(action):
    if action in ('screen', 'availability'):
        return {'screen': screen, 'availability': availability}[action]()[1]
    if action == 'verify':
        from burst12.verify95 import verify

        return verify()
    require(action in ('draw', 'prices'), __doc__)
    return {'draw': draw, 'prices': prices}[action]()


if __name__ == '__main__':
    sys.stdout.buffer.write(encode(main(*sys.argv[1:])))
