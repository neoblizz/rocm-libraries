#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.texts [--extension x3f x3s | --peer x4ea] [--write]."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cover11 import census as prior, releases as old
from eval10 import library
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha
from perfwave9.panel import compact, save
from xcov11 import census, inventory, releases


EQUALITY = '96884882354e33bce17dcd40ef191727790b7a32'
PENDING = {'x4ma': ('74a16e03344ad7cd4e9bc134114acea61ae01337', 9, 6),
           'x4ea': (EQUALITY, 11, 10), 'x4va': (EQUALITY, 1, 1)}


def tables(extensions):
    baseline = parse(library.REGISTRATION.read_bytes())['releases']
    for group, folder in library.RELEASES.items():
        for prefix, table in baseline[group]['tables'].items():
            yield 'L', folder / (prefix + '.co'), table['image'], table['bodies']
    for extension in ['x1', 'x2v', 'x2i', 'x2g', *extensions]:
        root, locations = (census.OUT, releases) if extension.startswith('x3') else (prior.OUT, old)
        report = parse((root / (extension + '-exclusions.json')).read_bytes())
        for group, manifest in report['releases'].items():
            for prefix, table in manifest['tables'].items():
                yield extension, locations.folder(group) / (prefix + '.co'), table['image'], table['bodies']


def index(job):
    extension, path, digest, count = job
    require(sha(path.read_bytes()) == digest, 'unbound image')
    cache = census.DATA / 'texts' / (digest + '.json')
    if not cache.exists():
        pairs = sorted(inventory.text_index(path).values())
        temporary = cache.with_suffix('.tmp')
        temporary.write_bytes(compact(pairs))
        temporary.replace(cache)
    pairs = parse(cache.read_bytes())
    require(len(pairs) == count and pairs == sorted(pairs), 'wrong symbol count')
    return extension, digest, pairs


def families(items):
    by_body, by_code, sources = {}, defaultdict(set), defaultdict(set)
    for extension, _, pairs in items:
        for body, code in pairs:
            require(by_body.setdefault(body, code) == code, 'ambiguous text')
            by_code[code].add(body)
            sources[code].add(extension)
    return by_body, by_code, sources


def report(extensions):
    (census.DATA / 'texts').mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(index, tables(extensions)))
    by_body, by_code, sources = families(results)
    collisions = {key: dict(extensions=sorted(sources[key]), bodies=sorted(values))
                  for key, values in by_code.items() if len(values) > 1}
    boundary = {key: value for key, value in collisions.items() if set(extensions) & set(value['extensions'])}
    return dict(schema='xcov11/link-extents/1', scope=['L', 'x1', 'x2v', 'x2i', 'x2g', *extensions],
                files=len(results), symbols=sum(len(pairs) for _, _, pairs in results),
                distinct_padded=len(by_body), distinct_unpadded=len(by_code),
                rule='SHA256 of ELF function extent and of the same bytes excluding trailing zeros only.',
                mapping_sha256=sha(compact(by_body)), images_sha256=sha(compact(results)),
                multiple_extents=len(collisions), multiple_extents_touching_X3=boundary)


def peer_check(extension):
    """Compare the complete staged X4t release, not just its exposed proof rows."""
    folder = Path.home() / 'pt-data/codex-tcov11/TypeTNExplicit'
    source, = releases.population()['x3c'].values()
    require((folder / 'logic.sha256').read_text().split() == [source['source'],
            'library/aquavanjaram/' + source['path']], 'different peer logic')
    peer, = (folder / 'Tensile/library/gfx942').glob('TensileLibrary*.co')
    digest = sha(peer.read_bytes())
    require(digest + '  ' + peer.name in (folder / 'device.sha256').read_text().splitlines(), 'peer image drift')
    comparison = sorted(inventory.text_index(peer).values())
    own = [(path, signature) for group, path, signature, _ in tables([extension]) if group == extension]
    require(len(own) == sum(map(len, releases.groups(extension).values())), 'incomplete X3 images')
    pairs = []
    for path, signature in own:
        require(sha(path.read_bytes()) == signature, 'X3 image drift')
        pairs.extend(inventory.text_index(path).values())
    result = {}
    for key, position in [('padded', 0), ('trimmed', 1)]:
        here = {pair[position] for pair in pairs}
        other = {pair[position] for pair in comparison}
        require(here and other and here.isdisjoint(other), 'close cross-builder alias before registration')
        result[key] = dict(own=len(here), peer=len(other), intersection=0)
    return dict(schema='xcov11/cross-text/1', extension=extension, peer='TypeTNExplicit',
                peer_source=source['source'], peer_image=digest, peer_texts=sha(compact(comparison)),
                own_images=sorted(signature for _, signature in own), own_texts=sha(compact(sorted(pairs))),
                counts=result)


def pending_check(tag):
    pin, images, proofs = PENDING[tag]
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-tcov11')
    raw = blob('graph/codex-tcov11/' + tag + '-plan.json', pin)
    plan = parse(raw)
    require(plan['cohort'] == tag, 'unexpected pending proof')
    (census.DATA / 'texts').mkdir(exist_ok=True, parents=True)
    jobs = []
    for name, release in plan['releases'].items():
        folder = Path.home() / 'pt-data/codex-tcov11' / name / 'Tensile/library/gfx942'
        for prefix, header in release['tables'].items():
            image = prefix + '.co'
            require(header['release'] == name and release['images'][image] == header['image'], 'unbound peer image')
            jobs.append((tag, folder / image, header['image'], header['bodies']))
    peer, _, _ = families(map(index, jobs))
    require(len(jobs) == images and len(plan['rows']) == proofs and all(
        peer[row['body']] == row['code'] == plan['kernels'][row['uid']]['abi']['code'] for row in plan['rows']),
        'incomplete pending comparison')
    counts = {}
    for extension in ('x3f', 'x3s'):
        own, _, _ = families(map(index, (job for job in tables([extension]) if job[0] == extension)))
        record = parse((census.OUT / (extension + '-exclusions.json')).read_bytes())
        require(sha(compact(own)) == record['trimmed']['mapping_sha256'], 'different X3 image set')
        require(not own.keys() & peer.keys() and set(own.values()).isdisjoint(peer.values()), 'pending peer collision')
        counts[extension] = dict(padded=len(own), trimmed=len(set(own.values())), padded_hits=0, trimmed_hits=0)
    schema = 'xcov11/cross-mixed/1' if tag == 'x4ma' else 'xcov11/cross-equality/1'
    return dict(schema=schema, peer=tag, revision=pin, plan=sha(raw), images=sorted(job[2] for job in jobs),
                peer_mapping=sha(compact(peer)), padded=len(peer), trimmed=len(set(peer.values())), counts=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extension', nargs='+', default=[])
    parser.add_argument('--peer', choices=['x3f', 'x3s', *PENDING])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.peer in PENDING:
        result = pending_check(args.peer)
        save(census.OUT / (args.peer + '-peer.json'), compact(result), args.write)
        print(result['padded'], result['trimmed'], result['counts'])
        return
    if args.peer:
        result = peer_check(args.peer)
        save(census.OUT / (args.peer + '-peer.json'), compact(result), args.write)
        print(result['counts'], result['peer_image'])
        return
    result = report(args.extension)
    stem = args.extension[-1] if args.extension else 'prior'
    save(census.OUT / (stem + '-texts.json'), compact(result), args.write)
    print({key: value for key, value in result.items() if isinstance(value, int)},
          'X3 collisions', len(result['multiple_extents_touching_X3']))


if __name__ == '__main__':
    main()
