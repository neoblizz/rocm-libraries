"""Usage: imported by attr11.read34 and attr11.accounting; verify the tree controller's two clocks."""

from datetime import datetime
from decimal import Decimal

from attr11 import budget27, budget34, released, suite27
from graph_origami.evidence import ROOT, git, require, sha, verified


STAGE = '347a4179bab4a37bcbefa3b4cd4a4448f7db317174fcff1c02b4756d1fd973e2'
BEFORE = '37fec0c15649f88e983353ec6bd874ddb20a78fadae5165b69d73ea91d7eee1b'
DURING = '029c00dd4e88cd2e61c0ebef6ceb2bd72ca73da2567aca89fdafd68392448470'


def evidence(path, expected):
    raw = path.read_bytes()
    require(sha(raw) == expected, 'clock evidence drift')
    return [line.split('\t') for line in raw.decode().splitlines()]


def bracket(rows, started, earlier):
    require(len(rows) == 3, 'clock sample count')
    bounds = []
    for local, pool, after in rows:
        low, stamp, high = map(Decimal, (local, pool, after))
        require(0 < high - low < 1 and (stamp < started if earlier else stamp > started), 'clock order or RTT')
        bounds.append(low - stamp)
    return min(bounds)


def prove(start):
    """In addition to offset checks, the committed files must predate C on the *same* pool clock."""
    runner = released.T34_RUNNER
    require(start['commit'] == runner and start['mode'] == budget34.MODES[0] and start['experiment'] == budget34.TAG
            and start['committed'] == git('log', '-1', '--format=%cI', runner)
            and start['started'] == '2026-12-18T11:38:20.741+00:00', 'wrong tree C witness')
    git('merge-base', '--is-ancestor', budget27.FORECAST_PIN, runner)
    started = Decimal(str(datetime.fromisoformat(start['started']).timestamp()))
    lead = Decimal(str(datetime.fromisoformat(start['committed']).timestamp())) - started
    old = bracket(evidence(ROOT / 'graph/add11/pool-clock.tsv', BEFORE), started, True)
    near = bracket(evidence(budget34.OUT / 'clock.tsv', DURING), started, False)
    require(0 < lead < min(old, near), 'unexplained tree clock lead')
    header, *files = evidence(budget34.OUT / 'receipt.tsv', STAGE)
    require(header[:2] == ['stage', runner] and Decimal(header[2]) > started, 'wrong stage pin')
    names = [str(path.relative_to(ROOT)) for path in (budget34.SEAL, suite27.FROZEN)]
    require([row[0] for row in files] == [*names, 'orchestration/ledger/frozen.json', *reversed(budget34.EXTRA)],
            'incomplete tree stage')
    for name, digest, stamp in files:
        require(digest == sha(released.read_at(runner, name)) and int(stamp) + 1 < started, 'late or changed stage')
    require(start['freeze'] == sha(verified(suite27.FROZEN, budget27.FORECAST_PIN)) == files[1][1]
            and sha(verified(budget34.SEAL, runner)) == files[0][1], 'tree seal drift')
    return dict(lead_s=float(lead), before_lower_s=float(old), during_lower_s=float(near),
                stage_margin_lower_s=float(started - max(int(row[2]) + 1 for row in files)))
