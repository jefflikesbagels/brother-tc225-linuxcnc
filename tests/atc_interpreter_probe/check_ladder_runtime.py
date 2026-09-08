"""Real HAL test driver, ONLY for the isolated run_ladder.hal fixture.

It refuses a session containing Mesa or motion. No physical output pins exist
in the intended namespace. Never run directly against the machine session.
"""
import time
import subprocess
import hal

driver = hal.component('tc225-atc-test-driver')
driver.ready()
pins = hal.get_info_pins()
assert not any(pin['NAME'].startswith(('hm2_', 'motion.', 'joint.', 'spindle.')) for pin in pins)
assert hal.get_value('test-request') is False
guard = 'tc225-atc-rotation.'


def setpin(name, value):
    hal.set_p(guard + name, str(value))


def setsignal(name, value):
    subprocess.run(['halcmd', 'sets', name, str(int(bool(value)))], check=True)


def wait_for(name, expected=True, timeout=1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if hal.get_value(name) == expected:
            return
        time.sleep(.005)
    raise AssertionError(f'{name}: expected {expected}, got {hal.get_value(name)}')


def code(value):
    for weight in (1, 2, 4, 8):
        setpin(f'bcd{weight}', bool(value & weight))


def reset(current=0, target=2):
    setsignal('test-request', False)
    wait_for('test-fault', False)
    wait_for('test-verified', False)
    # Allow timers and guard state to see request-low before starting again.
    time.sleep(.05)
    setsignal('test-permitted', True)
    setsignal('test-decel', False)
    code(current)
    setpin('target-position', target)
    setsignal('test-request', True)


production_codes = (1, 3, 2, 6, 7, 5, 4, 12, 13, 15)
for index, raw in enumerate(production_codes):
    setpin(f'codes-{index:02}', raw)
reset(current=production_codes[0])
wait_for(guard+'drive-ccw')
assert not hal.get_value(guard+'drive-cw')
code(production_codes[1])
time.sleep(.025)
assert not hal.get_value('test-hit')  # Target alone is not the stop condition.
setsignal('test-decel', True)
wait_for('test-hit')
wait_for(guard+'drive-ccw', False)
assert not hal.get_value('test-verified')  # Must settle before acknowledging.
wait_for('test-verified', timeout=1)

reset(current=production_codes[0], target=10)
wait_for(guard+'drive-cw')
code(production_codes[9])
setsignal('test-decel', True)
wait_for('test-hit')
setsignal('test-decel', False)
code(14)
time.sleep(.05)
assert not hal.get_value(guard+'drive-cw')  # Bounce cannot restart rotation.
wait_for('test-fault', timeout=1)

reset(current=production_codes[0])
wait_for(guard+'drive-ccw')
setsignal('test-permitted', False)
wait_for('test-fault')
setsignal('test-permitted', True)
time.sleep(.05)
assert not hal.get_value(guard+'drive-ccw')

reset(current=production_codes[0])
wait_for(guard+'drive-ccw')
wait_for('test-fault', timeout=12)  # Real ladder's ten-second overall timeout.
wait_for(guard+'drive-ccw', False)
setsignal('test-request', False)
print('PASS: actual ladder CCW/CW, target+decel, settling, bounce, permission loss and timeout')
