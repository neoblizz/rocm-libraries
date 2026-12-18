"""Usage: tcov11.admit and tcov11.results call withdrawal only for the pinned D27 L12 refusal."""

from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha
from tcov11 import fresh


TERMINAL = '86507e7304d7d07515cf213748c78dd52e93c083a7c9f32810bc7d924f6c1103'
PREFIX = 'graph/eval11/l12-'
E77 = '2cba5dff966'
CONFLICTS = ('gate.json', 'release.json', 'commitment.json', 'trace.json', 'labels.jsonl', 'reveal.json', 'score.json')


def withdrawal(pin, plan):
    """Keep every registered identity; this is not permission to ignore an absent forecast."""
    peer = 'origin/pt/codex-eval11'
    owner = 'origin/pt/codex-tcov11'
    terminal = git('rev-parse', E77)
    registration = git('rev-parse', '5f78672d6fa')
    refusal = git('rev-parse', 'aab5345a0e8')
    chain = (registration, refusal, terminal, pin, peer)
    for earlier, later in zip(chain, chain[1:]):
        git('merge-base', '--is-ancestor', earlier, later)
    name = PREFIX + 'terminal.json'
    for revision in {terminal, pin, peer}:
        book = parse(blob('orchestration/ledger/frozen.json', revision))
        raw = blob(name, revision)
        require(sha(raw) == book['polymorphic-tensile/' + name]['sha256'] == TERMINAL,
                'unfrozen L12 retirement')
    data = parse(raw)
    git('merge-base', '--is-ancestor', data['request'], owner)
    git('merge-base', '--is-ancestor', data['steering'], 'origin/pt/claude-steer-11')
    rejected = blob(PREFIX + 'refusal.json', refusal)
    evidence = parse(rejected)
    require(plan == blob(PREFIX + 'plan.json', registration) and sha(plan) == data['plan'] == evidence['plan_sha256']
            and sha(rejected) == data['refusal'] and data['panel'] == evidence['panel'] == 'L12'
            and data['status'] == 'refused_before_timing' and data['scored'] is False
            and data['timed_slots'] == evidence['timed_slots'] == 0
            and len(parse(plan)['rows']) == data['registered'] == 84
            and data['completed_untimed'] + len(evidence['rejections']) + data['unvisited'] == 84,
            'not the complete D27 withdrawal')
    for revision in {pin, peer}:
        require(rejected == blob(PREFIX + 'refusal.json', revision) and plan == blob(PREFIX + 'plan.json', revision)
                and data['multiples'] == sha(blob(PREFIX + 'multiples.json', revision)), 'changed withdrawal evidence')
    files = fresh.sources(peer, 'eval11')
    require(not any('l12-' + suffix in files for suffix in CONFLICTS) and not git(
        'log', '-1', '--format=%H', owner, '--', 'polymorphic-tensile/graph/codex-tcov11/held-l12.json'),
        'P7: withdrawal conflicts with acquisition or forecast')
    return dict(plan=data['plan'], refusal=data['refusal'])
