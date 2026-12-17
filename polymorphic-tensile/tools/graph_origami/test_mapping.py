"""Usage: PYTHONPATH=tools:<binding-build>/py python3 -m pytest tools/graph_origami/test_mapping.py"""

import pytest

from graph_origami import backend, freeze, mapping
from graph_origami.evidence import OUT, encode


def test_partition_and_exact_inventory():
    document = mapping.build()
    assert encode(document) == (OUT / 'mapping.json').read_bytes()
    for key, count in (('nodes', 83), ('parameters', 456)):
        section = document[key]
        consumed = set(section['read_or_conditional'])
        missing = set(section['not_consumed'])
        assert consumed.isdisjoint(missing) and len(consumed | missing) == count
        assert missing == set(section['supplied_or_closure_only']) | set(section['no_direct_binding'])
        assert {'StaggerU', 'StaggerUMapping', 'GlobalSplitU', 'WorkQueueStealing'} <= missing
    with pytest.raises(ValueError, match='unknown'):
        mapping.inventory({'DepthU'}, mapping.fields(), 'parameters')


def test_every_serialized_input_documented_and_no_shape_leak():
    panel, graph = freeze.inputs()
    expected = {key for record in mapping.fields() for key in record['fields']}
    for case in panel['rows']:
        if case['refusal']:
            continue
        kernel = panel['kernels'][case['uid']]
        before, after, *_ = backend.close(kernel, case['cell'], case['base'], case['edit'], graph)
        for cell in (before, after):
            spec = backend.arguments(kernel, cell)
            keys = {f'{group}.{field}' for group in ('hardware', 'problem', 'config', 'tensile')
                    for field in spec[group]}
            assert expected == keys | {'arch'}
            assert spec['problem']['size'] == [case['cell'][axis] for axis in ('M', 'N', 'K')]
            assert spec['config']['mt'] == [case['cell'][axis] for axis in ('MT0', 'MT1', 'DU')]
            assert spec['problem']['a_dtype'] == kernel['types']['a']
            assert spec['problem']['b_dtype'] == kernel['types']['b']
            assert spec['tensile']['wave_group_m'] == kernel['size']['WaveGroup'][0]
            assert spec['tensile']['prefetch_global_read'] == cell['PGR']
            assert spec['config']['stream_k'] == (backend.MODE[cell['WA']] if cell.get('TPS') == 'SK' else 0)
