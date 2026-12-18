#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.texts [--extension x3f [x3s]] [--write]."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from cover11 import census as prior, releases as old
from eval10 import library
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save
from xcov11 import census, inventory, releases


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extension', nargs='+', default=[])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report(args.extension)
    stem = args.extension[-1] if args.extension else 'prior'
    save(census.OUT / (stem + '-texts.json'), compact(result), args.write)
    print({key: value for key, value in result.items() if isinstance(value, int)},
          'X3 collisions', len(result['multiple_extents_touching_X3']))


if __name__ == '__main__':
    main()
