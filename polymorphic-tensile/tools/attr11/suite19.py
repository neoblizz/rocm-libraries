"""Usage: shared definitions imported by attr11.{plan19,run19,read19,score19}."""

from pathlib import Path

from graph_origami.evidence import ROOT, require


DATA = Path.home() / 'pt-data/codex-attr11/t19'
PROGRAM = DATA / 'v1'
OUT = ROOT / 'graph/attr11/t19'
FROZEN = ROOT / 'graph/edits/codex-attr11-t19-forecast.json'
OBSERVED = ROOT / 'graph/edits/codex-attr11-t19-observed.json'
TAG = 'attr11t19'
PANELS = {'L8A': ('L8', 2, 1567), 'L7A': ('L7', 2, 384), 'L9A': ('L9', 2, 105),
          'L8G': ('L8', 3, 433), 'L9G': ('L9', 3, 1822), 'L11G': ('L11', 3, 405)}
REVEALS = {'L8': 'c295f7eb0b5a5c08079b80705c5208cfdefe4359', 'L7': 'a427478d19fc4f93625cc54e24522e896817bcfd',
           'L9': '639ea7559c5751f32890aa9bbaa44c7d3f919a05', 'L11': 'afd090066782276f2629b78a2e5d2972470a78a0'}


def subset(data, mode):
    group, kind, begin, end = mode.split('-')
    require(group in PANELS and kind in ('R', 'W', 'C'), 'outside T19')
    low, high = int(begin), int(end)
    require(0 <= low < high <= PANELS[group][2] == len(data['jobs']) == len(set(data['order']))
            and data['panel'] == group and set(data['order']) == data['jobs'].keys(), 'unregistered range')
    return {case: data['jobs'][case] for case in data['order'][low:high]}
