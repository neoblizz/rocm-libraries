"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.registration. W3 supply replay, no draw or prices."""

from cpu11 import forecast, supply, support, wire
from detaxis.packet import uid_number
from gfx1201_9 import panel
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9.panel import compact


DRAW = 1201120
BOOTSTRAP = 11020


def catalog():
    raw = verified(support.SUPPORT, forecast.WIRE)
    manifest = parse(raw)
    rows = verified(support.CASES, forecast.WIRE)
    paths = verified(support.PROOFS, forecast.WIRE)
    require(sha(rows) == manifest['roster_sha256'] and sha(paths) == manifest['paths_sha256'], 'W1 supply drift')
    cases = unique((row['id'], row) for row in map(parse, rows.splitlines()))
    proofs = unique((proof['index'], proof) for proof in map(parse, paths.splitlines()))
    require(len(cases) == manifest['capacity']['W']['keys'] and len(proofs) == manifest['lengths']['accepted'],
            'incomplete W1 supply')
    directory, bundles, _ = panel.release()
    supply.closure(directory)
    screens, history = supply.history(directory, bundles)
    blocked = screens['reserve_GF']
    require(supply.summary(blocked) == manifest['masks'] and support.gf(directory, blocked) == manifest['gf'],
            'changed exclusions')
    for case in cases.values():
        proof = proofs[case['index']]
        require(support.candidate(case, directory, blocked) == case and case['cohort'] == 'single'
                and case['budget'] in ('short', 'original') and case['code'] == proof['code']
                and proof['image'] == manifest['images'][case['file']]['shadow'], 'W1 identity drift')
    receipt = dict(wire=forecast.WIRE, support_sha256=sha(raw), roster_sha256=sha(rows), paths_sha256=sha(paths),
                   history_sha256=history['e22_sha256'], exclusions=manifest['masks'], gf=manifest['gf'])
    return cases, proofs, receipt


def commands(selected, cases, proofs, jobs_sha256):
    """Rebuild commands in registration order, not roster, UID, or forecast order."""
    for field in ('id', *supply.AXES, 'problem'):
        values = [case[field] for case in selected]
        if field == 'uid':
            values = list(map(uid_number, values))
        require(len(set(values)) == len(selected), 'duplicate W ' + field)
    jobs = []
    for case in selected:
        require(compact(cases.get(case['id'])) == compact(case), 'not the registered W1 incumbent')
        jobs.append(wire.job(case, proofs[case['index']]))
    require(sha(compact(jobs)) == jobs_sha256, 'wrong W job list or order')
    return jobs


def replay_draw(selected, cases):
    """Validate a published E46 draw against the entire eligible catalog before pricing."""
    seen = {field: set() for field in (*supply.AXES, 'problem')}
    count = 0
    for case in sorted(cases.values(), key=lambda row: sha(compact([DRAW, row['id']]))):
        if any(case[field] in used for field, used in seen.items()):
            continue
        require(count < len(selected) and selected[count]['id'] == case['id'], 'not the E46 draw')
        for field, used in seen.items():
            used.add(case[field])
        count += 1
        if count == len(selected):
            return
    raise ValueError('insufficient independent W cases')


def bind(selected, jobs_sha256):
    require(len(selected) == forecast.PRIMARY['n'], 'W requires 96 independent registrations')
    cases, proofs, receipt = catalog()
    jobs = commands(selected, cases, proofs, jobs_sha256)
    replay_draw(selected, cases)
    for digest in {job['image'] for job in jobs}:
        require(sha((support.MODULES / (digest + '.hsaco')).read_bytes()) == digest, 'wrong private image')
    chosen = {case['index']: proofs[case['index']] for case in selected}
    return chosen, dict(receipt, cases_sha256=sha(compact(selected)), jobs_sha256=jobs_sha256)


if __name__ == '__main__':
    roster, paths, receipt = catalog()
    print('W3 eligible keys, proved indices, exclusion hash:', len(roster), len(paths), receipt['exclusions']['sha256'])
