"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.exposed --write|--check. Disclose together after P7 closes."""

import argparse

from cpu11 import cache, exposure, qualification, supply, venue, w2_graph, w2_replay
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


EDIT = w2_graph.EDIT.with_name('codex-cpu11-w-exposed.json')


def describe(plans, packet, replay, jobs, path, digest):
    return dict(audit=path, sha256=digest, release=venue.RELEASE, jobs=jobs,
                binding=plans['binding'], score_sha256=packet['score_sha256'],
                receipt_sha256=packet['run']['hashes']['receipt.json'],
                controls_clear=replay['controls_clear'], endpoint_vetoes=replay['failures'],
                n=replay['n'], contrasts=replay['summary'])


def report():
    plans, packet, replay, jobs = venue.trial()
    current = describe(plans, packet, replay, jobs, 'graph/burst11/d25-audit.json', venue.AUDIT)
    current.update(seal=venue.SEAL, qualification=plans['d25'], decision=replay['decision'],
                   amendment=plans['d25d'], adapter=plans['adapter'], trial='prospective venue qualification only')
    path = 'graph/burst11/w-timed-audit.json'
    raw = supply.blob(venue.RELEASE, path)
    require(sha(raw) == venue.HISTORICAL, 'different historical exposure')
    prior, old = exposure.historical(), parse(raw)
    require(prior['binding']['node_sha256'] == plans['selector']['exclude_sha256'] and
            old['score_sha256'].encode() in supply.blob(cache.B11, 'notes/codex-burst11.md'),
            'different B8 binding or score commitment')
    checked, history = exposure.recorded(venue.RELEASE, old, prior)
    require(qualification.stamp(history['run']['end']) < qualification.rule()[1], 'not the pre-E56 event job')
    historical = describe(prior, old, checked, history, path, sha(raw))
    historical.update(trial='pre-E56, descriptive only, not assessed against resolution limits')
    prediction = verified(w2_graph.EDIT, w2_replay.LINUX)
    edit = parse(prediction)
    require(edit['measured_delta'] is None, 'not a prediction')
    edit['evidence'][str(w2_graph.EDIT.relative_to(ROOT))] = sha(prediction)
    edit['measured_delta'] = dict(status='exposed', historical=historical, prospective=current,
                                  units='ln(after/before); first and repeat separately, positive slower',
                                  scope='Separate devices. No pooling, comparison across nodes, or price update. '
                                        'Public scores and ledger replayed, not private slots.',
                                  held_out=None, priced=False, dispatch=False)
    return edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    write = parser.parse_args().write
    publish(EDIT, encode(report()), write)
