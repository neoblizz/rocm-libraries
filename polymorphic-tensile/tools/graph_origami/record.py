"""Usage: PYTHONPATH=tools python3 -m graph_origami.record [--write]. F graph record, no labels."""

import argparse
from datetime import datetime, timezone

from graph_origami import device
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified


FROZEN_EDIT = ROOT / 'graph/edits/codex-origami-frozen.json'
PATHS = {
    'concentration': ['clamp:USO1->StaggerU', 'der:StaggerU->SU_eff', 'der:SU_eff->K_START_SPREAD',
                      'der:K_START_SPREAD->CHANNEL_DIVERSITY', 'perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING',
                      'perf:CHANNEL_CAMPING->TIME'],
    'reuse': ['clamp:USO1->StaggerUMapping', 'perf:StaggerUMapping->SHARED_OPERAND_REUSE',
              'perf:SHARED_OPERAND_REUSE->TIME'],
}


def graph_record(raw, timestamp):
    panel = device.frame()
    forecasts = parse(raw)
    receipt = forecasts['receipt']
    device.verify_plan(forecasts, panel, verified(device.BUILD, receipt['model_commit']))
    graph = parse(verified(GRAPH))
    lookup = {edge['id']: edge for edge in graph['edges']}
    edges = sorted({key for path in PATHS.values() for key in path} | {'clamp:USO1->strideShift'})
    nodes = sorted({lookup[key][field] for key in edges for field in ('source', 'target')})
    predictions = []
    for index, (case, row) in enumerate(zip(panel['rows'], forecasts['rows'], strict=True)):
        require(case['edit'] == 'add_node(USO,mode=1)' and not case['base'], 'unexpected F edit')
        predictions.append(dict(id=case['id'], uid=row['uid'], cell=case['cell'], stratum=case['family'],
                                starts=case['starts'], arm='traffic', pred_pct=row['delta_pct']['traffic'],
                                predicted_delta=row['delta_pct'], measured_delta=None, paths=PATHS,
                                closure=row['closure'], evidence=f'graph/origami/fresh-predictions.json:{index + 4}'))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id='codex-origami-frozen',
                model_commit=receipt['model_commit'], frozen_at=timestamp, status='frozen before measurement',
                edit='add_node(USO,mode=1)', nodes=nodes, edges=edges, regime='F; gfx1201, f16 NN/TN, GSU=1',
                estimand='100*(edited-reference)/reference cycles; joint price, not a sum over edges',
                limits='S3(b) diagnostic only; active vs inactive by distinct starts. No substitution.',
                source_sha256=sha(raw), registration=device.REGISTRATION, predictions=predictions)


def record(write):
    timestamp = datetime.now(timezone.utc).isoformat() if write else parse(FROZEN_EDIT.read_bytes())['frozen_at']
    publish(FROZEN_EDIT, encode(graph_record(device.PREDICTIONS.read_bytes(), timestamp)), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    record(parser.parse_args().write)
