"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.counter_audit. Verify B41's refusal and the B39 command only."""

import json

from cpu11 import cache, exposure, qualification, resolution, supply, w2_replay, wire
from graph_origami.evidence import encode, git, parse, require, sha, verified


B19 = '4e7c73224bd1183942d074590d2156993d4152f6'
B39 = 'a73d26ba7aabefdd090270ccec2d28f9231ba150'
B41 = 'dc715b0aa10116c37f3006fe8e6e038ff6c73e20'
W2D = 'c0cc5087ba09464a18136b725360f8d7109c275b'
LEDGER = 'orchestration/ledger/ledger.jsonl'
REMAINING = 'graph/burst11/w-counter-d21c.json'


def remaining(original, worker):
    require(original['kind'] == 'counter' and set(original['groups']) == {'cache', 'ea', 'sq', 'size'} and
            set(original['commands']) == {'w-' + name for name in original['groups']}, 'wrong initial counter set')
    return dict(original, commands={tag: args for tag, args in original['commands'].items() if tag != 'w-cache'},
                groups={key: names for key, names in original['groups'].items() if key != 'cache'},
                deadline='2026-12-18T06:00:00-08:00', worker_sha256=worker)


def silent(audit, names):
    """Check the reported absence of positive values by digest, without scoring the refused counters."""
    counts = dict.fromkeys(names, 0)
    stream = ''.join(json.dumps(dict(ordinal=index, counters=counts), sort_keys=True) + '\n'
                     for index in range(1, 761)).encode()
    expected = dict(dispatches=760, nonzero=counts, sha256=sha(stream))
    keys = [phase + '/' + key for phase in wire.COUNTERS for key in resolution.IDS]
    require(audit['coverage'] == dict.fromkeys(keys, expected) and
            audit['failures'] == [key + ': silent event' for key in keys], 'not eight complete silent streams')
    require(audit['admitted'] is False and 'score' not in audit, 'silent counters cannot be scored')
    return expected['sha256']


def ledger(pin, proof, prior, binding, phases, earliest):
    kind = 'gate' if phases == ['gate'] else 'counter'
    end = exposure.job(proof, prior, binding['devices']['0'], phases, earliest)
    tag = proof['tag']
    job = exposure.ledger(pin, tag, prior, binding, kind)
    lines = supply.blob(pin, LEDGER).splitlines(keepends=True)
    raw = b''.join(line for line in lines if tag.encode() in line and parse(line).get('tag') == tag)
    require(all(job[key] == proof[key] for key in ('job', 'start', 'end', 'cards')) and
            sha(raw) == proof['hashes'][LEDGER], 'different counter or gate ledger')
    return job, end


def check():
    git('merge-base', '--is-ancestor', B41, qualification.BURST)
    plan, prior, _ = qualification.sealed(w2_replay.B10, 'graph/burst11/w-counter-r48.json')
    decision = verified(cache.EDIT, W2D)
    require(decision == encode(cache.report()), 'changed W2d refusal')
    previous = parse(decision)['regime']
    raw = supply.blob(B41, 'graph/burst11/w-cache-audit.json')
    require(sha(raw) == cache.PRIVATE_AUDIT and cache.PRIVATE_AUDIT.encode() in
            supply.blob(cache.B11, 'notes/codex-burst11.md'), 'not the original B11 refusal')
    audit = parse(raw)
    gate, run = audit['gate'], audit['run']
    require(gate['tag'] == 'w-gate' and run['tag'] == 'w-cache', 'not the W2 cache group')
    binding = plan['binding']
    before = exposure.historical()['priors']['w-gate']
    _, barrier = ledger(B41, gate, before, binding, ['gate'], 0)
    job, _ = ledger(B41, run, prior, binding, wire.COUNTERS, barrier)
    require(job == previous['job'] and binding == previous['binding'], 'different job since W2d')
    stream = silent(audit, plan['groups']['cache'])
    seals = {}
    parent = cache.B11
    for pin, name in [(B19, 'graph/burst11/w-counter-remaining.json'), (B39, REMAINING)]:
        git('merge-base', '--is-ancestor', parent, pin)
        updated, seals[pin], _ = qualification.sealed(pin, name)
        worker = sha(supply.blob(pin, 'orchestration/slurm_worker.py'))
        require(updated == remaining(plan, worker), 'changed W2 command, counter or binding')
        parent = pin
    git('merge-base', '--is-ancestor', B39, B41)
    return dict(refusal=sha(raw), stream_sha256=stream, gate=gate['job'], job=job, seals=seals)


if __name__ == '__main__':
    print('W2 cache refusal and command evidence:', sha(encode(check())))
