"""Usage: masked python3 -B -m sweep12p.e1b freeze|publish|score [--write]. S48, separate record."""

import argparse
from pathlib import Path

from eval10.release import origin_push
from eval12 import pool
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12p import e1_release, e1_score


FILE = e1_release.OUT / 'e1b-freeze.json'
DATA = e1_release.DATA


def freeze():
    previous = verified(e1_release.FILE, 'HEAD')
    result = parse(previous)
    require(result['flags'].pop() == '1' and result['flags'][-1] == '--use_gpu_timer', 'different parent')
    raw = (DATA / 'e1b-pilot.json').read_bytes()
    pilot = parse(raw)
    job = result['rows'][0]
    for arm in 'ST':
        proof = pilot[arm]
        require(proof['argv'] == job['flags'][arm] + result['flags'] and proof['code'] == 76 and
                proof['stages'] == job['witness'][arm]['stages'], 'different preflight')
    result['sources']['e1b_run.sh'] = sha((ROOT / 'tools/sweep12p/e1b_run.sh').read_bytes())
    result.update(schema='sweep12p/e1b-freeze/1', panel='E1b', original=sha(previous), pilot=pilot,
                  pilot_sha256=sha(raw), scorer=sha(verified(e1_release.OUT / 'e1-scorer.sha256', 'HEAD')))
    return compact(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'publish', 'score'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    raw = freeze()
    save(FILE, raw, args.write and args.action == 'freeze')
    print(sha(raw))
    if args.action == 'publish':
        pin = git('log', '--diff-filter=A', '--format=%H', '--', str(FILE.relative_to(ROOT.parent)))
        require(raw == verified(FILE, pin), 'not published')
        receipt = dict(publication=origin_push(pool.branch('P01'), pin), sha256=sha(raw))
        save(DATA / 'e1b-witness.json', compact(receipt), True)
    elif args.action == 'score':
        e1_score.FILE = FILE
        e1_score.DATA = DATA / 'e1b'
        e1_score.TIMED = DATA / 'e1b-timed'
        result = e1_score.score()
        result.update(schema='sweep12p/e1b-score/1', panel='E1b')
        save(e1_release.OUT / 'e1b-result.json', compact(result), args.write)
        print({key: value for key, value in result.items() if key not in ('publication', 'rows', 'windows')})


if __name__ == '__main__':
    main()
