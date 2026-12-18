"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.pilot_score gate|events --write|--check. Exposed only."""

import argparse
from pathlib import Path

from cpu11 import contrast, forecast, pilot, supply, w2
from graph_origami.evidence import encode, parse, publish, require, sha, verified
from perfwave9.panel import compact


FILES = {phase: supply.OUT / ('w1b-' + phase + '.json') for phase in pilot.PHASES}
RESULTS = supply.OUT / 'w1b-score.json'
DECISION = forecast.EDIT_PATH.with_name('codex-cpu11-w-controls.json')


def outputs(entries):
    _, cases, _ = w2.inputs()
    repeated = {}
    transcripts = {}
    for entry in entries:
        phase = entry['phase']
        records = entry['records']
        transcripts[phase] = {row['id']: row['transcript'] for row in records}
        if phase != 'gate':
            repeated[phase] = {row['id']: contrast.measure(cases[row['id']], row) for row in records}
    result = dict(freeze=w2.FREEZE, device={key: entries[0]['meta'][key] for key in w2.DEVICE},
                  transcripts=transcripts)
    if repeated:
        passes = [repeated['first'], repeated['repeat']]
        result.update(contrast.panel(*passes), passes=passes)
    return result


def audit(phases, write):
    pilot.release()
    plan, cases, proofs = w2.inputs()
    if write:
        entries, _ = pilot.history(plan, cases, proofs, phases)
        other = w2.read(pilot.LOCAL, 'gate' if len(phases) == 1 else 'events')
        require(outputs(entries) == other, 'raw probe and parsed pilot disagree')
        for entry in entries:
            path = FILES[entry['phase']]
            publish(path, compact(entry), not path.exists())
    entries = [parse(FILES[phase].read_bytes()) for phase in phases]
    pilot.validate(plan, entries, cases, proofs, phases)
    ledger = Path(forecast.PTQ).parent.parent / 'ledger/ledger.jsonl'
    logs = [parse(line) for line in ledger.read_bytes().splitlines() if pilot.KIND.encode() in line]
    require(len(logs) >= len(phases) and all(all(log[key] == value for key, value in entry['meta'].items())
            for log, entry in zip(logs[:len(phases)], entries, strict=True)), 'pilot ledger mismatch')
    return outputs(entries)


def score(write):
    results = audit(pilot.PHASES, write)
    publish(RESULTS, encode(results), write)
    edit = parse(verified(forecast.EDIT_PATH, w2.FREEZE))
    edit['measured_delta'] = dict(controls_clear=results['controls_clear'], failures=results['failures'],
                                  summary=results['summary'], device=results['device'],
                                  scope='Exposed controls only. No tuning, pricing evidence or enablement.')
    for path in [pilot.RELEASE, *FILES.values(), RESULTS]:
        edit['evidence'][str(path.relative_to(forecast.ROOT))] = sha(path.read_bytes())
    publish(DECISION, encode(edit), write)
    print('W1 controls:', results['controls_clear'], results['failures'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('gate', 'events'))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'gate':
        print(audit(['gate'], args.write)['device'])
    else:
        score(args.write)
