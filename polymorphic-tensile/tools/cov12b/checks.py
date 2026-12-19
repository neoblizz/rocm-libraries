"""Usage: imported by cov12b.unreleased and cov12b.outputs. Source, D18 and split guards only."""

from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import subprocess

from cov12 import census as residual, history as joint
from cov12b import census, directory
from eval10 import library, strata
from eval12 import history, screen
from graph_origami.backend import cache_hint
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9 import inline
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from tcov11 import serial
from xcov11 import inventory as packed


OWNER = 'codex-cov12b'
PEER = 'codex-cov12'
EQ = 'polymorphic-tensile/graph/codex-cov12/eq-aliases.json'
EQ_SHA = 'cd85613f0ffe2b541872244ef6325fd09f958eeb0e83e2b5f62e3abea6262e1d'
ALIASES = census.OUT / 'aliases.json'
TOOLS = Path(__file__).parent
EDIT = ROOT / 'graph/edits'


def tips():
    return dict(joint.tips(), **{OWNER: git('rev-parse', 'origin/pt/' + OWNER)})


def bridges(entries, additions):
    """Component IDs can change. A bridge must join two *different* old components."""
    def tokens(records):
        for number, symbol, body, code in records:
            yield 'uid', number
            yield 'symbol', symbol
            yield 'text', body
            yield 'text', code

    new_tokens = set(tokens(additions))
    shared = new_tokens.intersection(tokens(entries))
    old = screen.components(entries)
    expanded = screen.components(entries + additions)
    parents = defaultdict(set)
    for number, previous in old.items():
        parents[expanded[number]].add(previous)
    merges = {number: sorted(group) for number, group in parents.items() if len(group) > 1}
    return dict(shared_tokens=len(shared), old_components=len(set(old.values())),
                expanded_components=len(set(expanded.values())), bridges=merges)


def close(revisions, aliases, recheck=None):
    """Retain E4, SG2, all plan rows and cross-extent transitive aliases. Never expand via shape."""
    require(revisions.keys() == set(joint.BRANCHES) | {OWNER}, 'missing D18 tip')
    blocked, entries, _, proof = joint.closure({key: revisions[key] for key in joint.BRANCHES})
    pending = dict(recheck or {})
    for path, digest, rows in joint.plans(OWNER, revisions[OWNER]):
        if path in pending:
            require(path.endswith('-plan.json') and digest == pending.pop(path), 'different recheck')
            continue
        fresh.include(blocked, rows)
        proof['plans'][path] = dict(sha256=digest, rows=len(rows))
    require(not pending, 'missing control registration')
    raw = subprocess.check_output(['git', 'show', revisions[PEER] + ':' + EQ], cwd=ROOT.parent)
    require(sha(raw) == EQ_SHA and sha(compact(aliases)) == directory.CATALOG, 'changed D18 catalog')
    peer = parse(raw)
    proof['joint_catalog'] = bridges(entries, peer + aliases)
    entries.extend(peer)
    entries.extend(aliases)
    fresh.close(blocked, entries)
    axes = {key: blocked[key] for key in fresh.packets.KEYS}
    proof.update(tips=revisions, rechecked=recheck or {}, catalogs={EQ: EQ_SHA, str(ALIASES.relative_to(ROOT.parent)):
                 directory.CATALOG}, alias_counts={OWNER: len(aliases), PEER: len(peer)}, closed=history.digest(axes),
                 counts={key: len(values) for key, values in axes.items()})
    return blocked, entries, proof


def inputs(*modules):
    paths = ('tools/model12/pricing.py', 'graph/pricing/mi300x.json')
    prior = ('tools/cov12/history.py', 'tools/eval12/history.py', 'tools/eval12/gaps.py', 'tools/eval12/preflight.py',
             'tools/sk11/fresh.py', 'tools/tcov11/serial.py', 'tools/xcov11/inventory.py', 'tools/eval10/library.py',
             'tools/eval10/strata.py', 'tools/perfwave9/inline.py', 'tools/tcov11/tables.py', 'tools/steer8/build_libs.sh',
             'graph/codex-tcov11/frontier.json', history.ARTIFACT.relative_to(ROOT).as_posix(),
             *(f'graph/codex-tcov11/{name}-dense.json' for name in ('side', 'mixed', 'equality', 'epilogue')))
    return dict(model=residual.MODEL, base=directory.BASE, t0=census.PIN, catalog=directory.CATALOG,
                source_tree=parse(verified(census.INDEX, directory.BASE))['source_tree'],
                census=sha(verified(census.INDEX, directory.BASE)), residual=sha(verified(residual.OUTPUT, census.PIN)),
                policy={key: sha(verified(key, residual.MODEL)) for key in paths},
                pinned={key: sha(verified(key, directory.BASE)) for key in prior},
                builder={key: sha((TOOLS / key).read_bytes()) for key in
                         ('census.py', 'directory.py', 'checks.py', *modules)}, sweep_inputs='identity plans only')


def exposure(item, shape, blocked):
    rows, cols, batch, depth = shape
    recipe, abi = item['recipe'], item['abi']
    values = dict(uid=str(uid_number(recipe['uid'])), symbol=recipe['symbol_sha256'], body=abi['body'],
                  code=abi['code'], problem=f'gfx942|{rows}|{cols}|{depth}|{batch}')
    hits = [key for key, value in values.items() if value in blocked[key]]
    require(len(set(hits) & set(fresh.ID)) in (0, 4), 'incomplete alias closure')
    return hits


def physical(shape, item):
    """Independent of history. Only the legacy allocation test may fall through to F."""
    if shape[2] != 1:
        return 'batch', None
    empty = dict(problem=set(), macro=set())
    if item['recipe']['swizzleA'] or item['recipe']['swizzleB']:
        reason, row = packed.candidate(shape, item, empty)
    else:
        reason, row = library.candidate(shape, item, empty)
    if reason != 'allocation_bound':
        return ('L' if row else reason), row
    reason, row = strata.candidate(shape, item, empty)
    if row is None:
        return reason, None
    split = max(row['natural'], row['parts'])
    if row['ga'] == 3 and row['tiles'] * item['sync_per_wg'] > 409600 * 16:
        return 'synchronizer_capacity', None
    if split not in ((2,) if row['ga'] == 2 else (2, 4, 8)):
        return 'outside_frozen_split_counts', None
    refusal = inline.refusal(row, split)
    if refusal:
        return refusal, None
    return 'F', row


def inspect(table, shape, index, issue, blocked):
    item = table.items[index]
    recipe, abi = item['recipe'], item['abi']
    size = recipe['size']
    group = size['workGroupMappingXCCGroup']
    guard = packed.schedule if table.entry['source_reason'] == 'sparse_or_swizzled' else serial.guard
    schedule = guard(item, {})
    domain, row = physical(shape, item)
    hits = exposure(item, shape, blocked)
    audit = dict(key=shape, index=index, uid=recipe['uid'], source_issue=issue, schedule=schedule,
                 physical=domain, hits=hits, ga=size['globalAccumulation'], gsu=size['globalSplitU'],
                 limits=item['limits'], control=item['internal']['gsu'], threads=item['threads'],
                 instruction=size['matrixInstruction'], wgm=size['workGroupMapping'],
                 xcc=[size['workGroupMappingXCC'], group], hints=[cache_hint(size, side) for side in 'AB'],
                 mbsk=item['mbsk'], service=serial.service_guard(item), packed=abi['packed'],
                 depth_u=size['depthU'], matrix_tile=[*size['macroTile'][:2], size['depthU']])
    if row:
        row['novel_macro'] = row['macro'] not in blocked['macro']
        row['cell']['dtypeB'] = item['dtypeB']
        row.update(logic_file=table.header['path'], code=abi['code'], stratum=domain,
                   scale_ab=item['scale_ab'], scale_cd=item['scale_cd'], bias=item['bias'])
        row['id'] = 'cov12b-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16]
        split = max(row['natural'], row['parts'])
        audit.update(pair=[row['natural'], row['parts']], logical=4 * shape[0] * shape[1] * split,
                     padded=4 * row['tiles'] * prod(size['macroTile']) * split)
        require(fresh.fresh(row, blocked) == (not hits), 'inconsistent exposure')
    return audit, row


def file_record(table, decisions):
    header = table.header
    require(len(decisions) == header['keys'], 'incomplete key accounting')
    return dict(header=header, interface=table.entry['interface'], tranche=table.entry['tranche'],
                **residual.partition(header['path']), decisions=decisions,
                reasons=Counter(item['reason'] for item in decisions), fresh=[])


def summary(files):
    return dict(files=len(files), keys=sum(item['header']['keys'] for item in files.values()),
                reasons=sum((Counter(item['reasons']) for item in files.values()), Counter()),
                unlocked=sum(bool(item['fresh']) for item in files.values()),
                pairs=sum(len(item['fresh']) for item in files.values()),
                files_by_owner=Counter(item['owner'] for item in files.values() if item['fresh']))


def emit(name, document, ops, write, *, prediction=None):
    path = census.OUT / f'supply-{name}.json'
    raw = compact(document)
    require(len(raw) < 5_000_000 and document['registration'] is False and
            len(document['rows']) == document['counts']['pairs'] and bool(prediction) == bool(document['rows']),
            'inconsistent binding release')
    save(path, raw, write)
    record = dict(schema='cov12b/binding/1', id=f'codex-cov12b-{name}', ops=ops, structural_changes=[],
                  regime='MI300X gfx942, 304 CU, 750 W, batch=1, USO=1, ' + name,
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'TIME'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  graph_path='incumbent -> D18 + packet + D27 + service gates -> GSU -> grid and reduction -> TIME',
                  predicted_delta=prediction, measured_delta=None,
                  evidence=dict(supply=str(path.relative_to(ROOT)), sha256=sha(raw), counts=document['counts'],
                                closure=document['closure']['closed'], inputs=document['inputs']))
    save(EDIT / f'codex-cov12b-{name}.json', encode(record), write)
    print(name, sha(raw), document['counts'], flush=True)
