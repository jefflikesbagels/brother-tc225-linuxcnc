"""Exercise the generated backend against mock pins in a private HAL session."""

import subprocess
import time

import hal


def command(*words):
    subprocess.run(['halcmd', *map(str, words)], check=True,
                   stdout=subprocess.DEVNULL)


def sets(name, value):
    command('sets', name, int(value) if isinstance(value, bool) else value)


def setp(name, value):
    command('setp', name, int(value) if isinstance(value, bool) else value)


def value(name):
    return hal.get_value(name)


def wait_for(name, expected=True, timeout=1.0):
    started = time.monotonic()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value(name) == expected:
            return time.monotonic() - started
        time.sleep(.005)
    raise AssertionError(f'{name} stayed {value(name)!r}; expected {expected!r}')


def raw(code):
    for weight in (1, 2, 4, 8):
        sets(f'atc-tool-bcd{weight}', bool(code & weight))


observer = hal.component('atc-stock-runtime-test')
observer.ready()
pins = hal.get_info_pins()
assert not any('.7i76.' in pin['NAME'] for pin in pins)
assert not any(pin['NAME'].startswith('tc225-atc-') for pin in pins)
assert not any(pin['NAME'].startswith(('joint.0.', 'joint.1.', 'spindle.'))
               for pin in pins)

for signal in (
    'estop-ext', 'mcc-power-ok', 'servo-enable-command',
    'spindle-drive-enable-output', 'alarm-all-ok', 'alarm-monitor-enable',
    'spindle-drive-ready', 'x-is-homed', 'y-is-homed', 'z-is-homed',
    'machine-is-enabled', 'in-position',
):
    sets(signal, True)
sets('cycle-idle', False)
sets('cycle-stop-pressed', False)
sets('spindle-enable', False)
sets('spindle-accurate-stop-in-place', True)
sets('atc-area-switch', False)
sets('atc-zero-switch', False)
sets('coolant-flood', True)
setp('joint.2.test-pos-fb', 0)
setp('motion.test-analog-out-00', 3)
raw(1)  # physical position 1
time.sleep(.08)  # allow the P0-low target tracker to settle
wait_for('atc-cycle-ready')

setp('motion.test-digital-out-00', True)
wait_for('atc-oriented')
wait_for('coolant-pump-on', False)

# At the change position, position 1 -> 3 is the increasing/CCW direction.
sets('atc-area-switch', True)
sets('atc-zero-switch', True)
setp('joint.2.test-pos-fb', 50)
setp('motion.test-digital-out-02', True)
wait_for('atc-rotate-ccw')
assert value('atc-rotate-cw') is False

# Target plus decel latches the hard stop, then the 0.3 s ladder timer verifies.
raw(2)  # measured code for physical position 3
stop_started = time.monotonic()
sets('atc-tool-decel', True)
wait_for('atc-rotate-ccw', False)
hard_stop_latency = time.monotonic() - stop_started
assert hard_stop_latency < .05, hard_stop_latency
wait_for('atc-rotation-hit')
# Once hit, encoder/decel bounce must never restart either direction.
raw(0)
sets('atc-tool-decel', False)
time.sleep(.03)
assert value('atc-rotate-ccw') is False
assert value('atc-rotate-cw') is False
raw(2)
sets('atc-tool-decel', True)
wait_for('atc-rotation-verified', timeout=.8)

setp('motion.test-digital-out-02', False)
setp('motion.test-digital-out-03', True)
sets('atc-area-switch', False)
sets('atc-zero-switch', False)
setp('joint.2.test-pos-fb', 0)
sets('tool-change-request', True)
wait_for('atc-cycle-finished')
wait_for('tool-change-confirmed')
wait_for('coolant-pump-on')

# A target change during rotation drops the hard output, faults the cycle, and
# clears only after P0 is low and the machine is disabled.
setp('motion.test-digital-out-03', False)
setp('motion.test-digital-out-00', False)
sets('tool-change-request', False)
time.sleep(.05)
setp('motion.test-analog-out-00', 4)
time.sleep(.05)
setp('motion.test-digital-out-00', True)
wait_for('atc-oriented')
sets('atc-area-switch', True)
sets('atc-zero-switch', True)
setp('joint.2.test-pos-fb', 50)
sets('atc-tool-decel', False)
setp('motion.test-digital-out-02', True)
wait_for('atc-rotate-ccw')
setp('motion.test-analog-out-00', 5)
wait_for('atc-cycle-fault')
assert value('atc-rotate-cw') is False
assert value('atc-rotate-ccw') is False
setp('motion.test-digital-out-02', False)
setp('motion.test-digital-out-00', False)
time.sleep(.05)
assert value('atc-cycle-fault') is True
sets('machine-is-enabled', False)
wait_for('atc-cycle-fault', False)

# Even a forced stale/malformed ladder direction cannot pass the independent
# hard gate when the sampled encoder code is unmapped.
sets('machine-is-enabled', True)
sets('atc-area-switch', False)
sets('atc-zero-switch', False)
setp('joint.2.test-pos-fb', 0)
raw(0)
setp('motion.test-analog-out-00', 1)
time.sleep(.05)
setp('motion.test-digital-out-00', True)
wait_for('atc-oriented')
sets('atc-area-switch', True)
sets('atc-zero-switch', True)
setp('joint.2.test-pos-fb', 50)
command('unlinkp', 'classicladder.0.out-18')
sets('atc-stock-want-ccw', True)
setp('motion.test-digital-out-02', True)
time.sleep(.03)
assert value('atc-stock-start-pocket-is-valid') is False
assert value('atc-rotate-ccw') is False
assert value('atc-rotate-cw') is False

print('PASS: real stock HAL/ClassicLadder success, hard stop/bounce, target-change and invalid-start inhibits, coolant, ack and fault reset')
print(f'Observed hard-stop latency <= {hard_stop_latency * 1000:.1f} ms with 1.5 ms servo period')
