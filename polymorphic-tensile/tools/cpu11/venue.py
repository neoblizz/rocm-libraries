"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.venue. Public D25d authority only; no draw or price."""

from cpu11 import exposure, qualification, resolution, supply
from graph_origami.evidence import encode, git, parse, require, sha


SEAL = '605b497eeb10635e19dd06ad4b0910361ed75b3a'
RELEASE = '864ddfd758a4b64382229466bf258f9551a1e043'
AUDIT = '8933e9cfda268e01736a1d4ffdd6aa539ef74b35507ae88d35dcda7a8765626e'
RECEIPT = 'e3858e01e3541dd3a3d18b9d16d8bb497c539725cadc5178d1e20272a701d0d3'
HISTORICAL = '0d99f9cc5d08726851972e47bd7cff36c5030e21b282ade8621250a67a8d75b4'
COMPLETION = '2026-12-18T05:00:00-08:00'


def committed(pin):
    return int(git('show', '-s', '--format=%ct', pin))


def trial():
    """B25 first. Do not load any historical event job as an input to qualification."""
    git('merge-base', '--is-ancestor', SEAL, RELEASE)
    git('merge-base', '--is-ancestor', RELEASE, qualification.BURST)
    commitment = supply.blob(SEAL, 'notes/codex-burst11.md').split(b'## B25. ')[-1]
    require(AUDIT.encode() in commitment and RECEIPT.encode() in commitment, 'B25 commitment absent')
    commands = qualification.commands(SEAL)
    device = commands['binding']
    prior = commands['priors']['d25-admit9']
    admission = exposure.ledger(SEAL, 'd25-admit9', prior, device, 'gate')
    raw = supply.blob(RELEASE, 'graph/burst11/d25-audit.json')
    require(sha(raw) == AUDIT, 'not the B25 audit')
    packet = parse(raw)
    require(packet['run']['hashes']['receipt.json'] == RECEIPT, 'not the B25 receipt')
    result, jobs = exposure.recorded(SEAL, packet, commands)
    deadline = qualification.stamp(commands['d25']['rule']['deadline'])
    require(qualification.stamp(admission['end']) <= qualification.stamp(jobs['gate']['start']) and
            qualification.stamp(jobs['run']['end']) <= committed(SEAL) <= deadline and
            committed(SEAL) <= committed(RELEASE), 'trial chronology')
    return commands, packet, result, dict(admission=admission, **jobs)


def authority():
    commands, _, result, jobs = trial()
    require(result['decision']['numerical_gate'] is True, 'no D25d clearance')
    bound = commands['binding']
    return dict(qualification=resolution.E56, qualification_sha256=qualification.E56_SHA,
                freeze=qualification.B24, seal=SEAL, release=RELEASE, receipt_sha256=RECEIPT, audit_sha256=AUDIT,
                jobs_sha256=sha(encode(jobs)), binding_sha256=sha(encode(bound)), node_sha256=bound['node_sha256'],
                bus_sha256=bound['devices']['0']['bus_sha256'], ordinal='0', completion=COMPLETION,
                adapter=commands['adapter'])


def check(registered, proof):
    fields = ('qualification', 'qualification_sha256', 'freeze', 'seal', 'release', 'receipt_sha256', 'audit_sha256',
              'binding_sha256', 'completion', 'adapter')
    require(all(registered[key] == proof[key] for key in fields) and
            sha(encode(registered['binding'])) == proof['binding_sha256'] and
            str(registered['hip']) == proof['ordinal'] and registered['owner'] == 'codex-burst11' and
            registered['command_sha256'] == sha(supply.blob(qualification.B24, 'graph/burst11/d25-timed.json')),
            'not the qualified W venue')


if __name__ == '__main__':
    print('W venue evidence SHA-256:', sha(encode(authority())))
