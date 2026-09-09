"""Exercise stock numeric adapters ONLY inside the isolated numeric fixture."""
import math
import subprocess
import time
import hal

observer = hal.component('atc-stock-numeric-test')
observer.ready()
pins = hal.get_info_pins()
assert not any(pin['NAME'].startswith(('hm2_', 'motion.', 'joint.', 'spindle.')) for pin in pins)
assert any(pin['NAME'] == 'atc-stock-encoder.out-s' for pin in pins)


def set_signal(name, value):
    subprocess.run(['halcmd', 'sets', name, str(value)], check=True)
    time.sleep(.015)


codes = (1, 3, 2, 6, 7, 5, 4, 12, 13, 15)
for raw in range(16):
    for weight in (1, 2, 4, 8):
        set_signal(f'atc-tool-bcd{weight}', int(bool(raw & weight)))
    expected = codes.index(raw) + 1 if raw in codes else 0
    assert hal.get_value('atc-current-position') == expected, raw

# The second weighted sum freezes the last valid target when P0 rises.
set_signal('atc-cycle-request', 0)
set_signal('atc-requested-position', 3)
set_signal('atc-cycle-request', 1)
assert hal.get_value('atc-stock-cycle-target') == 3
assert hal.get_value('atc-stock-target-equal-latch') is True
for weight in (1, 2, 4, 8):
    set_signal(f'atc-tool-bcd{weight}', int(bool(2 & weight)))
assert hal.get_value('atc-stock-position-equal-latch') is True
set_signal('atc-requested-position', 3.5)
assert hal.get_value('atc-stock-cycle-target') == 3
assert hal.get_value('atc-stock-target-equal-latch') is False
set_signal('atc-cycle-request', 0)
for requested in (-1, 0, .5, 1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10.5, 11, 1e100, 'nan', 'inf', '-inf'):
    set_signal('atc-requested-position', requested)
    value = float(requested)
    expected = int(value) if math.isfinite(value) and 1 <= value <= 10 and value.is_integer() else 0
    assert hal.get_value('atc-target-position') == expected, requested
for height in (-10, -.05, 0, .05, .050001, 50, 'nan', 'inf', '-inf'):
    set_signal('atc-z-position', height)
    value = float(height)
    assert hal.get_value('atc-stock-z-finite') == math.isfinite(value), height
    assert hal.get_value('atc-stock-home-height') == (math.isfinite(value) and abs(value) <= .05), height
    # wcomp intentionally handles the numeric boundary only; the separate
    # atc-stock-z-finite gate qualifies this before cycle permission.
    assert hal.get_value('atc-stock-start-height-ok') == (not math.isnan(value) and value <= .05), height
for speed in (-.051, -.05, 0, .05, .051, 'nan', 'inf', '-inf'):
    set_signal('spindle-vel-fb-rps', speed)
    value = float(speed)
    assert hal.get_value('atc-stock-spindle-speed-zero') == (math.isfinite(value) and abs(value) <= .05), speed

# The independent stock-HAL direction authority must agree with the same
# shortest-path rule as the ladder for every source/target pair.
for current, current_code in enumerate(codes, start=1):
    for target in range(1, 11):
        set_signal('atc-cycle-request', 0)
        set_signal('atc-rotation-request', 0)
        set_signal('atc-requested-position', target)
        for weight in (1, 2, 4, 8):
            set_signal(f'atc-tool-bcd{weight}', int(bool(current_code & weight)))
        set_signal('atc-cycle-request', 1)
        set_signal('atc-rotation-request', 1)
        delta = (target - current) % 10
        ccw = (hal.get_value('atc-stock-ccw-direct')
               or hal.get_value('atc-stock-ccw-wrap'))
        cw = (hal.get_value('atc-stock-cw-direct')
              or hal.get_value('atc-stock-cw-wrap'))
        assert bool(ccw) == (1 <= delta <= 5), (current, target, delta)
        assert bool(cw) == (6 <= delta <= 9), (current, target, delta)
        assert not (ccw and cw), (current, target)
set_signal('atc-rotation-request', 0)
set_signal('atc-cycle-request', 0)
set_signal('atc-requested-position', 1)
for weight in (1, 2, 4, 8):
    set_signal(f'atc-tool-bcd{weight}', 0)
set_signal('atc-cycle-request', 1)
set_signal('atc-rotation-request', 1)
assert hal.get_value('atc-stock-rotation-start-pocket') == 0
assert hal.get_value('atc-stock-start-pocket-is-valid') is False
print('PASS: stock HAL raw-code lookup, exact target validation, Z and spindle thresholds')
