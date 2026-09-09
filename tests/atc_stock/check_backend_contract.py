"""Static public-interface and mutual-exclusion checks for both ATC backends."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
modules = (ROOT / 'atc/backends/modules.hal').read_text()
modules += (ROOT / 'atc/rotation-interface.hal').read_text()
stock = (ROOT / 'atc/backends/stock.hal').read_text()
startup = (ROOT / 'atc/startup.hal').read_text()
ini = (ROOT / 'Brother_TC225.ini').read_text()

required = {
    'atc-cycle-request', 'atc-approach-request', 'atc-rotation-request',
    'atc-restore-request', 'atc-requested-position', 'atc-target-position',
    'atc-cycle-ready', 'atc-cycle-fault', 'atc-cycle-finished',
    'atc-at-normal-home', 'atc-at-change-position', 'atc-oriented',
    'spindle-orient', 'atc-rotation-permitted', 'atc-return-permitted',
    'atc-probe-selected', 'atc-selected-probe', 'atc-current-position',
    'atc-rotation-verified', 'atc-rotation-fault', 'atc-rotate-cw',
    'atc-rotate-ccw', 'coolant-pump-on', 'atc-pump-button',
    'atc-program-stop', 'tool-change-confirmed',
}


def net_names(text):
    return {
        words[1]
        for line in text.splitlines()
        if (words := line.split('#', 1)[0].split()) and words[0] == 'net'
    }


for name in required:
    assert name in net_names(modules), ('module backend', name)
    assert name in net_names(stock), ('stock backend', name)

assert startup.strip().endswith('source [ATC]BACKEND')
assert startup.count('source [ATC]BACKEND') == 1
assert 'BACKEND = atc/backends/modules.hal' in ini
assert modules.count('loadrt tc225_atc_') == 3
assert 'loadrt tc225_atc_' not in stock
for pin in ('motion.probe-input', 'hmi-pump.out', 'hmi-pump.clk',
            'halui.program.stop', 'iocontrol.0.tool-prepared'):
    assert f'unlinkp {pin}' in modules
    assert f'unlinkp {pin}' in stock

assert modules.index('addf tc225-atc-rotation') < modules.index(
    'addf classicladder.0.refresh') < modules.index('addf hm2_7i76e.0.write')
assert stock.index('addf classicladder.0.refresh') < stock.index(
    'addf atc-stock-hit-set') < stock.index('addf atc-stock-hard-rotate')
assert stock.index('addf atc-stock-hard-rotate') < stock.index(
    'addf atc-stock-drive-ccw') < stock.index('addf hm2_7i76e.0.write')
assert 'atc-stock-start-pocket-is-valid' in stock
assert 'atc-stock-authority-ccw' in stock and 'atc-stock-authority-cw' in stock

print('PASS: mutually exclusive selector and matching ATC public backend contracts')
