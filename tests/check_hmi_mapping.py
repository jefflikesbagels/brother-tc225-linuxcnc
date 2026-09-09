"""Static signal-path coverage, including button merges and enable sequencing."""
from pathlib import Path
import re
import csv
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'qtvcp/screens/brother_tc225'))
from signal_map import inventory
from docs.io.generate_hal_mapping import render
hmi=(ROOT/'tc225-hmi.hal').read_text()
post=(ROOT/'custom_postgui.hal').read_text()
io=(ROOT/'tc225-io.hal').read_text()
startup=(ROOT/'atc/backends/modules.hal').read_text()
assert io == render()
for n in range(1,9):
    assert f'net hmi-button-{n} => hmi-ui-{n}.in0' in hmi
    assert f'net gui-hmi-request-{n} => hmi-ui-{n}.in1' in hmi
    assert f'net hmi-button-{n}-combined <= hmi-ui-{n}.out => debounce.0.{n-1}.in' in hmi
    assert f'net gui-hmi-request-{n} <= brother_tc225.hmi-request-{n}' in post
    assert hmi.index(f'addf hmi-ui-{n} servo-thread') < hmi.index('addf debounce.0 servo-thread')
for i,name in enumerate(('start','stop'),8):
    assert f'net cycle-{name}-button => cycle-ui-{name}.in0' in hmi
    assert f'net gui-cycle-{name}-request => cycle-ui-{name}.in1' in hmi
    assert f'net cycle-{name}-combined <= cycle-ui-{name}.out => debounce.0.{i}.in' in hmi
    assert f'net gui-cycle-{name}-request <= brother_tc225.cycle-{name}-request' in post
assert 'net cycle-stop-pressed <= debounce.0.9.out => halui.program.stop' in hmi
assert 'net cycle-stop-pressed => cycle-reset-stop.in1' in hmi
assert 'net mcc-enable-command => hm2_7i76e.0.7i76.0.0.output-00' in io
assert 'net servo-enable-command => hm2_7i76e.0.7i76.0.0.output-01' in io
assert 'net servo-enable-button => debounce.0.10.in' in hmi
assert 'setp servo-enable-delay.on-delay 1.0' in hmi
assert 'setp spindle-drive-enable-delay.on-delay 1.0' in hmi
assert 'net mcc-confirmed => servo-enable-delay.in' in hmi
assert 'net servo-enable-command <= servo-enable-delay.out' in hmi
assert 'net spindle-drive-enable-output <= spindle-drive-enable-delay.out' in hmi
assert 'setp servo-drive-alarm-reset-pulse.width 0.5' in hmi
assert 'setp alarm-wait-delay.on-delay 0.5' in hmi
assert 'net alarm-monitor-enable => alarm-fault.in0' in hmi
assert 'net spindle-drive-healthy <= hm2_7i76e.0.7i76.0.0.input-29' in io
assert 'net spindle-drive-healthy => alarm-all-ok.in1' in hmi
assert 'net servo-enable-fault => servo-enable-reset-all.in1' in hmi
assert 'net coolant-washdown-selected <= hmi-valve.out' in hmi
assert 'net flood-coolant-valve => hm2_7i76e.0.7i76.0.0.output-07' in io
assert 'net coolant-pump-on => hm2_7i76e.0.7i76.0.0.output-09' in io
assert 'net washdown-gun-valve => hm2_7i76e.0.7i76.0.0.output-11' in io
assert 'net coolant-washdown-selected => hm2_7i76e.0.7i84.0.5.output-13' in io
assert not re.search(r'^net .*hm2_7i76e\.0\.7i76\.0\.0\.output-15$', io, re.MULTILINE)
assert 'net coolant-washdown-selected => coolant-washdown-not.in coolant-washdown-enable.in1' in startup
assert 'net coolant-flood-selected <= coolant-washdown-not.out => coolant-flood-enable.in1' in startup
assert 'net coolant-pump-on => coolant-flood-enable.in0 coolant-washdown-enable.in0' in startup
assert 'net flood-coolant-valve <= coolant-flood-enable.out' in startup
assert 'net washdown-gun-valve <= coolant-washdown-enable.out' in startup
for function in ('coolant-washdown-not', 'coolant-flood-enable', 'coolant-washdown-enable'):
    assert f'addf {function} servo-thread' in startup
    assert startup.index('addf tc225-atc-cycle servo-thread') < startup.index(f'addf {function} servo-thread')
    assert startup.index(f'addf {function} servo-thread') < startup.index('addf hm2_7i76e.0.write servo-thread')
assert 'coolant-valve-flood-gun-switch' not in io + hmi + startup
assert 'machine-is-enabled' not in post
# Every assigned CSV terminal must have exactly one matching diagnostic row.
rows = inventory(ROOT)
with (ROOT/'docs/io/tc225-signals.csv').open() as source:
    assigned = [row for row in csv.DictReader(source)
                if not row['description'].strip().lower().startswith('unused')]
assert len([row for row in rows if row.group != '7i85']) == len(assigned)
for terminal in assigned:
    number = terminal['signal'].rsplit('_', 1)[1]
    output = terminal['signal'].startswith('output_')
    matches = [row for row in rows if row.group == terminal['board']
               and row.output == output and row.label.startswith(number+' · ')]
    assert len(matches) == 1, terminal
    assert ' '.join(matches[0].label.split(' · ', 1)[1].split()) == ' '.join(terminal['description'].split())
# A pin may join a single HAL net only, including post-GUI pins.
nets={}
for filename in ('tc225-hardware.hal','tc225-motion.hal','tc225-io.hal','tc225-hmi.hal','custom_postgui.hal'):
    for line in (ROOT/filename).read_text().splitlines():
        tokens=line.split('#')[0].split()
        if not tokens or tokens[0]!='net':continue
        for pin in tokens[2:]:
            if pin in ('<=','=>','<=>'):continue
            assert nets.get(pin,tokens[1])==tokens[1], (pin,nets.get(pin),tokens[1])
            nets[pin]=tokens[1]
print(f'PASS: {len(assigned)} assigned CSV terminals, ten button paths, debounce order, Cycle Stop and single-net ownership')
