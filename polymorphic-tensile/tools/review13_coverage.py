#!/usr/bin/env python3
"""Usage: OPTGRAPH_SCORER=... python3 -B polymorphic-tensile/tools/review13_coverage.py (masked CPU, repo root).

Put the integrated utilities, tensilelite, rocisa, and the Track A session
on PYTHONPATH. For an archive, set REVIEW_GIT_BIN to the directory with
the archive revision shim. Only exposed E1c fixtures; no verification or delivery.
"""

from collections import Counter
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from review13_e2 import E1C, blob, full_key, margin, pinned, require


def main():
    require(os.environ.get('HIP_VISIBLE_DEVICES') == '-1', 'mask GPUs')
    import replay_autogsu
    from optgraph.__main__ import plan_edits, score_edits
    from optgraph.bench import KEY_COLUMNS, bench_argv, check_case
    from optgraph.ranking import rank

    freeze = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    evidence = json.loads(blob('f449f43dc71', 'graph/claude-steer-12/e1c-result.json'))['evidence']
    roster = json.loads(pinned(E1C / 'bench.json', freeze['roster_sha256']))
    witnesses = replay_autogsu.fixtures()
    wins = {}
    for index, identifier in enumerate(roster['order']):
        label = f'{index:03}'
        pins = evidence['per_row'][label]
        record = json.loads(pinned(E1C / f'run/records/{label}.json', pins['record_sha256']))
        if margin(record['pairs_us']) is None:
            continue
        case = roster['cases'][identifier]
        uid = case['solution_uid']
        require(record['edit_id'] == identifier and index == witnesses[uid][0] == case['index'], 'join')
        listing = pinned(E1C / f'run/slots/{label}/0-S.log', pins['logs_sha256'][0]).decode()
        names = dict(re.findall(r'^\s*--(Solution name|kernel name):\s*(.+?)\s*$', listing, re.M))
        command = case['argv'][0]
        binding = dict(key=full_key(command, KEY_COLUMNS), solution_uid=uid,
                       solution_index=int(command[command.index('--solution_index') + 1]),
                       solution_name=names['Solution name'], kernel_name=names['kernel name'].split(';')[0].strip())
        wins[uid] = binding, case['argv']

    require(len(wins) == 113, 'historical win count')
    if os.environ.get('REVIEW_GIT_BIN'):
        os.environ['PATH'] = os.environ['REVIEW_GIT_BIN'] + os.pathsep + os.environ['PATH']
    counts, statuses, ids, additions = Counter(), Counter(), set(), []
    selected = {uid: witnesses[uid] for uid in wins}
    with TemporaryDirectory(dir=Path(replay_autogsu.__file__).parent) as directory:
        for index, name, raw, uid, natural, target, cell in replay_autogsu.restrict(selected):
            path = Path(directory) / name
            path.write_bytes(raw)
            args = SimpleNamespace(logic=path, edits=None, edit_id_scheme=None, scores=None,
                                   scorer=os.environ['OPTGRAPH_SCORER'], backend='all')
            hashes = {}
            plan = plan_edits(args, hashes)
            scores = score_edits(args, hashes, plan)['scores']
            edit, = [row for row in plan['edits'] if row['param'] == 'GlobalSplitU']
            binding, commands = wins[uid]
            require((edit['solution_id'], edit['from'], edit['to']) == (uid, natural, target), 'edit')
            check_case(binding, 'gfx942', edit, plan['source'])
            pair = bench_argv(edit, binding['key'], solution_index=binding['solution_index'])
            require(pair * 5 == commands, 'command drift')
            statuses.update((score['backend'], score['status']) for score in scores
                            if score['edit_id'] == edit['id'])
            require(edit['id'] in rank(plan['edits'], scores, include_additions=True)[1], 'not runnable')
            default = rank(plan['edits'], scores)[1]
            if edit['id'] not in default:
                additions.append(index)
            else:
                require(default[0] == edit['id'], 'removal not first')
            ids.add(edit['id'])
            counts[cell, 'AutoGSU' in edit['derived_changes']] += 1
    require(len(ids) == 113 and sorted(additions) == [21, 87], 'coverage drift')
    print('cells and auto marker:', sorted(counts.items()))
    print('scores:', sorted(statuses.items()))
    print('admitted', len(ids), 'default', len(ids) - len(additions), 'opt-in', sorted(additions))


if __name__ == '__main__':
    main()
