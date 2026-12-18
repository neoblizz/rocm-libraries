"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_manifest.py (tracked evidence only)."""

from collections import Counter, defaultdict

from cover11 import admit, census, price, report
from graph_origami.evidence import ROOT, parse, sha


EDITS = ROOT / 'graph/edits'
PANELS = ('L3', 'L4', 'L5', 'L6', 'L7')
EXTENSIONS = tuple(dict.fromkeys(admit.EXTENSIONS.values()))


def receipts():
    return [parse(raw) for raw in (ROOT / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines()]


def test_every_exposed_batch_has_an_untimed_gate_and_receipt():
    ledger = receipts()
    plans = list(census.OUT.glob('x*-plan.json'))
    assert len(plans) == 8
    for plan in plans:
        tag = plan.stem.removesuffix('-plan')
        gate = census.OUT / (tag + '-gate.json')
        entry, = [item for item in ledger if item.get('kind') == 'cover11-' + tag + '-gate']
        assert entry['sha256'] == sha(gate.read_bytes())
        assert entry['checks'] == 8 * len(parse(plan.read_bytes())['rows'])
        assert entry['timings'] == entry['failed'] == 0


def test_each_source_increment_once_not_once_per_draw():
    source = parse(census.OUTPUT.read_bytes())
    files = {path: item for path, item in source['files'].items() if item['reason'] == census.PASS}
    coverage = Counter({key: source['screened'][key] for key in report.AXES})
    schedules = Counter()
    tested = Counter()
    for extension in EXTENSIONS:
        artifact = (census.OUT / (extension + '-exclusions.json')).read_bytes()
        added = parse(artifact)
        guard = parse((EDITS / f'codex-cover11-{extension}-interface.json').read_bytes())
        assert guard == report.record(added, dict(coverage))
        assert guard['evidence']['sha256'] == sha(artifact)
        for release in added['releases'].values():
            for table in release['tables'].values():
                path = 'gfx942/GridBased/' + table['file']
                assert path not in files
                files[path] = source['files'][path]
                assert (files[path]['solutions'], files[path]['keys']) == (table['kernels'], table['keys'])
        coverage.update(guard['counts']['added_source_and_serialized'])
        schedules.update(guard['counts']['admitted_schedules'])
        totals = census.totals(files)
        assert coverage == {key: totals[key] for key in report.AXES}
        tested.update(guard['correctness'])
    assert coverage == dict(files=119, solutions=121863, exact_keys=31895396)
    assert schedules == dict(files=89, solutions=96198, exact_keys=25719191)
    assert tested == dict(files=89, exposed_cases=133, distinct_texts=133, passed=1064, failed=0)


def test_forecast_to_observation_chain_and_disjoint_first_passes():
    registry = parse((ROOT / 'orchestration/ledger/frozen.json').read_bytes())
    ledger = receipts()
    blocked = defaultdict(set)
    for extension in EXTENSIONS:
        proofs = parse((census.OUT / (extension + '-exclusions.json')).read_bytes())
        for field in admit.IDENTITY:
            blocked[field].update(proofs['keys'][field])
    for group in PANELS:
        tag = group.lower()
        path = census.OUT / f'held-{tag}.json'
        raw = path.read_bytes()
        held = parse(raw)
        original = (EDITS / f'codex-cover11-{tag}-forecast.json').read_bytes()
        forecast = parse(original)
        observed = (EDITS / f'codex-cover11-{tag}-observed.json').read_bytes()
        companion = parse(observed)
        receipt, = [entry for entry in ledger if entry.get('kind') == f'cover11-{tag}-observed']
        assert receipt['sha256'] == sha(observed) and receipt['evidence'] == companion['evidence']
        assert forecast['schema'] == companion['schema'] == 'polymorphic-tensile/graph-v2-edit-record/1'
        assert forecast['measured_delta'] is None and forecast['structural_changes'] == []
        assert forecast['evidence']['forecast'] == sha(raw) == registry[str(path.relative_to(ROOT.parent))]['sha256']
        assert companion['evidence']['forecast_record'] == sha(original)
        assert held['components_sha256'] == sha((census.OUT / f'{tag}-components.jsonl').read_bytes())
        assert all(companion[key] == forecast[key] for key in ('ops', 'nodes', 'edges', 'paths', 'predictions', 'primary'))
        footprint = parse((census.OUT / f'{tag}-footprint.json').read_bytes())
        measured = companion['measured_delta']
        assert all(receipt[key] == measured[key] for key in ('primary', 'scoring'))
        rows = held['rows']
        assert measured['by_case'].keys() == rows.keys() == {item['cell'] for item in forecast['predictions']}
        assert len(rows) == len(forecast['predictions']) == footprint['totals']['selected'] == held['coverage']['bodies']
        assert len(rows) == sum(cell['n'] for cell in measured['scoring'].values())
        for item in forecast['predictions']:
            row = rows[item['cell']]
            for field in admit.IDENTITY:
                identity = admit.token(row, field)
                assert identity not in blocked[field]
                blocked[field].add(identity)
            vector = row['delta_pct'][price.EDIT]['edit']
            assert price.deltas(row['cycles']) == vector
            assert item['pred_pct'] == vector[held['methods'].index(item['method'])]
