"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/ga2r12/test_pricing.py. Old SG, no labels."""

import pytest

from eval10 import panel
from eval12.forecast import packets_for
from ga2r12 import pricing
from ga2r12.exposed import SOURCES
from graph_origami.evidence import parse, verified
from model12 import pricing as parent


@pytest.fixture(scope='module')
def sample():
    def read(suffix):
        return verified('graph/eval12/sg-' + suffix, SOURCES['SG'][0])

    plan = parse(read('plan.json'))
    panel.attach_kernels(plan, read('kernels.json'))
    rows = [next(row for row in plan['rows'] if (row['ga'], row['natural']) == category)
            for category in ((2, 2), (2, 1), (3, 2))]
    cases = {row['id'] for row in rows}
    frame = dict(plan, rows=rows, kernels={row['uid']: plan['kernels'][row['uid']] for row in rows})
    text = packets_for(read('packets.tsv'), cases).decode('ascii')
    return frame, text, parent.bind(frame, text), parse(read('prices.json'))['rows']


def test_clock_projection_never_routes_an_addition_or_ga3(sample):
    frame, _, packets, prices = sample
    removal, *others = frame['rows']
    case = removal['id']
    quote, reason = pricing.clock_projection(frame, removal, packets[case], prices[case])
    assert reason is None and quote['predicted_pct'] == prices[case]['delta_pct']['Fp8']
    assert quote['cycles'] == [prices[case]['cycles'][arm]['Fp8'] for arm in 'ST']
    assert quote['shape']['workspace'] == packets[case]['S']['launches'][1]['space'] > 0
    for row in others:
        case = row['id']
        assert pricing.clock_projection(frame, row, packets[case], prices[case]) == (None, 'not_ga2_removal')


def test_no_clock_on_bf16_or_a_new_contract(sample):
    frame, _, _, prices = sample
    row = frame['rows'][0]
    price, kernel = prices[row['id']], frame['kernels'][row['uid']]
    outside = dict(row, cell=dict(row['cell'], dtype='bf16', dtypeB='bf16'))
    assert pricing.abstention(frame, outside, kernel, price) == 'not_two_fnuz'
    assert pricing.abstention(frame, dict(row, scale_ab='Vector'), kernel, price) == 'outside_x1_scalar'
    assert pricing.abstention(frame, row, kernel, dict(price, native_fallback=None)) == 'different_post_contract'
    assert pricing.abstention(frame, row, kernel, dict(price, predicted_delta=None)) == 'unpriced_parent'


@pytest.mark.parametrize('position', [0, 1, 2])
def test_packet_change_fails_instead_of_fallback(sample, position):
    frame, text, _, _ = sample
    lines = text.splitlines()
    index = [index for index, line in enumerate(lines) if line.split()[0] == frame['rows'][0]['id']][position]
    fields = lines[index].split()
    fields[6] = str(int(fields[6]) + 1)
    lines[index] = ' '.join(fields)
    with pytest.raises(ValueError):
        parent.bind(frame, '\n'.join(lines))


def test_swapped_or_wrong_cost_fails_instead_of_fallback(sample):
    frame, _, packets, prices = sample
    row = frame['rows'][0]
    case = row['id']
    price = prices[case]
    for bad in (dict(price, packets_sha256='0' * 64), dict(price, delta_pct=dict(price['delta_pct'], Fp8=0)),
                dict(price, predicted_delta=0), dict(price, default='Fp8')):
        with pytest.raises(ValueError):
            pricing.clock_projection(frame, row, packets[case], bad)


def test_clock_quotes_bind_replayed_costs_and_keep_abstentions(sample, monkeypatch):
    frame, text, packets, prices = sample
    cases = [row['id'] for row in frame['rows']]

    def frozen(plan, bound, *, power_cap_w, cus):
        assert plan == frame and bound == packets and (power_cap_w, cus) == (750, 304)
        return [(case, prices[case], None, None) for case in cases]

    monkeypatch.setattr(parent, 'calculate', frozen)
    quotes = pricing.clock_quotes(frame, text, power_cap_w=750, cus=304)
    assert list(quotes) == cases
    for case, quote in quotes.items():
        source, target = quote['cycles']['GA2R']
        assert quote['delta_cycles']['GA2R'] == target - source
        assert quote['P1'] == prices[case]['predicted_delta']
        assert quote['packets_sha256'] == prices[case]['packets_sha256']
        if case == cases[0]:
            assert quote['abstain'] is None and quote['GA2R'] == prices[case]['delta_pct']['Fp8']
        else:
            assert quote['abstain'] == 'not_ga2_removal' and quote['GA2R'] == quote['P1']
            assert quote['cycles']['P1'] == quote['cycles']['GA2R']
    cases.pop()
    with pytest.raises(ValueError, match='incomplete'):
        pricing.clock_quotes(frame, text, power_cap_w=750, cus=304)


def test_missing_price_is_not_a_fallback(sample):
    frame, _, packets, prices = sample
    row = frame['rows'][1]
    case = row['id']
    with pytest.raises(ValueError, match='missing P1'):
        pricing.clock_quote(frame, row, packets[case], dict(prices[case], predicted_delta=None))
    with pytest.raises(ValueError, match='changed P1'):
        pricing.clock_quote(frame, row, packets[case], dict(prices[case], predicted_delta=99999))
