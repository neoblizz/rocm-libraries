"""Usage: masked P1 archive: python3 -B -m cov12b.odd_price PLAN KERNELS PACKETS --power-cap-w 750 --cus 304."""

from functools import lru_cache
from math import ceil, isfinite
import sys
from unittest.mock import patch

from busyrate9 import predict
from cov12b import odd
from graph_origami import backend
from graph_origami.evidence import require, unique
from model12 import pricing


METHOD = 'F0+B'
PATH = 'GlobalSplitU -> longest K -> dot2 + LDS -> bias writer + PostGSU -> EPILOGUE -> TIME'


@lru_cache(maxsize=1)
def rates():
    """Use the same offline gfx942 hardware constructor as P1, not a measured panel clock."""
    api = backend.binding(predict.NATIVE)
    device = api.get_hardware_for_arch(api.architecture_t.gfx942, **backend.HARDWARE['gfx942'])
    require(device.N_CU == 304 and device.mem3_perf_ratio == 4e9 / (2.1 / 1.5 * 1e6)
            and tuple(device.mem_bw_per_wg_coefficients) == (0., .015, 0.), 'different P1 memory service')
    return dict(native=predict.NATIVE, cus=device.N_CU, simds=4, wave=64, lanes=16, lds_bytes_per_clock=128,
                sector_bytes=128, mem3_bytes_per_clock=device.mem3_perf_ratio, fraction_per_wg=.015)


def traffic(count, writers, profile):
    require(count > 0 and 0 < writers <= profile['cus'], 'unsupported bias traffic')
    return count / (profile['mem3_bytes_per_clock'] * min(1., writers * profile['fraction_per_wg']))


def endpoint(row, kernel, item):
    """Add serialized, no-overlap service on the critical WG; useful bias traffic is not D traffic."""
    odd.identity(row, kernel)
    profile, size = rates(), kernel['recipe']['size']
    cols, depth, unroll = (row['cell'][name] for name in ('N', 'K', 'DU'))
    parts, calls = item['gsu'], item['launches']
    require(parts in (1, 2) and len(calls) == parts and calls[0]['width'] == profile['wave'] * profile['simds']
            and calls[0]['groups'] == 4 * parts and size['macroTile'][1] == cols and (parts == 1 or
            calls[1]['groups'] == cols // 2 and calls[1]['width'] == 256), 'unpriced gradient geometry')
    wave_clock = profile['wave'] // profile['lanes']
    _, inst_cols, inst_depth, _ = size['matrixInstruction']
    wave_tile = cols // (inst_cols * size['WaveGroup'][1])
    partials = profile['wave'] // inst_cols
    longest = ceil(ceil(depth / unroll) / parts) * unroll
    dots = longest // inst_depth * wave_tile * (inst_cols * inst_depth // profile['wave'] // 2)
    vector = min(max(cols // kernel['threads'], size['VectorWidthA']), size['grvwB'])
    require(partials == 2 and wave_tile == 4 and vector in (1, 2, 4) and not size['grvwB'] % vector,
            'unpriced gradient vectorization')
    lds = 2 * partials * cols * 4
    store = row['bias_bytes'] if parts == 1 else row['bias_workspace']
    terms = dict(reset=wave_tile * wave_clock, dot2=dots * wave_clock, lds=lds / profile['lds_bytes_per_clock'],
                 fold=vector * (partials - 1 + int(parts == 1)) * wave_clock, write=traffic(store, parts, profile))
    helper = 0
    if parts == 2:
        helper = cols * (parts + 1) * profile['sector_bytes']
        terms.update(helper_fold=(parts + 1) * wave_clock, helper_transfer=traffic(helper, calls[1]['groups'], profile))
    require(all(isfinite(value) and value > 0 for value in terms.values()), 'nonpositive bias service')
    return dict(longest_issued_k=longest, dot2_per_wave=dots, main_vector=vector, lds_bytes_per_owner=lds,
                main_store_bytes=store, helper_sector_bytes=helper, terms=terms, cycles=sum(terms.values()))


def extend(row, kernel, arms, parent):
    require(parent['default'] == 'F0' and parent['predicted_delta'] == parent['delta_pct']['F0']
            and parent['delta_pct']['zero'] == 0 and parent['path'] and parent['uid'] == row['uid'], 'wrong B parent')
    extra = {arm: endpoint(row, kernel, arms[arm]) for arm in 'ST'}
    costs = {arm: dict(values, **{METHOD: values['F0'] + extra[arm]['cycles']}) for arm, values in parent['cycles'].items()}
    delta = 100 * (costs['T'][METHOD] / costs['S'][METHOD] - 1)
    require(isfinite(delta) and delta > -100 and all(costs[arm][METHOD] > costs[arm]['F0'] > 0 for arm in 'ST'),
            'invalid marginal B charge')
    return dict(parent, cycles=costs, delta_pct=dict(parent['delta_pct'], **{METHOD: delta}), default=METHOD,
                predicted_delta=delta, base_method='F0', b_service=extra, profile=rates(), path=parent['path'] + '; ' + PATH)


def prices(frame, text, *, power_cap_w, cus):
    bound = odd.bind(frame, text)
    rows = unique((row['id'], row) for row in frame['rows'])
    require(all(row['uid'] in (odd.CONTROL, odd.OFFER) for row in rows.values()), 'no alternate layout')
    parent = pricing.calculate(frame, bound, power_cap_w=power_cap_w, cus=cus)
    return unique((case, extend(rows[case], frame['kernels'][rows[case]['uid']], bound[case], item))
                  for case, item, _, _ in parent)


if __name__ == '__main__':
    require('--screen-s' not in sys.argv, 'no S-only bias screening')
    with patch.object(pricing, 'prices', prices):
        pricing.main()
