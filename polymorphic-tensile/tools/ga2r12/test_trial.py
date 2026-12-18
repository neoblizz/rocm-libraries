"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/ga2r12/test_trial.py. Synthetic only."""

import pytest

from eval11.stream_plan import keys
from ga2r12 import trial
from graph_origami.evidence import sha
from perfwave9.panel import compact


def option(index):
    cell = dict(arch='gfx942', dtype='fp8', dtypeB='bf8', batch=1, layoutA='natural', MT0=32, MT1=16, M=32, N=16)
    return dict(id=f'row{index}', uid=f'0u{index + 1}', body=f'body{index}', code=f'code{index}',
                symbol=f'sym{index}', problem=f'problem{index}', logic_file=f'file{index % 4}', wire='x1',
                ga=2, natural=2, parts=1, cell=cell, out='fp8', tiles=1, arch='gfx942', scale_ab='Scalar',
                noise_cell='GA2/g>1', allocation='X1-F' if index % 2 else None)


def register(options):
    prior = option(10000)
    blocked = {field: {value} for field, value in zip(trial.IDENTITY, keys(prior), strict=True)}
    catalog = [keys(item)[:4] for item in [*options, prior]]
    return trial.draw(options, blocked, catalog)


def test_alias_closure_then_file_first_without_top_up():
    options = [option(index) for index in range(trial.MINIMUM)]
    prior = option(10000)
    alias = dict(option(5001), code=prior['body'])
    indirect = dict(option(5002), symbol=alias['symbol'])
    old_shape = dict(option(5003), problem=prior['problem'])
    full = options + [prior, alias, indirect, old_shape]
    plan = register(full)
    assert len(plan['rows']) == trial.MINIMUM and len(plan['replicate']) == 50
    assert register(list(reversed(full))) == plan
    clean = register(options)
    assert clean['closed'] != plan['closed']
    assert dict(clean, closed=plan['closed']) == plan
    with pytest.raises(ValueError, match='supply'):
        register(full[1:])
    with pytest.raises(ValueError, match='non-X1'):
        register([*options, dict(option(5004), natural=1, parts=2)])


def test_reject_unjoined_predecessor_or_alias_uid():
    options = [option(index) for index in range(trial.MINIMUM)]
    prior = dict(option(10000), uid=options[0]['uid'])
    blocked = {field: {value} for field, value in zip(trial.IDENTITY, keys(prior), strict=True)}
    catalog = [keys(item)[:4] for item in options]
    with pytest.raises(ValueError, match='supply'):
        trial.draw(options, blocked, catalog)
    for wrong in (prior['uid'], '01', 1):
        with pytest.raises(ValueError, match='numeric UID'):
            trial.draw(options, dict(blocked, uid={wrong}), catalog)
        with pytest.raises(ValueError, match='numeric UID'):
            trial.draw(options, blocked, [*catalog, (wrong, *keys(prior)[1:4])])


def fixture():
    plan = register([option(index) for index in range(trial.MINIMUM)])
    labels, quotes = [], {}
    for index, row in enumerate(plan['rows']):
        observed = -10. if index < 100 else (25. if index >= 120 else -0.1)
        first = dict(observed=observed, floor=1.)
        case = row['id']
        fields = {name: row[name] for name in trial.IDENTITY}
        quotes[case] = dict(**fields, P1=30., GA2R=observed, abstain=None)
        labels.append(dict(**fields, case=case, ga=2, natural=2, parts=1, logic_file=row['logic_file'],
                           pair='ST', launches=[2, 1], workspace_bytes=[4096, 0], first=first,
                           repeat=first if case in plan['replicate'] else None, observed=observed,
                           between_pp=0., resolved=abs(observed) > 1.))
    return plan, quotes, labels


def test_joint_primary_keeps_unresolved_in_denominator():
    result = trial.evaluate(*fixture())
    assert result['passed'] and result['sign']['calls']['precision'] == 100 / 120
    assert result['sign']['calls']['unresolved'] == 20 and result['sign']['difference'] == .2
    assert result['magnitude']['interval95'][1] < 0
    assert result['all']['n'] == sum(cell['n'] for cell in result['logic_file'].values()) == 500
    small = result['verification_descriptive']['budgets']['10']
    assert small['area'] == small['structural'] == small['captures']['GA2R'] == 50
    assert small['random_expected'] == 10


def test_registration_rejects_reordered_plan_and_alias_or_history_drift():
    plan = register([option(index) for index in range(trial.MINIMUM)])
    assert trial.registered(plan) == plan['rows']
    collision = dict(plan['joint'], hits=dict(plan['joint']['hits'], code=1))
    for changed in (dict(plan, rows=plan['rows'][::-1]), dict(plan, replicate=plan['replicate'][:-1]),
                    dict(plan, joint=collision), dict(plan, closed='')):
        with pytest.raises(ValueError):
            trial.registered(changed)
    rows = plan['rows']
    rows[0]['code'] = rows[1]['body']
    with pytest.raises(ValueError, match='alias collision'):
        trial.registered(dict(plan, rows_sha256=sha(compact(rows))))


def test_blind_inputs_reject_replaced_kernel_or_launch_bytes():
    plan = register([option(index) for index in range(trial.MINIMUM)])
    kernels = compact({row['uid']: {} for row in plan['rows']})
    packets = b'synthetic stream'
    raw = compact(dict(plan, packets_sha256=sha(packets), kernels_sha256=sha(kernels)))
    assert len(trial.inputs(raw, kernels, packets)['kernels']) == len(plan['rows'])
    with pytest.raises(ValueError, match='launch stream'):
        trial.inputs(raw, kernels, packets + b' ')
    with pytest.raises(ValueError, match='kernel directory'):
        trial.inputs(raw, kernels + b' ', packets)


@pytest.mark.parametrize('wins,unresolved,gate', [(16, 0, 'recall'), (51, 49, 'precision'), (0, 0, 'lower_positive')])
def test_threshold_equality_or_undefined_is_not_a_sign_pass(wins, unresolved, gate):
    rows = [dict(observed=-10, resolved=index < 100, predicted_pct={'GA2R': -1 if index < wins or index >= 100 else 0})
            for index in range(100 + unresolved)]
    result = trial.sign_test(rows, 'GA2R', trial.SEEDS['sign'], prior_gates=True)
    assert result['calls']['calls'] == wins + unresolved
    assert not result['gates'][gate] and not result['passed']


def test_all_fallback_is_not_a_trial_success():
    plan, quotes, labels = fixture()
    for quote in quotes.values():
        quote.update(abstain='outside', GA2R=quote['P1'])
    result = trial.evaluate(plan, quotes, labels)
    assert result['abstentions'] == 500 and result['magnitude']['interval95'] == [0., 0.]
    assert not result['passed'] and result['sign']['calls']['precision'] is None


def test_magnitude_alone_does_not_pass():
    plan, quotes, labels = fixture()
    for quote in quotes.values():
        quote['GA2R'] = max(0., quote['GA2R'])
    result = trial.evaluate(plan, quotes, labels)
    assert result['magnitude']['upper_below_zero'] and not result['sign']['passed'] and not result['passed']


def test_reject_partial_wrong_identity_or_resolution():
    plan, quotes, labels = fixture()
    with pytest.raises(ValueError, match='invalid'):
        trial.join(dict(plan, abi='abi4p'), quotes, labels)
    for altered in (labels[:-1], labels[::-1], [dict(labels[0], resolved=False), *labels[1:]],
                    [dict(labels[0], launches=[1, 1]), *labels[1:]]):
        with pytest.raises(ValueError):
            trial.join(plan, quotes, altered)
    quote = quotes[labels[0]['case']]
    quote['abstain'] = 'changed'
    with pytest.raises(ValueError, match='fallback'):
        trial.join(plan, quotes, labels)
