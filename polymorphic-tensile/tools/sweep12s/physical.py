"""Usage: imported by sweep12p.register for C9 physical-envelope input verification."""

from functools import lru_cache
import subprocess

from graph_origami.evidence import ROOT, git, parse, require, sha, verified


PIN = '0e3ac22c6c2'


def blob(name):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{name}'], cwd=ROOT.parent)


@lru_cache(maxsize=1)
def supply():
    git('merge-base', '--is-ancestor', PIN, 'origin/pt/codex-cov12')
    ledger = parse(blob('orchestration/ledger/frozen.json'))
    edit = 'graph/edits/codex-cov12-x1f.json'
    raw = blob(edit)
    require(sha(raw) == ledger['polymorphic-tensile/' + edit]['sha256'], 'unfrozen C9')
    evidence = parse(raw)['evidence']
    data = blob(evidence['supply'])
    require(sha(data) == evidence['sha256'], 'C9 manifest drift')
    offer = parse(data)
    inputs = offer['inputs']
    require(offer['extension'] == 'x1' and offer['abi'] == 'abi1' and
            inputs['policy'] == sha(verified('graph/pricing/mi300x.json', '671aebfb541')) and
            inputs['original'] == sha(verified('graph/eval11/l4-plan.json', 'HEAD')), 'C9 source drift')
    rows = []
    for owner, batch in offer['batches'].items():
        raw = blob('graph/codex-cov12/' + batch['file'])
        require(sha(raw) == batch['sha256'] and len(parse(raw)) == batch['pairs'], 'C9 shard drift')
        for row in parse(raw):
            file = row['logic_file']
            check = offer['files'][file]
            require(check['owner'] == owner and check['digit'] == sha(file.encode())[0] and
                    check['d27']['refusals'] == 0 and row['stratum'] == 'X1-F' and row['wire'] == 'x1',
                    'C9 unbound row')
            rows.append(dict(row, allocation='X1-F'))
    require(len(rows) == len(offer['packet_hashes']) == 4011 and
            {row['id'] for row in rows} == offer['packet_hashes'].keys(), 'C9 packet inventory drift')
    return rows, offer, sha(data)
