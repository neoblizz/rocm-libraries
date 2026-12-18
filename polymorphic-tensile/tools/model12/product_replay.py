"""Usage: tools/model12/cpu.sh product_replay GF|L15 (separate product binding process)."""

from collections import Counter
import sys

from eval10 import panel
from eval11 import release
from graph_origami.evidence import parse, require, sha
from model12.replay import artifact, history
from perfwave9.panel import compact


def gf():
    from add11 import g1_price, g1_wire

    frame, receipt, documents, proof = history('GF')
    panel.attach_kernels(frame, artifact('GF', 'kernels.json'))
    raw = artifact('GF', 'packets.tsv')
    packets = g1_wire.bind(frame, raw.decode('ascii'))
    rows, _, refused = g1_price.price(frame, packets)
    require(not refused and rows == documents[release.ADD]['rows'], 'GF replay drift')
    actual = release.project(frame, proof['plan_sha256'], sha(raw), documents,
                             sha(compact({case: sha(compact(pair)) for case, pair in packets.items()})))
    require(actual == receipt['rows'], 'GF projection drift')
    return dict(proof, packets_sha256=sha(raw), projection_sha256=sha(compact(actual)),
                matched={'F0': len(actual)}, status='descriptive only')


def stream():
    from sk11 import price, project

    frame, receipt, documents, proof = history('L15')
    source, rows, bills = project.source()
    original = documents['codex-sk11']['rows']
    require(receipt['rows'].keys() == original.keys() == {row['id'] for row in frame['rows']}, 'L15 coverage')
    matched = Counter()
    for case, expected in original.items():
        row = rows[case]
        bill = price.pair(row)
        require(bill == bills[case], 'K4 changed')
        projection = project.project(row, bill, source['caveat'])
        require(all(expected[key] == value for key, value in projection.items())
                and receipt['rows'][case] == {'F0': bill['F0']['delta_pct'], 'zero': 0.}, 'L15 replay drift')
        matched[row['kind']] += 1
    require(matched == {'parallel': 168, 'tree': 88}, 'changed L15 strata')
    return dict(proof, bound_sha256=source['bound_sha256'], matched=matched,
                projection_sha256=sha(compact(receipt['rows'])))


if __name__ == '__main__':
    sys.stdout.buffer.write(compact({'L15': stream, 'GF': gf}[sys.argv[1]]()))
