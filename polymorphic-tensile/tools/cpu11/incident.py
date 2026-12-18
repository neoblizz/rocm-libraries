"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.incident --write|--check. W1 ENOSPC, hashes only."""

import argparse
from pathlib import Path

from cpu11 import forecast, support, w2
from graph_origami.evidence import encode, parse, publish, require, sha, verified


REFUSAL = forecast.EDIT_PATH.with_name('codex-cpu11-w-incomplete.json')
PIN = '28a9dbf62e9eec8de1907d141436945267419e18'
DIGESTS = {'gate/receipt.json': '436ee70ed99a2959cb6f5abae61823e25595d336e781bda6e03e603bbcd1f4ab',
           'first/receipt.json': 'df8770d5eb199e7d296b2be458fc5eaa51430e0916290641db0e98a224070855',
           'repeat/s000.stdout': 'cf1e6e4a464aec8ff96e12d226a74b0cd3ce97c53435a212ce04b36d80ee3f27',
           'repeat/s000.stderr': '9d0fb13c4a7f5378224b5f82019a45ee7894bd2b2e836c98ac33d2093c94342d',
           'repeat/s001.stderr': '3c9ebc5f4b741e44c11fb73e3a5d7732ec9b8ac2d1a79c82d2b5d590f6933e84',
           'repeat/s001.stdout': '7c5d5ae915c6221b170d763acf0cb838c19bcb4b7fa26a8889658a33f4bd7238'}


def reason(stdout, stderr):
    lines = stdout.splitlines()
    require(len(lines) == 2 and lines[0].startswith(b'DEVICE ') and lines[1].startswith(b'PICK 5097 '),
            'not the pre-binding interruption')
    require(b'LLVM ERROR: IO failure on output stream: No space left on device' in stderr, 'not storage failure')
    return 'LLVM ENOSPC after PICK; no BIND, SLOT or valid postcheck for the repeat chunk.'


def incident():
    directory = support.DATA / 'local'
    require({name: sha((directory / name).read_bytes()) for name in DIGESTS} == DIGESTS, 'pilot packet changed')
    repeat = directory / 'repeat'
    require({path.name for path in repeat.iterdir()} == {Path(name).name for name in DIGESTS
                                                        if name.startswith('repeat/')}, 'extra attempts')
    message = reason((repeat / 's001.stdout').read_bytes(), (repeat / 's001.stderr').read_bytes())
    record = parse(verified(forecast.EDIT_PATH, w2.FREEZE))
    require(record['measured_delta'] is None, 'pilot already scored')
    record['acquisition'] = dict(attempt='W1', revision=PIN, forecast=w2.FREEZE, status='refused', reason=message,
                                 primary_processes=4, repeat_ended=['s000'], repeat_interrupted=['s001'],
                                 not_attempted=['s002', 's003'], postcheck=False, hashes=DIGESTS,
                                 eligible_for_any_score=False, grants_registration=False)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    publish(REFUSAL, encode(incident()), parser.parse_args().write)
