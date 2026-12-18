#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.aux_link [--write]. R170 metadata, no new selection."""

import argparse

from cov12b import aux_control as control, aux_price, aux_supply, census, checks, oracle, oracle_replay
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import save


B8 = 'dcdacefea5398398fa909bbb050032f60eada18d'
S32 = 'b737ffd12883f8bdd3d95e5eada05a408fcab831'
EDIT = checks.EDIT / 'codex-cov12b-e-link.json'


def addendum():
    note = git('show', S32 + ':polymorphic-tensile/notes/codex-sweep12s.md').split('## S32 —', 1)[1]
    require('release **all unclaimed 8–f files** to codex-sweep12p' in note and 'digit-a Half NN' in note,
            'different B8 handoff')
    parents, offers = {}, {}
    for name in aux_supply.CLASSES:
        edit = checks.EDIT / f'codex-cov12b-{name}.json'
        source = verified(edit, B8)
        parent = parse(source)
        evidence = control.seal(edit, B8)
        raw = verified(census.OUT / f'supply-{name}.json', B8)
        document = parse(raw)
        require(sha(raw) == evidence['sha256'] and parent['predicted_delta']['rates'] == aux_price.DIGEST
                and parent['measured_delta'] is None, 'changed B8 evidence')
        parents[parent['id']] = dict(path=edit.relative_to(ROOT).as_posix(), sha256=sha(source),
                                     supply_sha256=sha(raw), closure=evidence['closure'])
        for row in document['rows']:
            case = row['id']
            original = document['files'][row['logic_file']]
            require(case not in offers and original['fresh'] == [case], 'different B8 case')
            offers[case] = dict(parent=parent['id'], original_owner=original['owner'], digit=original['digit'],
                                owner_at_B8='codex-sweep12p', packets_sha256=document['packet_hashes'][case],
                                writer_support=document['writer_support'][case])
    first, second = [parse(verified(parent['path'], B8)) for parent in parents.values()]
    require(offers.keys() == set(control.OFFERS) and first['predicted_delta'] == second['predicted_delta'] and
            first['edges'] == second['edges'] and first['nodes'] == second['nodes'], 'not a common metadata delta')
    service = checks.EDIT / 'codex-cov12b-aux-service.json'
    require(control.seal(service, aux_price.SERVICE)['table'] == aux_price.DIGEST, 'different E service')
    return dict(schema='cov12b/edge-addendum/1', id=EDIT.stem, structural_changes=[],
                regime='B8 only: gfx942 304 CU 750 W, strict static GA2 1->2, batch 1, ReLU + bias, Half E',
                scope='Metadata union with the two B8 edit IDs. No new registration, prediction, files or credit.',
                ops=['expose existing EPILOGUE node and perf:EPILOGUE->TIME edge on both parent records'],
                nodes=first['nodes'] + ['EPILOGUE'], edges=first['edges'] + ['perf:EPILOGUE->TIME'],
                graph_path=first['graph_path'] + '; ' + first['predicted_delta']['graph_path'],
                predicted_delta=first['predicted_delta'], measured_delta=None, additional_files=0,
                evidence=dict(pin=B8, parents=parents, offers=offers, handoff=S32, service=aux_price.SERVICE,
                              service_sha256=sha(verified(service, aux_price.SERVICE)),
                              oracle_sha256=sha(verified(oracle.EDIT, oracle_replay.PIN)),
                              source=sha((checks.TOOLS / 'aux_link.py').read_bytes())))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    raw = encode(addendum())
    save(EDIT, raw, cli.parse_args().write)
    print(EDIT.name, sha(raw))
