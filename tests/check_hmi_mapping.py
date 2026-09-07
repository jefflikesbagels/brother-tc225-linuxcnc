"""Static signal-path coverage, including button merges and unchanged MCC source."""
from pathlib import Path
import re
import csv
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'qtvcp/screens/brother_tc225'))
from signal_map import inventory
hmi=(ROOT/'tc225-hmi.hal').read_text()
post=(ROOT/'custom_postgui.hal').read_text()
io=(ROOT/'tc225-io.hal').read_text()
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
assert 'net machine-is-enabled => hm2_7i76e.0.7i76.0.0.output-00' in io
assert 'machine-is-enabled' not in post
# Every assigned CSV terminal must have exactly one matching diagnostic row.
rows = inventory(ROOT)
with (ROOT/'docs/io/tc225-signals.csv').open() as source:
    assigned = [row for row in csv.DictReader(source)
                if row['description'].strip().lower() != 'unused']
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
