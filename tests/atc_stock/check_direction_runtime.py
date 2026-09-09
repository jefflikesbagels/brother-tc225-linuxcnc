"""Run every direction pair through the installed ClassicLadder runtime."""

import subprocess
import time

import hal


def setp(name, value):
    subprocess.run(['halcmd', 'setp', name, str(int(value))], check=True,
                   stdout=subprocess.DEVNULL)


def get(name):
    return bool(hal.get_value(name))


def wait_bool(name, expected=True, timeout=.8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if get(name) == expected:
            return
        time.sleep(.005)
    raise AssertionError((name, get(name), expected))


def request(value):
    # The integrated profile connects both established I0 and cycle I8 to P2.
    setp('classicladder.0.in-00', value)
    setp('classicladder.0.in-08', value)


def reset_rotation():
    request(False)
    setp('classicladder.0.in-01', False)
    setp('classicladder.0.in-02', False)
    setp('classicladder.0.in-03', False)
    setp('classicladder.0.in-04', False)
    setp('classicladder.0.in-05', False)
    time.sleep(.02)


observer = hal.component('atc-stock-direction-test')
observer.ready()

# I8 is the cycle program's P2 input. I5 supplies decel for the valid
# same-position case. IW0/IW1 are decoded current and frozen target.
for current in range(1, 11):
    for target in range(1, 11):
        setp('classicladder.0.in-08', 0)
        time.sleep(.008)
        setp('classicladder.0.s32in-00', current)
        setp('classicladder.0.s32in-01', target)
        setp('classicladder.0.in-05', current == target)
        setp('classicladder.0.in-08', 1)
        time.sleep(.012)
        delta = (target - current) % 10
        assert get('classicladder.0.out-18') == (1 <= delta <= 5), (current, target)
        assert get('classicladder.0.out-19') == (6 <= delta <= 9), (current, target)
        assert not (get('classicladder.0.out-18') and
                    get('classicladder.0.out-19')), (current, target)

print('PASS: real ClassicLadder shortest direction for all 100 pocket pairs')

# Fault/settling cases use both copies of P2, exactly as the integrated net.
reset_rotation()
setp('classicladder.0.s32in-00', 0)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
request(True)
wait_bool('classicladder.0.out-02')  # invalid current position

reset_rotation()
setp('classicladder.0.s32in-00', 2)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
request(True)
wait_bool('classicladder.0.out-02')  # same pocket without decel

reset_rotation()
setp('classicladder.0.s32in-00', 1)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
request(True)
wait_bool('classicladder.0.out-00')
setp('classicladder.0.in-01', False)
wait_bool('classicladder.0.out-00', False)
wait_bool('classicladder.0.out-02')  # permission loss

reset_rotation()
setp('classicladder.0.s32in-00', 1)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
setp('classicladder.0.in-02', True)
setp('classicladder.0.in-03', False)
setp('classicladder.0.in-05', True)
request(True)
wait_bool('classicladder.0.out-02', timeout=.8)  # settled mismatch

reset_rotation()
setp('classicladder.0.s32in-00', 1)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
setp('classicladder.0.in-02', True)
setp('classicladder.0.in-03', True)
setp('classicladder.0.in-05', False)
request(True)
wait_bool('classicladder.0.out-02', timeout=.8)  # settled decel absent

reset_rotation()
setp('classicladder.0.s32in-00', 2)
setp('classicladder.0.s32in-01', 2)
setp('classicladder.0.in-01', True)
setp('classicladder.0.in-02', True)
setp('classicladder.0.in-03', True)
setp('classicladder.0.in-05', True)
request(True)
wait_bool('classicladder.0.out-01', timeout=.8)
assert not get('classicladder.0.out-02')

print('PASS: real ClassicLadder invalid/same-pocket, permission, settling and verification cases')
