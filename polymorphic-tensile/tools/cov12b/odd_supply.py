"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.odd_supply [--preview|--write]. No prices."""

import argparse
from collections import Counter

from cov12b import aux_control, aux_link, census, checks, directory, odd, odd_control as control, odd_live, odd_price
from cov12b import odd_replay, odd_scan, odd_service, route
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


GATED = 'b15be1243d91b40c1c5b40487ef9ff1f18e83a67'
PRIOR = census.OUT / 'supply-gradient_B.json'
OUT = census.OUT / 'supply-gradient_B-odd.json'
EDIT = checks.EDIT / 'codex-cov12b-gradient_B-odd.json'


def proof(blocked, closure):
    frame, digest = control.registered(GATED)
    row, = frame['rows']
    gate = parse(verified(control.GATE, GATED))
    captures = verified(odd_replay.OUT, GATED)
    odd_replay.verify(parse(captures), gate)
    seal = aux_control.seal(control.EDIT, odd_replay.PIN)
    require(closure['plans'][control.PLAN.relative_to(ROOT.parent).as_posix()] == dict(rows=1, sha256=digest)
            and not closure['rechecked'] and str(uid_number(row['uid'])) in blocked['uid']
            and all(row[key] in blocked[key] for key in ('symbol', 'body', 'code', 'problem')),
            'public B9 control not closed')
    jobs = parse(verified(control.JOBS, odd_replay.PIN))
    packets = odd.bind(frame, verified(control.PACKETS, odd_replay.PIN).decode('ascii'))
    require(jobs['plan_sha256'] == digest == seal['plan'] and jobs['jobs'][row['id']]['command'] ==
            odd.command(row, packets[row['id']], ['ST']), 'changed control command')
    return row, jobs['build'], dict(registration=digest, jobs=seal['jobs'], seal=odd_replay.PIN, gate=sha(compact(gate)),
                                    captures=sha(captures), admitted=8, verifier=seal['modules'], archive=seal['archive'],
                                    replay=sha(verified(checks.TOOLS / 'odd_replay.py', GATED)))


def decisions(blocked, exposed, offer):
    original = parse(verified(PRIOR, aux_control.SCREEN))
    require(not original['rows'] and original['counts']['keys'] == 24 and len(original['files']) == 6,
            'changed B4 negative')
    files = original['files']
    source = directory.population()
    for path, table in directory.read({key: source[key] for key in files}).items():
        record = files[path]
        require(record['header'] == table.header, 'different gradient table')
        for (shape, index, issue), item in zip(table.choices, record['decisions'], strict=True):
            current, _ = checks.inspect(table, shape, index, issue, blocked)
            require(list(shape) == item['key'] and index == item['index'] and current['uid'] == item['uid']
                    and set(item['hits']) <= set(current['hits']), 'different B4 key')
            item.update(b4_reason=item['reason'], current_hits=current['hits'])
            problem = f'gfx942|{shape[0]}|{shape[1]}|{shape[3]}|{shape[2]}'
            if current['hits']:
                item['reason'] = 'prior_exposure'
                if item['uid'] == exposed['uid'] and problem == exposed['problem']:
                    item.update(reason='public_control', id=exposed['id'])
                elif problem == exposed['problem']:
                    item['reason'] = 'same_problem_as_control'
            else:
                require(problem == offer['problem'] and current['instruction'] == [32, 32, 8, 1]
                        and item['b4_reason'] == 'exact_pattern_or_split_depth', 'unaccounted fresh key')
                if item['uid'] == offer['uid']:
                    require(path == offer['logic_file'] and index == offer['index'], 'wrong NN offer')
                    item.update(reason='fresh', id=offer['id'], split_bytes_with_bias=1050624)
                    record['fresh'].append(offer['id'])
                else:
                    item.update(reason='same_problem_as_offer', offer=offer['id'])
        record['reasons'] = Counter(item['reason'] for item in record['decisions'])
    return files


def tranche(revisions):
    report = control.screen()
    blocked, entries, closure = route.closure(revisions)
    exposed, build, evidence = proof(blocked, closure)
    closure['plus_offers'] = odd_service.reserve(blocked, entries)
    frame = odd_scan.subset(report['diagnostic'], odd.OFFER)
    row, = frame['rows']
    case = row['id']
    require(fresh.fresh(row, blocked), 'later reservation intersects the NN offer; no replacement')
    closure['joint'] = route.confirm(frame, blocked, entries)
    stream, cut = odd_scan.packets(frame)
    raw, receipt, tasks = odd_live.serialize(frame, report['preflight'])
    require(stream == raw and cut['packet_hashes'][case] == tasks[case]['packets_sha256']
            and cut['interface'] == report['preflight']['interface'] == parse(control.PLAN.read_bytes())['preflight']['interface']
            and all(receipt[key] == build[key] for key in ('hip', 'host', 'libraries', 'pack', 'pack_source', 'probe',
                    'probe_source', 'releases', 'helpers')), 'different gradient interface, helper or live verifier')
    size = frame['kernels'][row['uid']]['recipe']['size']
    require(size['VectorWidthA'] == 2 and size['VectorWidthB'] == 1 and size['grvwB'] == 8
            and report['static_opcodes'][row['uid']]['v_dot2_f32_f16'] == 136, 'unpriced NN bias vector')
    files = decisions(blocked, exposed, row)
    counts, original = checks.summary(files), files[row['logic_file']]
    require(counts['unlocked'] == counts['pairs'] == 1 and original['fresh'] == [case]
            and original['owner'] == 'codex-sweep12s' and original['digit'] == sha(row['logic_file'].encode())[0] == 'b',
            'wrong original partition')
    s32 = git('show', aux_link.S32 + ':polymorphic-tensile/notes/codex-sweep12s.md').split('## S32 —', 1)[1]
    require('release **all unclaimed 8–f files** to codex-sweep12p' in s32, 'missing pool handoff')
    inputs = dict(builder=GATED, proofs=evidence, source=sha((checks.TOOLS / 'odd_supply.py').read_bytes()),
                  model=report['inputs']['model'], policy=report['inputs']['policy'], service=control.SERVICE,
                  profile=report['profile'], screen=sha(compact(report)), modules=report['inputs']['builder'],
                  price=sha(verified(checks.TOOLS / 'odd_price.py', control.SERVICE)), sweep_inputs='identity plans only',
                  original=report['inputs']['original'], service_edit=sha(verified(odd_service.EDIT, control.SERVICE)))
    return dict(frame, schema='cov12b/supply/1', registration=False, files=files, counts=counts, closure=closure,
                selector=cut['d27'], build=receipt, packet_hashes=cut['packet_hashes'], inputs=inputs, proof_case=exposed['id'],
                interface=cut['interface'], probe=odd_live.PROBE, prior=PRIOR.relative_to(ROOT).as_posix(),
                handoff=dict(pin=aux_link.S32, from_owner=original['owner'], owner_at_offer='codex-sweep12p', digit='b'),
                scope='B9G carrier only. Full D/dBias gate on NN itself, then P1 F0+B, F0 and zero. Not timed coverage.')


def edit(document):
    prediction = dict(method=odd_price.METHOD, comparator=['F0', 'zero'], graph_path=odd_price.PATH,
                      delta='(Origami F0(T) + B(T)) - (Origami F0(S) + B(S))',
                      percent='100 * ((F0(T) + B(T)) / (F0(S) + B(S)) - 1)',
                      numeric='sweep only after successful live admission, freeze before timing')
    return dict(schema='cov12b/binding/1', id=EDIT.stem, structural_changes=[],
                ops=['bind B9 odd Half B gradient', 'USO1 both arms', 'same GA2 GSU 1->2', 'add perf:EPILOGUE->TIME'],
                regime='MI300X gfx942 304 CU 750 W batch=1, NN 512x256x1023',
                nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'EPILOGUE', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:EPILOGUE->TIME'],
                graph_path='incumbent -> D18 + packet + D27 + service gates -> ' + odd_price.PATH,
                predicted_delta=prediction, measured_delta=None, evidence=dict(supply=OUT.relative_to(ROOT).as_posix(),
                sha256=sha(compact(document)), counts=document['counts'], closure=document['closure']['closed'],
                handoff=document['handoff'], inputs=document['inputs']))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = cli.parse_args()
    result = tranche(checks.tips() if args.write or args.preview else parse(OUT.read_bytes())['closure']['tips'])
    print(result['closure']['closed'], result['closure']['joint'], result['counts'], result['packet_hashes'])
    for file, data in ((OUT, compact(result)), (EDIT, encode(edit(result)))):
        if not args.preview:
            save(file, data, args.write)
        print(file.name, sha(data), len(data))
