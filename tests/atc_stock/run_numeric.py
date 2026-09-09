"""Run the stock numeric HAL fixture in private IPC/network/filesystem namespaces.

No Mesa driver, motion component, custom ATC module, or physical output is loaded.
Requires bwrap and the installed LinuxCNC stock components. Never connects to an
existing HAL session. Run from any directory with python3.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'atc'))
from settings import Settings
from pocket_map import PocketMap
from stock.numeric import build


def main():
    parts = build(Settings.load(ROOT / 'atc/settings.ini'),
                  PocketMap.load(ROOT / 'atc/pockets.csv'))
    lines = ['loadrt threads name1=servo-thread period1=1500000']
    lines += [f'loadrt {module} names={",".join(names)}'
              for module, names in parts['components'].items()]
    lines += parts['special_loads'] + parts['wiring']
    lines += [f'addf {name} servo-thread' for name in parts['functions']]
    lines += ['start', 'loadusr -w /usr/bin/python3 tests/atc_stock/check_numeric_runtime.py']
    with tempfile.TemporaryDirectory(prefix='atc-stock-numeric-') as directory:
        fixture = Path(directory) / 'numeric.hal'
        fixture.write_text('\n'.join(lines) + '\n')
        environment = os.environ.copy()
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        result = subprocess.run([
            'bwrap', '--die-with-parent', '--ro-bind', '/', '/',
            '--tmpfs', '/opt', '--ro-bind', str(fixture), '/opt/numeric.hal',
            '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/run', '--tmpfs', '/tmp',
            '--unshare-ipc', '--unshare-pid', '--unshare-net', '--setenv', 'HOME', '/tmp',
            '--chdir', str(ROOT), 'halrun', '-f', '/opt/numeric.hal',
        ], text=True, capture_output=True, env=environment, timeout=30)
        print(result.stdout, end='')
        print(result.stderr, end='', file=sys.stderr)
        result.check_returncode()
        # halrun/loadusr exit alone is not sufficient evidence that assertions ran.
        if 'PASS: stock HAL raw-code lookup' not in result.stdout:
            raise RuntimeError('Numeric test did not report completion')


if __name__ == '__main__':
    main()
