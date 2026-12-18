"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10."""

from ga3_10.contract import FROZEN, JOBS, MANIFEST, PRICES
from ga3_10.frame import PARTS
from graph_origami.evidence import parse, unique
from perfwave9.trace import decode


def test_every_incumbent_is_paired_on_exactly_four_distinct_packets():
    contract = parse(FROZEN.read_bytes())
    jobs = parse(JOBS.read_bytes())['jobs']
    observers = parse(MANIFEST.read_bytes())
    prices = unique((row['case'], row) for row in map(parse, PRICES.read_bytes().splitlines()))
    assert len(jobs) == len({item['body'] for item in observers.values()}) == 528
    assert prices.keys() == observers.keys() == jobs.keys()
    assert len(set(contract['replicas'])) == 54 and set(contract['replicas']) <= jobs.keys()
    for case, job in jobs.items():
        row = prices[case]
        assert row['uid'] == job['uid'] and row['body'] == observers[case]['body']
        name, arms, pairs = decode(job['command'])
        assert name == case and not pairs and len(arms) == 4
        for parts, (_, _, launches, mask) in zip(PARTS, arms.values(), strict=True):
            launch, = launches
            assert mask == 3 and launch.split()[3:] == [observers[case]['symbol'], row['arms'][str(parts)]['packet'],
                                                        str(parts * job['tiles']), str(job['width'])]
        assert len({arm['packet'] for arm in row['arms'].values()}) == 4


def test_observer_sites_are_ordered_and_separate_switches():
    copies = parse(MANIFEST.read_bytes())
    for copy in copies.values():
        sites = copy['sites']
        assert copy['sgprs'] <= 92
        assert 0 < sites['start'] < sites['main'] < sites['ready'] < sites['fenced'] < sites['skip']
        assert sites['skip'] < sites['winner'] < sites['reduced'] < sites['direct'] < sites['exit'] < copy['bytes']
        if 'fast' in sites:
            assert sites['start'] < sites['fast'] < sites['fast_exit'] < sites['main']
        assert all(0 <= begin < end <= copy['bytes'] for begin, end in copy['regions'].values())
