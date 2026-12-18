"""Usage: masked python3 -B -m sweep12p.register SG2 [--write]; evaluator for sign12 G2."""

from collections import Counter
from math import isfinite
import subprocess

from eval10.timed import REGISTRY, blob
from eval12 import forecast, plan, pool, screen, sg2
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save


PIN = '9a5a755d7c1'
BRANCH = 'origin/pt/codex-sign12'
POLICY = 'graph/edits/codex-sign12-sign.json'
ORDER = '0dda644f70fe74cfc52eeeb5eda0f0b6e648e6b17d99e73bd834560e2acbb1ae'
SEED = 12006


def policy():
    git('merge-base', '--is-ancestor', PIN, BRANCH)
    name = 'polymorphic-tensile/' + POLICY
    raw = blob(PIN, name)
    record = parse(raw)
    require(sha(raw) == parse(blob(PIN, REGISTRY))[name]['sha256'] and record['method'] == 'P1+S'
            and record['P1_pin'] == forecast.P1 and record['decision']['seed'] == SEED
            and record['holdout']['ordered_ids'] == ORDER, 'unsealed or different sign edge')
    return record


def reserve():
    source = parse(verified(sg2.OUT, 'HEAD'))
    raw = sg2.PRIVATE.read_bytes()
    rows = parse(raw)
    require(sha(raw) == source['sha256'] == policy()['holdout']['reserve'] and len(rows) == 1000
            and sha(compact([row['id'] for row in rows])) == source['ordered_ids'] == ORDER
            and Counter(map(sg2.stratum, rows)) == source['selected']
            and Counter(row['natural'] for row in rows) == {2: 405, 4: 365, 8: 230}, 'SG2 reserve drift')
    return [dict(row, wire='x1', stratum=f"g{row['natural']}") for row in rows]


def terms():
    return dict(scope='SG2: all 1,000 reserved X1 GA3 removals, no filtering or replacement',
                methods=['P1', 'P1+S', 'F0', 'zero'], **policy()['decision'])


def registration(selection, write):
    blocked, entries, manifests, proof = selection
    rows = reserve()
    proof.update(G2=git('rev-parse', PIN), ordered_ids=ORDER, order='SG2 private reserve unaltered')
    plan.EXTENSIONS['SG2'] = ['x1']
    plan.CONTRACTS['SG2'] = terms()
    screen.SEEDS['SG2'] = SEED
    result = plan.register('SG2', [], write, (blocked, entries, manifests, proof, rows))
    require(sha(result['kernels.json']) == policy()['holdout']['kernels']
            and max(map(len, result.values())) < 5_000_000, 'SG2 directory drift or oversized')
    for suffix, data in result.items():
        if write:
            save(pool.path('SG2', suffix), data, True)
        print(suffix, len(data), sha(data))


def project(row, item, job):
    require(all(row[key] == item[key] for key in ('uid', 'problem', 'body', 'ga', 'natural', 'parts')) and
            job['packets_sha256'] == item['packets_sha256'], 'different SG2 pair')
    deltas = item['delta_pct']
    require(set(deltas) == {'P1', 'P1+S', 'zero'} and deltas['zero'] == 0, 'SG2 arms')
    for method in ['P1', 'P1+S']:
        before, after = (item['cycles'][arm][method] for arm in 'ST')
        require(all(isfinite(value) and value > 0 for value in (before, after)) and
                deltas[method] == 100 * (after / before - 1), 'SG2 endpoint drift')
    require(item['cycles']['T']['P1'] == item['cycles']['T']['P1+S'] and
            (item['abstain'] is None or deltas['P1'] == deltas['P1+S']), 'changed fallback or T')
    return deltas


def prices(config, witnesses):
    builder = policy()
    witness = witnesses['builder']
    require(witness['revision'] == git('rev-parse', PIN) and witness['branch'] == BRANCH and
            witness['pushed'] <= witnesses['registration']['pushed'], 'G2 publication')
    files = [pool.path('SG2', name) for name in ('plan.json', 'kernels.json', 'packets.tsv')]
    frame = parse(verified(files[0], 'HEAD'))
    require(frame['rows'] == reserve() and frame['forecast'] == witness['revision'], 'not sealed SG2')
    extra = [POLICY, 'graph/codex-sign12', 'graph/edits/codex-model12-p1.json']
    with forecast.archive(PIN, forecast.ARCHIVE + extra) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in builder['sources'].items()),
                'G2 archive drift')
        command = ['tools/sign12/cpu.sh', 'pricing', *files, '--power-cap-w', '750', '--cus', '304']
        raw = subprocess.check_output(command, cwd=root, env=env)
        data = parse(raw)
        require(data['policy_sha256'] == sha((root / POLICY).read_bytes()) and
                data['calibration'] == builder['calibration']['rates'] and data['control'] == forecast.P1 and
                data['plan_sha256'] == config['plan_sha256'] and data['packets_sha256'] == config['packets_sha256']
                and data['rows'].keys() == config['jobs'].keys(), 'different G2 inputs')
    with forecast.archive(forecast.P1, forecast.ARCHIVE) as (root, env):
        control, call = forecast.run_p1(root, env, [file.read_bytes() for file in files], False)
    require(control.keys() == data['rows'].keys(), 'incomplete F0')
    reference = {}
    for row in frame['rows']:
        case = row['id']
        item = data['rows'][case]
        project(row, item, config['jobs'][case])
        original = control[case]
        forecast.check_price(row, original, config['jobs'][case], False)
        require(original['predicted_delta'] == item['delta_pct']['P1'] and
                all(original['cycles'][arm]['Fp8'] == item['cycles'][arm]['P1'] for arm in 'ST'), 'P1 drift')
        reference[case] = dict(delta=original['delta_pct']['F0'],
                               cycles={arm: original['cycles'][arm]['F0'] for arm in 'ST'})
    return dict(data, panel='SG2', s_only=False, builder=builder, witnesses=witnesses,
                reference=reference, reference_call=call,
                jobs_sha256=sha(compact(config)), builder_output_sha256=sha(raw),
                gate_sha256=sha(verified(pool.path('SG2', 'gate.json'), 'HEAD')))
