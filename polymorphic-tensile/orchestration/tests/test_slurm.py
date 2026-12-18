"""Usage: python3 -m pytest -q orchestration/tests/test_slurm.py (offline)."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
CLI = runpy.run_path(str(ROOT / 'bin/ptslurm'))
WORKER = runpy.run_path(str(ROOT / 'slurm_worker.py'))


def test_submission(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = argparse.Namespace(tag='smoke-rdna', device='gfx1201', nogpu=True)
    script = CLI['submit'](args, ['echo', '$(exit 12)', 'a b', 'one; two'])
    mock = '''sbatch() { printf '%s\\n' "$@" >args; echo '812;extra'; }\n'''
    job = subprocess.check_output(['bash', '-s'], input=mock + script, text=True).strip()
    folder = CLI['ROOT'] / args.tag
    assert job == '812' and (folder / 'id').read_text().strip() == job
    argv = (folder / 'args').read_text().splitlines()
    assert {'--no-requeue', '--nodes=1', '--exclusive', '--time=00:10:00', '--job-name=pt-smoke-rdna',
            '--gres=gpu:gfx1201:1'} <= set(argv)
    assert argv[-4:] == ['echo', '$(exit 12)', 'a b', 'one; two']
    subprocess.run(['bash', '-n', folder / 'batch.sh'], check=True)
    assert subprocess.run(['bash', '-s'], input=mock + script, text=True).returncode != 0
    (folder / 'started').write_text(job)
    (folder / 'result').write_text('4')
    assert subprocess.check_output(['bash', '-s'], input=CLI['status'](args.tag, job), text=True) == 'exit 4\n'
    assert subprocess.run(['bash', '-s'], input=CLI['status'](args.tag, '811'), text=True).returncode != 0


def test_cpu_submission(monkeypatch):
    args = argparse.Namespace(tag='bootstrap', device='gfx1201', nogpu=True)
    with pytest.raises(ValueError, match='require a command'):
        CLI['submit'](args, [])
    monkeypatch.setenv('PT_SLURM_ROCM', '../invalid')
    with pytest.raises(ValueError, match='ROCm directory'):
        CLI['submit'](args, ['true'])
    monkeypatch.setenv('PT_SLURM_ROCM', 'work/sdk/opt/rocm-7.1.0')
    script = CLI['submit'](args, ['true'])
    assert 'PT_CPU_ONLY=1' in script and 'HIP_VISIBLE_DEVICES=-1' in script
    assert 'ROCM_PATH="$HOME"/work/sdk/opt/rocm-7.1.0' in script


def test_missing_submission_freeze():
    args = argparse.Namespace(tag='no-freeze', device='gfx1201', nogpu=False, freeze=None)
    with pytest.raises(ValueError, match='requires --freeze'):
        CLI['submit'](args, ['true'])
    assert 'PT_CPU_ONLY=0' in CLI['submit'](args, [])


def test_delayed_result(tmp_path):
    folder = tmp_path / CLI['ROOT'] / 'guard'
    folder.mkdir(parents=True)
    (folder / 'id').write_text('812\n')
    (folder / 'started').write_text('812\n')

    def status(active=''):
        mock = f'squeue() {{ echo "{active}"; }}\n'
        script = CLI['status']('guard', '812')
        return subprocess.check_output(['bash', '-s'], input=mock + script, cwd=tmp_path, text=True).strip()

    assert status('RUNNING') == 'RUNNING'
    assert status() == 'NO_RESULT'
    (folder / 'result').write_text('1\n')
    assert status() == 'exit 1'
    (folder / 'started').write_text('813\n')
    assert not status()


def test_startup_failure():
    detect = CLI['startup_failure']
    result = '812|pt-guard|FAILED|1:0|00:00:14|submit|start|end|node'
    assert detect(result, '812', 'guard')
    assert not detect('exit 1', '812', 'guard')
    for unexpected in (result + '\n' + result, result.replace('1:0', '0:0'), result.replace('812', '815'),
                       result.replace('pt-guard', 'pt-other'), result.replace('FAILED', 'COMPLETED')):
        with pytest.raises(ValueError, match='scheduler receipt'):
            detect(unexpected, '812', 'guard')


def test_failed_allocation_with_unassigned_record():
    detect = CLI['startup_failure']
    head = '812|pt-guard|FAILED|1:0|'
    submitted = '2026-12-18T02:27:08'
    empty = head + f'00:00:00|{submitted}|None|{submitted}|None assigned'
    failed = head + f'00:00:12|{submitted}|2026-12-18T04:44:36|2026-12-18T04:44:48|node'
    assert detect(empty + '\n' + failed, '812', 'guard')
    for other in (empty.replace('812', '813'), empty.replace('guard', 'other'), empty.replace('1:0', '0:0'),
                  empty.replace('02:27:08', '02:27:09'), empty.replace('None assigned', 'node'),
                  empty.replace('00:00:00', '00:00:03'), empty + '\n' + empty):
        with pytest.raises(ValueError, match='scheduler receipt'):
            detect(other + '\n' + failed, '812', 'guard')


def test_exclusion(monkeypatch):
    monkeypatch.setenv('PT_SLURM_EXCLUDE', 'excluded')
    assert '--exclude=excluded' in CLI['options']('gfx1201', 'qualification')
    monkeypatch.setenv('PT_SLURM_EXCLUDE', 'excluded,refused')
    assert '--exclude=excluded,refused' in CLI['options']('gfx1201', 'qualification')
    monkeypatch.setenv('PT_SLURM_EXCLUDE', 'excluded,')
    with pytest.raises(ValueError, match='invalid exclude'):
        CLI['options']('gfx1201', 'qualification')
    monkeypatch.setenv('PT_SLURM_NODE', 'another')
    with pytest.raises(ValueError, match='pin or exclude'):
        CLI['options']('gfx1201', 'qualification')


def test_first_eligible_only():
    matches = WORKER['binding_matches']
    card = dict(product='AMD Radeon RX 9070 XT', runtime=70125424, power_cap_w=304)
    selected = dict(device='gfx1201', rocm='7.1.0', cu=64, hip_sha256='a' * 64)
    rule = dict(selected, selector='D25c', partition='default', exclude_sha256='b' * 64,
                runtime=70125424, power_cap_w=304)
    actual = dict(selected, node_sha256='c' * 64, devices={'0': card})
    plan = dict(binding=rule, kind='gate')
    assert matches(plan, actual, ['true'])
    assert not matches(dict(plan, binding=dict(rule, refused={'c' * 64: {}})), actual, ['true'])
    assert not matches(plan, actual, ['probe'])
    assert not matches(dict(plan, kind='timed'), actual, ['true'])
    for change in [dict(node_sha256='b' * 64), dict(hip_sha256='d' * 64), dict(cu=32), dict(devices={}),
                   dict(devices={'0': dict(card, power_cap_w=300)})]:
        assert not matches(plan, dict(actual, **change), ['true'])


def test_d25d_sysfs(tmp_path):
    address = '0000:10:00.0'
    directory = tmp_path / address
    directory.mkdir()
    fields = dict(vendor='0x1002', device='0x7550', revision='0xc0', mem_info_vram_total=str(16 * 2**30))
    for name, value in fields.items():
        (directory / name).write_text(value + '\n')
    observed = WORKER['pci_fields'](address, tmp_path)
    assert observed == dict(vendor='0x1002', device='0x7550', revision='0xc0', vram_bytes=16 * 2**30)
    (directory / 'revision').unlink()
    with pytest.raises(FileNotFoundError):
        WORKER['pci_fields'](address, tmp_path)
    with pytest.raises(ValueError, match='PCI'):
        WORKER['pci_fields']('../other', tmp_path)


@pytest.mark.parametrize('device,key,runtime', [('gfx1201', 'D25D', 70125424), ('mi300x', 'D21B', 70125424),
                                                ('mi355x', 'P5', 70226015)])
def test_pci_only_admission_even_when_named(device, key, runtime):
    rule = WORKER[key]
    product = rule.get('product', 'Named Accelerator')
    info = f'''Agent 2
    Name: {rule['arch']}
    Marketing Name: {product}
    Compute Unit: {rule['cu']}
    Max Clock Freq. (MHz): 2400
    Segment: GLOBAL; FLAGS: COARSE GRAINED
    Size: {rule['global_pool_kib']}(0xfec000) KB'''
    agents, _ = WORKER['devices'](info, '', '', pci_only=True)
    card = dict(sku=rule.get('sku', 'N/A' if key == 'P5' else 'G2950200'), power_cap_w=rule['power_cap_w'],
                sclk_mhz=134, mclk_mhz=2000, compute_mode=rule.get('compute_mode'), memory_mode=rule.get('memory_mode'))
    record = dict(agents=agents, cards={'0': card}, gpus='0', idle=True, matches=True, pci_only=True,
                  rocm='7.2.0' if key == 'P5' else '7.1.0', device=device, node_sha256='b' * 64, d21c=key == 'D21B')
    pci = {name: rule[name] for name in ('vendor', 'device', 'revision')}
    pci.update(vram_bytes=rule['vram_gib'] << 30)
    identity = dict(product=product, bus='0000:10:00.0', runtime=runtime, driver=runtime, pci=pci)

    def bind(gpu):
        return WORKER['binding'](record, 'GPU[0] : PCI Bus: 0000:10:00.0\n', 'Driver version: 6.16.13', [gpu])

    actual = bind(identity)
    assert actual['devices']['0']['pci'] == dict(pci, global_pool_kib=rule['global_pool_kib'])
    assert product not in json.dumps(actual)
    for bad in ({}, dict(pci, revision='0xff'), dict(pci, device='0x0000'), dict(pci, vendor='0x0000'),
                {name: value for name, value in pci.items() if name != 'revision'}):
        with pytest.raises(ValueError, match='witness'):
            bind(dict(identity, pci=bad))
    with pytest.raises(ValueError, match='mapping'):
        bind(dict(identity, bus='0000:11:00.0'))
    if key == 'D21B':
        record['d21c'] = False
        with pytest.raises(ValueError, match='D21b mandatory'):
            bind(identity)
    if key == 'P5':
        record['rocm'] = '7.2.2'
        with pytest.raises(ValueError, match='P5 runtime pair'):
            bind(identity)
        updated = bind(dict(identity, runtime=70253211, driver=70253211))
        assert updated != actual and updated['devices']['0']['pci'] == actual['devices']['0']['pci']


def test_alternate_partition(monkeypatch):
    monkeypatch.setenv('PT_SLURM_CAMPAIGN', 'codex-burst12')
    options = runpy.run_path(str(ROOT / 'bin/ptslurm'))['options']
    with pytest.raises(ValueError, match='alternate unpinned'):
        options('mi300x', 'd12-alt-inventory')
    monkeypatch.setenv('PT_SLURM_PARTITION', 'mi300x')
    with pytest.raises(ValueError, match='first unpinned'):
        options('mi300x', 'd12-inventory')
    result = options('mi300x', 'd12-alt-inventory')
    assert {'--gres=gpu:mi300:1', '--partition=mi300x', '--exclusive'} <= set(result)
    monkeypatch.setenv('PT_SLURM_NODE', 'node')
    with pytest.raises(ValueError, match='alternate unpinned'):
        options('mi300x', 'd12-alt-inventory')
    monkeypatch.setenv('PT_SLURM_PARTITION', 'other')
    with pytest.raises(ValueError, match='unregistered'):
        options('mi300x', 'd12-a-gate')


def test_new_campaign(monkeypatch):
    monkeypatch.setenv('PT_SLURM_CAMPAIGN', 'codex-burst12')
    runner = runpy.run_path(str(ROOT / 'bin/ptslurm'))
    assert runner['ROOT'] != CLI['ROOT']
    assert '--exclusive' in runner['options']('mi300x', 'd12-inventory')
    command = runner['submit'](argparse.Namespace(tag='m12-inventory', device='mi355x', nogpu=False), [])
    subprocess.run(['bash', '-n'], input=command, text=True, check=True)
    assert '--gres=gpu:mi355x:1' in command and '--exclusive' not in command and 'gpu-lock.sh -w 2' in command
    with pytest.raises(ValueError, match='mismatch'):
        runner['options']('gfx1201', 'wh-gate-01')
    monkeypatch.setenv('PT_SLURM_NODE', 'node')
    with pytest.raises(ValueError, match='unpinned'):
        runner['options']('mi300x', 'd12-inventory')


def test_d25d_only_generic():
    info = '''Agent 2
    Name: gfx1201
    Marketing Name: AMD Radeon Graphics
    Compute Unit: 64
    Max Clock Freq. (MHz): 2400
    Segment: GLOBAL; FLAGS: COARSE GRAINED
    Size: 16695296(0xfec000) KB'''
    agents, _ = WORKER['devices'](info, '', '')
    card = dict(sku='G2950200', power_cap_w=304, sclk_mhz=14, mclk_mhz=96, compute_mode=None, memory_mode=None)
    record = dict(agents=agents, cards={'0': card}, gpus='0', idle=True, matches=True,
                  rocm='7.1.0', device='gfx1201', node_sha256='b' * 64)
    pci = dict(vendor='0x1002', device='0x7550', revision='0xc0', vram_bytes=16 * 2**30)
    identity = dict(product='AMD Radeon Graphics', bus='0000:10:00.0', runtime=70125424, driver=70125424, pci=pci)

    def bind(gpu, inventory=record):
        return WORKER['binding'](inventory, 'GPU[0] : PCI Bus: 0000:10:00.0\n', 'Driver version: 6.16.13', [gpu])

    result = bind(identity)
    assert result['devices']['0']['reported_product'] == identity['product']
    assert result['devices']['0']['product'] == 'AMD Radeon RX 9070 XT'
    assert result['devices']['0']['product_witness'] == dict(pci, global_pool_kib=16695296)
    for wrong in (dict(vendor='0x1003'), dict(device='0x7551'), dict(revision='0xc2'), dict(revision='0xc3'),
                  dict(vram_bytes=12 * 2**30), dict(vram_bytes=24 * 2**30), dict(revision=None)):
        with pytest.raises(ValueError, match='witness'):
            bind(dict(identity, pci=dict(pci, **wrong)))
    for product in ('AMD Radeon RX 9070', 'AMD Radeon RX 9070 XT Other'):
        with pytest.raises(ValueError, match='product'):
            bind(dict(identity, product=product), dict(record, agents=[dict(agents[0], product=product)]))
    with pytest.raises(ValueError, match='pool'):
        bind(identity, dict(record, agents=[dict(agents[0], global_pool_kib=None)]))
    with pytest.raises(ValueError, match='cap'):
        bind(identity, dict(record, cards={'0': dict(card, power_cap_w=250)}))
    selector = dict(selector='D25d', device='gfx1201', cu=64, rocm='7.1.0', partition='default',
                    runtime=70125424, power_cap_w=304, exclude_sha256='a' * 64, hip_sha256='c' * 64,
                    witness=WORKER['D25D'])
    matches = WORKER['binding_matches']
    actual = dict(result, hip_sha256=selector['hip_sha256'])
    assert matches(dict(kind='gate', binding=selector), actual, ['true'])
    for changed in (dict(witness={}), dict(selector='D25c'), dict(refused={'d' * 64: {}}),
                    dict(exclude_sha256=result['node_sha256'])):
        assert not matches(dict(kind='gate', binding=dict(selector, **changed)), actual, ['true'])
    assert not matches(dict(kind='timed', binding=selector), actual, ['true'])


def test_missing_worker_freeze(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('PT_CPU_ONLY', '0')
    command = ['touch', 'launched']
    with pytest.raises(ValueError, match='requires a freeze'):
        WORKER['execute'](dict(cpu_only=False), 'no-freeze', command)
    with pytest.raises(ValueError, match='unmasked'):
        WORKER['execute'](dict(cpu_only=True), 'no-freeze', command)
    assert not Path('launched').exists()
    monkeypatch.setenv('PT_CPU_ONLY', '1')
    monkeypatch.setenv('HIP_VISIBLE_DEVICES', '-1')
    monkeypatch.setenv('ROCR_VISIBLE_DEVICES', '')
    assert WORKER['execute'](dict(cpu_only=True), 'masked', command) == 0 and Path('launched').exists()


def test_frozen_deadline():
    bounded = WORKER['bounded']
    deadline = '2026-12-18T03:30:00-08:00'
    command = ['python3', '-B', 'w.py', 'timed']
    now = datetime.fromisoformat('2026-12-18T11:29:40+00:00')
    assert bounded({}, command, now) == command
    for plan in (dict(deadline=deadline), dict(d25=dict(rule=dict(deadline=deadline)))):
        assert bounded(plan, command, now) == ['timeout', '-k', '3s', '17s', *command]
        for late in ('11:29:59', '11:30:00', '11:35:03'):
            with pytest.raises(ValueError, match='expired'):
                bounded(plan, command, datetime.fromisoformat('2026-12-18T' + late + '+00:00'))


def test_inventory_binding(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key, value in dict(SLURM_JOB_ID='843', SLURM_JOB_NAME='pt-inventory', SLURM_JOB_NUM_NODES='1',
                           SLURM_JOB_GPUS='0', SLURMD_NODENAME='node', PT_CPU_ONLY='0').items():
        monkeypatch.setenv(key, value)
    main = WORKER['main']
    monkeypatch.setitem(main.__globals__, 'inventory', lambda device: dict(matches=True, idle=True, rocm='7.1.0'))
    monkeypatch.setitem(main.__globals__, 'admit', lambda record: record.update(binding='checked'))
    monkeypatch.setitem(main.__globals__, 'execute', lambda *args: pytest.fail('unexpected payload'))
    monkeypatch.setitem(main.__globals__, 'probe', lambda name, *args: 'Counter_Name: RAW\n')
    Path('available').write_text('Counter_Name: RAW\n')
    for device in ('mi300x', 'mi325x', 'gfx1201'):
        assert main(device, 'inventory') == 0
        receipt = json.loads(Path('receipt.json').read_bytes())
        assert ('binding' in receipt) == (device == 'mi300x')
        assert 'command_sha256' not in receipt and 'returncode' not in receipt


def test_refusals(monkeypatch):
    for args in (['submit', 'mi300x', '../other'], ['status', 'x', '--', 'true']):
        with pytest.raises(ValueError):
            CLI['main'](args)
    monkeypatch.setenv('PT_SLURM_GPUS', '0')
    with pytest.raises(ValueError):
        CLI['options']('gfx1201', 'test')
    monkeypatch.delenv('SLURM_JOB_ID', raising=False)
    with pytest.raises(SystemExit, match='allocation'):
        WORKER['main']('mi300x', 'test')


def test_idle():
    use = 'GPU[0] : GPU use (%): 0\n'
    empty = 'No KFD PIDs currently running'
    assert WORKER['idle'](use, empty, '0')
    none = 'PID 30 is using 0 DRM device(s)'
    assert WORKER['idle'](use, none, '0')
    assert not WORKER['idle'](use, none + '\nPID 23 is using 1 DRM device(s): 0', '0')
    assert not WORKER['idle'](use, none + '\nUnable to get PID 32', '0')
    assert not WORKER['idle'](use, empty, '0,1')
    for loads, pids in [(use, ''), (use, 'PID 5 is using 1 DRM device(s): 0'), ('', empty),
                        (use * 2, empty), (use + 'GPU[1] : GPU use (%): 1', empty)]:
        assert not WORKER['idle'](loads, pids, '0')


def test_independent_device_views():
    info = 'Agent 1\n Name: CPU\nAgent 2\n Name: gfx942\n Marketing Name: AMD Instinct MI300X\n Compute Unit: 304\n'
    smi = '''GPU[3] : Card SKU: 123
GPU[3] : Max Graphics Package Power (W): 750.0
GPU[3] : sclk clock level: 0 (800Mhz)
GPU[3] : mclk clock level: 1 (1300MHz)'''
    agents, cards = WORKER['devices'](info, smi, 'GPU[3] : Compute Partition: SPX\nGPU[3] : Memory Partition: NPS1')
    assert agents == [dict(arch='gfx942', product='AMD Instinct MI300X', cu=304, max_mhz=None)]
    assert cards == {'3': dict(sku='123', power_cap_w=750, compute_mode='SPX', memory_mode='NPS1',
                               sclk_mhz=800, mclk_mhz=1300)}
    assert WORKER['devices']('', 'GPU[1] : read failed', '')[1]['1']['power_cap_w'] is None


def test_admission():
    product = 'AMD Instinct MI300X'
    agent = dict(arch='gfx942', product=product, cu=304, max_mhz=2100)
    card = dict(sku='123', power_cap_w=750, sclk_mhz=800, mclk_mhz=1300, compute_mode='SPX', memory_mode='NPS1')
    record = dict(agents=[agent, agent], cards={'0': card, '1': card}, gpus='0,1', idle=True, matches=True,
                  rocm='7.1.0', device='mi300x', node_sha256='a' * 64)
    buses = 'GPU[0] : PCI Bus: 0000:10:00.0\nGPU[1] : PCI Bus: 0000:20:00.0\n'
    driver = 'Driver version: 6.16.13'
    identities = [dict(product=product, runtime=70125424, driver=70125424, bus=f'0000:{addr}:00.0')
                  for addr in ('20', '10')]
    bind = WORKER['binding']
    pin = bind(record, buses, driver, identities)
    assert pin['devices']['0']['smi'] == '1' and pin['devices']['1']['smi'] == '0'
    assert bind(record, buses, driver, identities[::-1]) != pin
    assert bind(dict(record, node_sha256='b' * 64), buses, driver, identities) != pin
    for change in [dict(agents=[dict(agent, cu=38)] * 2), dict(cards={}), dict(gpus='1'), dict(rocm='7.2.0'),
                   dict(idle=False), dict(cards={'0': card, '1': dict(card, power_cap_w=600)})]:
        with pytest.raises(ValueError):
            bind(dict(record, **change), buses, driver, identities)
    for field in card:
        broken = dict(card, **{field: None})
        with pytest.raises(ValueError):
            bind(dict(record, cards={'0': broken, '1': broken}), buses, driver, identities)
    with pytest.raises(ValueError, match='PCI'):
        bind(record, buses, driver, identities[:1] * 2)
    with pytest.raises(ValueError, match='HIP'):
        bind(record, buses, driver, [dict(row, runtime=71600000) for row in identities])


def test_d21b_witness_and_exclusion(monkeypatch):
    rule = WORKER['D21B']
    addresses = [f'0000:{index + 1:02x}:00.0' for index in range(8)]
    monkeypatch.setitem(rule, 'smi0_bus_sha256', hashlib.sha256(addresses[0].encode()).hexdigest())
    bus = ''.join(f'GPU[{index}] : PCI Bus: {address}\n' for index, address in enumerate(addresses))
    pci = dict(vendor='0x1002', device='0x74a1', revision='0x00', vram_bytes=201310208 * 1024)
    identities = [dict(bus=address, product=WORKER['GENERIC'], runtime=70125424, driver=70125424, pci=pci)
                  for address in reversed(addresses)]
    agent = dict(product=WORKER['GENERIC'], arch='gfx942', cu=304, max_mhz=2100, global_pool_kib=201310208)
    card = dict(sku='M3000100', compute_mode='SPX', memory_mode='NPS1', power_cap_w=750, sclk_mhz=136, mclk_mhz=900)
    cards = {str(index): card.copy() for index in range(8)}
    record = dict(agents=[agent] * 8, device='mi300x', cards=cards, gpus='0,1,2,3,4,5,6,7', idle=True, matches=True,
                  rocm='7.1.0', node_sha256=rule['node_sha256'])

    def bind(rows=identities):
        return WORKER['binding'](record, bus, 'Driver version: 7.1.9', rows)

    actual = bind()
    assert list(actual['excluded']) == ['7'] and len(actual['devices']) == 7
    assert actual['devices']['0']['smi'] == '7' and actual['devices']['0']['product'] == 'AMD Instinct MI300X'
    cards['7']['mclk_mhz'] = None
    sparse = bind()
    assert sparse['excluded']['0']['reason'] == ['mclk_mhz'] and '0' not in sparse['devices']
    for broken in (dict(vendor='0x1001'), dict(device='0x74a5'), dict(revision='0x01'), dict(vram_bytes=191 << 30)):
        with pytest.raises(ValueError, match='witness'):
            bind([identities[0], dict(identities[1], pci=dict(pci, **broken)), *identities[2:]])
    for field, bad in (('power_cap_w', 700), ('compute_mode', 'CPX'), ('memory_mode', 'NPS4'), ('sku', 'M325')):
        with monkeypatch.context() as patch:
            patch.setitem(cards['1'], field, bad)
            with pytest.raises(ValueError, match='D21b'):
                bind()
    for row in cards.values():
        row['sclk_mhz'] = None
    with pytest.raises(ValueError, match='no complete device'):
        bind()


def test_e88_worker_pin():
    source = CLI['worker_source']
    assert source('mi300x', 'inventory') == (ROOT / 'slurm_worker.py').read_bytes()
    for device, tag in [('mi300x', 'wh-first-01'), ('gfx1201', 'wh-repeat-05')]:
        with pytest.raises(ValueError, match='E88'):
            source(device, tag)


def test_d21c_unpinned(monkeypatch):
    for key in ('NODE', 'EXCLUDE', 'PARTITION', 'GPUS'):
        monkeypatch.delenv('PT_SLURM_' + key, raising=False)
    options = CLI['options']
    for tag in ('inventory-300c', 'inventory-300c2'):
        assert '--gres=gpu:gfx942-mi300x:1' in options('mi300x', tag)
        with pytest.raises(ValueError, match='unpinned'):
            options('mi325x', tag)
        for key, value in [('NODE', 'picked'), ('EXCLUDE', 'dropped'), ('PARTITION', 'other'), ('GPUS', '8')]:
            with monkeypatch.context() as patch:
                patch.setenv('PT_SLURM_' + key, value)
                with pytest.raises(ValueError, match='unpinned'):
                    options('mi300x', tag)


@pytest.mark.parametrize('product', ['AMD Instinct MI300X', 'AMD Radeon Graphics'])
def test_d21c_allocation(product):
    rule = WORKER['D21B']
    agent = dict(product=product, arch='gfx942', cu=304, max_mhz=2100, global_pool_kib=rule['global_pool_kib'])
    card = dict(sku='M3000100', compute_mode='SPX', memory_mode='NPS1', power_cap_w=750, sclk_mhz=136, mclk_mhz=900)
    actual = dict(agents=[agent], cards={'0': card}, device='mi300x', gpus='0', idle=True, matches=True,
                  rocm='7.1.0', node_sha256='a' * 64, d21c=True)
    pci = dict(vendor='0x1002', device='0x74a1', revision='0x00', vram_bytes=192 << 30)
    entry = dict(bus='0000:10:00.0', product=product, runtime=70125424, driver=70125424, pci=pci)

    def admit():
        return WORKER['binding'](actual, 'GPU[0] : PCI Bus: 0000:10:00.0\n', 'Driver version: 7.1.9', [entry])

    result = admit()
    assert not result['excluded'] and result['d21b']['node_sha256'] == actual['node_sha256']
    assert result['devices']['0']['product_witness']['device'] == '0x74a1'
    entry['pci'] = dict(pci, device='0x74a5')
    with pytest.raises(ValueError, match='witness'):
        admit()
    entry['pci'] = pci
    card['mclk_mhz'] = None
    with pytest.raises(ValueError, match='no complete device'):
        admit()


def test_frozen_measurement(tmp_path):
    artifact = tmp_path / 'probe'
    artifact.write_bytes(b'original')
    record = dict(binding=dict(node_sha256='a' * 64, devices={'0': dict(bus_sha256='b' * 64)}), worker='c' * 64)
    plan = dict(binding=record['binding'], ordinals=['0'], commands={'example': ['probe']},
                worker_sha256=record['worker'], files={'probe': WORKER['digest'](artifact)})
    raw = json.dumps(plan).encode()
    prior = dict(sha256=hashlib.sha256(raw).hexdigest(), commit='d' * 40)
    check = WORKER['check_freeze']
    args = (prior, raw, 'example', ['probe'], tmp_path)
    assert check(record, *args) == ['0']
    for change in [dict(worker='e' * 64), dict(binding=dict(record['binding'], node_sha256='f' * 64)),
                   dict(binding=dict(record['binding'], devices={'0': dict(bus_sha256='a' * 64)}))]:
        with pytest.raises(ValueError, match='registered'):
            check(dict(record, **change), *args)
    for tag, command in [('other', ['probe']), ('example', ['different'])]:
        with pytest.raises(ValueError, match='registered'):
            check(record, prior, raw, tag, command, tmp_path)
    artifact.write_bytes(b'changed')
    with pytest.raises(ValueError, match='artifact changed'):
        check(record, *args)
