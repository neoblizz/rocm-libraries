"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_oracle.py"""

from copy import deepcopy

import pytest

from cov12b import aux_control as control, aux_price, aux_veto, oracle, side
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


def test_veto_cannot_admit_a_passing_subset():
    veto = parse(aux_veto.OUT.read_bytes())
    assert not veto['admitted'] and veto['cpu_columns'] == aux_veto.columns()
    assert veto['cpu_columns']['sampled_rows'] == [0] and veto['cpu_columns']['positive_rows'] == 66
    assert veto['cpu_columns']['reference_E'] < 0 and veto['cpu_columns']['D'] == 0
    half, fp8 = control.CONTROLS
    assert veto['checks'][half]['failed'] == ['S', 'T'] and not veto['checks'][fp8]['failed']
    result = dict(rows=veto['checks'], replicates={}, run=dict(jobs_sha256=sha(oracle.JOBS.read_bytes())))
    with pytest.raises(ValueError, match='failed, timed'):
        oracle.verify_checks(result, veto)
    with pytest.raises(ValueError, match='incorrect blind cohort'):
        oracle.verify_checks(dict(result, rows={fp8: result['rows'][fp8]}), veto)


def test_b7_immutable_carrier_and_public_price():
    old, new = (parse(path.read_bytes()) for path in (control.JOBS, oracle.JOBS))
    assert old['jobs'] == new['jobs'] and old['plan_sha256'] == new['plan_sha256'] == sha(control.PLAN.read_bytes())
    assert {key for key in old['build'] if old['build'][key] != new['build'][key]} == {'probe', 'probe_source'}
    frame = parse(control.PLAN.read_bytes())
    text = control.PACKETS.read_text()
    forecasts = aux_price.prices(frame, text, power_cap_w=750, cus=304)
    assert set(forecasts) == set(control.CONTROLS) and not set(control.OFFERS).intersection(forecasts)
    assert forecasts == parse(control.EDIT.read_bytes())['predicted_delta'] == parse(oracle.EDIT.read_bytes())['predicted_delta']
    for case, bill in forecasts.items():
        assert bill['default'] == 'F0+E' and bill['delta_pct']['zero'] == 0 and bill['rate_sha256'] == aux_price.DIGEST
        assert bill['packets_sha256'] == new['jobs'][case]['packets_sha256']
        for arm in 'ST':
            service = bill['e_service'][arm]
            assert service['cycles'] > 0 and service['writer'] == ('main' if arm == 'S' else 'post')
            assert bill['cycles'][arm]['F0+E'] == bill['cycles'][arm]['F0'] + service['cycles']
    with pytest.raises(ValueError, match='unsupported device'):
        aux_price.prices(frame, text, power_cap_w=600, cus=304)


def test_e_tags_strides_relu_and_bias_required_on_both_arms():
    frame = parse(control.PLAN.read_bytes())
    packets = control.PACKETS.read_text()
    pairs = side.bind(frame, packets)
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        assert sha(compact(pairs[case])) == control.screen()['preflight']['packet_hashes'][case]
        for arm, item in pairs[case].items():
            for index, launch in enumerate(item['launches']):
                offset = 0 if index else (34 if row['scale_ab'] else 32)
                assert launch['raw'][offset] == 11
                positions = (0, 8, -16, -14) if index else (offset, offset - 4, offset + 2, offset + 6)
                for position in positions:
                    damaged = deepcopy(item['launches'])
                    damaged[index]['raw'][position] ^= 1
                    with pytest.raises(ValueError, match='arguments'):
                        side.validate(row, kernel, arm, item, damaged[0], damaged[1] if arm == 'T' else None)
